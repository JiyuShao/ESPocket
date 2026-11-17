"""Durable instruction admission and cycle checks on the existing execution journal.

This module plans native actions; it does not launch chats, release unknown work,
or provide a scheduler. Native observations are caller-supplied evidence, not an
independent connection to the host.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from state import Store, WorkflowError, canonical_json, git, now
import tracker
from assigned_inputs import retired
import work_frontier
import device as device_flow
import pr_delivery
import integration as integration_flow

BLOCK = re.compile(r"^```agent-control\s*\n(.*?)^```\s*$", re.MULTILINE | re.DOTALL)
MAX_OBSERVATION_AGE = 300
NATIVE_THREAD_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)


def instant(value):
    if not isinstance(value, str):
        raise WorkflowError("Evidence timestamps must be ISO strings")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise WorkflowError("Evidence timestamps must include a timezone")
    return result.astimezone(timezone.utc)


def instruction_source(root, path, thread_id, tickets):
    """Parse one original source with the same normalization used at receipt."""
    raw = path.read_bytes()
    blocks = BLOCK.findall(raw.decode("utf-8"))
    if not blocks:
        return None
    if len(blocks) != 1:
        raise WorkflowError("One agent-control block per record: " + str(path))
    value = json.loads(blocks[0])
    if not isinstance(value, dict):
        raise WorkflowError("agent-control must contain an object")
    if value.get("target_thread_id") != thread_id:
        return None
    if (type(value.get("schema_version")) is not int or value["schema_version"] != 1 or value.get("action") != "execute" or
            value.get("host_id") != "local" or
            not isinstance(value.get("id"), str) or
            not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}", value["id"]) or
            not isinstance(value.get("authorization"), str) or not value["authorization"].strip() or
            not isinstance(value.get("tickets"), list) or not value["tickets"] or
            any(not isinstance(ticket, str) or ticket not in tickets for ticket in value["tickets"])):
        raise WorkflowError("Invalid or missing instruction fields: " + str(path))
    value["tickets"] = sorted(set(value["tickets"]))
    return {"id": value["id"], "instruction": value,
            "source": path.relative_to(root).as_posix(),
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "digest": hashlib.sha256(canonical_json(value).encode()).hexdigest()}


def discover(root, thread_id):
    """Discover new admissions only; retired records remain historical evidence."""
    instructions = {}
    tickets = tracker.load(root)
    for path in sorted(root.glob(".scratch/*/records/*.md")):
        if retired(path.relative_to(root).as_posix()):
            continue
        source = instruction_source(root, path, thread_id, tickets)
        if source is None or all(retired(ticket) for ticket in source["instruction"]["tickets"]):
            continue
        work_frontier.descriptions(source["instruction"])
        previous = instructions.get(source["id"])
        if previous and previous["digest"] != source["digest"]:
            raise WorkflowError("Instruction ID reused with different content: " + source["id"])
        instructions[source["id"]] = source
    return instructions


def acknowledged_sources(root, receipts, discovered):
    """Replay only acknowledged original paths, including retired source Efforts.

    Discovery policy cannot invalidate prior receipt evidence, and an alternate
    file with the same ID/digest cannot replace a missing acknowledged source.
    Invalid originals stay absent so callers retain their existing drift fence.
    """
    sources = dict(discovered)
    tickets = tracker.load(root)
    for receipt in receipts:
        identifier = receipt["id"]
        discovered_source = sources.get(identifier)
        if (discovered_source and discovered_source["source"] != receipt["source"]
                and discovered_source["digest"] != receipt["digest"]):
            raise WorkflowError("Instruction ID reused with different content: " + identifier)
        sources.pop(identifier, None)
        try:
            relative = Path(receipt["source"])
            if (relative.is_absolute() or len(relative.parts) != 4 or ".." in relative.parts
                    or relative.parts[0] != ".scratch" or relative.parts[2] != "records"
                    or relative.suffix != ".md"):
                raise WorkflowError("Acknowledged source must be its original tracker record")
            path = tracker.inside(root, relative)
            original = Path(root) / relative
            if any(part.is_symlink() for part in [original, *original.parents]
                   if part.is_relative_to(root)):
                raise WorkflowError("Acknowledged source cannot be replaced by a symlink")
            source = instruction_source(root, path, receipt["instruction"]["target_thread_id"], tickets)
            if source and source["id"] == identifier:
                work_frontier.descriptions(source["instruction"])
                sources[identifier] = source
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sources



def instruction_frontier(root, thread_id, receipts, locations=()):
    """Isolate drift by stable ID; never replace an acknowledged receipt.

    A relocated original may supply the same normalized bytes. Every source
    with that ID must agree; old source/digest fields remain immutable.
    """
    all_receipts = {item["id"]: item for item in receipts}
    receipts = {identifier: item for identifier, item in all_receipts.items()
                if item["instruction"]["target_thread_id"] == thread_id
                and any(not retired(ticket) for ticket in item["instruction"]["tickets"])}
    originals = {item["source"]: identifier for identifier, item in receipts.items()}
    for location in locations:
        identifier = location.get("instruction_id")
        receipt = receipts.get(identifier)
        if receipt and location.get("digest") == receipt["digest"]:
            originals[location["observed_source"]] = identifier
    groups, conflicts = {}, {}
    tickets = tracker.load(root)
    for path in sorted(root.glob(".scratch/*/records/*.md")):
        relative = path.relative_to(root).as_posix()
        try:
            source = instruction_source(root, path, thread_id, tickets)
            if source is None:
                continue
            identifier = source["id"]
            if all(retired(ticket) for ticket in source["instruction"]["tickets"]):
                continue
            if identifier in all_receipts:
                receipts.setdefault(identifier, all_receipts[identifier])
            elif retired(relative):
                continue
            if any(part.is_symlink() for part in [path, *path.parents] if part.is_relative_to(root)):
                raise WorkflowError("Instruction source cannot be a symlink")
            work_frontier.descriptions(source["instruction"])
        except (OSError, ValueError, KeyError, TypeError):
            if relative in originals:
                identifier = originals[relative]
                conflicts.setdefault(identifier, set()).update(receipts[identifier]["instruction"]["tickets"])
                continue
            if retired(relative):
                continue
            raise
        groups.setdefault(identifier, []).append(source)
    sources = {}
    for identifier in sorted(set(groups) | set(receipts)):
        candidates, receipt = groups.get(identifier, []), receipts.get(identifier)
        expected = receipt["digest"] if receipt else (candidates[0]["digest"] if candidates else None)
        if identifier in conflicts or not candidates or any(item["digest"] != expected for item in candidates):
            affected = conflicts.setdefault(identifier, set())
            if receipt:
                affected.update(receipt["instruction"]["tickets"])
            for item in candidates:
                affected.update(item["instruction"]["tickets"])
            continue
        sources[identifier] = next((item for item in candidates if receipt and
            item["source"] == receipt["source"]), candidates[0])
    return sources, conflicts


def active_receipts(store, db, thread_id):
    return [item for item in store.rows(db, "instruction")
            if item["instruction"]["target_thread_id"] == thread_id
            and any(not retired(ticket) for ticket in item["instruction"]["tickets"])]


def validate_thread_id(root, thread_id):
    """Reject an automation slug when native chat bindings are available."""
    if NATIVE_THREAD_ID.fullmatch(thread_id):
        return
    known = set()
    for path in (root / ".agent-runtime").glob("native-*.json"):
        try:
            value = json.loads(path.read_text())
            identifier = value.get("snapshot", {}).get("thread", {}).get("id")
            if isinstance(identifier, str):
                known.add(identifier)
        except (OSError, ValueError, TypeError):
            continue
    if known:
        raise WorkflowError("thread-id must be the bound native chat ID, not an automation identifier")


def snapshot(store, owner, generation, thread_id, *, limit=40):
    """Return a bounded, read-only coordination snapshot.

    The snapshot is intentionally assembled from the existing journal in one
    transaction.  It never admits work, updates progress, or manufactures a
    wake; callers can use it to inspect the current frontier without changing
    the durable state they are inspecting.
    """
    if type(limit) is not int or limit < 1:
        raise WorkflowError("Snapshot limit must be a positive integer")
    validate_thread_id(store.root, thread_id)
    with store.transaction() as db:
        coordinator = store.check_coordinator(db, owner, generation)
        receipts = [item for item in store.rows(db, "event-receipt")
                     if item.get("thread_id") == thread_id]
        pending = sum(item.get("status") == "pending" for item in receipts)
        recent = []
        for row in db.execute(
                "SELECT seq, at, kind, payload FROM events "
                "WHERE payload LIKE ? ORDER BY seq DESC LIMIT ?",
                (f'%\"thread_id\":\"{thread_id}\"%', limit)):
            recent.append({"seq": row[0], "at": row[1], "kind": row[2],
                           "payload": json.loads(row[3])})
        tickets = tracker.load(store.root)
        frontier = {
            "ready_tickets": sorted(key for key, item in tickets.items()
                                     if item.get("status") == "ready-for-agent"),
            "claims": len([item for item in store.rows(db, "claim")
                           if item.get("status") != "released"]),
            "deliveries": len(store.rows(db, "delivery")),
        }
        return {
            "read_only": True,
            "owner": coordinator["owner"],
            "generation": coordinator["generation"],
            "thread_id": thread_id,
            "events": {"pending": pending, "recent": recent},
            "frontier": frontier,
        }


def sync(store, owner, generation, thread_id):
    validate_thread_id(store.root, thread_id)
    with store.transaction() as db:
        current = store.check_coordinator(db, owner, generation)
        if current.get("stopping"):
            raise WorkflowError("Coordinator stopping; instructions remain pending in Markdown")
        managed = store.read(db, "control", "managed-efforts") or {"type": "policy", "efforts": []}
        managed["type"] = "policy"
        received = []
        receipts = store.rows(db, "instruction")
        sources, conflicts = instruction_frontier(store.root, thread_id, receipts,
                                                  store.rows(db, "instruction-location"))
        received.extend({"id": identifier, "receipt": "reconciliation-required"}
                        for identifier in sorted(conflicts))
        for identifier, source in sources.items():
            previous = store.read(db, "instruction", identifier)
            if previous:
                if source["source"] != previous["source"]:
                    location = {"instruction_id": identifier, "digest": previous["digest"],
                                "original_source": previous["source"], "observed_source": source["source"],
                                "source_sha256": source["source_sha256"]}
                    key = "instruction-location-" + hashlib.sha256(canonical_json(location).encode()).hexdigest()[:24]
                    if not store.read(db, "instruction-location", key):
                        store.save_record(db, "instruction-location", key,
                            {"id": key, **location, "observed_at": now(),
                             "coordinator_owner": owner, "coordinator_generation": generation})
                received.append({"id": identifier, "receipt": "already-received"})
                continue
            efforts = {str(Path(ticket).parents[1]) for ticket in source["instruction"]["tickets"] if not retired(ticket)}
            for effort in efforts:
                if not (store.root / effort / "spec.md").is_file():
                    raise WorkflowError("Instruction effort needs its original Spec: " + effort)
            managed["efforts"] = sorted(set(managed["efforts"]) | (efforts - set(current["efforts"])))
            current["efforts"] = sorted(set(current["efforts"]) | efforts)
            payload = {**source, "receipt": "received", "received_at": now(),
                       "coordinator_owner": owner, "coordinator_generation": generation}
            store.put(db, "instruction", identifier, payload)
            store.event(db, "instruction-received", payload)
            received.append({"id": identifier, "receipt": "received"})
        # Ready is project-wide authorization; receipts remain special handoffs.
        ready_efforts = {str(Path(ticket).parents[1]) for ticket, item in tracker.load(store.root).items()
                         if item["status"] == "ready-for-agent" and not retired(ticket)}
        for effort in ready_efforts:
            if not (store.root / effort / "spec.md").is_file():
                raise WorkflowError("Ready effort needs its original Spec: " + effort)
        discovered = ready_efforts - set(current["efforts"])
        managed["efforts"] = sorted(set(managed["efforts"]) | ready_efforts)
        if discovered:
            current["efforts"] = sorted(set(current["efforts"]) | discovered)
            store.event(db, "ready-efforts-discovered", {"efforts": sorted(discovered)})
        current["type"] = "coordinator"
        store.put(db, "control", "coordinator", current)
        store.put(db, "control", "managed-efforts", managed)
    return received


def authorized_ticket(store, db, ticket):
    """Ready tickets are user-authorized; records add explicit handoff scope."""
    if retired(ticket):
        return False
    # Drift fences only the union of the conflicting instruction's scopes.
    receipts = store.rows(db, "instruction")
    frontiers = {}
    thread_ids = {item["instruction"]["target_thread_id"] for item in receipts}
    # Fresh conflicting IDs also fence their scopes before any receipt exists.
    for path in store.root.glob(".scratch/*/records/*.md"):
        if retired(path.relative_to(store.root).as_posix()):
            continue
        for block in BLOCK.findall(path.read_text()):
            try:
                value = json.loads(block)
                target = value.get("target_thread_id") if isinstance(value, dict) else None
                if isinstance(target, str) and target:
                    thread_ids.add(target)
            except ValueError:
                continue
    for thread_id in thread_ids:
        sources, conflicts = instruction_frontier(store.root, thread_id, receipts,
                                                  store.rows(db, "instruction-location"))
        if any(ticket in affected for affected in conflicts.values()):
            return False
        frontiers[thread_id] = sources
    tickets = tracker.load(store.root)
    if tickets.get(ticket, {}).get("status") == "ready-for-agent":
        return True
    # Newly admitted efforts still require the listed tickets for non-ready
    # states, while existing admission retains its original contract.
    managed = store.read(db, "control", "managed-efforts") or {"type": "policy", "efforts": []}
    managed["type"] = "policy"
    if str(Path(ticket).parents[1]) not in managed["efforts"]:
        return True  # Existing admission retains its original contract.
    for receipt in store.rows(db, "instruction"):
        if ticket in receipt["instruction"]["tickets"]:
            sources = frontiers[receipt["instruction"]["target_thread_id"]]
            if receipt["id"] in sources and sources[receipt["id"]]["digest"] == receipt["digest"]:
                return True
    return False


def observation(path, at=None):
    raw = Path(path).read_bytes()
    evidence = json.loads(raw)
    at = instant(at or now())
    observed = instant(evidence["observed_at"])
    if not -5 <= (at - observed).total_seconds() <= MAX_OBSERVATION_AGE:
        raise WorkflowError("Refresh stale/future native evidence")
    snapshot = evidence["snapshot"]
    thread = snapshot["thread"]
    if not isinstance(thread, dict):
        raise WorkflowError("Native evidence must contain a thread object")
    if not thread.get("id") or thread.get("hostId") != "local":
        raise WorkflowError("Native evidence must identify a local thread")
    turns = snapshot.get("turns", [])
    def summary(turn):
        return {key: turn.get(key) for key in ("id", "status", "startedAt", "completedAt", "error")}
    latest = max(turns, key=lambda item: item.get("startedAt") or 0) if turns else None
    turn = summary(latest) if latest else None
    working_directories = sorted({item["cwd"] for item in (latest or {}).get("items", [])
                                  if item.get("type") == "commandExecution" and
                                  item.get("status") == "completed" and isinstance(item.get("cwd"), str)})
    finished = [item for item in turns if item.get("status") in {"completed", "failed", "interrupted"}]
    completed = summary(max(finished, key=lambda item: item.get("startedAt") or 0)) if finished else None
    return {"thread": {key: thread.get(key) for key in ("id", "hostId", "cwd", "status")},
            "turn": turn, "finished_turn": completed, "command_worktrees": working_directories,
            "observed_at": evidence["observed_at"],
            "evidence_sha256": hashlib.sha256(raw).hexdigest(),
            "evidence_path": str(Path(path).resolve())}


def completed_device_observer(path, report_sha256, thread_id, at=None):
    """Validate caller-supplied native evidence, not a live host API query."""
    native = observation(path, at)
    if (native["thread"]["id"] != thread_id or native["thread"].get("status", {}).get("type") != "idle"
            or not native.get("turn") or native["turn"].get("status") != "completed"):
        raise WorkflowError("Device Operator must have a fresh completed idle native turn")
    envelope = json.loads(Path(path).read_text())
    turns = envelope["snapshot"]["turns"]
    if any(item.get("status") == "inProgress" for item in turns):
        raise WorkflowError("Device Operator snapshot contains an active turn")
    turn = next(item for item in turns if item.get("id") == native["turn"]["id"])
    marker = "ESPOCKET_DEVICE_UNKNOWN_OBSERVATION_SHA256=" + report_sha256
    if not any(item.get("type") == "commandExecution" and item.get("status") == "completed" and
               type(item.get("exitCode")) is int and item["exitCode"] == 0 and marker in (item.get("output") or {}).get("text", "").splitlines()
               for item in turn.get("items", [])):
        raise WorkflowError("Completed Device Operator command does not bind this report fingerprint")
    return native


def _cleanup_binding_artifacts(created):
    """Called only while the original rollback-capable journal lock is held."""
    for path, identity in reversed(created):
        # Never remove a preexisting artifact or a replacement after drift.
        try:
            current = path.lstat()
            if (current.st_dev, current.st_ino) == identity:
                path.unlink()
        except FileNotFoundError:
            pass


def _sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _retain_native(store, evidence_path, native, created):
    """Keep original bytes under their digest; existing evidence is never replaced."""
    source = Path(evidence_path)
    if source.is_symlink():
        raise WorkflowError("Native evidence cannot be a symlink")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(source, flags), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise WorkflowError("Native evidence must be a regular file")
        raw = stream.read()
    if hashlib.sha256(raw).hexdigest() != native["evidence_sha256"]:
        raise WorkflowError("Native evidence changed during binding")
    directory = store.runtime_dir / "records" / "native-evidence"
    # Validate each runtime component before creating descendants. No symlink
    # alias may redirect retained proof outside the original runtime.
    for component in (store.runtime_dir, directory.parent, directory):
        if component.is_symlink():
            raise WorkflowError("Native evidence retention cannot use a symlink")
        component.mkdir(exist_ok=True)
        if not component.is_dir():
            raise WorkflowError("Native evidence retention requires a directory")
        # Persist the directory entry as well as its future contents. Sync even
        # an existing entry: a prior parent-fsync failure may have left it behind.
        _sync_directory(component.parent)
    path = directory / (native["evidence_sha256"] + ".json")
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        if path.is_symlink():
            raise WorkflowError("Retained native evidence cannot be a symlink")
        with os.fdopen(os.open(path, flags), "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode) or stream.read() != raw:
                raise WorkflowError("Retained native evidence collision or drift")
            # Reuse may adopt an exact-byte orphan from failed sync/cleanup.
            os.fsync(stream.fileno())
    else:
        with os.fdopen(descriptor, "wb") as stream:
            info = os.fstat(stream.fileno())
            created.append((path, (info.st_dev, info.st_ino)))
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    # Publish the entry before committing a path, including orphan adoption.
    _sync_directory(directory)
    return {**native, "evidence_path": str(path)}


def bind(store, owner, generation, claim_id, evidence_path):
    native = observation(evidence_path)
    created = []
    with store.transaction() as db:
        db.on_rollback(lambda: _cleanup_binding_artifacts(created))
        store.check_coordinator(db, owner, generation)
        item = store.read(db, "claim", claim_id)
        if not item or item["status"] != "active" or item["coordinator_generation"] != generation:
            raise WorkflowError("Bind requires a live claim in the current generation")
        thread, turn = native["thread"], native["turn"]
        directories = [thread.get("cwd", ""), *native["command_worktrees"]]
        if (not any(Path(directory).resolve() == Path(item["worktree"]).resolve() for directory in directories) or
                thread.get("status", {}).get("type") != "active" or not turn or
                turn.get("status") != "inProgress"):
            raise WorkflowError("Native worker must be active in the claimed worktree")
        if git(item["worktree"], "branch", "--show-current") != item["branch"]:
            raise WorkflowError("Claimed branch no longer matches native worktree")
        for other in store.rows(db, "claim"):
            if (other["id"] != claim_id and other["status"] != "released" and
                    other.get("native_thread_id") == thread["id"]):
                raise WorkflowError("Native worker is already bound to another claim")
        if item.get("native_thread_id") not in {None, thread["id"]}:
            raise WorkflowError("Reconcile the old native worker before rebinding")
        native = _retain_native(store, evidence_path, native, created)
        item.update(native_thread_id=thread["id"], native_evidence=native, updated_at=now())
        store.put(db, "claim", claim_id, item)
        store.event(db, "native-bound", {"claim": claim_id, "thread": thread["id"],
                                          "evidence_sha256": native["evidence_sha256"]})
    return item


def observe(store, owner, generation, thread_id, evidence_path, at=None):
    validate_thread_id(store.root, thread_id)
    """One failed native turn counts once; no leases are released by a timeout."""
    native = observation(evidence_path, at)
    if native["thread"]["id"] != thread_id or not native["finished_turn"]:
        raise WorkflowError("Native coordinator evidence does not match the bound thread")
    turn = native["finished_turn"]
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        key = f"{thread_id}:{generation}"
        previous = store.read(db, "recovery", key) or {"failures": 0, "seen_turns": []}
        if turn["id"] in previous["seen_turns"]:
            return previous
        started = turn.get("startedAt") or 0
        if started < previous.get("last_started_at", 0):
            raise WorkflowError("An older turn cannot overwrite newer recovery state")
        failures = 0 if turn["status"] == "completed" else previous["failures"] + 1
        # Three consecutive failures enter a cooldown; the next wake may probe.
        delay = 0 if not failures else (60 * 2 ** (failures - 1) if failures < 3 else 1800)
        retry_at = (instant(at or now()) + timedelta(seconds=delay)).isoformat()
        result = {"thread_id": thread_id, "coordinator_generation": generation,
                  "failures": failures, "state": "healthy" if not failures else
                  ("backoff" if failures < 3 else "cooldown"), "retry_at": retry_at,
                  "last_turn_id": turn["id"], "last_started_at": started,
                  "last_failure_turn_id": (turn["id"] if failures else previous.get("last_failure_turn_id")),
                  "seen_turns": previous["seen_turns"] + [turn["id"]],
                  "native_evidence": native}
        store.put(db, "recovery", key, result)
        store.event(db, "coordinator-observed", result)
    return result


def current_integrations(store, db):
    """Map delivered inputs to the current successful combination per worktree."""
    order = {json.loads(row["payload"])["id"]: row["seq"] for row in
             db.execute("SELECT seq, payload FROM events WHERE kind='integration' ORDER BY seq")}
    records = [{**json.loads(row["payload"]), "id": row["id"]} for row in
               db.execute("SELECT id, payload FROM objects WHERE kind='integration' ORDER BY id")]
    successful = [item for item in records if item.get("status") == "integrated"]
    edges, successor_issues = integration_flow.successor_edges(store, db)
    by_id = {item["id"]: item for item in successful}
    latest = {}
    def workspace(item):
        return str(Path(item["worktree"]).resolve()) if item.get("worktree") else "id:" + item["id"]
    for item in sorted(successful, key=lambda item: (item.get("created_at", ""), order.get(item["id"], 0))):
        latest[workspace(item)] = item
    def ancestry_issue(older, current):
        if not older.get("commit") or not current.get("commit"):
            return {"reason": "missing_commit_metadata"}
        try:
            ancestry = subprocess.run(["git", "-C", str(store.root), "merge-base", "--is-ancestor",
                                       older["commit"], current["commit"]], capture_output=True)
        except OSError as error:
            return {"reason": "unknown_ancestry", "ancestry_error": str(error)[:1024]}
        if ancestry.returncode:
            return {"reason": "nonancestor" if ancestry.returncode == 1 else "unknown_ancestry",
                    "ancestry_exit_code": ancestry.returncode,
                    "ancestry_error": ancestry.stderr.decode(errors="replace").strip()[:1024]}
        return None

    def resolve(item):
        current, seen = item, set()
        while True:
            if current["id"] in seen:
                return current, {"reason": "cyclic_successor_resolution"}
            seen.add(current["id"])
            # Only validated explicit receipts may cross workspace boundaries.
            # A workspace's latest record can itself have an explicit successor.
            if current["id"] in edges:
                following = by_id.get(edges[current["id"]])
                if following is None:
                    return current, {"reason": "missing_successor_metadata"}
            else:
                following = latest[workspace(current)]
                if following["id"] == current["id"]:
                    return current, None
                issue = ancestry_issue(current, following)
                if issue:
                    return following, issue
            current = following

    result, previous, issues, proven, blocked = {}, {}, {}, set(), {}
    for item in successful:
        current, resolution_issue = resolve(item)
        issue = resolution_issue
        if item["id"] != current["id"]:
            issue = issue or ancestry_issue(item, current)
            if not issue:
                previous.setdefault(current["id"], []).append(item)
        for delivery_id in item.get("delivery_ids", []):
            result.setdefault(delivery_id, {})[current["id"]] = current
            key = (delivery_id, current["id"])
            if resolution_issue:
                # A direct input on another traversal cannot discharge a broken
                # intermediate hop or a cycle in the combined traversal.
                blocked.setdefault(key, []).append({**resolution_issue, "integration": item})
            elif issue:
                issues.setdefault(key, []).append({**issue, "integration": item})
            else:
                proven.add(key)
    return {key: [{**item, "previous_integrations": previous.get(item["id"], []),
                   "successor_diagnostics": successor_issues,
                   "lineage_issues": blocked.get((key, item["id"]), []) +
                       ([] if (key, item["id"]) in proven else issues.get((key, item["id"]), []))}
                  for item in value.values()] for key, value in result.items()}


def combined_check_matches(check, combination):
    """Require an exact integration target or combined commit/source association."""
    if check.get("delivery_id") or check.get("target_kind") != "integration":
        return False
    commit, source = combination.get("commit"), combination.get("worktree")
    if commit and check.get("commit") != commit:
        return False
    if source and check.get("source_worktree") and Path(source).resolve() != Path(check["source_worktree"]).resolve():
        return False
    return (check.get("target_id") == combination["id"] or
            bool(commit and check.get("target_id") == commit) or
            bool(not check.get("target_id") and commit and source and check.get("source_worktree") and
                 Path(source).resolve() == Path(check["source_worktree"]).resolve()))


def progress_plan(store, db, generation, thread_id, actions, waiting, at=None):
    """Count unchanged executable work across completed turns, never planner calls.

    This is a local evidence classifier, not a watchdog for a running process.
    Follow actions await an already running owner and must not provoke a duplicate.
    Only execution facts enter the digest: queue order, heartbeats, native success
    and this classifier's own writes cannot manufacture delivery progress.
    """
    key = f"{thread_id}:{generation}"
    previous = store.read(db, "progress", key) or {}
    recovery = store.read(db, "recovery", key) or {}
    turn = recovery.get("native_evidence", {}).get("finished_turn") or {}
    new_turn = bool(turn.get("id") and turn["id"] != previous.get("last_turn_id"))
    claims = store.rows(db, "claim")
    deliveries = store.rows(db, "delivery")
    evidence = {kind: store.rows(db, kind) for kind in ("check", "review", "integration")}
    combinations = current_integrations(store, db)
    check_order = {json.loads(row["payload"])["id"]: row["seq"] for row in
                   db.execute("SELECT seq, payload FROM events WHERE kind='check' ORDER BY seq")}

    def check_fact(item):
        if item.get("status") == "passed":
            return item  # Successful immutable attempts remain real evidence.
        # Retain every immutable attempt in the journal, but compare the cause
        # independently of fresh IDs, timestamps, log paths and timing noise.
        def normalize(text):
            for value, replacement in ((item.get("snapshot_worktree"), "<snapshot>"),
                                       (item.get("id"), "<attempt>")):
                if value:
                    text = text.replace(value, replacement)
            return text

        results = []
        for result in item.get("results", []):
            if (result.get("exit_code") == 0 and not result.get("timed_out") and
                    not result.get("interrupted") and not result.get("error")):
                continue
            fact = {field: result.get(field) for field in
                    ("argv", "exit_code", "timed_out", "interrupted", "error")}
            output = result.get("log_sha256")
            path = Path(result.get("log_path") or "")
            # Use verified diagnostics so two distinct errors with the same
            # exit code remain distinct. Never mutate the original log. Large
            # or unavailable logs conservatively retain their recorded hash.
            try:
                raw = (path.read_bytes() if output and path.is_file() and not path.is_symlink() and
                       path.stat().st_size <= 4 * 1024 * 1024 else None)
            except OSError:
                raw = None
            if raw is not None and hashlib.sha256(raw).hexdigest() == output:
                text = normalize(raw.decode("utf-8", errors="surrogateescape"))
                text = re.sub(r"(?m)^(Ran \d+ tests? in )\d+(?:\.\d+)?s$", r"\1<duration>s", text)
                output = hashlib.sha256(text.encode("utf-8", errors="surrogateescape")).hexdigest()
            fact["output_sha256"] = output
            results.append(fact)
        return json.loads(normalize(canonical_json({
            "delivery_id": item.get("delivery_id"), "commit": item.get("commit"),
            "target_kind": item.get("target_kind"), "target_id": item.get("target_id"),
            "source_worktree": item.get("source_worktree"),
            "status": item.get("status"), "error": item.get("error"),
            "commands": item.get("commands"), "results": results})))

    def fingerprint(action):
        claim = next((item for item in claims if item["id"] == action.get("claim")), {})
        delivery = next((item for item in deliveries if item["id"] == action.get("delivery")), {})
        ticket = action.get("ticket") or claim.get("ticket") or delivery.get("ticket")
        relevant_claims = [item for item in claims if not ticket or item["ticket"] == ticket]
        relevant_deliveries = [item for item in deliveries if not ticket or item.get("ticket") == ticket]
        claim_ids = {item["id"] for item in relevant_claims}
        delivery_ids = {item["id"] for item in relevant_deliveries}
        relevant_combinations = [combination for identifier in delivery_ids for combination in combinations.get(identifier, [])]
        relevant_combinations += [issue["integration"] for combination in relevant_combinations
                                  for issue in combination.get("lineage_issues", [])]
        checks = [item for item in evidence["check"] if not ticket or item.get("delivery_id") in delivery_ids or
                  any(combined_check_matches(item, combination) for combination in relevant_combinations)]
        latest_checks = {}
        for item in sorted(checks, key=lambda item: (item.get("created_at", ""), check_order.get(item["id"], 0))):
            latest_checks[canonical_json([item.get("delivery_id"), item.get("commit"),
                                          item.get("source_worktree"), item.get("target_id")])] = check_fact(item)
        facts = {
            "claim": [{field: item.get(field) for field in
                       ("id", "ticket", "kind", "status", "result", "baseline", "native_thread_id")}
                      for item in relevant_claims],
            "delivery": relevant_deliveries,
            "check": sorted({canonical_json(check_fact(item)) for item in checks}),
            "latest_checks": latest_checks,
            "review": [item for item in evidence["review"] if not ticket or item.get("delivery_id") in delivery_ids],
            "integration": [item for item in evidence["integration"] if not ticket or
                            item.get("claim_id") in claim_ids or delivery_ids.intersection(item.get("delivery_ids", []))],
            # A failed -> recovered transition is evidence once; successive
            # successful native turns are not evidence of execution progress.
            "fault_failures": recovery.get("failures", 0),
            "last_failure_turn_id": recovery.get("last_failure_turn_id"),
        }
        return hashlib.sha256(canonical_json(facts).encode()).hexdigest()

    entries, repairs = {}, []
    material = fingerprint({})
    classifications = (["progress"] if previous.get("material_evidence") and
                       previous["material_evidence"] != material else [])
    for action in actions:
        effective_action = action.get("next_action", action["action"])
        if effective_action in {"follow_check", "follow_native", "follow_operation"}:
            classifications.append("waiting")
            continue
        identity = canonical_json({field: action[field] for field in
            ("action", "ticket", "claim", "delivery", "integration", "attempt", "operation", "thread_id", "device", "id", "next_action", "work_item")
            if field in action and not (field == "attempt" and effective_action == "resolve_failed_check")})
        digest = fingerprint(action)
        if action.get("external"):
            wait_id = "external-" + hashlib.sha256((key + identity).encode()).hexdigest()[:24]
            previous_wait = store.read(db, "progress-external-wait", wait_id)
            if previous_wait is None:
                wait = {
                    "id": wait_id,
                    "thread_id": thread_id,
                    "coordinator_generation": generation,
                    "action": action,
                    "external": True,
                    "reason": action.get("error") or "External action requires recovery",
                    "retry_at": (instant(at or now()) + timedelta(minutes=30)).isoformat(),
                    "recorded_at": now(),
                }
                store.put(db, "progress-external-wait", wait_id, wait)
                store.event(db, "progress-external-wait", wait)
                waiting.append({**action, "external": True,
                                "reason": "External action is waiting for its recovery condition",
                                "retry_at": wait["retry_at"]})
            else:
                waiting.append({**action, "external": True,
                                "reason": "External failure is in cooldown",
                                "retry_at": previous_wait.get("retry_at")})
            entries[identity] = {"action": action, "evidence": digest,
                                 "unchanged_turns": 0, "external_wait": wait_id}
            classifications.append("waiting")
            continue
        old = previous.get("entries", {}).get(identity, {})
        changed = bool(old and old.get("evidence") != digest)
        repeats = 0 if not old or changed else old.get("unchanged_turns", 0)
        if old and not changed and new_turn and turn.get("status") == "completed":
            repeats += 1
        entry = {"action": action, "evidence": digest, "unchanged_turns": repeats}
        if repeats >= 2:
            cooling_down = old.get("retry_at") and instant(at or now()) < instant(old["retry_at"])
            if not cooling_down and (new_turn or not old.get("retry_at")):
                attempts = old.get("repair_attempts", 0) + 1
                delay = 60 * 2 ** (attempts - 1) if attempts < 3 else 1800
                entry["repair_attempts"] = attempts
                entry["retry_at"] = (instant(at or now()) + timedelta(seconds=delay)).isoformat()
                entry["repair_id"] = "progress-" + hashlib.sha256((key + identity + digest).encode()).hexdigest()[:24]
                repair = {"id": entry["repair_id"], "action": "repair_stalled_action", "pending_action": action,
                          "unchanged_turns": repeats, "retry_at": entry["retry_at"],
                          "last_turn_id": turn.get("id"), "evidence_sha256": digest,
                          "next_step": "Inspect why this executable action produced no new execution evidence; repair its cause before retrying"}
                store.put(db, "progress-repair", repair["id"], repair)
                store.event(db, "progress-stalled", repair)
                repairs.append(repair)
            else:
                entry.update(retry_at=old["retry_at"], repair_id=old["repair_id"],
                             repair_attempts=old.get("repair_attempts", 1))
                repair = store.read(db, "progress-repair", entry["repair_id"])
                if instant(at or now()) >= instant(entry["retry_at"]):
                    repairs.append({**repair, "pending_action": action})
                else:
                    waiting.append({"reason": "Unchanged executable action is in recovery backoff",
                                    "repair_id": entry["repair_id"], "retry_at": entry["retry_at"],
                                    "pending_action": action})
            classifications.append("stalled")
        else:
            classifications.append("progress" if changed else
                                   "failure" if effective_action == "resolve_failed_check" else "pending")
        entries[identity] = entry
    external_waits = {canonical_json(entry["action"])
                      for entry in entries.values() if entry.get("external_wait")}
    actions = [action for action in actions if canonical_json(action) not in external_waits]
    state = {"thread_id": thread_id, "coordinator_generation": generation,
             "last_turn_id": turn.get("id"), "entries": entries, "material_evidence": material,
             "classification": ("stalled" if "stalled" in classifications else
                                "progress" if "progress" in classifications else
                                "failure" if "failure" in classifications else
                                "pending" if "pending" in classifications else
                                "waiting" if actions or waiting else "complete")}
    store.put(db, "progress", key, state)
    if "stalled" in classifications:
        # Keep independent executable work available during this action's backoff.
        stalled = {canonical_json(entry["action"]) for entry in entries.values() if entry["unchanged_turns"] >= 2}
        actions = [action for action in actions if canonical_json(action) not in stalled] + repairs
    return actions, waiting, state["classification"]


def coordinator_recovery(store, db, owner, generation, thread_id, at=None, active_native=None):
    """Return the shared owner cooldown gate before any new task admission."""
    recovery = store.read(db, "recovery", f"{thread_id}:{generation}")
    recovering_now = (active_native and active_native["turn"] and
                      active_native["turn"].get("status") == "inProgress" and
                      (not recovery or active_native["turn"]["id"] != recovery["last_turn_id"]))
    stop_context = getattr(store, "_stop_turn_context", ())
    recovering_now = recovering_now or (
        len(stop_context) == 4 and stop_context[:3] == (owner, generation, thread_id) and
        isinstance(stop_context[3], str) and bool(stop_context[3]) and
        (not recovery or stop_context[3] not in
         (recovery.get("last_turn_id"), recovery.get("last_failure_turn_id"))))
    if recovery and recovery["failures"] and not recovering_now:
        action = "wait_retry" if instant(at or now()) < instant(recovery["retry_at"]) else "resume_coordinator"
        return {"can_finish": action == "wait_retry", "outcome": "recovering", "actions": [
            {"action": action, "retry_at": recovery["retry_at"], "failures": recovery["failures"]}], "waiting": []}
    return None


def delivery_obligations(store, db, current, thread_id, at=None):
    """Project PR duties without running a second task-dispatch planner."""
    eligible = {item["id"] for item in store.rows(db, "delivery") if any(
        item.get("ticket", "").startswith(effort + "/issues/") for effort in current.get("efforts", []))}
    combinations = {item["id"]: item for key, rows in current_integrations(store, db).items()
                    if key in eligible for item in rows}
    return pr_delivery.obligations(store, db, thread_id, combinations.values(), at)


def _work_plan(store, owner, generation, thread_id, evidence_paths=(), at=None):
    validate_thread_id(store.root, thread_id)
    natives, native_history = {}, []
    for path in evidence_paths:
        item = observation(path, at)
        native_history.append(item)
        natives[item["thread"]["id"]] = item
    actions, waiting = [], []
    tickets = tracker.load(store.root)
    with store.transaction() as db:
        current = store.check_coordinator(db, owner, generation)
        receipts = {item["id"]: item for item in active_receipts(store, db, thread_id)}
        sources, conflicts = instruction_frontier(store.root, thread_id, store.rows(db, "instruction"),
                                                  store.rows(db, "instruction-location"))
        for identifier in sorted(set(sources) | set(receipts) | set(conflicts)):
            source, receipt = sources.get(identifier), receipts.get(identifier)
            if identifier in conflicts:
                actions.append({"action": "reconcile_changed_instruction", "id": identifier})
            elif receipt is None:
                actions.append({"action": "receive_instruction", "id": identifier})
            elif source is None or receipt["digest"] != source["digest"]:
                actions.append({"action": "reconcile_changed_instruction", "id": identifier})
        affected_tickets = {ticket for affected in conflicts.values() for ticket in affected}
        queue = {item["ticket"]: item for item in store.rows(db, "queue")}
        requested = {ticket for item in receipts.values() for ticket in item["instruction"]["tickets"] if not retired(ticket)}
        ready_tickets = {ticket for ticket, item in tickets.items() if item["status"] == "ready-for-agent" and not retired(ticket)}
        pending_efforts = {str(Path(ticket).parents[1]) for identifier, source in sources.items()
                           if identifier not in receipts for ticket in source["instruction"]["tickets"]}
        missing_efforts = sorted({str(Path(ticket).parents[1]) for ticket in ready_tickets}
                                 - set(current["efforts"]) - pending_efforts)
        if missing_efforts and not current.get("stopping"):
            actions.append({"action": "sync_ready_efforts", "efforts": missing_efforts})
        requested.update(ticket for ticket in ready_tickets
                         if str(Path(ticket).parents[1]) in current["efforts"])
        def order(ticket):
            item = tickets.get(ticket, {})
            receipt_times = [receipt["received_at"] for receipt in receipts.values()
                             if ticket in receipt["instruction"]["tickets"]]
            received = min(receipt_times, default=queue.get(ticket, {}).get("waiting_since", now()))
            return (item.get("priority", 1000), queue.get(ticket, {}).get("waiting_since", received),
                    item.get("sequence", 10**9), ticket)
        selected = sorted(requested, key=order)
        all_claims = store.rows(db, "claim")
        claims = [item for item in all_claims if item["status"] != "released"]
        recovery = coordinator_recovery(store, db, owner, generation, thread_id, at, natives.get(thread_id))
        if recovery:
            return recovery
        deliveries = store.rows(db, "delivery")
        reviewed = {item["delivery_id"] for item in store.rows(db, "review") if item.get("status") == "accepted"}
        integrated = {identifier for item in store.rows(db, "integration") if item.get("status") == "integrated"
                      for identifier in item.get("delivery_ids", [])}
        integrated_claims = {item.get("claim_id") for item in store.rows(db, "integration")
                             if item.get("status") == "integrated"}
        checks = store.rows(db, "check")
        check_order = {json.loads(row["payload"])["id"]: row["seq"] for row in
                       db.execute("SELECT seq, payload FROM events WHERE kind='check' ORDER BY seq")}
        operations = [item for item in store.rows(db, "operation") if item["status"] != "released"]
        combinations = current_integrations(store, db)

        def failed_check_action(identifier, attempt):
            return {"action": "resolve_failed_check", "delivery": identifier, "attempt": attempt["id"],
                    "error": attempt.get("error"), "failed_commands": [
                        {key: result.get(key) for key in ("argv", "exit_code", "timed_out", "error", "log_path")}
                        for result in attempt.get("results", []) if result.get("exit_code") != 0 or
                        result.get("timed_out") or result.get("interrupted") or result.get("error")],
                    "next_step": "Inspect the retained failure, repair its cause, then create a new check attempt"}

        def delivery_action(delivery):
            identifier = delivery["id"]
            active_checks = [item["id"] for item in operations
                             if item.get("description") == "Independent check of " + delivery["commit"]]
            if active_checks:
                return {"action": "follow_check", "delivery": identifier, "operations": active_checks}
            attempts = [item for item in checks if item.get("delivery_id") == identifier and
                        item.get("commit") == delivery["commit"]]
            latest = max(attempts, key=lambda item: (item.get("created_at", ""),
                         check_order.get(item["id"], 0))) if attempts else None
            # Once an integrated record has a concrete current combination,
            # delivery-level checks belong to the pre-integration handoff.
            # A later failed handoff check must not shadow the combination's
            # own passed check and repeatedly reopen resolve_failed_check.
            # Legacy integrations without commit/worktree evidence still use
            # the historical delivery check until their lineage is repaired.
            current_combinations = combinations.get(identifier, []) if identifier in integrated else []
            has_current_combination = any(item.get("commit") and item.get("worktree")
                                          for item in current_combinations)
            if latest and latest.get("status") != "passed" and not has_current_combination:
                return failed_check_action(identifier, latest)
            if identifier in integrated:
                for combination in current_combinations:
                    if combination.get("lineage_issues"):
                        candidates = []
                        for issue in combination["lineage_issues"]:
                            prior = [item for item in checks if combined_check_matches(item, issue["integration"])]
                            prior_latest = max(prior, key=lambda item: (item.get("created_at", ""),
                                               check_order.get(item["id"], 0))) if prior else None
                            candidates.append((issue, prior_latest))
                        issue, prior_latest = max(candidates, key=lambda candidate: (
                            bool(candidate[1] and candidate[1].get("status") != "passed"),
                            (candidate[1] or {}).get("created_at", ""),
                            check_order.get((candidate[1] or {}).get("id"), 0)))
                        old = issue["integration"]
                        context = ({"prior_attempt": prior_latest["id"], "prior_status": prior_latest.get("status")}
                                   if prior_latest else {})
                        if prior_latest and prior_latest.get("status") != "passed":
                            context.update(prior_failed_attempt=prior_latest["id"],
                                           prior_failed_commit=prior_latest.get("commit"),
                                           prior_error=prior_latest.get("error"))
                        return {"action": "reconcile_integration_lineage", "delivery": identifier,
                                "integration": combination["id"], "commit": combination.get("commit"),
                                "worktree": combination.get("worktree"), "previous_integration": old["id"],
                                "previous_commit": old.get("commit"),
                                "unresolved_integrations": [item["integration"]["id"] for item in combination["lineage_issues"]],
                                **{key: value for key, value in issue.items() if key != "integration"}, **context,
                                "next_step": "Reconcile the previous delivered input with the current workspace lineage before acceptance"}
                    active = [item["id"] for item in operations if combination.get("commit") and
                              item.get("description") == "Independent check of " + combination["commit"]]
                    if active:
                        return {"action": "follow_check", "delivery": identifier,
                                "integration": combination["id"], "operations": active}
                    attempts = [item for item in checks if combined_check_matches(item, combination)]
                    combined_latest = max(attempts, key=lambda item: (item.get("created_at", ""),
                                          check_order.get(item["id"], 0))) if attempts else None
                    if combined_latest and combined_latest.get("status") != "passed":
                        return {**failed_check_action(identifier, combined_latest), "integration": combination["id"]}
                    if not combined_latest and combination.get("commit") and combination.get("worktree"):
                        prior = [item for item in checks if any(combined_check_matches(item, old)
                                 for old in combination.get("previous_integrations", []))]
                        prior_latest = max(prior, key=lambda item: (item.get("created_at", ""),
                                           check_order.get(item["id"], 0))) if prior else None
                        context = ({"prior_failed_attempt": prior_latest["id"],
                                    "prior_failed_commit": prior_latest.get("commit")}
                                   if prior_latest and prior_latest.get("status") != "passed" else {})
                        return {"action": "check_current_combination", "delivery": identifier,
                                "integration": combination["id"], "commit": combination["commit"],
                                "worktree": combination["worktree"], **context,
                                "check_commands": [
                                    ["/Users/jiyu/.espressif/tools/python/v6.0.1/venv/bin/python",
                                     "scripts/firmware/prepare_host_dependencies.py"],
                                    ["python3", "scripts/check.py"],
                                ],
                                "next_step": "Run an independent unified check of this exact current combination before acceptance"}
                action = "reconcile_acceptance"
            elif identifier in reviewed:
                action = "integrate_delivery"
            elif latest:
                return {"action": "accept_delivery", "delivery": identifier, "attempt": latest["id"]}
            else:
                action = "review_delivery"
            return {"action": action, "delivery": identifier}

        def waiting_reasons(ticket):
            reasons = tracker.reasons(store.root, ticket, tickets)
            if ticket in affected_tickets:
                reasons.append("Acknowledged instruction changed or conflicting; reconcile its original receipt")
            pause = store.read(db, "ticket-control", ticket)
            if pause and pause.get("state") == "paused":
                reasons.append("Ticket paused: " + pause["reason"])
            if current.get("stopping"):
                reasons.append("Coordinator stopping")
            return reasons

        bound = {item.get("native_thread_id") for item in claims}
        for identifier, native in natives.items():
            if identifier != thread_id and identifier not in bound:
                actions.append({"action": "reconcile_unclaimed_native", "thread_id": identifier})
        for claim in claims:
            claim_deliveries = [item for item in deliveries if item["claim_id"] == claim["id"]]
            if claim["coordinator_generation"] != generation or claim["status"] != "active":
                actions.append({"action": "reconcile_claim", "claim": claim["id"]})
            elif claim_deliveries:
                latest = max(claim_deliveries, key=lambda item: item.get("revision", 0))
                actions.append({**delivery_action(latest), "claim": claim["id"]})
            elif claim.get("kind") == "integration":
                # The integration writer is a native executor under the same
                # binding fence; its durable successor can release the slot
                # only after recording a combination and auditing stop state.
                if not claim.get("native_thread_id"):
                    actions.append({"action": "bind_or_reconcile_native", "claim": claim["id"]})
                    continue
                linked = [item for item in store.rows(db, "integration")
                          if item.get("claim_id") == claim["id"] and
                          item.get("status") == "integrated"]
                linked.sort(key=lambda item: (item.get("created_at", ""), item.get("id", "")))
                integration = linked[-1] if linked else None
                delivery_ids = set(integration.get("delivery_ids", [])) if integration else set()
                linked_deliveries = [item for item in deliveries if item.get("id") in delivery_ids]
                linked_deliveries.sort(key=lambda item: (item.get("revision", 0),
                                                         item.get("created_at", ""), item.get("id", "")))
                if integration and linked_deliveries:
                    active_for_combination = [item for item in operations
                                              if integration.get("commit") and
                                              item.get("description") == "Independent check of " + integration["commit"]]
                    if not active_for_combination:
                        # The writer's integrated record is durable and the
                        # process audit has to be completed before the claim
                        # can release its worker slot.  Emit this handoff
                        # before planning the check so the claim cannot make
                        # its own successor fail capacity admission.
                        actions.append({"action": "release_integration_claim", "claim": claim["id"],
                                        "integration": integration["id"],
                                        "commit": integration.get("commit"),
                                        "worktree": integration.get("worktree"),
                                        "result": "delivered",
                                        "check_commands": [
                                            ["/Users/jiyu/.espressif/tools/python/v6.0.1/venv/bin/python",
                                             "scripts/firmware/prepare_host_dependencies.py"],
                                            ["python3", "scripts/check.py"],
                                        ],
                                        "next_step": "After confirming the integration writer and descendants stopped, run run.py release --confirmed-stopped; then run the fixed current-combination check"})
                    else:
                        actions.append({"action": "follow_operation", "claim": claim["id"],
                                        "integration": integration["id"],
                                        "operations": [item["id"] for item in active_for_combination],
                                        "next_step": "Wait for the integration operation and its descendants to finish before releasing the claim"})
                elif integration:
                    actions.append({"action": "reconcile_integration_claim", "claim": claim["id"],
                                    "integration": integration["id"],
                                    "next_step": "Register or recover the integrated claim delivery before acceptance"})
                else:
                    actions.append({"action": "reconcile_integration_claim", "claim": claim["id"],
                                    "next_step": "Reconcile the active integration claim with its integration record before release"})
            elif not claim.get("native_thread_id"):
                actions.append({"action": "bind_or_reconcile_native", "claim": claim["id"]})
            else:
                native = natives.get(claim["native_thread_id"])
                if not native:
                    action = "refresh_native_evidence"
                elif (not any(Path(directory).resolve() == Path(claim["worktree"]).resolve() for directory in
                              [native["thread"].get("cwd", ""), *native["command_worktrees"]]) or
                      git(claim["worktree"], "branch", "--show-current") != claim["branch"]):
                    action = "reconcile_native_worktree"
                elif (native["thread"].get("status", {}).get("type") == "active" and native["turn"] and
                      native["turn"].get("status") == "inProgress"):
                    action = "follow_native"
                else:
                    action = "collect_or_reconcile_native"
                actions.append({"action": action, "claim": claim["id"], "thread_id": claim["native_thread_id"]})
        # A released integration claim can belong to an older effort than the
        # current instruction selection.  Its integrated record still owns a
        # mandatory current-combination check (or its failure/acceptance
        # successor), so do not let selection filtering strand that lifecycle
        # immediately after the worker slot is released.
        action_deliveries = {item.get("delivery") for item in actions if item.get("delivery")}
        integration_records = {row["id"]: {**json.loads(row["payload"]), "id": row["id"]} for row in
                               db.execute("SELECT id, payload FROM objects WHERE kind='integration' ORDER BY id")}
        for integration in integration_records.values():
            if integration.get("status") != "integrated" or not integration.get("claim_id"):
                continue
            claim = store.read(db, "claim", integration["claim_id"])
            if not claim or claim.get("kind") != "integration" or claim.get("status") != "released":
                continue
            for delivery_id in integration.get("delivery_ids", []):
                if delivery_id in action_deliveries:
                    continue
                delivery = next((item for item in deliveries if item.get("id") == delivery_id), None)
                if not delivery:
                    actions.append({"action": "reconcile_integration_claim", "claim": claim["id"],
                                    "integration": integration["id"], "delivery": delivery_id,
                                    "next_step": "Recover the integrated claim delivery before its current-combination check"})
                    continue
                action = delivery_action(delivery)
                action_deliveries.add(delivery_id)
                if action["action"] == "reconcile_acceptance":
                    ticket = delivery.get("ticket")
                    if tickets.get(ticket, {}).get("status") in tracker.TERMINAL:
                        continue
                    reasons = waiting_reasons(ticket)
                    if reasons:
                        waiting.append({"ticket": ticket, "delivery": delivery_id, "reasons": reasons})
                        continue
                selected_integration = integration_records.get(action.get("integration"), integration)
                actions.append({"claim": selected_integration.get("claim_id") or claim["id"],
                                "integration": selected_integration["id"], **action})
        device_actions, device_work = work_frontier.plan_device(
            store, db, owner, generation, receipts, waiting_reasons)
        actions.extend(device_actions)
        waiting.extend(item for item in device_work
                       if item["state"] in {"prerequisite_wait", "resource_wait", "recovery_or_occupied"})
        described = [(receipt, item) for receipt in receipts.values()
                     for item in work_frontier.descriptions(receipt["instruction"])]
        host_resources = work_frontier.host_descriptions(receipts)
        device_only = {item["ticket"] for _, item in described
                       if item["resource_class"].startswith("device-")} - set(host_resources)
        for ticket in selected:
            if ticket in device_only:
                continue
            if any(item["ticket"] == ticket for item in claims):
                continue
            if ticket not in tickets:
                actions.append({"action": "reconcile_missing_ticket", "ticket": ticket})
                continue
            submitted = [item for item in deliveries if item.get("ticket") == ticket]
            if tickets[ticket]["status"] in tracker.TERMINAL:
                if submitted:
                    latest = max(submitted, key=lambda item: (item.get("created_at", ""), item.get("revision", 0)))
                    if latest["id"] in action_deliveries:
                        continue
                    next_action = delivery_action(latest)
                    if latest["id"] not in integrated or next_action["action"] != "reconcile_acceptance":
                        actions.append({**next_action, "action": "reconcile_terminal_delivery", "ticket": ticket,
                                        "next_action": next_action["action"]})
                continue
            if submitted:
                latest = max(submitted, key=lambda item: (item.get("created_at", ""), item.get("revision", 0)))
                if latest["id"] in action_deliveries:
                    continue
                next_action = delivery_action(latest)
                reasons = (waiting_reasons(ticket) if latest["id"] in integrated and
                           next_action["action"] == "reconcile_acceptance" else [])
                if reasons:
                    waiting.append({"ticket": ticket, "delivery": latest["id"], "reasons": reasons})
                else:
                    actions.append({**next_action, "ticket": ticket})
                continue
            handed_back = [item for item in all_claims if item["ticket"] == ticket and
                           item["status"] == "released" and item.get("result") == "delivered" and
                           item["kind"] not in {"review", "test"} and
                           not (item["kind"] == "integration" and item["id"] in integrated_claims)]
            if handed_back:
                latest = max(handed_back, key=lambda item: item.get("ended_at", ""))
                actions.append({"action": "reconcile_missing_delivery", "ticket": ticket,
                                "claim": latest["id"]})
                continue
            reasons = waiting_reasons(ticket)
            if reasons:
                waiting.append({"ticket": ticket, "reasons": reasons})
            else:
                try:
                    resources = host_resources.get(ticket, {}).get("resources",
                        {"workers": 1, "cpu": 1, "memory_mb": 512, "disk_mb": 256})
                    store.check_capacity(db, resources)
                except WorkflowError as error:
                    actions.append({"action": "reconcile_capacity", "ticket": ticket, "reason": str(error),
                                    "resources": resources, "next_step": "Replan this ticket after capacity changes; retain current reservations"})
                else:
                    actions.append({"action": "dispatch", "ticket": ticket,
                                    **({"resources": resources, "resource_class": host_resources[ticket]["resource_class"]}
                                       if ticket in host_resources else {})})
        device_waits = device_flow.absence_waits(store, db, owner, generation, thread_id, at, native_observations=native_history)
        waiting.extend(device_waits.values())
        waiting_operations = {item["operation"] for item in device_waits.values()}
        for operation in store.rows(db, "operation"):
            if operation["status"] != "released" and operation["id"] not in waiting_operations:
                actions.append({"action": "follow_operation", "operation": operation["id"]})
        for device in store.rows(db, "device"):
            if device.get("state") != "released" and device.get("device_id") not in device_waits:
                actions.append({"action": "reconcile_device", "device": device.get("id", device.get("device_id"))})
        actions, waiting, progress = progress_plan(store, db, generation, thread_id, actions, waiting, at)
    return {"can_finish": not actions, "outcome": "action_required" if actions else
            ("recovering" if progress == "stalled" else "blocked" if waiting else
             "complete" if selected else "no_managed_instructions"),
            "actions": actions, "waiting": waiting, "progress": progress, "device_work": device_work}


def plan(store, owner, generation, thread_id, evidence_paths=(), at=None):
    result = _work_plan(store, owner, generation, thread_id, evidence_paths, at)
    with store.transaction() as db:
        current = store.check_coordinator(db, owner, generation)
        result["device_status"] = work_frontier.device_summary(store, db, instant(at or now()))
        if current.get("stopping"):
            return result
        actions, waiting = delivery_obligations(store, db, current, thread_id, at)
    if any(item.get("action") == "wait_retry" for item in result["actions"]):
        return {**result, "waiting": result["waiting"] + waiting + [
            {"reason": "pr_delivery_deferred_during_owner_cooldown", "pending_action": item}
            for item in actions]}
    return {**result, "can_finish": bool(result["can_finish"]) and not actions,
            "outcome": "action_required" if actions else result["outcome"],
            "actions": result["actions"] + actions, "waiting": result["waiting"] + waiting}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("sync", "bind", "observe", "plan"):
        command = commands.add_parser(name)
        command.add_argument("--owner", required=True)
        command.add_argument("--generation", type=int, required=True)
        if name != "bind":
            command.add_argument("--thread-id", required=True)
        if name == "bind":
            command.add_argument("--claim", required=True)
        if name in {"bind", "observe"}:
            command.add_argument("--native", type=Path, required=True)
        if name == "plan":
            command.add_argument("--native", type=Path, action="append", default=[])
            command.add_argument("--finish", action="store_true", help="Exit 3 while any action remains")
    command = commands.add_parser("pr-record", help="Record original current-head PR CI evidence in the existing journal")
    command.add_argument("--owner", required=True)
    command.add_argument("--generation", type=int, required=True)
    command.add_argument("--thread-id", required=True)
    command.add_argument("--repository", required=True)
    command.add_argument("--pr", type=int, required=True)
    command.add_argument("--head", required=True)
    command.add_argument("--observation", type=Path, required=True)
    command.add_argument("--integration", action="append", default=[])
    command.add_argument("--expected-base-ref", help="Explicitly register an authorized base ref; pair with --expected-head-ref")
    command.add_argument("--expected-head-ref", help="Explicitly register an authorized head ref; pair with --expected-base-ref")
    command = commands.add_parser("pr-external-wait", help="Record immutable proven account CI startup wait")
    command.add_argument("--owner", required=True)
    command.add_argument("--generation", type=int, required=True)
    command.add_argument("--thread-id", required=True)
    command.add_argument("--publication", required=True)
    command.add_argument("--evidence", type=Path, action="append", required=True)
    command.add_argument("--recovery-condition", required=True)
    args = parser.parse_args(argv)
    try:
        store = Store(args.root)
        if args.command == "pr-external-wait":
            validate_thread_id(store.root, args.thread_id)
            value = pr_delivery.external_wait(store, args.owner, args.generation, args.thread_id,
                args.publication, args.evidence, args.recovery_condition)
        elif args.command == "pr-record":
            validate_thread_id(store.root, args.thread_id)
            value = pr_delivery.record(store, args.owner, args.generation, args.thread_id,
                args.repository, args.pr, args.head, args.observation, args.integration,
                expected_base_ref=args.expected_base_ref, expected_head_ref=args.expected_head_ref)
        elif args.command == "sync":
            value = sync(store, args.owner, args.generation, args.thread_id)
        elif args.command == "bind":
            value = bind(store, args.owner, args.generation, args.claim, args.native)
        elif args.command == "observe":
            value = observe(store, args.owner, args.generation, args.thread_id, args.native)
        else:
            value = plan(store, args.owner, args.generation, args.thread_id, args.native)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 3 if args.command == "plan" and args.finish and not value["can_finish"] else 0
    except (WorkflowError, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
