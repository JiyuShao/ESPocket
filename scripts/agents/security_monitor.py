"""Narrow offline contract for a managed security-monitor stage.

It models the backend boundary without importing serial, opening a port, or
writing the agent Store. A real runner must be injected by the managed host.
"""
import argparse, base64, hashlib, json, time
from pathlib import Path

TASK='stub-backup-once-20261107-f31185aa'
DEVICE='espocket-s3-a0f262e30b68'
OP='operation-2b02d9a639d747568943dd1ca4b20b57'
GEN=12

class Refused(RuntimeError): pass

def validate_binding(b):
    if not isinstance(b,dict) or b.get('task_id')!=TASK or b.get('device_id')!=DEVICE:
        raise Refused('task/device binding')
    if b.get('device_generation')!=GEN or b.get('device_operation')!=OP:
        raise Refused('recovery lease generation/operation')
    if not b.get('token_sha256') or b.get('device_go') is not False:
        raise Refused('security monitor requires retained no-GO lease')
    return b

def run(binding, query, close, *, now=time.monotonic, deadline=30.0, cleanup_deadline=120.0):
    """Capture exactly one security response, then close; never runs followups."""
    validate_binding(binding)
    started=now(); raw=b''; close_ok=False; close_error=None
    try:
        raw=query(deadline)
        if not isinstance(raw,(bytes,bytearray)) or len(raw)!=20:
            raise Refused('security response must be exactly 20 bytes')
        raw=bytes(raw)
        # This stage records raw monitor evidence only. API parsing/allowlist is
        # deliberately delegated to the reviewed transport package.
        api_status='UNKNOWN_UNTIL_REVIEWED_CAPTURE'
        report={'task_id':TASK,'device_id':DEVICE,'lease_generation':GEN,
          'operation_id':OP,'status':'MONITOR_ONLY_HOLD','security_raw_b64':base64.b64encode(raw).decode(),
          'security_bytes':20,'api_status':api_status,'spi_attach_count':0,'geometry_count':0,
          'rdid_count':0,'ram_load_count':0,'stub_load_count':0,'collector_count':0,
          'hello_count':0,'rtc_rts_count':0,'backup_verified':False,'restore_ok':False,
          'final_settings':'UNKNOWN','final_runtime_mode_after_close':'UNKNOWN',
          'postboot_data_equality':'UNKNOWN','deadline_seconds':deadline,
          'cleanup_deadline_seconds':cleanup_deadline,'device_go':False}
        return report
    finally:
        try:
            close_ok=bool(close())
        except Exception as exc:
            close_error=f'{type(exc).__name__}: {exc}'
        if not close_ok:
            # Caller must retain the lease and unknown occupancy.
            raise Refused('security monitor close/HOLD')

def main(argv=None):
    ap=argparse.ArgumentParser();ap.add_argument('--binding',required=True);ap.add_argument('--report',required=True)
    args=ap.parse_args(argv)
    binding=json.loads(Path(args.binding).read_text())
    # No implicit serial/backend import is permitted by this narrow CLI.
    raise Refused('managed security-monitor runner injection required; no device action')

if __name__=='__main__':
    main()
