#!/usr/bin/env python3
"""Fixed security-only runner: PortIO open, ROM sync, one op20/20B, close."""
import argparse,base64,json,math,os,struct,sys
from pathlib import Path
# The live transport is an explicitly injected, reviewed artifact.  The old
# implementation hard-coded a deleted /private/tmp checkout, which made even
# the offline contract impossible to exercise from a clean repository.
TRANSPORT_ROOT_ENV='ESPOCKET_SECURITY_MONITOR_TRANSPORT_ROOT'

_MAX_ROM_BLOCKS = 2
_MAX_ROM_BANNER_LINES = 8
_ROM_CONTINUATION_PREFIXES = (
    'Build:', 'rst:', 'boot:', 'Saved PC:', 'mode:', 'load:', 'entry ',
)

def _rom_line_kind(line):
    """Classify one known ESP ROM preamble line; ordinary logs stay rejected."""
    try:
        text = bytes(line).decode('ascii').strip()
    except (UnicodeDecodeError, TypeError):
        return None
    if text.startswith('ESP-ROM:'):
        return 'header'
    if text.lower() == 'waiting for download':
        return 'end'
    if text.startswith(_ROM_CONTINUATION_PREFIXES):
        return 'continuation'
    return None

def read_frame_allow_rom_banner(io, max_wire, timeout):
    """Read one SLIP frame, discarding at most one recognized ROM banner line.

    USB-JTAG serial can emit a short, known ESP ROM preamble before the first
    SLIP byte while the chip leaves reset.  The transport adapter intentionally
    rejects every non-SLIP byte, so the runner owns this finite filter.  The
    each block must start with ``ESP-ROM:...`` and end with ``waiting for
    download``; at most two blocks are accepted. Arbitrary ASCII firmware
    output is still rejected and no byte resynchronization is attempted.
    """
    banner_lines = int(getattr(io, '_rom_banner_lines', 0))
    blocks_completed = int(getattr(io, '_rom_blocks_completed', 0))
    banner_complete = bool(getattr(io, '_rom_banner_complete', False))
    while True:
        io.check_fd()
        first = io.byte(timeout)
        if first == 0xC0:
            wire = bytearray((first,))
            while True:
                left = min(io.clock.left(timeout), timeout)
                if left <= 0:
                    raise RuntimeError('frame deadline')
                value = io.byte(left)
                wire.append(value)
                if len(wire) > max_wire:
                    raise RuntimeError('wire cap')
                if value == 0xC0:
                    if banner_lines or blocks_completed:
                        io._rom_banner_complete = True
                    return bytes(wire)
        line = bytearray((first,))
        while line[-1] != 10:
            if len(line) > 256:
                raise RuntimeError('unexpected non-SLIP byte; no discard/resync')
            left = min(io.clock.left(timeout), timeout)
            if left <= 0:
                raise RuntimeError('unexpected non-SLIP byte; no discard/resync')
            line.append(io.byte(left))
        kind = _rom_line_kind(line)
        if banner_complete or blocks_completed >= _MAX_ROM_BLOCKS:
            raise RuntimeError('unexpected non-SLIP byte; no discard/resync')
        if kind == 'header':
            if banner_lines != 0:
                raise RuntimeError('unexpected non-SLIP byte; no discard/resync')
        elif kind == 'end':
            if banner_lines == 0 or banner_lines >= _MAX_ROM_BANNER_LINES:
                raise RuntimeError('unexpected non-SLIP byte; no discard/resync')
            blocks_completed += 1
            banner_lines = 0
        elif kind == 'continuation':
            if banner_lines == 0 or banner_lines >= _MAX_ROM_BANNER_LINES:
                raise RuntimeError('unexpected non-SLIP byte; no discard/resync')
        else:
            raise RuntimeError('unexpected non-SLIP byte; no discard/resync')
        if kind != 'end':
            banner_lines += 1
        io._rom_banner_lines = banner_lines
        io._rom_blocks_completed = blocks_completed

def install_rom_banner_filter(io):
    """Install the narrow preamble filter on this single managed PortIO FD."""
    io.read_frame = lambda max_wire, timeout: read_frame_allow_rom_banner(io, max_wire, timeout)
    return io

def sync_once(rpc):
    """Perform one ROM sync with the ESP32-S3 12-byte first response shape."""
    value, payload, _ = rpc.command(
        8, b'\x07\x07\x12\x20' + 32 * b'\x55', response_bytes=4, status_bytes=0)
    if value == 0 or payload != b'\0' * 4:
        raise RuntimeError('ROM sync response/stub detection')
    for _ in range(7):
        raw = rpc.io.read_frame(26, rpc.clock.left())
        decoded = rpc.host.slip_decode(raw, 12)
        if len(decoded) != 12:
            raise RuntimeError('sync response length')
        direction, op, length, value = struct.unpack('<BBHI', decoded[:8])
        if (direction, op, length) != (1, 8, 4) or value == 0 or decoded[8:] != b'\0' * 4:
            raise RuntimeError('ROM sync response/stub detection')

def query_once(rpc,report):
    if hasattr(rpc, 'io'):
        sync_once(rpc)
    else:
        # Narrow test doubles and reviewed offline callers may expose the
        # adapter's original sync method without transport internals.
        rpc.sync()
    report['rom_sync_observed']=True
    report['query_sent']=True
    _,raw,_=rpc.command(20,response_bytes=20,status_bytes=4)
    if not isinstance(raw,(bytes,bytearray)) or len(raw)!=20: raise RuntimeError('security response length')
    return bytes(raw)

def classify_rx(report, report_path):
    """Classify retained bytes without changing the strict decoder contract."""
    path=Path(report_path).resolve().parent/'rx.raw'
    try: raw=path.read_bytes()[:64]
    except OSError: raw=b''
    report['rx_prefix']=raw.hex()
    printable=sum(32 <= b < 127 or b in (9,10,13) for b in raw)
    report['ascii_boot_log']=bool(raw) and printable >= max(1, len(raw)*3//4)
    report['boot_log_classification']=(
        'ascii_boot_log' if report['ascii_boot_log'] else
        ('binary_or_empty' if raw else 'empty'))

def selected_port(explicit=None):
    return explicit or os.environ.get('ESPOCKET_DEVICE_PORT') or os.environ.get('ESPOCKET_SECURITY_MONITOR_PORT') or '/dev/cu.usbmodem101'

def configure_transport_port(adapter, explicit=None):
    """Propagate the admitted callout path into the fixed transport adapter."""
    port = selected_port(explicit)
    adapter.PORT = port
    return port

def _identity_object(pairs):
    identity = {}
    for key, value in pairs:
        if key in identity:
            raise ValueError('Duplicate device identity field')
        identity[key] = value
    return identity

def _reject_identity_constant(value):
    raise ValueError('Nonfinite device identity value')

def _finite_identity_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('Nonfinite device identity value')
    return number

def run(io,rpc,close,report_path,*,test_only=False):
    counts={k:0 for k in ('spi_attach_count','geometry_count','rdid_count','ram_load_count','stub_load_count','collector_count','hello_count','rtc_rts_count')}
    report={'status':'FAIL','device_identity':None,'security_bytes':0,**counts,'restore_ok':False,'final_settings':'UNKNOWN','final_runtime_mode_after_close':'UNKNOWN','postboot_data_equality':'UNKNOWN','cleanup_status':'HOLD','occupancy_unknown':True,'device_go':False,'rom_sync_observed':False,'query_sent':False}
    if test_only:
        report['test_only'] = True
    try:
        identity=json.loads(os.environ.get('ESPOCKET_DEVICE_IDENTITY',''),
                            object_pairs_hook=_identity_object,
                            parse_constant=_reject_identity_constant,
                            parse_float=_finite_identity_float)
        if not isinstance(identity,dict) or not identity:
            raise ValueError('Device identity must be a nonempty JSON object')
        report['device_identity']=identity
        raw=query_once(rpc,report); report.update(status='PASS',security_bytes=20,security_raw_b64=base64.b64encode(raw).decode())
    except Exception as exc: report['error']=f'{type(exc).__name__}: {exc}'
    try:
        if not close(): report['status']='HOLD';report['cleanup_status']='HOLD';report['occupancy_unknown']=True
        elif report['status']=='FAIL': report['cleanup_status']='CLOSED'
        else: report['cleanup_status']='CLOSED';report['occupancy_unknown']=False
    except Exception as exc:
        report['status']='HOLD';report['cleanup_status']='HOLD';report['occupancy_unknown']=True;report['close_error']=f'{type(exc).__name__}: {exc}'
    classify_rx(report, report_path)
    Path(report_path).write_text(json.dumps(report)+'\n'); return report

class _Host:
 def slip_encode(self,b): return b'\xc0'+b+b'\xc0'
 def slip_decode(self,b,n): return b[1:-1]

class _Budget:
 def before(self,*a): pass
 def after(self,*a): pass
 def refresh(self): pass
class _Capture:
 def __init__(self,base):
  self.events=[]; self.rx=os.fdopen(os.open(base/'rx.raw',os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'wb'); self.tx=os.fdopen(os.open(base/'tx.raw',os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'wb'); self.ev=os.fdopen(os.open(base/'events.jsonl',os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'w',encoding='utf-8')
 def event(self,v): self.events.append(v); self.ev.write(json.dumps(v)+'\n'); self.ev.flush()
 def raw(self,k,data): f=self.rx if k=='rx' else self.tx; f.write(data); f.flush()
 def close(self):
  for f in (self.rx,self.tx,self.ev): f.close()
class _FakePort:
 def __init__(self,rx=b''): self.is_open=False;self.dtr=False;self.rts=False;self._rx=bytearray(rx)
 @property
 def in_waiting(self): return len(self._rx)
 def open(self): self.is_open=True
 def close(self): self.is_open=False
 def fileno(self): return 7
 def write(self,b): return len(b)
 def read(self,n): out=bytes(self._rx[:n]); del self._rx[:n]; return out
 def setDTR(self,v): self.dtr=v
 def setRTS(self,v): self.rts=v

def main(argv=None):
 ap=argparse.ArgumentParser();ap.add_argument('--report',required=True);ap.add_argument('--port');ap.add_argument('--test-only',action='store_true');a=ap.parse_args(argv)
 fake = os.getenv('ESPOCKET_SECURITY_MONITOR_FAKE') == '1'
 if fake and not a.test_only: raise SystemExit('FAKE transport is test-only')
 if fake and a.test_only:
  # Exercise the real query/report path with a narrow offline RPC double.
  # Its output is explicitly excluded from managed device evidence.
  class OfflineRPC:
   def sync(self): pass
   def command(self,op,**kwargs):
    if op != 20 or kwargs != {'response_bytes':20,'status_bytes':4}:
     raise RuntimeError('unexpected offline command')
    return 0, bytes(20), b''
  output = Path(a.report).resolve()
  output.parent.mkdir(parents=True, exist_ok=True)
  if output.exists(): raise SystemExit('report already exists')
  result = run(None, OfflineRPC(), lambda: True, output, test_only=True)
  return 0 if result['status'] == 'PASS' else 2
 if a.test_only: raise SystemExit('--test-only requires ESPOCKET_SECURITY_MONITOR_FAKE=1')
 # Validate the original lease, process group and serial connection lock
 # before importing an injected transport or opening any device descriptor.
 from device import require_managed
 require_managed(selected_port(a.port), stages=('security-monitor',), recovery_allowed=True)
 transport_root = os.getenv(TRANSPORT_ROOT_ENV)
 if not transport_root:
  raise SystemExit('managed security-monitor transport injection required; set ' + TRANSPORT_ROOT_ENV)
 transport_root = Path(transport_root).resolve()
 if not transport_root.is_dir():
  raise SystemExit('managed security-monitor transport directory is unavailable')
 sys.path.insert(0,str(transport_root)); import adapter
 host=adapter.fixed_host()[0]
 import serial
 configure_transport_port(adapter, a.port)
 base=Path(a.report).resolve().parent; cap=_Capture(base); clock=adapter.Clock(); port=serial.Serial(port=None,baudrate=115200,timeout=.05,write_timeout=1,exclusive=True,rtscts=False,dsrdtr=False,xonxoff=False); port.port=selected_port(a.port)
 io=adapter.PortIO(port,cap,clock); result=None
 try:
  io.open(); install_rom_banner_filter(io)
  rpc=adapter.RPC(io,host,clock,_Budget()); io.enter_rom(); result=run(io,rpc,lambda:(io.close() is None),a.report)
 finally:
  if not io.closed:
   try: io.close()
   except Exception: pass
  cap.close()
 return 0 if result and result.get('status')=='PASS' else 2
if __name__=='__main__': raise SystemExit(main())
