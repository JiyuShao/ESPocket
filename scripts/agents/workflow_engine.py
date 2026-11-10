"""Workflow Engine adapter for the existing fenced Orchestrator.

Instructions enter through control.sync; control.plan owns the complete frontier.
Claims, resources, native bindings and immutable execution observations retain
their existing authorities. This adapter neither launches workers nor releases
leases, clears pending events, repairs blockers or resumes native Codex Goals.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import control
import execution_status
import run as coordinator
from state import Store, WorkflowError, git, primary_root


def runtime_identity():
    """Identify imported bytes, independently of where the journal lives."""
    checkout = Path(__file__).resolve().parents[2]
    modules = (sys.modules[__name__], coordinator, control, execution_status)
    files = {}
    for module in modules:
        path = Path(module.__file__).resolve()
        if not path.is_relative_to(checkout):
            raise WorkflowError("Workflow modules must load from the same execution checkout")
        files[path.relative_to(checkout).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"checkout": str(checkout), "commit": git(checkout, "rev-parse", "HEAD"),
            "modules_sha256": files}


class _BindingTransaction:
    """Share one journal transaction across the existing binding authorities."""

    def __init__(self, store, db):
        self.store, self.db = store, db

    def __getattr__(self, name):
        return getattr(self.store, name)

    @contextmanager
    def transaction(self):
        # Only the outer Store transaction may commit or roll back.
        yield self.db


class WorkflowEngine:
    """An explicit facade over the current single-owner workflow authorities."""

    def __init__(self, store, owner, generation, thread_id):
        if type(generation) is not int or generation < 1:
            raise WorkflowError("Positive coordinator generation required")
        control.validate_thread_id(store.root, thread_id)
        self.store, self.owner, self.generation, self.thread_id = store, owner, generation, thread_id

    def sync(self):
        return control.sync(self.store, self.owner, self.generation, self.thread_id)

    def reconcile(self, evidence_paths=(), at=None):
        # Keep recovery cooldown, PR, candidate, device and delivery obligations.
        # In particular, a pass does not acknowledge arbitrary historical events.
        result = control.plan(self.store, self.owner, self.generation, self.thread_id,
                              evidence_paths, at)
        return {**result, "workflow_state": "WAITING_FOR_EVENT" if result["can_finish"]
                else "ACTION_REQUIRED", "runtime": runtime_identity()}

    def admit_task_execution(self, contract):
        # The existing admission transaction validates assigned inputs and writes
        # both the claim and its first immutable execution observation atomically.
        return coordinator.claim(self.store, self.owner, self.generation, contract)

    def bind_executor(self, claim_id, evidence_path):
        # Binding, lifecycle validation and append-only observations share the
        # original journal lock/rollback; rejection must not rebind the claim.
        with control._binding_artifacts() as artifacts, self.store.transaction() as db:
            return self._bind_executor(_BindingTransaction(self.store, db), claim_id, evidence_path, artifacts)

    def _bind_executor(self, store, claim_id, evidence_path, artifacts):
        claim = control.bind(store, self.owner, self.generation, claim_id, evidence_path,
                             _artifacts=artifacts)
        execution_id = claim.get("execution_id")
        if not execution_id:
            raise WorkflowError("Historical claim needs explicit execution reconciliation")
        history = execution_status.history(store, execution_id)
        if not history:
            raise WorkflowError("Claim has no atomic initial execution observation")
        latest = history[-1]
        observation = execution_status._running(claim)
        if latest["status"] == "planned":
            latest = execution_status.transition(
                store, self.owner, self.generation, execution_id, "ready",
                expected=latest["id"], claim_id=claim_id,
                limitations=["Admission only; native execution not yet recorded"])
        if latest["status"] == "running":
            # Revalidate the actual fresh bound turn before an idempotent reply.
            if (latest.get("admission", {}).get("id") != claim_id
                    or latest["coordinator_generation"] != self.generation
                    or (latest.get("observation") or {}).get("turn_id") != observation["turn_id"]):
                raise WorkflowError("Changed execution requires explicit stale/blocked reconciliation")
            return {**latest, "idempotent": True}
        if latest["status"] != "ready":
            raise WorkflowError("Resolve the existing execution observation before binding")
        return execution_status.transition(
            store, self.owner, self.generation, execution_id, "running",
            expected=latest["id"], claim_id=claim_id,
            limitations=["Native Agent turn observed at snapshot time; no device or product acceptance"])

    def record_result(self, execution_id, status, *, expected, evidence):
        if status not in {"succeeded", "failed"}:
            raise WorkflowError("A result requires succeeded or failed and immutable evidence")
        return execution_status.transition(
            self.store, self.owner, self.generation, execution_id, status,
            expected=expected, evidence=evidence,
            limitations=["Referenced action only; ownership cleanup and product acceptance remain separate"])


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    result.add_argument("--owner", required=True)
    result.add_argument("--generation", required=True, type=int)
    result.add_argument("--thread-id", required=True)
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("identity")
    commands.add_parser("sync")
    plan = commands.add_parser("reconcile")
    plan.add_argument("--native", type=Path, action="append", default=[])
    plan.add_argument("--finish", action="store_true")
    admit = commands.add_parser("admit")
    admit.add_argument("--contract", type=Path, required=True)
    bind = commands.add_parser("bind")
    bind.add_argument("--claim", required=True)
    bind.add_argument("--native", type=Path, required=True)
    terminal = commands.add_parser("result")
    terminal.add_argument("--execution", required=True)
    terminal.add_argument("--status", choices=("succeeded", "failed"), required=True)
    terminal.add_argument("--expected", required=True)
    terminal.add_argument("--evidence-kind", choices=("check", "integration"), required=True)
    terminal.add_argument("--evidence-id", required=True)
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        root = primary_root(args.root)
        if not (root / ".agent-runtime/state.sqlite3").is_file():
            raise WorkflowError("Workflow Engine requires the existing coordination journal")
        if args.command == "identity":
            # Identity is read-only, even on a checkout with a live journal.
            from stop_hook import ReadOnlyProjection
            store = ReadOnlyProjection(root)
            with store.transaction() as db:
                current = store.check_coordinator(db, args.owner, args.generation)
                policy = store.read(db, "control", "admission-inputs")
            control.validate_thread_id(root, args.thread_id)
            value = {"runtime": runtime_identity(), "owner": current["owner"],
                     "generation": current["generation"], "thread_id": args.thread_id,
                     "primary_root": str(root), "admission_policy": policy}
        else:
            engine = WorkflowEngine(Store(root), args.owner, args.generation, args.thread_id)
            if args.command == "sync":
                value = engine.sync()
            elif args.command == "reconcile":
                value = engine.reconcile(args.native)
            elif args.command == "admit":
                value = engine.admit_task_execution(json.loads(args.contract.read_text()))
            elif args.command == "bind":
                value = engine.bind_executor(args.claim, args.native)
            else:
                value = engine.record_result(args.execution, args.status, expected=args.expected,
                    evidence={"kind": args.evidence_kind, "id": args.evidence_id})
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 3 if args.command == "reconcile" and args.finish and not value["can_finish"] else 0
    except (WorkflowError, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
