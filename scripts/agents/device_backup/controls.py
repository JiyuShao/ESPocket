"""Task-specific OFFLINE controls. No serial, SDK or Store dependencies.
Transport callbacks are host-test seams, not an approved device adapter.
"""
import hashlib
import json
import os
import stat
import struct
import time
from pathlib import Path

STUB_SHA = 'eefc2fc988afdc6ee77e93650f0ee5d6374cbb349b3daf205ce5e5e2c009e863'
IDENTITY = {'pid':'4097', 'vid':'12346', 'usb_serial':'A0:F2:62:E3:0B:68'}
SIZE = 32 * 1024 * 1024
WINDOW = 1024 * 1024
FRAME = 4096
CAPS = dict(rx=136*WINDOW, tx=3*WINDOW, images=67*WINDOW,
            coverage=2*WINDOW, other=43*WINDOW)

class Refused(RuntimeError): pass


def hash_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(65536), b''): h.update(b)
    return h.hexdigest()


def slip_encode(payload):
    return b'\xc0'+payload.replace(b'\xdb',b'\xdb\xdd').replace(b'\xc0',b'\xdb\xdc')+b'\xc0'


def slip_decode(wire, max_decoded):
    # Exactly one frame: no resync, byte dropping, repeated delimiters or retry.
    if not wire or wire[0] != 192 or wire[-1] != 192:
        raise Refused('missing SLIP boundary')
    if len(wire) > 2*max_decoded+2: raise Refused('wire bound')
    out=bytearray(); i=1
    while i < len(wire)-1:
        b=wire[i]; i+=1
        if b==192: raise Refused('embedded boundary')
        if b==219:
            if i>=len(wire)-1 or wire[i] not in (220,221): raise Refused('escape')
            b={220:192,221:219}[wire[i]]; i+=1
        out.append(b)
        if len(out)>max_decoded: raise Refused('decoded bound')
    return bytes(out)


class Deadlines:
    def __init__(self, clock=time.monotonic):
        self.clock=clock; self.start=clock(); self.read_start=None; self.pass_start=None
        self.rpc_start=None; self.cleanup_start=None
    def begin_reads(self):
        if self.read_start is not None: raise Refused('reads replay')
        self.read_start=self.clock()
    def begin_pass(self): self.pass_start=self.clock()
    def begin_rpc(self): self.rpc_start=self.clock()
    def remaining(self, phase='read'):
        now=self.clock(); limits=[self.start+2100-now]
        if phase=='read':
            if None in (self.read_start,self.pass_start,self.rpc_start):
                raise Refused('missing read clock')
            limits += [self.read_start+1800-now,self.pass_start+900-now,self.rpc_start+30-now]
        elif phase=='cleanup':
            if self.cleanup_start is None: raise Refused('missing cleanup clock')
            limits += [self.cleanup_start+120-now]
        else: raise Refused('unknown phase')
        left=min(limits)
        if left<=0: raise Refused('absolute deadline')
        return min(left,3.0)
    def begin_cleanup(self):
        if self.cleanup_start is not None: raise Refused('cleanup replay')
        self.cleanup_start=self.clock()


class Budget:
    """Guard uses measured allocated bytes plus pending-write margin.
    Caller MUST provide a current complete lstat inventory, including failed files;
    this class does not substitute logical lengths for allocated-byte admission.
    """
    def __init__(self, allocated, inventory_complete, rescan):
        if inventory_complete is not True: raise Refused('incomplete inventory')
        if set(allocated)!=set(CAPS): raise Refused('budget categories')
        if any(type(v) is not int or v<0 for v in allocated.values()): raise Refused('budget values')
        self.allocated=dict(allocated); self.rescan=rescan
        self._check(self.allocated)
    @staticmethod
    def _check(values):
        if any(values[k]>CAPS[k] for k in CAPS) or sum(values.values())>251*WINDOW:
            raise Refused('allocated budget')
    def before(self, category, pending):
        if category not in CAPS or type(pending) is not int or pending<0: raise Refused('pending category')
        current=self.rescan()
        if set(current)!=set(CAPS): raise Refused('inventory categories changed')
        if any(type(v) is not int or v<0 for v in current.values()): raise Refused('inventory value')
        projected=dict(current); projected[category]+=pending+65536
        # Last MiB is reserved for terminal evidence, not readable payload.
        if category!='other': projected['other']+=WINDOW
        self._check(projected)
        if sum(projected.values())>256*WINDOW: raise Refused('hard budget')
        self.allocated=current


class Collector:
    """Exactly 64 READ_FLASH requests on the SAME provided transport object.
    Transport implements command_status(op,payload,timeout)->raw SLIP response,
    read_frame(max_wire,timeout)->raw SLIP frame, write_wire(wire,timeout), and
    capture_rx/capture_tx(raw). Those callbacks must persist all raw before decode.
    Capture/storage/serial implementation is deliberately not supplied here.
    """
    def __init__(self, transport, deadlines, budget, sinks, record):
        if len(sinks)!=2: raise Refused('exactly two image sinks')
        self.t=transport; self.clock=deadlines; self.budget=budget; self.sinks=sinks
        self.record=record; self.used=False; self.coverage=[]
    def rx(self,wire,limit):
        if len(wire)>limit: raise Refused('transport exceeded wire bound')
        self.budget.before('rx',len(wire)); self.t.capture_rx(wire)
    def run(self):
        if self.used: raise Refused('collector replay')
        self.used=True; self.clock.begin_reads()
        for pass_no in range(2):
            self.clock.begin_pass()
            for offset in range(0,SIZE,WINDOW):
                self.clock.begin_rpc(); timeout=self.clock.remaining()
                body=struct.pack('<IIII',offset,WINDOW,FRAME,1)
                # Generic command headers only for this one opcode, never FLASH_BEGIN.
                raw=self.t.command_status(0xd2,body,timeout)
                self.rx(raw,34)
                decoded=slip_decode(raw,16)
                # ESP stub status response: response/op/length/value + 2 status bytes.
                if len(decoded)!=10 or decoded[:2]!=b'\x01\xd2' or decoded[2:4]!=b'\x02\x00' or decoded[8:]!=b'\x00\x00':
                    raise Refused('READ_FLASH command status')
                md5=hashlib.md5(); received=0; packets=0
                while received<WINDOW:
                    raw=self.t.read_frame(8194,self.clock.remaining())
                    self.rx(raw,8194); data=slip_decode(raw,FRAME)
                    if len(data)!=FRAME: raise Refused('short/long read frame')
                    self.budget.before('images',len(data)); written=self.sinks[pass_no].write(data)
                    if written!=len(data): raise Refused('short image write')
                    md5.update(data); received+=len(data); packets+=1
                    ack=slip_encode(struct.pack('<I',received))
                    self.budget.before('tx',len(ack)); self.t.capture_tx(ack)
                    self.t.write_wire(ack,self.clock.remaining())
                raw=self.t.read_frame(34,self.clock.remaining()); self.rx(raw,34)
                if slip_decode(raw,16)!=md5.digest(): raise Refused('window MD5')
                self.clock.remaining()
                row={'pass':pass_no,'offset':offset,'bytes':received,'packets':packets,
                     'md5':md5.hexdigest(),'complete':True}
                self.budget.before('coverage',512); self.record(row); self.coverage.append(row)
        return self.coverage


def private_image(path):
    """Exclusive create only. Caller keeps partial files after any failure."""
    p=Path(path)
    if p.parent.is_symlink() or stat.S_IMODE(p.parent.stat().st_mode)!=0o700:
        raise Refused('private image directory')
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    return os.fdopen(fd,'wb',buffering=65536)


class CheckedExit:
    def __init__(self, clock, record): self.clock=clock; self.record=record; self.used=False
    def run(self, rtc_write, rtc_read, set_rts, wait):
        if self.used: raise Refused('exit replay')
        self.used=True; self.clock.begin_cleanup()
        # Caller is a future reviewed adapter, not arbitrary register interface.
        self.clock.remaining('cleanup')
        ack=rtc_write(0x6000812c,0,1,self.clock.remaining('cleanup'))
        self.record({'step':'rtc-write','address':0x6000812c,'value':0,'mask':1,'ack':ack})
        if ack is not True: raise Refused('RTC ACK unclear: hold, no RTS')
        value=rtc_read(0x6000812c,self.clock.remaining('cleanup'))
        self.record({'step':'rtc-readback','value':value})
        if type(value) is not int or not 0<=value<=0xffffffff or value & 1: raise Refused('RTC readback: hold, no RTS')
        for value in (True,False):
            self.clock.remaining('cleanup'); result=set_rts(value)
            self.record({'step':'rts','value':value,'api_result':result})
            if result is not True: raise Refused('RTS API error: hold')
            if value:
                if self.clock.remaining('cleanup')<0.1: raise Refused('cleanup deadline')
                wait(0.1)
        self.clock.remaining('cleanup')


