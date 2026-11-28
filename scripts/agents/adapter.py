"""Private one-task serial protocol adapter; live launch is independently gated.
No serial, managed API or SDK import occurs at module load. No Store finalizer.
"""
import hashlib,importlib,json,os,secrets,stat,struct,sys,time
from pathlib import Path

TASK='stub-backup-once-20261107-f31185aa'
DEVICE='espocket-s3-a0f262e30b68'
PORT='/dev/cu.usbmodem101'
HOST=Path(os.environ['ESPOCKET_SECURITY_MONITOR_HOST_ROOT']).expanduser().resolve() if os.environ.get('ESPOCKET_SECURITY_MONITOR_HOST_ROOT') else None
HOST_SHA='013033459dc04fb0910a96fbedf53f4c53c43c3225bb73ada54faa043be7f5a7'
IDENTITY={'pid':'4097','vid':'12346','usb_serial':'A0:F2:62:E3:0B:68'}
LABEL='dfe600f18'

class Refused(RuntimeError):pass


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return h.hexdigest()


def fixed_host():
    if HOST is None:
        raise Refused('reviewed security-monitor host injection required; set ESPOCKET_SECURITY_MONITOR_HOST_ROOT')
    m=HOST/'manifest.json'
    if sha(m)!=HOST_SHA:raise Refused('host manifest drift')
    for row in json.loads(m.read_text())['files']:
        p=Path(row['path'])
        if p.parent!=HOST or p.is_symlink() or sha(p)!=row['sha256']:
            raise Refused('host fixed file drift')
    sys.path.insert(0,str(HOST))
    return tuple(importlib.import_module(n) for n in ('controls','plans','verify','inventory'))


def validate_security_capture_contract(policy):
    """Validate pre-open shape constraints; API value is post-open evidence."""
    if not isinstance(policy,dict) or not policy.get('evidence') or policy.get('request_response_bytes') != 20:
        raise Refused('incomplete security capture contract')
    if policy.get('required_chip_id') != 9 or policy.get('forbidden_flags_mask') != 5:
        raise Refused('unbound security shape policy')
    if policy.get('flash_crypt_cnt_rule') != 'bit_count_even':
        raise Refused('unbound security parity policy')
    values=policy.get('supported_values')
    if values is not None:
        if type(values) is not list: raise Refused('invalid security API constraint')
        for v in values:
            if type(v) is not int or not 0<=v<=0xffffffff: raise Refused('invalid security API constraint')
    return policy


def local_gate(binding,env,package_sha):
    # Runs before importing serial, managed APIs or enumerating/opening any port.
    if not isinstance(binding,dict):raise Refused('missing binding')
    for key in ('device_generation','device_operation','token_sha256','review','package_manifest_sha256'):
        if not binding.get(key):raise Refused('null binding '+key)
    if binding.get('task_id')!=TASK or binding.get('device_id')!=DEVICE:
        raise Refused('task/device binding drift')
    if binding.get('owner')!='codex-01a153ef' or binding.get('coordinator_generation')!=2:
        raise Refused('owner fence drift')
    if type(binding['device_generation']) is not int or binding['device_generation']<=11:
        raise Refused('old/invalid generation')
    if binding.get('device_go') is not True or binding['package_manifest_sha256']!=package_sha:
        raise Refused('no fixed reviewed Device GO')
    if binding.get('expected_label')!=LABEL or binding.get('identity')!=IDENTITY or binding.get('port')!=PORT:
        raise Refused('fixed identity/image drift')
    token=env.get('ESPOCKET_DEVICE_TOKEN','')
    if not token or hashlib.sha256(token.encode()).hexdigest()!=binding['token_sha256']:
        raise Refused('managed token drift')
    if env.get('ESPOCKET_DEVICE_ID')!=DEVICE or env.get('ESPOCKET_DEVICE_GENERATION')!=str(binding['device_generation']):
        raise Refused('managed env drift')
    review=binding['review']
    if not isinstance(review,dict) or set(review)!={'path','sha256'} or sha(review['path'])!=review['sha256']:
        raise Refused('independent review reference')
    data=json.loads(Path(review['path']).read_text())
    if data.get('status')!='PASS' or data.get('task_id')!=TASK or data.get('package_manifest_sha256')!=package_sha:
        raise Refused('review is not current task package PASS')
    if data.get('independent') is not True or data.get('device_entry_reviewed') is not True:
        raise Refused('missing independent device-entry review')
    if binding.get('security_api_policy')!=data.get('security_api_policy') or not isinstance(binding.get('security_api_policy'),dict):
        raise Refused('unbound security field policy')
    policy=binding['security_api_policy']
    # API value is post-open evidence; only shape constraints are checked here.
    validate_security_capture_contract(policy)
    if binding.get('closure_guard_reviewed') is not True or data.get('closure_guard_reviewed') is not True:
        raise Refused('UNKNOWN ending not independently reviewed')
    return binding


class Clock:
    def __init__(self,now=time.monotonic,sleep=time.sleep):
        self.now=now;self.sleep=sleep;self.start=now();self.phase_end=self.start+60
        self.cleanup_started=False
    def left(self,limit=3):
        left=min(self.start+2100,self.phase_end)-self.now()
        if left<=0:raise Refused('absolute phase/overall deadline')
        return min(limit,left)
    def cleanup(self):
        if self.cleanup_started:raise Refused('exit replay')
        self.cleanup_started=True;self.phase_end=min(self.start+2100,self.now()+120)
    def wait(self,seconds):
        if self.left(seconds)<seconds:raise Refused('sleep crosses deadline')
        self.sleep(seconds);self.left()


class Capture:
    """All raw and events retained; delegated budget checks/commits use st_blocks."""
    def __init__(self,rx,tx,events,budget):self.rx=rx;self.tx=tx;self.events=events;self.budget=budget
    def raw(self,kind,data):
        f=self.rx if kind=='rx' else self.tx
        self.budget.before(kind,len(data))
        if f.write(data)!=len(data):raise Refused('short raw evidence write')
        f.flush();self.budget.after(kind,f)
    def event(self,value):
        data=(json.dumps(value,separators=(',',':'))+'\n').encode()
        self.budget.before('other',len(data))
        if self.events.write(data)!=len(data):raise Refused('short event evidence write')
        self.events.flush();self.budget.after('other',self.events)


class DiskGuard:
    def __init__(self,inventory,roots=()):
        self.inventory=inventory;self.roots=roots;self.files={};self.refresh()
    def refresh(self):
        self.snapshot=self.inventory.measure(self.roots);self.totals=dict(self.snapshot['allocated'])
        for fd,(category,previous) in list(self.files.items()):
            self.files[fd]=(category,os.fstat(fd).st_blocks*512)
    def before(self,category,n):
        from controls import CAPS
        p=dict(self.totals);p[category]+=n+65536
        if category!='other':p['other']+=1048576
        if any(p[k]>CAPS[k] for k in CAPS) or sum(p.values())>251*1048576:
            raise Refused('complete allocated budget/cleanup reserve')
    def track(self,category,stream):self.files[stream.fileno()]=(category,os.fstat(stream.fileno()).st_blocks*512)
    def after(self,category,stream):
        fd=stream.fileno();allocated=os.fstat(fd).st_blocks*512
        if fd not in self.files:raise Refused('untracked evidence/image stream')
        oldcat,old=self.files[fd]
        if category!=oldcat:raise Refused('tracked category drift')
        self.totals[category]+=allocated-old;self.files[fd]=(category,allocated)


class ImageSink:
    def __init__(self,file,budget):self.file=file;self.budget=budget;budget.track('images',file)
    def write(self,data):
        self.budget.before('images',len(data));n=self.file.write(data);self.file.flush()
        self.budget.after('images',self.file)
        return n


class PortIO:
    def __init__(self,port,capture,clock):
        self.port=port;self.capture=capture;self.clock=clock;self.fd=None;self.buffer=bytearray()
        self.entered=False;self.closed=False;self.exit_used=False
    def check_fd(self):
        if self.fd is None or not self.port.is_open or self.port.fileno()!=self.fd:
            raise Refused('same FD violated')
    def open(self):
        if self.fd is not None:raise Refused('no reopen')
        # Properties are set before opening. Results reflect requests, not physical lines.
        for name,value in [('baudrate',115200),('timeout',0.05),('write_timeout',1),('rtscts',False),('dsrdtr',False),('xonxoff',False),('dtr',False),('rts',False),('port',PORT)]:
            setattr(self.port,name,value);self.capture.event({'api':'setattr-before-open','name':name,'value':value,'result':'returned'})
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
            b=self.byte(left);wire.append(b)
            if len(wire)>max_wire:raise Refused('wire cap')
            if len(wire)==1 and b!=192:raise Refused('unexpected non-SLIP byte; no discard/resync')
            if len(wire)>1 and b==192:return bytes(wire)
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
        self.closed=True
        try:self.port.close()
        except BaseException as e:
            self.capture.event({'api':'close','result':'raised','error':type(e).__name__});raise
        self.capture.event({'api':'close','result':'returned','still_open':self.port.is_open})
        if self.port.is_open:raise Refused('serial close not established')


class RPC:
    def __init__(self,io,host,clock,budget):self.io=io;self.host=host;self.clock=clock;self.budget=budget;self.stub=False
    def command(self,op,data=b'',checksum=0,response_bytes=0,status_bytes=None):
        if status_bytes is None:status_bytes=2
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
        value,data,_=self.command(10,struct.pack('<I',address),response_bytes=0,status_bytes=2)
        # esptool loader.check_command/read_reg consumes the ROM response header val;
        # the two-byte payload is status/reserved and must be all zero.
        if data != b'\0\0': raise Refused('READ_REG status/reserved')
        if type(value) is not int or not 0<=value<=0xffffffff: raise Refused('READ_REG value')
        return value
    def write_reg(self,address,value,mask,delay,timeout):
        result,data,_=self.command(9,struct.pack('<IIII',address,value,mask,delay),response_bytes=0,status_bytes=2)
        if data != b'\0\0' or type(result) is not int: raise Refused('WRITE_REG status')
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

class Hello:
    def __init__(self,io,clock):self.io=io;self.clock=clock;self.seed=secrets.randbits(32);self.used=False
    def once(self,expected):
        if self.used:raise Refused('hello replay')
        self.used=True;rid=self.seed+1
        request={'version':1,'request_id':rid,'op':'hello'}
        frame=b'@ESPTEST '+json.dumps(request,separators=(',',':')).encode()+b'\n'
        self.io.write_wire(frame,self.clock.left())
        deadline=self.clock.now()+self.clock.left()
        while self.clock.now()<deadline:
            line=self.io.port.readline(4096)
            if not line:continue
            self.io.capture.raw('rx',line)
            if not line.startswith(b'@ESPTEST '):continue
            try:r=json.loads(line[len(b'@ESPTEST '):])
            except Exception:raise Refused('malformed hello')
            if r.get('request_id')!=rid:continue
            if r.get('version')!=1 or r.get('ok') is not True:raise Refused('hello error')
            image=r.get('image_identity'); caps=r.get('capabilities')
            if image!=expected or not isinstance(caps,list) or not {'hello','snapshot','release'}.issubset(caps):raise Refused('hello identity/capabilities')
            return {'request_id':rid,'image_identity':image,'capabilities':caps}
        raise Refused('hello timeout')

def require_live_binding(binding,env,package_sha,review):
    """Strict pre-open fence. Returns no serial object; caller opens only after pass."""
    b=dict(binding or {})
    if b.get('device_go') is not True:raise Refused('Device GO required before serial open')
    b['package_manifest_sha256']=package_sha;b['review']=review
    return local_gate(b,env,package_sha)

def cleanup_report(identity,hello,events,serial_closed,process_stopped,occupancy_unknown=False):
    # This report is private evidence; root's reviewed guard consumes it.
    return {'task_id':TASK,'status':'PASS' if serial_closed and process_stopped and not occupancy_unknown else 'FAIL',
            'device_identity':identity,'hello':hello,'serial_closed':serial_closed,
            'process_stopped':process_stopped,'occupancy_unknown':occupancy_unknown,
            'restore_ok':False,'final_settings':'UNKNOWN','final_runtime_mode_after_close':'UNKNOWN',
            'postboot_data_equality':'UNKNOWN','device_actions':'read+reviewed-exit-only'}

def checked_rtc_exit(rpc,io,clock,events,wait=time.sleep):
    """Single reviewed exit: RTC ACK/readback precedes exactly one RTS pulse."""
    if getattr(io,'exit_used',False):raise Refused('exit replay')
    io.exit_used=True;clock.cleanup()
    ack=rpc.write_reg(0x6000812c,0,1,0,clock.left())
    events({'step':'rtc-write','address':0x6000812c,'value':0,'mask':1,'ack':ack})
    if ack is not True:raise Refused('RTC ACK unclear; no RTS')
    value=rpc.read_reg(0x6000812c,clock.left())
    events({'step':'rtc-readback','value':value})
    if type(value) is not int or isinstance(value,bool) or not 0<=value<=0xffffffff or value&1:
        raise Refused('RTC readback invalid; no RTS')
    io.exit_rts(True);events({'step':'rts','value':True,'api':'returned'})
    clock.wait(.1);io.exit_rts(False);events({'step':'rts','value':False,'api':'returned'})
