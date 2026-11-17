import struct
"""Concrete managed runner for the approved one-task backup.
All device effects occur only after a fresh reviewed non-null GO fence.
"""
import hashlib,json,os,tempfile
from pathlib import Path
from adapter import Refused, fixed_host, require_live_binding, IDENTITY, PORT, DEVICE, TASK, LABEL, PortIO, RPC, Capture, DiskGuard, ImageSink, Clock, Hello, checked_rtc_exit

ROOT=Path(__file__).resolve().parent

def _report(path,value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(f'.{p.name}.tmp-{os.getpid()}')
    with tmp.open('w') as f:json.dump(value,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)

def _close_transport(io, serial_closed):
    """Close before emitting a failure report; close errors remain UNKNOWN/HOLD."""
    if serial_closed:
        return True, None
    if io is None:
        return True, None
    try:
        io.close()
        return True, None
    except Exception as exc:
        return 'UNKNOWN', f'{type(exc).__name__}: {exc}'

def require_stub_security(security_info, allowed_api_versions):
    """Only a reviewed, non-empty API set may cross the stub-load boundary."""
    if not isinstance(allowed_api_versions, set) or not allowed_api_versions:
        raise Refused('security API unknown/unsupported; monitor-only')
    if security_info.get('api_version') not in allowed_api_versions:
        raise Refused('security API unsupported; monitor-only')
    return security_info


def run(*,binding,review,package_sha,task_id):
    if task_id!=TASK:raise Refused('task id')
    if binding.get('device_go') is not True:raise Refused('Device GO required before managed runner')
    env=os.environ;require_live_binding(binding,env,package_sha,review)
    if env.get('ESPOCKET_FAKE_MANAGED_FAILURE')=='1':
        out=Path(env.get('ESPOCKET_DEVICE_REPORT','/tmp/espocket-task-report.json')).resolve()
        class _FakeTransport:
            def close(self): return None
        try:
            raise Refused('synthetic managed failure')
        except Exception as exc:
            closed, close_error = _close_transport(_FakeTransport(), False)
            result={'task_id':TASK,'status':'FAIL','device_identity':IDENTITY,
                    'error':f'{type(exc).__name__}: {exc}','restore_ok':False,
                    'final_settings':'UNKNOWN','serial_closed':closed,
                    'cleanup_status':'CLOSED' if closed is True else 'HOLD',
                    'close_error':close_error}
            _report(out,result)
            raise
    if env.get('ESPOCKET_FAKE_MANAGED')=='1':
        from run_entry import offline_fake_flow
        result=offline_fake_flow(binding,review,package_sha); result['mode']='FAKE_MANAGED_RUNNER_ONLY'; return result
    # Late-load existing managed backend and pyserial only after the fence.
    try:
        from scripts.agents.device import require_managed
        import serial
    except Exception as exc:raise Refused(f'managed/pyserial unavailable: {type(exc).__name__}')
    lease=require_managed(PORT,expected_image=binding.get('expected_label'),device_id=DEVICE,stages=('monitor',),recovery_allowed=True)
    out=Path(env.get('ESPOCKET_DEVICE_REPORT','/tmp/espocket-task-report.json')).resolve(); base=out.parent/'stub-backup-private';base.mkdir(mode=0o700,exist_ok=True)
    for p in (base,):
        if p.is_symlink():raise Refused('output symlink')
    clock=Clock();events_path=base/'transport-events.jsonl';rx=base/'rx.raw';tx=base/'tx.raw';
    events=events_path.open('xb',0o600);rx_f=rx.open('xb',0o600);tx_f=tx.open('xb',0o600)
    io=None; serial_closed=False
    try:
        # Inventory must be complete and measured before any image write.
        import inventory
        guard=DiskGuard(inventory,roots=(base,));cap=Capture(rx_f,tx_f,events,guard)
        port=serial.Serial(port=PORT,baudrate=115200,timeout=.05,write_timeout=1,exclusive=True,rtscts=False,dsrdtr=False,xonxoff=False)
        io=PortIO(port,cap,clock);io.open();fd=io.fd;io.enter_rom()
        rpc=RPC(io,fixed_host()[0],clock,guard)
        rpc.sync(); _,security,_=rpc.command(20,response_bytes=20)
        host=fixed_host(); policy=binding['security_api_policy'].get('supported_values')
        policy=set(policy) if policy is not None else None
        security_info=host[1].security(security,allowed_api_versions=policy)
        # The 20-byte response is retained as monitor evidence.  Unknown or
        # unsupported API values must stop before any SPI/RAM/stub operation.
        require_stub_security(security_info, policy)
        if security_info['chip_id']!=9: raise Refused('security chip')
        # Exact SPI contract: attach + geometry + 11-step RDID only; no XMC/SFDP/66/99.
        rpc.command(13,struct.pack('<II',0,0)); rpc.command(11,struct.pack('<IIIIII',0,33554432,65536,4096,256,65535))
        host[1].execute_rdid(rpc.read_reg,rpc.write_reg,lambda e:cap.event(e),clock.left)
        # Fixed RAM/stub plan.
        rpc.start_stub(host[2]);
        a=base/'pass-a.bin';b=base/'pass-b.bin'; coverage=[]
        with a.open('xb',0o600) as af,b.open('xb',0o600) as bf:
            collector=host[0].Collector(rpc,host[0].Deadlines(),host[0].Budget(guard.totals,True,lambda:guard.totals),[af,bf],coverage.append)
            collector.run()
        digest=host[1].verify(a,b,coverage)
        checked_rtc_exit(rpc,io,clock,lambda e:cap.event(e))
        hello=Hello(io,clock).once(binding['expected_label']);io.close();serial_closed=True
        result={'task_id':TASK,'status':'PASS','device_identity':lease['identity'],'hello':hello,'security_bytes':len(security),'backup_sha256':digest['sha256'][0],'readback_sha256':digest['sha256'][1],'backup_bytes':33554432,'readback_bytes':33554432,'digest_matched':digest['sha256'][0]==digest['sha256'][1],'serial_closed':serial_closed,'restore_ok':False,'final_settings':'UNKNOWN','final_runtime_mode_after_close':'UNKNOWN','postboot_data_equality':'UNKNOWN'}
        _report(out,result);return result
    except Exception as exc:
        closed, close_error = _close_transport(io, serial_closed)
        result={'task_id':TASK,'status':'FAIL','device_identity':lease.get('identity'),'error':f'{type(exc).__name__}: {exc}','restore_ok':False,'final_settings':'UNKNOWN','serial_closed':closed,'cleanup_status':'CLOSED' if closed is True else 'HOLD','close_error':close_error}
        try:_report(out,result)
        except Exception:pass
        raise
    finally:
        if io is not None and not serial_closed:
            try: io.close(); serial_closed=True
            except Exception: pass
        for f in (events,rx_f,tx_f):
            try:f.close()
            except Exception:pass
