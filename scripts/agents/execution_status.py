"""Formal delivery-stage and execution-observation state machine.

Matt owns the Markdown ``Status`` field.  This module owns the runtime
``Delivery Stage`` projection and its ``Execution Observation`` details.  It
does not edit ticket files, create candidates, or dispatch native workers.

The stage is the single user-facing progress axis.  Observation, waiting-for,
evidence validity, and blocker details explain the current execution without
creating a second competing lifecycle.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

from state import Store, WorkflowError, new_id, now
import tracker


DELIVERY_STAGES = (
    "todo",
    "in_progress",
    "awaiting_merge",
    "awaiting_candidate",
    "awaiting_acceptance",
    "acceptance_in_progress",
    "completed",
    "paused",
    "cancelled",
)
STATES = DELIVERY_STAGES
ACTIVE_STATES = {"in_progress", "awaiting_merge", "awaiting_candidate", "acceptance_in_progress"}
TERMINAL_STATES = {"completed", "cancelled"}
LANES = {"host", "integration", "device", "human"}

STAGE_LABELS = {
    "todo": "待开发",
    "in_progress": "执行中",
    "awaiting_merge": "待合并",
    "awaiting_candidate": "待生成候选",
    "awaiting_acceptance": "待验收",
    "acceptance_in_progress": "验收中",
    "completed": "完成",
    "paused": "已暂停",
    "cancelled": "已取消",
}
STAGE_ALIASES = {**{stage: stage for stage in DELIVERY_STAGES},
                 **{label: stage for stage, label in STAGE_LABELS.items()},
                 "complete": "completed", "canceled": "cancelled"}

OBSERVATIONS = ("planned", "ready", "running", "blocked", "stale", "succeeded", "failed", "cancelled")
WAITING_FOR = {"none", "dependency", "user", "resource", "external", "worker", "review", "device"}
EVIDENCE_VALIDITY = {"unverified", "valid", "invalid", "expired"}

# The graph is intentionally small.  Blocked/stale/failed are observations,
# not additional delivery stages.  A paused item resumes at the stage it held
# before the user or process explicitly paused it.
TRANSITIONS = {
    "todo": {"in_progress"},
    "in_progress": {"awaiting_merge"},
    "awaiting_merge": {"awaiting_candidate"},
    "awaiting_candidate": {"awaiting_acceptance"},
    "awaiting_acceptance": {"acceptance_in_progress"},
    "acceptance_in_progress": {"completed"},
    "paused": set(),  # resumed through the saved resume_stage
    "completed": set(),
    "cancelled": set(),
}


def _stage(value):
    try:
        return STAGE_ALIASES[value]
    except (KeyError, TypeError):
        raise WorkflowError("Unknown Delivery Stage: " + str(value))


def _label(value):
    return STAGE_LABELS[_stage(value)]


def _observation(value):
    if value not in OBSERVATIONS:
        raise WorkflowError("Unknown Execution Observation: " + str(value))
    return value


def _waiting_for(value):
    value = value or "none"
    if value not in WAITING_FOR:
        raise WorkflowError("Unknown waiting_for value: " + str(value))
    return value


def _evidence_validity(value):
    value = value or "unverified"
    if value not in EVIDENCE_VALIDITY:
        raise WorkflowError("Unknown evidence_validity value: " + str(value))
    return value


def _ticket(store: Store, ticket: str):
    path = tracker.inside(store.root, ticket)
    if path.parent.name != "issues" or not path.is_file():
        raise WorkflowError("Execution Status must reference a Matt issue ticket")
    key = path.relative_to(store.root).as_posix()
    value = tracker.load(store.root).get(key)
    if not value:
        raise WorkflowError("Unknown Matt ticket: " + ticket)
    if value["status"] in tracker.TERMINAL:
        raise WorkflowError("Cannot create execution work for a terminal Matt ticket")
    return key, value


def _validate_resources(resources):
    if resources is None:
        return []
    if not isinstance(resources, list) or any(not isinstance(item, str) or not item.strip() for item in resources):
        raise WorkflowError("Execution resources must be nonempty strings")
    result = sorted(set(item.strip() for item in resources))
    if any(item.startswith("serial-port:") and item == "serial-port:" for item in result):
        raise WorkflowError("Serial resource must include a port")
    return result


def _lock_id(resource: str) -> str:
    return hashlib.sha256(resource.encode()).hexdigest()


def _active_lock(store: Store, db, resource: str):
    return store.read(db, "execution-lock", _lock_id(resource))


def _acquire(store: Store, db, item):
    if item["delivery_stage"] not in ACTIVE_STATES:
        return
    for resource in item["resources"]:
        lock = _active_lock(store, db, resource)
        if lock and lock.get("status") == "active" and lock.get("execution_id") != item["id"]:
            raise WorkflowError("Execution resource is busy: " + resource)
    for resource in item["resources"]:
        store.put(db, "execution-lock", _lock_id(resource), {
            "id": _lock_id(resource), "resource": resource, "execution_id": item["id"],
            "status": "active", "updated_at": now(),
        })


def _release(store: Store, db, item):
    for resource in item.get("resources", []):
        lock = _active_lock(store, db, resource)
        if lock and lock.get("execution_id") == item["id"]:
            lock.update(status="released", released_at=now(), updated_at=now())
            store.put(db, "execution-lock", _lock_id(resource), lock)


def _release_for_acceptance(store: Store, db, item):
    """Release preparation locks while a candidate waits for acceptance.

    A device reservation may deliberately retain its serial port between
    candidate creation and the start of physical acceptance. Host,
    integration, and other preparation resources are released so independent
    work can continue. ``blocked`` never calls this helper, so unknown or
    failed work keeps its existing occupancy.
    """
    for resource in item.get("resources", []):
        if resource.startswith("serial-port:"):
            continue
        lock = _active_lock(store, db, resource)
        if lock and lock.get("execution_id") == item["id"]:
            lock.update(status="released", released_at=now(), updated_at=now())
            store.put(db, "execution-lock", _lock_id(resource), lock)


def _acquire_acceptance_serial(store: Store, db, item):
    """Reserve only the serial resource while acceptance is queued."""
    serials = [resource for resource in item.get("resources", [])
               if resource.startswith("serial-port:")]
    for resource in serials:
        lock = _active_lock(store, db, resource)
        if lock and lock.get("status") == "active" and lock.get("execution_id") != item["id"]:
            raise WorkflowError("Execution resource is busy: " + resource)
    for resource in serials:
        store.put(db, "execution-lock", _lock_id(resource), {
            "id": _lock_id(resource), "resource": resource, "execution_id": item["id"],
            "status": "active", "updated_at": now(),
        })


def _require_device_package(item):
    if not item.get("candidate_id"):
        raise WorkflowError("Acceptance requires candidate_id")
    if not item.get("device_task_id"):
        raise WorkflowError("Acceptance requires device_task_id")


def _decorate(item):
    item = dict(item)
    stage = item["delivery_stage"]
    item["delivery_stage_label"] = STAGE_LABELS.get(stage, stage)
    item.setdefault("execution_observation", "planned")
    item.setdefault("waiting_for", "none")
    item.setdefault("evidence_validity", "unverified")
    item.setdefault("resume_stage", None)
    return item


def create(store: Store, owner: str, generation: int, execution_id: str | None,
           ticket: str, lane: str, resources=(), delivery_stage="todo", candidate_id=None,
           device_task_id=None, reason="", next_action="", *, observation=None, waiting_for="none", evidence_validity="unverified",
           resume_stage=None, evidence=()):
    if lane not in LANES:
        raise WorkflowError("Unknown execution lane: " + lane)
    stage = _stage(delivery_stage)
    observation = _observation(observation or "planned")
    waiting_for = _waiting_for(waiting_for)
    evidence_validity = _evidence_validity(evidence_validity)
    key, matt = _ticket(store, ticket)
    if lane in {"host", "integration"} and matt["status"] != "ready-for-agent":
        raise WorkflowError("Host execution requires Matt Status ready-for-agent")
    if lane in {"device", "human"} and matt["status"] not in {"ready-for-agent", "ready-for-human"}:
        raise WorkflowError("Device/human execution requires Matt Status ready-for-agent or ready-for-human")
    resources = _validate_resources(list(resources))
    if observation == "blocked":
        if not reason.strip() or not next_action.strip():
            raise WorkflowError("Blocked observation requires reason and next_action")
        waiting_for = waiting_for if waiting_for != "none" else "external"
    if stage in {"awaiting_acceptance", "acceptance_in_progress"}:
        _require_device_package({"lane": lane, "candidate_id": candidate_id,
                                 "device_task_id": device_task_id})
    if stage == "completed":
        raise WorkflowError("Create work first, then complete it with evidence")
    if stage == "paused" and (not reason.strip() or not next_action.strip()):
        raise WorkflowError("Paused stage requires reason and next_action")
    if stage == "cancelled" and not reason.strip():
        raise WorkflowError("Cancelled stage requires reason")
    execution_id = execution_id or new_id("execution")
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        if store.read(db, "execution-status", execution_id):
            raise WorkflowError("Execution ID already exists: " + execution_id)
        resume_stage = _stage(resume_stage or "todo")
        item = {
            "id": execution_id, "ticket": key, "lane": lane,
            "delivery_stage": stage, "delivery_stage_label": STAGE_LABELS[stage],
            "execution_observation": observation,
            "waiting_for": waiting_for,
            "evidence_validity": evidence_validity,
            "matt_status": matt["status"],
            "resources": resources, "candidate_id": candidate_id,
            "device_task_id": device_task_id, "owner": owner,
            "coordinator_generation": generation, "created_at": now(), "updated_at": now(),
            "evidence": sorted(set(item for item in evidence if item)),
            "blocker": ({"reason": reason, "next_action": next_action, "updated_at": now()}
                        if observation == "blocked" or stage == "paused" else None),
            "resume_stage": resume_stage if stage == "paused" else None,
        }
        _acquire(store, db, item)
        if stage == "awaiting_acceptance":
            _acquire_acceptance_serial(store, db, item)
        store.put(db, "execution-status", execution_id, item)
        store.event(db, "execution-status-created", {"id": execution_id, "ticket": key,
                                                       "delivery_stage": stage,
                                                       "execution_observation": observation})
        return _decorate(item)


def transition(store: Store, owner: str, generation: int, execution_id: str, target: str,
               reason="", next_action="", evidence=(), candidate_id=None, device_task_id=None,
               *, observation=None, waiting_for=None, evidence_validity=None):
    target_stage = _stage(target)
    evidence = [item for item in evidence if item]
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        item = store.read(db, "execution-status", execution_id)
        if not item:
            raise WorkflowError("Unknown Execution ID: " + execution_id)
        item = _decorate(item)
        current = item["delivery_stage"]
        if (item.get("execution_observation") in {"blocked", "stale", "failed"}
                and current != "paused"
                and target_stage not in {"paused", "cancelled"}
                ):
            raise WorkflowError("Resolve the current Execution Observation before advancing")
        if current in TERMINAL_STATES:
            raise WorkflowError("Terminal execution is immutable")
        elif current == "paused" and target_stage != "cancelled":
            if target_stage != item.get("resume_stage"):
                raise WorkflowError("Paused execution must resume at " + str(item.get("resume_stage")))
            if not reason.strip():
                raise WorkflowError("Resuming a paused execution requires a reason")
            item["resume_stage"] = None
            item["blocker"] = None
            item["execution_observation"] = "ready"
            item["waiting_for"] = "none"
        elif target_stage not in {"paused", "cancelled"} and target_stage not in TRANSITIONS[current]:
            raise WorkflowError(f"Invalid Delivery Stage transition: {current} -> {target_stage}")
        if candidate_id:
            item["candidate_id"] = candidate_id
        if device_task_id:
            item["device_task_id"] = device_task_id
        if target_stage in {"awaiting_acceptance", "acceptance_in_progress"}:
            _require_device_package(item)
        if target_stage == "completed":
            if not item.get("candidate_id"):
                raise WorkflowError("Completed Delivery Stage requires candidate_id")
            if not (evidence or item.get("evidence")):
                raise WorkflowError("Completed Delivery Stage requires evidence")
            validity = evidence_validity or item.get("evidence_validity", "unverified")
            if validity != "valid":
                raise WorkflowError("Completed Delivery Stage requires evidence_validity=valid")
            if item.get("blocker") or item.get("waiting_for") not in {None, "none"}:
                raise WorkflowError("Completed Delivery Stage requires all blockers cleared")
            if item.get("execution_observation") != "succeeded":
                raise WorkflowError("Completed Delivery Stage requires succeeded observation")
        if evidence:
            item["evidence"] = sorted(set(item.get("evidence", []) + evidence))
        if evidence_validity is not None:
            item["evidence_validity"] = _evidence_validity(evidence_validity)
        if observation is not None:
            item["execution_observation"] = _observation(observation)
        if waiting_for is not None:
            item["waiting_for"] = _waiting_for(waiting_for)
        if target_stage == "paused":
            if not reason.strip() or not next_action.strip():
                raise WorkflowError("Paused stage requires reason and next_action")
            item["resume_stage"] = current
            item["blocker"] = {"reason": reason, "next_action": next_action, "updated_at": now()}
            item["execution_observation"] = "blocked"
            item["waiting_for"] = "user"
        if target_stage == "cancelled":
            if not reason.strip():
                raise WorkflowError("Cancelled stage requires reason")
            item["execution_observation"] = "cancelled"
            item["waiting_for"] = "none"
            item["blocker"] = {"reason": reason, "next_action": "永久终止，不自动恢复", "updated_at": now()}
        elif target_stage in ACTIVE_STATES and observation is None:
            item["execution_observation"] = "running"
            item["waiting_for"] = "none"
        elif target_stage not in {"paused", "cancelled", "completed"} and observation is None:
            item["execution_observation"] = "ready"
            item["waiting_for"] = "none"
        if target_stage == "completed":
            item["execution_observation"] = "succeeded"
            item["waiting_for"] = "none"
        item["delivery_stage"] = target_stage
        item["delivery_stage_label"] = STAGE_LABELS[target_stage]
        item["updated_at"] = now()
        if target_stage in {"completed", "cancelled", "paused"}:
            _release(store, db, item)
        elif target_stage == "awaiting_acceptance":
            if current in ACTIVE_STATES:
                _release_for_acceptance(store, db, item)
            _acquire_acceptance_serial(store, db, item)
        else:
            _acquire(store, db, item)
        store.put(db, "execution-status", execution_id, item)
        store.event(db, "execution-status-transition", {
            "id": execution_id, "from": current, "to": target_stage,
            "reason": reason, "evidence": evidence,
        })
        return _decorate(item)


def observe(store: Store, owner: str, generation: int, execution_id: str,
            observation, *, reason="", next_action="", waiting_for=None,
            evidence=(), evidence_validity=None):
    """Record an execution fact without changing the delivery stage."""
    observation = _observation(observation)
    evidence = sorted(set(item for item in evidence if item))
    if observation in {"blocked", "stale", "failed"} and (not reason.strip() or not next_action.strip()):
        raise WorkflowError("This observation requires reason and next_action")
    if observation == "succeeded" and evidence_validity not in {None, "valid"}:
        raise WorkflowError("Succeeded observation requires valid evidence")
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        item = store.read(db, "execution-status", execution_id)
        if not item:
            raise WorkflowError("Unknown Execution ID: " + execution_id)
        item = _decorate(item)
        if item.get("delivery_stage") in TERMINAL_STATES:
            raise WorkflowError("Terminal execution is immutable")
        if evidence:
            item["evidence"] = sorted(set(item.get("evidence", []) + evidence))
        if evidence_validity is not None:
            item["evidence_validity"] = _evidence_validity(evidence_validity)
        if waiting_for is not None:
            item["waiting_for"] = _waiting_for(waiting_for)
        elif observation in {"blocked", "stale", "failed"} and item.get("waiting_for") == "none":
            item["waiting_for"] = "external"
        elif observation in {"planned", "ready", "running", "succeeded", "cancelled"}:
            item["waiting_for"] = "none"
        item["execution_observation"] = observation
        item["blocker"] = ({"reason": reason, "next_action": next_action, "updated_at": now()}
                           if observation in {"blocked", "stale", "failed"} else item.get("blocker"))
        if observation in {"planned", "ready", "running", "succeeded", "cancelled"}:
            item["blocker"] = None
        item["last_observed_at"] = now()
        item["updated_at"] = item["last_observed_at"]
        store.put(db, "execution-status", execution_id, item)
        store.event(db, "execution-observation", {"id": execution_id, "observation": observation,
                                                    "reason": reason, "next_action": next_action,
                                                    "evidence": evidence})
        return _decorate(item)


def list_status(store: Store, ticket=None):
    rows = store.list("execution-status")
    tickets = tracker.load(store.root)
    result = []
    for item in rows:
        if ticket and item["ticket"] != ticket:
            continue
        item = _decorate(item)
        item["matt_status"] = tickets.get(item["ticket"], {}).get("status", "UNKNOWN")
        result.append(item)
    return sorted(result, key=lambda item: (item["ticket"], item["id"]))


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    sub = p.add_subparsers(dest="command", required=True)
    create_p = sub.add_parser("create")
    create_p.add_argument("--owner", required=True); create_p.add_argument("--generation", type=int, required=True)
    create_p.add_argument("--id"); create_p.add_argument("--ticket", required=True); create_p.add_argument("--lane", required=True, choices=sorted(LANES))
    create_p.add_argument("--resource", action="append", default=[])
    create_p.add_argument("--stage", "--delivery-stage", dest="delivery_stage", choices=sorted(set(STATES) | set(STAGE_LABELS.values())))
    create_p.add_argument("--observation", "--execution-observation", dest="observation", choices=OBSERVATIONS)
    create_p.add_argument("--waiting-for", choices=sorted(WAITING_FOR), default="none")
    create_p.add_argument("--evidence-validity", choices=sorted(EVIDENCE_VALIDITY), default="unverified")
    create_p.add_argument("--resume-stage", choices=sorted(set(STATES) | set(STAGE_LABELS.values())))
    create_p.add_argument("--candidate"); create_p.add_argument("--device-task")
    create_p.add_argument("--reason", default=""); create_p.add_argument("--next-action", default="")
    create_p.add_argument("--evidence", action="append", default=[])
    trans = sub.add_parser("transition")
    trans.add_argument("--owner", required=True); trans.add_argument("--generation", type=int, required=True)
    trans.add_argument("--id", required=True); trans.add_argument("--to", required=True,
                        choices=sorted(set(STATES) | set(STAGE_LABELS.values())))
    trans.add_argument("--reason", default=""); trans.add_argument("--next-action", default="")
    trans.add_argument("--evidence", action="append", default=[]); trans.add_argument("--candidate"); trans.add_argument("--device-task")
    trans.add_argument("--observation", "--execution-observation", dest="observation", choices=OBSERVATIONS)
    trans.add_argument("--waiting-for", choices=sorted(WAITING_FOR))
    trans.add_argument("--evidence-validity", choices=sorted(EVIDENCE_VALIDITY))
    observe_p = sub.add_parser("observe")
    observe_p.add_argument("--owner", required=True); observe_p.add_argument("--generation", type=int, required=True)
    observe_p.add_argument("--id", required=True); observe_p.add_argument("--observation", "--execution-observation", dest="observation", required=True, choices=OBSERVATIONS)
    observe_p.add_argument("--reason", default=""); observe_p.add_argument("--next-action", default="")
    observe_p.add_argument("--evidence", action="append", default=[]); observe_p.add_argument("--waiting-for", choices=sorted(WAITING_FOR))
    observe_p.add_argument("--evidence-validity", choices=sorted(EVIDENCE_VALIDITY))
    show = sub.add_parser("list"); show.add_argument("--ticket")
    return p


def main(argv=None):
    args = parser().parse_args(list(sys.argv[1:] if argv is None else argv))
    try:
        store = Store(args.root)
        if args.command == "create":
            value = create(store, args.owner, args.generation, args.id, args.ticket, args.lane,
                           args.resource, args.delivery_stage or "todo", args.candidate, args.device_task,
                           args.reason, args.next_action,
                           observation=args.observation, waiting_for=args.waiting_for,
                           evidence_validity=args.evidence_validity, resume_stage=args.resume_stage,
                           evidence=args.evidence)
        elif args.command == "transition":
            value = transition(store, args.owner, args.generation, args.id, args.to, args.reason,
                                args.next_action, args.evidence, args.candidate, args.device_task,
                                observation=args.observation, waiting_for=args.waiting_for,
                                evidence_validity=args.evidence_validity)
        elif args.command == "observe":
            value = observe(store, args.owner, args.generation, args.id, args.observation,
                            reason=args.reason, next_action=args.next_action, evidence=args.evidence,
                            waiting_for=args.waiting_for, evidence_validity=args.evidence_validity)
        else:
            value = list_status(store, args.ticket)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    except (WorkflowError, OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
