"""Derived fixed wire adapter; no serial import or device entry."""
import struct
from .controls import Refused

class PortIO:
    def __init__(self,port,capture,clock,endpoint):
        self.endpoint=endpoint
        self.port=port;self.capture=capture;self.clock=clock;self.fd=None;self.buffer=bytearray()
        self.entered=False;self.closed=False;self.exit_used=False;self.open_attempted=False;self.close_attempted=False
    def check_fd(self):
        if self.fd is None or not self.port.is_open or self.port.fileno()!=self.fd:
            raise Refused('same FD violated')
    def open(self):
        if self.fd is not None:raise Refused('no reopen')
        # Properties are set before opening. Results reflect requests, not physical lines.
        for name,value in [('baudrate',115200),('bytesize',8),('parity','N'),('stopbits',1),('exclusive',True),('timeout',0.05),('write_timeout',1),('rtscts',False),('dsrdtr',False),('xonxoff',False),('dtr',False),('rts',False),('port',self.endpoint)]:
            setattr(self.port,name,value);self.capture.event({'api':'setattr-before-open','name':name,'value':value,'result':'returned'})
        self.open_attempted=True
        self.port.open();self.fd=self.port.fileno();self.capture.event({'api':'open','result':'returned','fd':self.fd})
    def read_chunk(self,maximum,timeout):
        self.check_fd();self.port.timeout=min(self.clock.left(timeout),timeout)
        available=getattr(self.port,'in_waiting',0)
        data=self.port.read(min(maximum,max(1,available),4096))
        if not isinstance(data,bytes) or len(data)>maximum:raise Refused('serial read contract')
        if data:self.capture.raw('rx',data)
        return data
    def byte(self,timeout):
        while not self.buffer:
            data=self.read_chunk(4096,timeout)
            self.buffer.extend(data)
        value=self.buffer[0];del self.buffer[0];return value
    def read_frame(self,max_wire,timeout):
        end=self.clock.now()+min(timeout,self.clock.left(timeout));wire=bytearray()
        while True:
            left=min(end-self.clock.now(),self.clock.left(timeout))
            if left<=0:raise Refused('frame deadline')
            if not self.buffer:self.buffer.extend(self.read_chunk(4096,left))
            if not self.buffer:continue
            if not wire:
                if self.buffer[0]!=192:raise Refused('unexpected non-SLIP byte')
                wire.append(self.buffer.pop(0))
            stop=self.buffer.find(192)
            count=stop+1 if stop>=0 else len(self.buffer)
            wire.extend(self.buffer[:count]);del self.buffer[:count]
            if len(wire)>max_wire:raise Refused('wire cap')
            if stop>=0:return bytes(wire)
    def write_wire(self,data,timeout):
        self.check_fd();self.port.write_timeout=min(self.clock.left(timeout),timeout)
        self.capture.raw('tx',data)
        try:n=self.port.write(data)
        except BaseException as exc:
            self.capture.event({'api':'write','intended':len(data),'result':'raised','error':type(exc).__name__});raise
        self.capture.event({'api':'write','intended':len(data),'returned':n})
        if n!=len(data):raise Refused('short serial write; no retry')
    def capture_rx(self,raw):pass # Already persisted on each underlying read, before decode.
    def capture_tx(self,raw):pass # Actual write_wire persists every intended byte before API call.
    def _dtr(self,value):
        self.check_fd()
        try:r=self.port.setDTR(value)
        except BaseException as e:
            self.capture.event({'api':'setDTR','value':value,'result':'raised','error':type(e).__name__});raise
        self.capture.event({'api':'setDTR','value':value,'returned':r})
    def _rts_sdk(self,value):
        self.check_fd()
        try:r=self.port.setRTS(value)
        except BaseException as e:
            self.capture.event({'api':'setRTS','value':value,'result':'raised','error':type(e).__name__});raise
        self.capture.event({'api':'setRTS','value':value,'returned':r})
        # Exact fixed SDK _setRTS workaround, including macOS: no hidden call omitted.
        self._dtr(self.port.dtr)
    def enter_rom(self):
        if self.entered:raise Refused('ROM entry replay')
        self.entered=True
        self._rts_sdk(False);self._dtr(False);self.clock.wait(.1)
        self._dtr(True);self._rts_sdk(False);self.clock.wait(.1)
        self._rts_sdk(True);self._dtr(False);self._rts_sdk(True);self.clock.wait(.1)
        self._dtr(False);self._rts_sdk(False)
    def exit_rts(self,value):
        self._rts_sdk(value);return True
    def close(self):
        if self.closed:return
        self.close_attempted=True
        try:self.port.close()
        except BaseException as e:
            self.capture.event({'api':'close','result':'raised','error':type(e).__name__});raise
        self.capture.event({'api':'close','result':'returned','still_open':self.port.is_open})
        if self.port.is_open:raise Refused('serial close not established')
        self.closed=True


class RPC:
    def __init__(self,io,host,clock,budget):self.io=io;self.host=host;self.clock=clock;self.budget=budget;self.stub=False
    def command(self,op,data=b'',checksum=0,response_bytes=0,status_bytes=None):
        expected_status=2 if self.stub else 4
        if status_bytes is None:status_bytes=expected_status
        if status_bytes != expected_status:raise Refused('status shape differs from ROM/stub phase')
        allowed={5,6,7,8,9,10,11,13,20,0xd2}
        if op not in allowed:raise Refused('forbidden opcode')
        request=struct.pack('<BBHI',0,op,len(data),checksum)+data
        self.io.write_wire(self.host.slip_encode(request),self.clock.left())
        raw=self.io.read_frame(2*(8+response_bytes+status_bytes)+2,self.clock.left())
        decoded=self.host.slip_decode(raw,8+response_bytes+status_bytes)
        if len(decoded)!=8+response_bytes+status_bytes:raise Refused('exact response length')
        direction,echo,length,value=struct.unpack('<BBHI',decoded[:8])
        if direction!=1 or echo!=op or length!=response_bytes+status_bytes:
            raise Refused('response correlation/header')
        if decoded[8+response_bytes:]!=b'\0'*status_bytes:raise Refused('nonzero response status/reserved')
        return value,decoded[8:8+response_bytes],raw
    def read_reg(self,address,timeout):
        value,data,_=self.command(10,struct.pack('<I',address),response_bytes=0)
        # esptool loader.check_command/read_reg consumes the ROM response header val;
        # status/reserved bytes are four in ROM and two in stub, and must be zero.
        if data: raise Refused('READ_REG unexpected data')
        if type(value) is not int or not 0<=value<=0xffffffff: raise Refused('READ_REG value')
        return value
    def write_reg(self,address,value,mask,delay,timeout):
        result,data,_=self.command(9,struct.pack('<IIII',address,value,mask,delay),response_bytes=0)
        if data or type(result) is not int: raise Refused('WRITE_REG status')
        return True
    def command_status(self,op,data,timeout):
        if not self.stub or op!=0xd2:raise Refused('D2 requires attested stub')
        self.budget.refresh();return self.command(op,data)[2]
    def read_frame(self,*a):return self.io.read_frame(*a)
    def write_wire(self,*a):return self.io.write_wire(*a)
    def capture_rx(self,*a):pass
    def capture_tx(self,*a):pass
    def sync(self):
        # One command, exactly 8 correlated ROM responses; no SDK loops/discard.
        value,_,_=self.command(8,b'\x07\x07\x12\x20'+32*b'\x55')
        if value==0:raise Refused('unknown resident stub')
        for _ in range(7):
            raw=self.io.read_frame(26,self.clock.left())
            d=self.host.slip_decode(raw,12)
            if len(d)!=12:raise Refused('sync response length')
            direction,op,length,value=struct.unpack('<BBHI',d[:8])
            if (direction,op,length)!=(1,8,4) or value==0 or d[8:]!=b'\0'*4:
                raise Refused('ROM sync response/stub detection')
    def start_stub(self,plans):
        for op,body,checksum in plans.ram_plan():self.command(op,body,checksum)
        raw=self.io.read_frame(10,self.clock.left())
        if self.host.slip_decode(raw,4)!=b'OHAI':raise Refused('missing exact stub OHAI')
        self.stub=True
    def d2_window(self,offset,collector,clock):
        body=struct.pack('<IIII',offset,1048576,4096,1)
        raw=self.command_status(0xd2,body,clock.left())
        # Host Collector owns bounded frame/ACK/hash semantics; adapter only supplies transport.
        return raw

