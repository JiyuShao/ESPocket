"""Append-only observations of admitted work; never an executor or scheduler."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import uuid

try:
    from .state import Store, WorkflowError, new_id, now
except ImportError:
    from state import Store, WorkflowError, new_id, now

KIND = "execution"
ACTIVITIES = ("host", "integration", "device", "human")
TRANSITIONS = {
    None: {"planned"},
    "planned": {"ready", "blocked", "stale"},
    "ready": {"running", "blocked", "stale"},
    "running": {"succeeded", "failed", "blocked", "stale"},
    "blocked": {"ready", "stale"},
    "stale": {"ready", "blocked"},
    "succeeded": set(), "failed": set(),
}


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise WorkflowError(name + " must be nonempty text")
    return value


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", value):
        raise WorkflowError("Invalid execution identifier")
    return value


def _timestamp(value):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("timezone required")
        return stamp
    except (AttributeError, TypeError, ValueError) as error:
        raise WorkflowError("Expected timestamp with timezone") from error


def _file(path, digest):
    if not isinstance(path, str) or not Path(path).is_absolute():
        raise WorkflowError("Evidence needs an absolute path")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise WorkflowError("Evidence needs a SHA256")
    try:
        content = Path(path).read_bytes()
    except OSError as error:
        raise WorkflowError("Evidence file unavailable") from error
    if hashlib.sha256(content).hexdigest() != digest:
        raise WorkflowError("Evidence SHA256 mismatch")
    return content


def _immutable(store, db, kind, identifier):
    """Resolve through the journal, never accept a caller's arbitrary record path."""
    _identifier(identifier)
    row = store.read(db, kind, identifier)
    if not row:
        raise WorkflowError("Missing immutable " + kind + " record")
    expected = store.runtime_dir / "records" / kind / (identifier + ".json")
    if row.get("record_path") != str(expected):
        raise WorkflowError("Immutable record path differs from journal location")
    try:
        payload = json.loads(_file(row["record_path"], row.get("record_sha256")))
    except (TypeError, ValueError) as error:
        raise WorkflowError("Invalid immutable record JSON") from error
    if not isinstance(payload, dict) or row != {
        **payload, "record_path": str(expected), "record_sha256": row["record_sha256"]
    } or payload.get("id") != identifier:
        raise WorkflowError("Immutable record differs from indexed payload")
    return row


def records(store, db):
    """Bind every actual SQL execution key to its complete canonical record."""
    verified = []
    for indexed in db.execute("SELECT kind,id,payload FROM objects WHERE kind=? ORDER BY id", (KIND,)):
        try:
            payload = json.loads(indexed["payload"])
        except (TypeError, ValueError) as error:
            raise WorkflowError("Invalid execution index JSON") from error
        if (not isinstance(payload, dict) or indexed["kind"] != KIND
                or indexed["id"] != payload.get("id")):
            raise WorkflowError("Execution index key differs from payload identity")
        canonical = _immutable(store, db, KIND, indexed["id"])
        if canonical != payload:
            raise WorkflowError("Execution index differs from canonical record")
        if (not isinstance(payload.get("execution_id"), str)
                or type(payload.get("revision")) is not int or payload["revision"] < 1):
            raise WorkflowError("Invalid execution index history fields")
        verified.append(canonical)
    return verified


def _history(store, db, execution_id):
    rows = [row for row in records(store, db) if row.get("execution_id") == execution_id]
    rows.sort(key=lambda row: row["revision"])
    previous = None
    for revision, row in enumerate(rows, 1):
        if row["revision"] != revision or row.get("previous") != previous:
            raise WorkflowError("Execution history is forked or incomplete")
        previous = row["id"]
    return rows


def _ticket(store, ticket, assigned_root=None):
    if not isinstance(ticket, str):
        raise WorkflowError("Original ticket required")
    relative = Path(ticket)
    root = Path(assigned_root).resolve() if assigned_root else store.root
    path = root / relative
    if (relative.is_absolute() or ".." in relative.parts or len(relative.parts) != 4
            or relative.parts[0] != ".scratch" or relative.parts[2] != "issues"
            or relative.suffix != ".md" or not path.resolve().is_relative_to(root)):
        raise WorkflowError("Ticket must be a repository .scratch effort issue")
    if assigned_root:
        try:
            from .assigned_inputs import file
        except ImportError:
            from assigned_inputs import file
        path = file(root, ticket)
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as error:
        raise WorkflowError("Original ticket is unavailable") from error


def _admission(store, db, identifier, ticket, ticket_sha, generation):
    claim = store.read(db, "claim", identifier)
    if (not claim or claim.get("status") != "active" or claim.get("ticket") != ticket
            or claim.get("ticket_sha256") != ticket_sha
            or type(claim.get("generation")) is not int or claim["generation"] < 1
            or claim.get("coordinator_generation") != generation):
        raise WorkflowError("Active matching claim admission required")
    if claim.get("id") != identifier or type(claim.get("coordinator_generation")) is not int:
        raise WorkflowError("Invalid claim identity/generation")
    _text(claim.get("owner"), "Admitted owner")
    return claim


def _running(claim):
    bound = claim.get("native_evidence") or {}
    try:
        uuid.UUID(claim.get("native_thread_id", ""))
        raw = json.loads(_file(bound.get("evidence_path"), bound.get("evidence_sha256")))
        stamp = _timestamp(raw["observed_at"])
        age = (datetime.now(timezone.utc) - stamp).total_seconds()
        snapshot = raw["snapshot"]
        thread = snapshot["thread"]
        turn = snapshot["turns"][0]
        worktree = str(Path(claim["worktree"]).resolve())
        worktrees = [thread.get("cwd")] + [
            item.get("cwd") for item in turn.get("items", []) if item.get("type") == "commandExecution"]
        if (not -30 <= age <= 300 or bound.get("observed_at") != raw["observed_at"]
                or snapshot.get("schemaVersion") != 1
                or thread.get("id") != claim["native_thread_id"]
                or thread.get("id") != bound.get("thread", {}).get("id")
                or thread.get("status", {}).get("type") != "active"
                or turn.get("status") != "inProgress" or turn.get("completedAt") is not None
                or turn.get("error") is not None or not turn.get("id")
                or turn.get("id") != bound.get("turn", {}).get("id")
                or worktree not in [str(Path(p).resolve()) for p in worktrees if isinstance(p, str)]):
            raise WorkflowError("Fresh bound active Agent turn observation required")
    except (AttributeError, KeyError, IndexError, TypeError, ValueError) as error:
        raise WorkflowError("Invalid bound native observation") from error
    return {"path": bound["evidence_path"], "sha256": bound["evidence_sha256"],
            "observed_at": raw["observed_at"], "thread_id": thread["id"], "turn_id": turn["id"]}


def _terminal(store, db, reference, admission, target):
    if not isinstance(reference, dict) or reference.get("kind") not in {"check", "integration"}:
        raise WorkflowError("Supported immutable check/integration evidence required")
    claim = store.read(db, "claim", admission["id"])
    if (not claim or type(claim.get("generation")) is not int
            or type(claim.get("coordinator_generation")) is not int
            or claim.get("generation") != admission["generation"]
            or claim.get("owner") != admission["owner"]
            or claim.get("coordinator_generation") != admission["coordinator_generation"]):
        raise WorkflowError("Admitted claim generation/owner changed")
    if (not isinstance(claim.get("baseline"), str)
            or not re.fullmatch(r"[0-9a-f]{40}", claim["baseline"])):
        raise WorkflowError("Admitted baseline must be a full commit SHA")
    kind = reference["kind"]
    identifier = _identifier(reference.get("id"))
    row = _immutable(store, db, kind, identifier)
    claim_id = row.get("claim_id")
    if kind == "check":
        provenance = row.get("checker_provenance") or {}
        if not isinstance(provenance, dict):
            raise WorkflowError("Invalid checker provenance")
        claim_id = provenance.get("claim_id")
        if claim_id != admission["id"] and row.get("delivery_id"):
            delivery = _immutable(store, db, "delivery", _identifier(row["delivery_id"]))
            if (not isinstance(row.get("commit"), str)
                    or not re.fullmatch(r"[0-9a-f]{40}", row["commit"])
                    or delivery.get("commit") != row["commit"]
                    or delivery.get("claim_generation") != admission["generation"]):
                raise WorkflowError("Check commit differs from admitted delivery")
            claim_id = delivery.get("claim_id")
        elif claim_id == admission["id"] and row.get("commit") != claim.get("baseline"):
            raise WorkflowError("Direct checker receipt differs from admitted baseline")
    if claim_id != admission["id"]:
        raise WorkflowError("Terminal evidence does not belong to admitted claim")
    if kind == "integration" and (row.get("initial_commit") != claim.get("baseline")
            or row.get("worktree") != claim.get("worktree")
            or row.get("coordinator_generation") != claim.get("coordinator_generation")):
        raise WorkflowError("Integration receipt differs from admitted inputs")
    results = row.get("results")
    if not isinstance(results, list) or not results:
        raise WorkflowError("Terminal evidence needs actual command results")
    exits = []
    for result in results:
        if not isinstance(result, dict):
            raise WorkflowError("Command result must be an object")
        argv = result.get("argv")
        if (not isinstance(argv, list) or not argv
                or any(not isinstance(arg, str) or not arg for arg in argv)
                or type(result.get("exit_code")) is not int):
            raise WorkflowError("Actual argv and exit code required")
        if _timestamp(result.get("ended_at")) < _timestamp(result.get("started_at")):
            raise WorkflowError("Invalid command execution interval")
        _file(result.get("log_path"), result.get("log_sha256"))
        exits.append(result["exit_code"])
    success = "passed" if kind == "check" else "integrated"
    failure = "failed" if kind == "check" else "needs-owner-resolution"
    if target == "succeeded":
        flags = ("error", "timed_out", "interrupted", "cleanup_error", "cleanup_unknown")
        valid = (row.get("status") == success and all(code == 0 for code in exits)
                 and not any(item.get(flag) for item in [row, *results] for flag in flags))
    else:
        valid = row.get("status") == failure and any(code != 0 for code in exits)
    if not valid or any(item.get("cleanup_unknown") for item in [row, *results]):
        raise WorkflowError("Terminal status and actual command results disagree")
    return {"kind": kind, "id": identifier, "record_sha256": row["record_sha256"],
            "outcome": row["status"], "meaning": "Recorded action only; no product/physical acceptance"}


def initial_claim(store, db, owner, generation, claim):
    """Initial observation in the caller's admission transaction, with no launch claim."""
    record = {"id": claim["execution_record_id"], "execution_id": claim["execution_id"],
              "revision": 1, "previous": None, "status": "planned", "ticket": claim["ticket"],
              "ticket_sha256": claim["ticket_sha256"], "observed_ticket_sha256": claim["ticket_sha256"],
              "activity": "integration" if claim["kind"] == "integration" else "host",
              "coordinator_owner": owner, "coordinator_generation": generation, "created_at": now(),
              "admission": {"id": claim["id"], "generation": claim["generation"],
                            "owner": claim["owner"], "coordinator_generation": generation},
              "observation": None, "evidence": None, "reason": None, "responsible": None,
              "next_action": claim["next_step"], "recovery_conditions": None,
              "limitations": ["Admission recorded only; native execution and acceptance not observed"]}
    return store.save_record(db, KIND, record["id"], record)


def transition(store, owner, generation, execution_id, target, *, expected, ticket=None,
               activity=None, claim_id=None, evidence=None, reason=None, responsible=None,
               next_action=None, recovery_conditions=None, limitations=None):
    _identifier(execution_id)
    if type(generation) is not int or generation < 1:
        raise WorkflowError("Positive coordinator generation required")
    if (not isinstance(limitations, list) or not limitations
            or any(not isinstance(x, str) or not x.strip() for x in limitations)):
        raise WorkflowError("Explicit observation limitations required")
    with store.transaction() as db:
        coordinator = store.check_coordinator(db, owner, generation)
        if type(coordinator.get("generation")) is not int:
            raise WorkflowError("Invalid coordinator generation")
        history = _history(store, db, execution_id)
        previous = history[-1] if history else None
        if expected != (previous["id"] if previous else None):
            raise WorkflowError("Execution predecessor CAS conflict")
        if target not in TRANSITIONS.get(previous["status"] if previous else None, set()):
            raise WorkflowError("Illegal execution lifecycle transition")
        if (previous and previous["coordinator_generation"] != generation
                and target not in {"blocked", "stale"}):
            raise WorkflowError("Prior coordinator generation requires explicit stale/blocked reconciliation")
        if previous:
            if ticket is not None or activity is not None:
                raise WorkflowError("Ticket/activity are immutable; create a new execution")
            ticket, activity = previous["ticket"], previous["activity"]
        elif activity not in ACTIVITIES:
            raise WorkflowError("Explicit supported activity required")
        admitted = store.read(db, "claim", (previous.get("admission") or {}).get("id", "")) if previous else None
        assigned_root = admitted["worktree"] if admitted and admitted.get("assigned_inputs") else None
        current_sha = _ticket(store, ticket, assigned_root)
        ticket_sha = previous["ticket_sha256"] if previous else current_sha
        admission = previous.get("admission") if previous else None
        observation = terminal = None
        if target in {"ready", "running"}:
            if coordinator.get("stopping") or current_sha != ticket_sha:
                raise WorkflowError("Coordinator stopping or ticket changed; reconcile admission")
            claim = _admission(store, db, claim_id, ticket, ticket_sha, generation)
            admission = {"id": claim["id"], "generation": claim["generation"], "owner": claim["owner"],
                         "coordinator_generation": generation}
            if target == "running":
                if admission != previous.get("admission"):
                    raise WorkflowError("Running must use the ready admission")
                observation = _running(claim)
        elif target in {"succeeded", "failed"}:
            if not admission or current_sha != ticket_sha:
                raise WorkflowError("Terminal transition needs unchanged admitted ticket")
            terminal = _terminal(store, db, evidence, admission, target)
        elif target in {"blocked", "stale"}:
            for value, label in [(reason, "Reason"), (responsible, "Responsible owner"),
                                 (next_action, "Next action"), (recovery_conditions, "Recovery conditions")]:
                _text(value, label)
        record = {"id": new_id("execution"), "execution_id": execution_id,
                  "revision": len(history) + 1, "previous": expected, "status": target,
                  "ticket": ticket, "ticket_sha256": ticket_sha, "observed_ticket_sha256": current_sha,
                  "activity": activity, "coordinator_owner": owner, "coordinator_generation": generation,
                  "created_at": now(), "admission": admission, "observation": observation,
                  "evidence": terminal, "reason": reason, "responsible": responsible,
                  "next_action": next_action, "recovery_conditions": recovery_conditions,
                  "limitations": limitations}
        # All validation precedes the only write. No resource methods or old rows are touched.
        return store.save_record(db, KIND, record["id"], record)


def history(store, execution_id):
    with store.transaction() as db:
        return _history(store, db, _identifier(execution_id))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    read = sub.add_parser("history")
    read.add_argument("--execution", required=True)
    write = sub.add_parser("transition")
    write.add_argument("--owner", required=True)
    write.add_argument("--generation", required=True, type=int)
    write.add_argument("--execution", required=True)
    write.add_argument("--to", required=True, choices=[s for s in TRANSITIONS if s])
    write.add_argument("--expected", required=True, help="Previous record ID, or NONE for creation")
    write.add_argument("--ticket")
    write.add_argument("--activity", choices=ACTIVITIES)
    write.add_argument("--claim", dest="claim_id")
    write.add_argument("--evidence-kind", choices=("check", "integration"))
    write.add_argument("--evidence-id")
    for name in ("reason", "responsible", "next-action", "recovery-conditions"):
        write.add_argument("--" + name)
    write.add_argument("--limitation", action="append", required=True)
    args = parser.parse_args(argv)
    try:
        store = Store(args.root)
        if args.command == "history":
            value = history(store, args.execution)
        else:
            value = transition(store, args.owner, args.generation, args.execution, args.to,
                expected=None if args.expected == "NONE" else args.expected,
                ticket=args.ticket, activity=args.activity, claim_id=args.claim_id,
                evidence={"kind": args.evidence_kind, "id": args.evidence_id},
                reason=args.reason, responsible=args.responsible, next_action=args.next_action,
                recovery_conditions=args.recovery_conditions, limitations=args.limitation)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    except (WorkflowError, OSError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
