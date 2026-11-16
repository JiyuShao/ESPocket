"""Durable, idempotent wake events on the existing coordination journal.

Events are receipts for a later planner wake.  They never dispatch work or
change ticket ownership; the fenced Orchestrator remains the only writer.
"""

from __future__ import annotations

import hashlib
import re

from state import WorkflowError, canonical_json, now


EVENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")


def emit(store, owner, generation, thread_id, event_id, event_kind, payload):
    """Record one wake event, returning the same receipt on replay.

    A reused id with different owner, generation, kind, or payload is a
    protocol error.  This gives external hooks an idempotent handoff without
    adding another journal or silently accepting stale coordinators.
    """
    if not isinstance(thread_id, str) or not thread_id.strip():
        raise WorkflowError("Event thread id is required")
    if not isinstance(event_id, str) or not EVENT_ID.fullmatch(event_id):
        raise WorkflowError("Event id must be a stable identifier")
    if not isinstance(event_kind, str) or not event_kind.strip():
        raise WorkflowError("Event kind is required")
    if not isinstance(payload, dict):
        raise WorkflowError("Event payload must be an object")
    payload_hash = hashlib.sha256(canonical_json(payload).encode()).hexdigest()
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        previous = store.read(db, "event-receipt", event_id)
        if previous:
            same = (previous.get("owner") == owner and
                    previous.get("coordinator_generation") == generation and
                    previous.get("thread_id") == thread_id and
                    previous.get("event_kind") == event_kind and
                    previous.get("payload_sha256") == payload_hash)
            if not same:
                raise WorkflowError("Event id already exists with different content")
            return {**previous, "duplicate": True}
        receipt = {
            "id": event_id,
            "owner": owner,
            "coordinator_generation": generation,
            "thread_id": thread_id,
            "event_kind": event_kind,
            "payload": payload,
            "payload_sha256": payload_hash,
            "status": "pending",
            "received_at": now(),
        }
        store.put(db, "event-receipt", event_id, receipt)
        store.event(db, "wake-event", {
            "id": event_id,
            "thread_id": thread_id,
            "event_kind": event_kind,
            "payload_sha256": payload_hash,
        })
        return {**receipt, "duplicate": False}
