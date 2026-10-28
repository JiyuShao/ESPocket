"""Read-only supervision primitives for the Tech Lead heartbeat.

The supervisor consumes caller-provided snapshots and facts.  It never writes the
execution journal, releases leases, or dispatches work.  The Orchestrator remains
the only owner of those mutations.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Mapping


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _stable(value: Any) -> Any:
    """Remove identifiers and timing noise while retaining diagnostic identity."""
    if isinstance(value, Mapping):
        ignored = {"id", "turn_id", "started_at", "completed_at", "created_at", "updated_at",
                   "observed_at", "retry_at", "record_path", "log_path", "evidence_path"}
        return {str(k): _stable(v) for k, v in sorted(value.items()) if k not in ignored}
    if isinstance(value, list):
        return [_stable(item) for item in value]
    return value


def failure_fingerprint(action: Mapping[str, Any], facts: Mapping[str, Any] | None = None) -> str:
    """Return a stable digest for one failure, independent of attempts and timing."""
    payload = {"action": _stable(action), "facts": _stable(facts or {})}
    return hashlib.sha256(_json(payload).encode()).hexdigest()


def classify(snapshot: Mapping[str, Any], facts: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Classify current evidence without treating elapsed time as failure."""
    facts = facts or {}
    turn = snapshot.get("latestTurn") or snapshot.get("turn") or {}
    if not turn:
        turns = [item for item in (snapshot.get("turns") or []) if isinstance(item, Mapping)]
        if turns:
            turn = max(turns, key=lambda item: item.get("startedAt") or item.get("started_at") or 0)
    actions = list(facts.get("actions") or [])
    waiting = list(facts.get("waiting") or [])
    occupied = list(facts.get("unknown_occupancy") or [])
    has_recovery = any(item.get("action") in {"resolve_failed_check", "inspect_failed_ci", "repair_stalled_action", "resume_coordinator"}
                       for item in actions if isinstance(item, Mapping))
    has_delivery = any(item.get("action") in {"review_delivery", "reconcile_missing_delivery", "bind_or_reconcile_native"}
                       for item in actions if isinstance(item, Mapping))
    follow = {"follow_check", "follow_native", "follow_operation", "follow_pr_ci", "wait_retry"}
    actionable = any(item.get("action") not in follow for item in actions if isinstance(item, Mapping))
    if turn.get("status") in {"inProgress", "active"}:
        state = "normal_activity"
    elif has_recovery:
        state = "recovery_required"
    elif has_delivery:
        state = "delivery_or_binding_pending"
    elif occupied:
        state = "unknown_occupancy"
    elif actionable:
        state = "pending"
    elif turn.get("status") == "failed":
        state = "recovery_required"
    elif any(item.get("external") or item.get("human") or item.get("paused") for item in waiting
             if isinstance(item, Mapping)):
        state = "external_wait"
    elif any(item.get("action") in {"follow_check", "follow_native", "follow_operation", "follow_pr_ci"}
             for item in actions if isinstance(item, Mapping)):
        state = "external_wait"
    elif turn.get("status") in {"failed", "interrupted"}:
        state = "recovery_required"
    elif not turn:
        state = "unknown_observation"
    else:
        state = "healthy" if not actions else "pending"
    return {"state": state, "actions": actions, "waiting": waiting,
            "unknown_occupancy": occupied, "observed_turn": turn.get("id")}


def validate_observation(envelope: Mapping[str, Any], at: datetime | None = None,
                         max_age_seconds: int = 300) -> Mapping[str, Any]:
    """Validate a fresh native evidence envelope without contacting the host."""
    observed = envelope.get("observed_at")
    snapshot = envelope.get("snapshot")
    if not isinstance(observed, str) or not isinstance(snapshot, Mapping):
        raise ValueError("observation requires observed_at and snapshot")
    try:
        timestamp = datetime.fromisoformat(observed.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("observation timestamp must be ISO-8601") from error
    if timestamp.tzinfo is None:
        raise ValueError("observation timestamp must include a timezone")
    now = at or datetime.now(timezone.utc)
    age = (now - timestamp.astimezone(timezone.utc)).total_seconds()
    if age < -5 or age > max_age_seconds:
        raise ValueError("observation is stale or from the future")
    thread = snapshot.get("thread")
    if not isinstance(thread, Mapping) or thread.get("hostId") != "local" or not thread.get("id"):
        raise ValueError("observation must identify a local native thread")
    return envelope


def supervision_report(envelope: Mapping[str, Any], facts: Mapping[str, Any] | None = None,
                       at: datetime | None = None) -> dict[str, Any]:
    """Produce a serializable read-only report for a control/CLI adapter."""
    validate_observation(envelope, at)
    facts = dict(facts or {})
    thread = envelope["snapshot"].get("thread") or {}
    expected_thread = facts.get("expected_thread_id")
    if expected_thread and thread.get("id") != expected_thread:
        raise ValueError("observation thread does not match expected binding")
    expected_cwd = facts.get("expected_cwd")
    if expected_cwd and thread.get("cwd") != expected_cwd:
        raise ValueError("observation cwd does not match expected project")
    result = classify(envelope["snapshot"], facts)
    result.update({"observed_at": envelope["observed_at"], "thread_id": envelope["snapshot"]["thread"]["id"],
                   "read_only": True})
    return result


@dataclass
class RecoveryTracker:
    """In-memory, replay-safe recovery bookkeeping for one supervisor process."""
    entries: dict[str, dict[str, Any]] = field(default_factory=dict)

    def observe(self, fingerprint: str, turn_id: str | None, status: str,
                now: datetime | None = None) -> dict[str, Any]:
        now = now or datetime.now(timezone.utc)
        entry = self.entries.setdefault(fingerprint, {"fingerprint": fingerprint, "attempts": 0})
        seen = entry.setdefault("observed_turns", [])
        observation = [turn_id, status]
        if turn_id and observation in seen:
            return dict(entry)
        if turn_id:
            seen.append(observation)
        if status in {"completed", "progress"}:
            entry.update(state="progressing" if status == "progress" else "verification_pending",
                         next_action="verify_recovery")
            return dict(entry)
        entry["attempts"] += 1
        attempt = entry["attempts"]
        # Project authorization uses ten, twenty and thirty minute recovery windows.
        delay = 600 if attempt == 1 else 1200 if attempt == 2 else 1800
        entry.update(state="cooldown" if attempt >= 3 else "backoff",
                     next_action="diagnose_mechanism" if attempt >= 3 else "recover",
                     retry_at=(now + timedelta(seconds=delay)).isoformat())
        return dict(entry)

    def retry_allowed(self, fingerprint: str, now: datetime | None = None) -> bool:
        entry = self.entries.get(fingerprint)
        if not entry or not entry.get("retry_at"):
            return True
        now = now or datetime.now(timezone.utc)
        return now >= datetime.fromisoformat(entry["retry_at"])

    def handoff(self, fingerprint: str, target: str, reason: str) -> dict[str, Any]:
        handoff_id = "supervision-" + hashlib.sha256(
            _json({"fingerprint": fingerprint, "target": target}).encode()
        ).hexdigest()[:24]
        return {"id": handoff_id, "fingerprint": fingerprint, "target": target,
                "reason": reason, "status": "pending", "read_only": True}


def recovery_decision(report: Mapping[str, Any], memo: Mapping[str, Any],
                      at: datetime | None = None) -> dict[str, Any]:
    """Choose supervision work, never dispatch or declare a repair verified.

    Accept the existing project memo as well as RecoveryTracker entries. Preserve
    fault identity, accumulated attempts and cooldown across supervisor restarts.
    """
    now = at or datetime.now(timezone.utc)
    expected = memo.get("target_thread_id")
    if expected and expected != report.get("thread_id"):
        raise ValueError("recovery memo does not match observed thread")
    attempts = memo.get("attempts", 0)
    if type(attempts) is not int or attempts < 0:
        raise ValueError("recovery attempts must be a nonnegative integer")
    retry = memo.get("retry_not_before") or memo.get("retry_at")
    if retry:
        deadline = datetime.fromisoformat(retry.replace("Z", "+00:00"))
        if deadline.tzinfo is None:
            raise ValueError("recovery retry timestamp must include a timezone")
    state = report["state"]
    if state == "normal_activity":
        action = "follow_native"
    elif state in {"unknown_observation", "unknown_occupancy"}:
        action = "reconcile_observation"
    elif state in {"recovery_required", "delivery_or_binding_pending", "pending"}:
        action = ("wait_retry" if retry and now < deadline else
                  "diagnose_mechanism" if attempts >= 3 else "recover")
    elif attempts:
        action = "verify_recovery" if state == "healthy" else "follow_existing_wait"
    else:
        action = "observe"
    return {"next_action": action, "fault_id": memo.get("fault_id") or memo.get("fingerprint"),
            "handoff_id": memo.get("handoff_id"), "attempts": attempts,
            "retry_not_before": retry, "read_only": True, "recovery_verified": False}


def main(argv=None):
    """Read native evidence, planner facts and the existing recovery memo only."""
    import argparse
    from pathlib import Path
    import sys

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--observation", type=Path, required=True)
    parser.add_argument("--facts", type=Path, required=True)
    parser.add_argument("--recovery-memo", type=Path, required=True)
    parser.add_argument("--at", help="Explicit ISO timestamp for offline replay")
    args = parser.parse_args(argv)
    try:
        at = datetime.fromisoformat(args.at.replace("Z", "+00:00")) if args.at else None
        if at and at.tzinfo is None:
            raise ValueError("replay time must include a timezone")
        observation = json.loads(args.observation.read_text())
        facts = json.loads(args.facts.read_text())
        memo = json.loads(args.recovery_memo.read_text())
        if not all(isinstance(item, Mapping) for item in (observation, facts, memo)):
            raise ValueError("supervision inputs must be JSON objects")
        report = supervision_report(observation, facts, at)
        report["recovery"] = recovery_decision(report, memo, at)
        print(_json(report))
        return 3 if report["recovery"]["next_action"] in {"recover", "diagnose_mechanism"} else 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(_json({"error": str(error), "read_only": True}), file=sys.stderr)
        return 2


def _state_key(thread_id: str, generation: int) -> str:
    if not isinstance(thread_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", thread_id) or generation < 1:
        raise ValueError("thread_id and positive generation are required")
    return f"{thread_id}:{generation}"


def _memo_path(store: Any, thread_id: str, generation: int) -> Path:
    candidate = store if isinstance(store, (str, Path)) else getattr(store, "root", None)
    if candidate is None:
        raise ValueError("store must provide an explicit project root")
    root = Path(candidate).expanduser().absolute()
    if root.is_symlink():
        raise ValueError("project root symlink is not accepted")
    runtime = root / ".agent-runtime"
    directory = runtime / "supervision"
    for component in (runtime, directory):
        if component.exists() and component.is_symlink():
            raise ValueError("supervision memo directory symlink is not accepted")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (_state_key(thread_id, generation).replace(":", "-") + ".json")
    if path.is_symlink() or path.parent != directory:
        raise ValueError("supervision memo escaped its directory")
    return path


def _load_memo(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("supervision memo is unreadable or corrupt") from error
    if not isinstance(value, dict):
        raise ValueError("supervision memo must contain an object")
    if value.get("thread_id") is not None and not isinstance(value["thread_id"], str):
        raise ValueError("supervision memo thread_id must be a string")
    if value.get("generation") is not None and (type(value["generation"]) is not int or value["generation"] < 1):
        raise ValueError("supervision memo generation must be a positive integer")
    if value.get("entries") is not None and not isinstance(value["entries"], dict):
        raise ValueError("supervision memo entries must be an object")
    if value.get("seen_turns") is not None and (
        not isinstance(value["seen_turns"], list) or any(not isinstance(item, str) for item in value["seen_turns"])):
        raise ValueError("supervision memo seen_turns must be a string list")
    if value.get("handoffs") is not None and not isinstance(value["handoffs"], list):
        raise ValueError("supervision memo handoffs must be a list")
    if value.get("last_report") is not None and not isinstance(value["last_report"], dict):
        raise ValueError("supervision memo last_report must be an object")
    return value


def _save_memo(path: Path, payload: Mapping[str, Any]) -> None:
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("supervision memo target symlink is not accepted")
    data = (_json(payload) + "\n").encode()
    fd, temporary = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def durable_observe(store: Any, thread_id: str, generation: int, fingerprint: str,
                    turn_id: str | None, status: str, report: Mapping[str, Any],
                    now: datetime | None = None) -> dict[str, Any]:
    """Persist a read-only memo outside the execution journal."""
    at = now or datetime.now(timezone.utc)
    path = _memo_path(store, thread_id, generation)
    previous = _load_memo(path)
    tracker = RecoveryTracker(entries=dict(previous.get("entries") or {}))
    result = tracker.observe(fingerprint, turn_id, status, at)
    payload = {"thread_id": thread_id, "generation": generation,
               "entries": tracker.entries, "seen_turns": list(previous.get("seen_turns") or []),
               "last_report": dict(report), "handoffs": list(previous.get("handoffs") or []),
               "updated_at": at.isoformat()}
    _save_memo(path, payload)
    return {**result, "thread_id": thread_id, "generation": generation}


def durable_handoff(store: Any, thread_id: str, generation: int,
                    fingerprint: str, target: str, reason: str) -> dict[str, Any]:
    """Record a stable handoff receipt without claiming it was delivered."""
    path = _memo_path(store, thread_id, generation)
    payload = _load_memo(path) or {"thread_id": thread_id, "generation": generation,
                                   "entries": {}, "seen_turns": []}
    receipt = RecoveryTracker().handoff(fingerprint, target, reason)
    receipts = list(payload.get("handoffs") or [])
    existing = next((item for item in receipts if item.get("id") == receipt["id"]), None)
    if existing is None:
        receipts.append(receipt)
    payload["handoffs"] = receipts
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    _save_memo(path, payload)
    return existing or receipt


if __name__ == "__main__":
    raise SystemExit(main())
