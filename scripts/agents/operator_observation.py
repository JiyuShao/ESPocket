#!/usr/bin/env python3
"""Read-only bridge for historical UNKNOWN evidence.

``prepare`` writes a provisional report. A real Device Operator must then emit
its SHA from a native terminal turn; ``finalize`` accepts that fresh snapshot.
Neither phase opens serial, creates attempts, writes Store rows, or proves
cleanup/restore. The resulting files are only inputs to the existing
historical-unknown gate.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib, json, sys
from pathlib import Path
try:
    from .device import historical_observation_input
    from .state import Store, WorkflowError
except ImportError:  # pragma: no cover
    from device import historical_observation_input
    from state import Store, WorkflowError

def _sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def _ref(path):
    if path.is_symlink() or not path.is_file(): raise WorkflowError(f"Observation input missing or symlinked: {path}")
    return {"path": str(path.resolve()), "bytes": path.stat().st_size, "sha256": _sha(path)}
def _now(): return datetime.now(timezone.utc).isoformat()

def _load_thread(path):
    raw=json.loads(path.read_text()); src=raw.get("snapshot",raw)
    thread,turns=src.get("thread"),src.get("turns")
    if not isinstance(thread,dict) or not isinstance(turns,list) or not turns: raise WorkflowError("read_thread input must contain thread and turns")
    if thread.get("hostId")!="local" or not thread.get("id"): raise WorkflowError("Native source must identify a local thread")
    if any(t.get("status")=="inProgress" for t in turns): raise WorkflowError("Native source contains an active turn")
    completed=[t for t in turns if t.get("status")=="completed"]
    if not completed: raise WorkflowError("Native source has no completed turn")
    latest=max(completed,key=lambda t:t.get("startedAt") or 0)
    if any(i.get("status")=="inProgress" for i in latest.get("items",[])): raise WorkflowError("Native source latest turn contains an active item")
    if thread.get("status",{}).get("type") not in ("idle","notLoaded"): raise WorkflowError("Native source thread is neither idle nor notLoaded")
    return thread,turns,latest

def _binding(args):
    store=Store(Path(args.root).resolve())
    with store.transaction() as db:
        lease=store.read(db,"device",args.device_id)
        if not lease or lease.get("generation")!=args.generation or lease.get("operation_id")!=args.operation_id: raise WorkflowError("Device/generation/operation binding mismatch")
        if lease.get("command",{}).get("attempt")!=args.attempt_id: raise WorkflowError("Historical attempt does not match retained command")
        context=historical_observation_input(store,db,args.device_id)
    return store,lease,context

def prepare(args):
    _,lease,context=_binding(args); thread,turns,_=_load_thread(Path(args.read_thread))
    if thread["id"]!=args.operator_thread_id: raise WorkflowError("Operator thread ID does not match native source")
    out=Path(args.report).resolve()
    if out.exists(): raise WorkflowError("Output report path must be new")
    report={**context,"schema_version":1,"role":"device_operator","owner":lease["coordinator_owner"],"coordinator_generation":lease["coordinator_generation"],"thread_id":args.operator_thread_id,"observed_at":_now(),"execution_closure":"unknown","reason":args.reason,"known_descendants":[],"passive_outputs":[_ref(Path(args.ps)),_ref(Path(args.lsof))],"source":{"kind":"codex.read_thread","thread_status":thread.get("status"),"thread_id":args.operator_thread_id,"device_id":args.device_id,"generation":args.generation,"operation_id":args.operation_id,"attempt_id":args.attempt_id,"phase":"provisional"}}
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    return {"phase":"provisional","operator_report":{"path":str(out),"sha256":_sha(out)},"thread_id":args.operator_thread_id,"thread_status":thread.get("status"),"serial_accessed":False,"attempt_recorded":False,"lease_written":False}

def finalize(args):
    _,lease,_=_binding(args); report_path=Path(args.report).resolve()
    if report_path.is_symlink() or not report_path.is_file(): raise WorkflowError("Provisional report missing or symlinked")
    report=json.loads(report_path.read_text()); report_sha=_sha(report_path)
    src=report.get("source",{})
    if (src.get("phase")!="provisional" or report.get("device_id")!=args.device_id or
        report.get("lease_generation")!=args.generation or report.get("thread_id")!=args.operator_thread_id or
        src.get("thread_id", report.get("thread_id"))!=args.operator_thread_id or src.get("operation_id")!=args.operation_id or
        src.get("attempt_id")!=args.attempt_id): raise WorkflowError("Provisional report binding drifted")
    thread,turns,latest=_load_thread(Path(args.read_thread))
    if thread["id"]!=args.operator_thread_id: raise WorkflowError("Operator thread ID does not match native source")
    marker="ESPOCKET_DEVICE_UNKNOWN_OBSERVATION_SHA256="+report_sha
    if not any(marker in (i.get("output") or {}).get("text","").splitlines() for i in latest.get("items",[]) if i.get("type")=="commandExecution" and i.get("status")=="completed" and i.get("exitCode")==0): raise WorkflowError("Native turn lacks the exact report SHA marker; obtain a fresh operator terminal observation")
    native_path=Path(args.native).resolve()
    if native_path.exists(): raise WorkflowError("Native output path must be new")
    native={"schemaVersion":1,"observed_at":_now(),"source":{"kind":"codex.read_thread","thread_status":thread.get("status"),"thread_id":thread["id"],"turn_id":latest.get("id"),"report_sha256":report_sha},"snapshot":{"thread":thread,"turns":turns}}
    native_path.parent.mkdir(parents=True,exist_ok=True); native_path.write_text(json.dumps(native,ensure_ascii=False,indent=2)+"\n")
    return {"phase":"final","native":{"path":str(native_path),"sha256":_sha(native_path)},"operator_report":{"path":str(report_path),"sha256":report_sha},"thread_id":args.operator_thread_id,"turn_id":latest.get("id"),"thread_status":thread.get("status"),"execution_closure":"unknown","serial_accessed":False,"attempt_recorded":False,"lease_written":False}

def build(args):
    """Compatibility dispatcher for offline callers; no device side effects."""
    return prepare(args) if getattr(args, "phase", "finalize") == "prepare" else finalize(args)

def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument("phase",choices=("prepare","finalize")); p.add_argument("--root",required=True); p.add_argument("--device-id",required=True); p.add_argument("--generation",type=int,required=True); p.add_argument("--operation-id",required=True); p.add_argument("--attempt-id",required=True); p.add_argument("--operator-thread-id",required=True); p.add_argument("--read-thread",required=True); p.add_argument("--ps",required=True); p.add_argument("--lsof",required=True); p.add_argument("--report",required=True); p.add_argument("--native"); p.add_argument("--reason",default="Historical execution accounting")
    try:
        a=p.parse_args(argv)
        if a.phase=="finalize" and not a.native: p.error("finalize requires --native")
        print(json.dumps(prepare(a) if a.phase=="prepare" else finalize(a),ensure_ascii=False,indent=2)); return 0
    except (WorkflowError,OSError,ValueError,TypeError,KeyError) as e: print(f"BLOCKED: {e}",file=sys.stderr); return 2
if __name__=="__main__": raise SystemExit(main())
