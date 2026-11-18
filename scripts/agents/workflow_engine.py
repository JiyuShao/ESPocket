"""Local implementation of the Agent Workflow Engine.

The engine is deliberately a thin layer over the existing coordination
journal.  It does not create a second database or scheduler: the existing
Orchestrator remains the fenced writer and this module supplies the common
event, TaskExecution, dependency, resource, binding and recovery operations.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - supported runtimes use Python 3.11+
    tomllib = None

import events
import execution_status
import run as coordinator
import tracker
from state import Store, WorkflowError, new_id, now


ACTIVE_STAGES = execution_status.ACTIVE_STATES
LANES = execution_status.LANES
NUMERIC_RESOURCES = {"workers", "cpu", "memory_mb", "disk_mb", "builds", "integration"}
DEFAULT_REQUIREMENTS = {"workers": 1, "cpu": 1, "memory_mb": 512, "disk_mb": 256}


def workflow_engine_enabled(root: Path) -> bool:
    """Read the project switch and fail closed when it is absent or invalid."""
    if tomllib is None:
        return False
    path = Path(root) / ".codex" / "config.toml"
    try:
        with path.open("rb") as handle:
            config = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError):
        return False
    section = config.get("workflow_engine", {})
    return section.get("enabled") is True


def _ticket(store, ticket):
    path = tracker.inside(store.root, ticket)
    if path.parent.name != "issues" or not path.is_file():
        raise WorkflowError("TaskExecution must reference an issue ticket")
    key = path.relative_to(store.root).as_posix()
    item = tracker.load(store.root).get(key)
    if not item:
        raise WorkflowError("Unknown ticket: " + ticket)
    if item["status"] in tracker.TERMINAL:
        raise WorkflowError("Cannot execute a terminal ticket")
    return key, item


def _normalize_dependencies(dependencies):
    if dependencies is None:
        return []
    if not isinstance(dependencies, (list, tuple)) or any(
        not isinstance(value, str) or not value.strip() for value in dependencies
    ):
        raise WorkflowError("Task dependencies must be nonempty strings")
    return sorted(set(value.strip() for value in dependencies))


def _normalize_resources(resources):
    if resources is None:
        return []
    if not isinstance(resources, (list, tuple)) or any(
        not isinstance(value, str) or not value.strip() for value in resources
    ):
        raise WorkflowError("Task resources must be nonempty strings")
    result = sorted(set(value.strip() for value in resources))
    if any(value == "serial-port:" for value in result):
        raise WorkflowError("Serial resource must include a port")
    return result


def _requirements(lane, requirements=None, contract=None):
    if contract is not None:
        value = dict(contract.get("resources", {}))
    else:
        value = dict(DEFAULT_REQUIREMENTS)
    if requirements is not None:
        if not isinstance(requirements, dict):
            raise WorkflowError("Resource requirements must be an object")
        value.update(requirements)
    if lane == "integration":
        value["integration"] = 1
    if lane == "build":
        value["builds"] = 1
    if set(value) - NUMERIC_RESOURCES or any(
        type(item) is not int or item < 0 for item in value.values()
    ):
        raise WorkflowError("Resource requirements must use nonnegative integer quantities")
    if value.get("workers", 0) < 1 or value.get("cpu", 0) < 1:
        raise WorkflowError("Every TaskExecution needs a worker and CPU")
    return {key: value[key] for key in sorted(value) if value[key]}


def _execution_rows(store, db):
    return store.rows(db, "execution-status")


def _is_successful(item):
    return item.get("delivery_stage") == "completed" or item.get("execution_observation") == "succeeded"


def _latest_for_ticket(rows, ticket):
    matching = [item for item in rows if item.get("ticket") == ticket]
    if not matching:
        return None
    return max(matching, key=lambda item: (item.get("updated_at", ""), item.get("id", "")))


def _dependency_graph(rows, node_id=None, dependencies=()):
    graph = {item["id"]: list(item.get("dependencies", [])) for item in rows}
    if node_id:
        graph[node_id] = list(dependencies)
    ticket_ids = {}
    for item in rows:
        ticket_ids.setdefault(item.get("ticket"), []).append(item["id"])
    for ticket, ids in ticket_ids.items():
        ticket_ids[ticket] = max(ids)
    resolved = {}
    for node, deps in graph.items():
        resolved[node] = []
        for dep in deps:
            target = dep if dep in graph else ticket_ids.get(dep)
            if target:
                resolved[node].append(target)
    return resolved


def _assert_acyclic(rows, node_id, dependencies):
    graph = _dependency_graph(rows, node_id, dependencies)
    visiting, finished = set(), set()

    def visit(node):
        if node in visiting:
            raise WorkflowError("Task dependency cycle detected")
        if node in finished:
            return
        visiting.add(node)
        for dependency in graph.get(node, ()):
            visit(dependency)
        visiting.remove(node)
        finished.add(node)

    for node in graph:
        visit(node)


def _dependency_blockers(store, db, ticket, dependencies):
    rows = _execution_rows(store, db)
    tickets = tracker.load(store.root)
    blockers = list(tracker.reasons(store.root, ticket, tickets))
    for dependency in dependencies:
        execution = store.read(db, "execution-status", dependency)
        if execution is None:
            execution = _latest_for_ticket(rows, dependency)
        if execution is not None:
            if not _is_successful(execution):
                blockers.append("Dependency execution incomplete: " + dependency)
            continue
        referenced = tickets.get(dependency)
        if referenced is None or referenced.get("status") not in tracker.TERMINAL:
            blockers.append("Dependency: " + dependency)
    return sorted(set(blockers))


def _occupied(store, db, exclude_execution=None, exclude_claim=None):
    occupied = {key: 0 for key in NUMERIC_RESOURCES}
    for kind in ("claim", "operation"):
        for item in store.rows(db, kind):
            if kind == "claim" and item.get("id") == exclude_claim:
                continue
            if item.get("status") != "released":
                for key, value in item.get("resources", {}).items():
                    if key in occupied:
                        occupied[key] += value
    for item in _execution_rows(store, db):
        if item.get("id") == exclude_execution or item.get("delivery_stage") not in ACTIVE_STAGES:
            continue
        reserved = item.get("resources_reserved")
        if reserved is None:
            reserved = any(lock.get("status") == "active" and lock.get("execution_id") == item.get("id")
                           for lock in store.rows(db, "execution-lock"))
        if reserved:
            for key, value in item.get("resource_requirements", {}).items():
                if key in occupied:
                    occupied[key] += value
    return occupied


def _capacity_blockers(store, db, requirements, exclude_execution=None, exclude_claim=None):
    budget = store.read(db, "control", "budget")
    if not budget:
        raise WorkflowError("Initialize coordinator and budgets first")
    occupied = _occupied(store, db, exclude_execution, exclude_claim)
    limits = {**budget, "workers": min(budget["workers"], budget["runtime_limit"] - 1)}
    return [f"Capacity waiting: {key} {occupied.get(key, 0)} + {value} > {limits.get(key, 0)}"
            for key, value in requirements.items()
            if occupied.get(key, 0) + value > limits.get(key, 0)]


def _resource_blockers(store, db, resources, requirements, exclude_execution=None, exclude_claim=None):
    blockers = _capacity_blockers(store, db, requirements, exclude_execution, exclude_claim)
    for resource in resources:
        lock = execution_status._active_lock(store, db, resource)
        if lock and lock.get("status") == "active" and lock.get("execution_id") != exclude_execution:
            blockers.append("Resource waiting: " + resource)
    return sorted(set(blockers))


def _binding_values(store, db, item, executor, evidence, worktree=None, branch=None, commit=None):
    """Validate a native binding against the assigned Git worktree.

    A binding is execution evidence, so merely supplying four strings is not
    enough.  The worktree must belong to this repository, be independent from
    the primary checkout, and report the exact branch and HEAD that were
    assigned to the TaskExecution.  Claims additionally fence the executor
    identity and the contract's worktree/branch/baseline.
    """
    values = {
        "thread_id": evidence.get("thread_id"),
        "worktree": worktree or evidence.get("worktree"),
        "branch": branch or evidence.get("branch"),
        "commit": commit or evidence.get("commit"),
    }
    if any(not isinstance(value, str) or not value.strip() for value in values.values()):
        raise WorkflowError("Native binding evidence values must be nonempty strings")
    path = Path(values["worktree"])
    if not path.is_absolute() or not path.is_dir() or path.resolve() == store.root:
        raise WorkflowError("Native binding needs an independent absolute worktree")
    try:
        worktree_root = Path(coordinator.git(path, "rev-parse", "--show-toplevel")).resolve()
        repository_root = coordinator.primary_root(path)
        actual_branch = coordinator.git(path, "branch", "--show-current")
        actual_commit = coordinator.git(path, "rev-parse", "HEAD")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise WorkflowError("Native binding worktree is not a readable Git worktree") from error
    if worktree_root != path.resolve() or repository_root != store.root:
        raise WorkflowError("Native binding worktree belongs to another checkout")
    if (actual_branch, actual_commit) != (values["branch"], values["commit"]):
        raise WorkflowError("Native binding does not match the worktree branch and commit")
    expected = {
        "worktree": item.get("worktree"),
        "branch": item.get("branch"),
        "commit": item.get("commit"),
    }
    for field, assigned in expected.items():
        if assigned and values[field] != assigned:
            raise WorkflowError(f"Native binding {field} differs from the assigned TaskExecution")
    if item.get("executor") and item["executor"] != executor:
        raise WorkflowError("Native binding executor differs from the assigned executor")
    claim_id = item.get("claim_id")
    if claim_id:
        claim = store.read(db, "claim", claim_id)
        if not claim or claim.get("status") == "released":
            raise WorkflowError("Native binding requires an active claim")
        if claim.get("owner") != executor:
            raise WorkflowError("Native binding executor differs from the claim owner")
    return values


def _put_execution(store, db, item):
    item = dict(item)
    item["delivery_stage_label"] = execution_status.STAGE_LABELS[item["delivery_stage"]]
    store.put(db, "execution-status", item["id"], item)
    # TaskExecution is the durable board record; execution-status remains the
    # compatibility projection consumed by existing status and overview code.
    store.put(db, "task-execution", item["id"], item)


def _new_execution(store, db, owner, generation, execution_id, ticket, lane, resources,
                   requirements, dependencies, blockers, executor=None, package=None):
    waiting_for = "none"
    observation = "ready"
    reason = ""
    next_action = "Bind a native executor"
    if blockers:
        observation = "blocked"
        waiting_for = "dependency" if any(value.startswith(("Dependency", "Matt responsibility", "External/", "Ticket"))
                                           for value in blockers) else "resource"
        reason = "; ".join(blockers)
        next_action = "Reconcile the blocker, then run the scheduler loop again"
    item = {
        "id": execution_id, "ticket": ticket, "lane": lane,
        "delivery_stage": "todo", "delivery_stage_label": execution_status.STAGE_LABELS["todo"],
        "execution_observation": observation, "waiting_for": waiting_for,
        "evidence_validity": "unverified", "matt_status": tracker.load(store.root)[ticket]["status"],
        "resources": list(resources), "resource_requirements": requirements,
        "resources_reserved": False, "dependencies": list(dependencies),
        "candidate_id": None, "device_task_id": None, "owner": owner,
        "executor": executor, "coordinator_generation": generation,
        "created_at": now(), "updated_at": now(), "last_observed_at": now(),
        "evidence": [], "blocker": ({"reason": reason, "next_action": next_action, "updated_at": now()}
                                    if blockers else None),
        "next_action": next_action, "worktree": package.get("worktree") if package else None,
        "branch": package.get("branch") if package else None,
        "commit": package.get("baseline") if package else None,
        "contract": package,
        "claim_id": None,
    }
    store.put(db, "execution-status", execution_id, item)
    store.put(db, "task-execution", execution_id, item)
    store.event(db, "task-execution-admitted", {
        "id": execution_id, "ticket": ticket, "observation": observation,
        "waiting_for": waiting_for, "claim_id": None,
    })
    return item


class WorkflowEngine:
    """Fenced workflow operations used by the single Scheduler Loop owner."""

    def __init__(self, store: Store, owner: str, generation: int,
                 thread_id: str = "workflow-engine", *, enabled=None):
        self.store = store
        self.owner = owner
        self.generation = generation
        self.enabled = workflow_engine_enabled(store.root) if enabled is None else bool(enabled)
        if not self.enabled:
            raise WorkflowError(
                "Workflow Engine is disabled; use the manual Matt/GitHub flow"
            )
        # The fourth argument was accepted by the original delivery adapter.
        # Retain it as the event-thread fence while keeping the new three
        # argument API valid for direct callers.
        if not isinstance(thread_id, str) or not thread_id.strip():
            raise WorkflowError("Workflow Engine thread_id must be a nonempty string")
        self.thread_id = thread_id

    def ingest_event(self, event_id, event_kind, payload, thread_id=None):
        return events.emit(self.store, self.owner, self.generation, thread_id or self.thread_id,
                           event_id, event_kind, payload)

    def admit_task_execution(self, ticket, lane="host", dependencies=(), resources=(),
                             resource_requirements=None, execution_id=None, contract=None):
        if lane not in LANES:
            raise WorkflowError("Unknown execution lane: " + lane)
        dependencies = _normalize_dependencies(dependencies)
        resources = _normalize_resources(resources)
        execution_id = execution_id or new_id("execution")
        with self.store.transaction() as db:
            self.store.check_coordinator(db, self.owner, self.generation)
            key, matt = _ticket(self.store, ticket)
            current = self.store.read(db, "control", "coordinator")
            if not any(key.startswith(effort + "/issues/") for effort in current.get("efforts", [])):
                raise WorkflowError("Ticket is outside the user-authorized effort scope")
            from control import authorized_ticket
            if not authorized_ticket(self.store, db, key):
                raise WorkflowError("Ticket is not authorized for execution")
            existing = [item for item in _execution_rows(self.store, db)
                        if item.get("ticket") == key and item.get("delivery_stage") not in {"completed", "cancelled"}]
            if existing:
                current_item = existing[0]
                if (current_item.get("lane") != lane or
                        current_item.get("dependencies", []) != dependencies or
                        current_item.get("resources", []) != resources):
                    raise WorkflowError("TaskExecution already exists with different admission content")
                return dict(current_item, idempotent=True)
            existing_claim = next((item for item in self.store.rows(db, "claim")
                                   if item.get("ticket") == key and item.get("status") == "active"), None)
            if existing_claim and contract is None:
                return self._admit_without_contract(db, key, existing_claim)
            package = None
            if contract is not None:
                package = coordinator.validate_contract(self.store, contract)
                if package["ticket"] != key:
                    raise WorkflowError("Contract ticket does not match TaskExecution ticket")
                resources = resources or []
            requirements = _requirements(lane, resource_requirements, package)
            _assert_acyclic(_execution_rows(self.store, db), execution_id, dependencies)
            blockers = _dependency_blockers(self.store, db, key, dependencies)
            blockers += _resource_blockers(self.store, db, resources, requirements)
            if package is not None and not blockers:
                claim = coordinator.claim_in_transaction(self.store, db, self.owner, self.generation,
                                                         contract, execution_id=execution_id)
            else:
                claim = None
            item = _new_execution(self.store, db, self.owner, self.generation, execution_id,
                                  key, lane, resources, requirements, dependencies,
                                  sorted(set(blockers)), package=package)
            if claim:
                item["claim_id"] = claim["id"]
                item["executor"] = claim["owner"]
                item["worktree"] = claim["worktree"]
                item["branch"] = claim["branch"]
                item["commit"] = claim["baseline"]
                _put_execution(self.store, db, item)
                self.store.event(db, "task-execution-claim-bound", {
                    "id": execution_id, "claim_id": claim["id"], "ticket": key,
                })
            return dict(item, claim=claim)

    def bind_executor(self, execution_id, executor, evidence, worktree=None, branch=None, commit=None):
        if not executor or not isinstance(evidence, dict):
            raise WorkflowError("Executor and native binding evidence are required")
        required = {"thread_id", "worktree", "branch", "commit"}
        if required - evidence.keys():
            raise WorkflowError("Native binding evidence requires thread_id, worktree, branch and commit")
        with self.store.transaction() as db:
            self.store.check_coordinator(db, self.owner, self.generation)
            item = self.store.read(db, "execution-status", execution_id)
            if not item:
                raise WorkflowError("Unknown TaskExecution: " + execution_id)
            if item.get("execution_observation") == "running":
                existing = item.get("native_binding", {})
                expected = {
                    "thread_id": evidence.get("thread_id"),
                    "worktree": worktree or evidence.get("worktree"),
                    "branch": branch or evidence.get("branch"),
                    "commit": commit or evidence.get("commit"),
                }
                if item.get("executor") == executor and existing == expected:
                    return dict(item, idempotent=True)
                raise WorkflowError("TaskExecution is already bound to another native executor")
            if item.get("delivery_stage") != "todo":
                raise WorkflowError("Native binding is only allowed from Delivery Stage todo")
            if item.get("execution_observation") in {"blocked", "stale", "failed"}:
                raise WorkflowError("Resolve the TaskExecution observation before binding")
            blockers = _dependency_blockers(self.store, db, item["ticket"], item.get("dependencies", []))
            blockers += _resource_blockers(self.store, db, item.get("resources", []),
                                            item.get("resource_requirements", {}), execution_id,
                                            item.get("claim_id"))
            if blockers:
                blockers = sorted(set(blockers))
                waiting_for = "dependency" if any(value.startswith(("Dependency", "Matt responsibility", "External/", "Ticket"))
                                                   for value in blockers) else "resource"
                item.update(execution_observation="blocked", waiting_for=waiting_for,
                            blocker={"reason": "; ".join(blockers),
                                     "next_action": "Retry binding after the blocker is reconciled", "updated_at": now()},
                            next_action="Retry binding after the blocker is reconciled", updated_at=now(),
                            last_observed_at=now())
                _put_execution(self.store, db, item)
                self.store.event(db, "task-execution-blocked", {"id": execution_id,
                                                                 "waiting_for": waiting_for,
                                                                 "blockers": blockers})
                return item
            values = _binding_values(self.store, db, item, executor, evidence, worktree, branch, commit)
            item.update(delivery_stage="in_progress", delivery_stage_label=execution_status.STAGE_LABELS["in_progress"],
                        execution_observation="running", waiting_for="none", blocker=None,
                        executor=executor, native_binding=values,
                        worktree=values["worktree"], branch=values["branch"],
                        commit=values["commit"], resources_reserved=not bool(item.get("claim_id")),
                        last_observed_at=now(), updated_at=now(), next_action="Record the executor result")
            execution_status._acquire(self.store, db, item)
            claim_id = item.get("claim_id")
            if claim_id:
                claim = self.store.read(db, "claim", claim_id)
                if claim and claim.get("status") == "active":
                    claim.update(native_thread_id=values["thread_id"], native_evidence=dict(values),
                                 updated_at=now())
                    self.store.put(db, "claim", claim_id, claim)
            _put_execution(self.store, db, item)
            self.store.event(db, "task-execution-bound", {
                "id": execution_id, "executor": executor, "thread_id": values["thread_id"],
            })
            return item

    def check_dependencies(self, execution_id):
        """Return the current dependency blockers without changing state."""
        with self.store.transaction() as db:
            self.store.check_coordinator(db, self.owner, self.generation)
            item = self.store.read(db, "execution-status", execution_id)
            if not item:
                raise WorkflowError("Unknown TaskExecution: " + execution_id)
            blockers = _dependency_blockers(self.store, db, item["ticket"], item.get("dependencies", []))
            return {"execution_id": execution_id, "ready": not blockers, "blockers": blockers}

    def acquire_resources(self, execution_id):
        """Acquire named and numeric resources for an already-bound executor."""
        with self.store.transaction() as db:
            self.store.check_coordinator(db, self.owner, self.generation)
            item = self.store.read(db, "execution-status", execution_id)
            if not item:
                raise WorkflowError("Unknown TaskExecution: " + execution_id)
            if item.get("delivery_stage") != "in_progress" or not item.get("executor"):
                raise WorkflowError("Resources can be acquired only for a bound running TaskExecution")
            blockers = _resource_blockers(self.store, db, item.get("resources", []),
                                            item.get("resource_requirements", {}), execution_id,
                                            item.get("claim_id"))
            if blockers:
                raise WorkflowError("; ".join(blockers))
            execution_status._acquire(self.store, db, item)
            item["resources_reserved"] = not bool(item.get("claim_id"))
            item["updated_at"] = now()
            _put_execution(self.store, db, item)
            self.store.event(db, "task-execution-resources-acquired", {"id": execution_id})
            return item

    def record_result(self, execution_id, status, *, evidence=(), result=None, reason="", next_action="",
                      next_stage=None, candidate_id=None, device_task_id=None):
        if status not in {"succeeded", "failed", "stale", "blocked"}:
            raise WorkflowError("Unknown TaskExecution result: " + status)
        if status in {"failed", "stale", "blocked"} and (not reason.strip() or not next_action.strip()):
            raise WorkflowError("Failed, stale and blocked results require reason and next_action")
        if status == "succeeded" and not evidence:
            raise WorkflowError("Succeeded TaskExecution requires evidence")
        with self.store.transaction() as db:
            self.store.check_coordinator(db, self.owner, self.generation)
            item = self.store.read(db, "execution-status", execution_id)
            if not item:
                raise WorkflowError("Unknown TaskExecution: " + execution_id)
            if item.get("execution_observation") != "running":
                raise WorkflowError("TaskExecution result requires a running native executor")
            if candidate_id:
                item["candidate_id"] = candidate_id
            if device_task_id:
                item["device_task_id"] = device_task_id
            next_stage_value = None
            if next_stage:
                next_stage_value = execution_status._stage(next_stage)
                if next_stage_value not in execution_status.TRANSITIONS.get(item["delivery_stage"], set()):
                    raise WorkflowError(
                        f"Invalid Policy Delivery Stage transition: {item['delivery_stage']} -> {next_stage_value}"
                    )
                if next_stage_value in {"awaiting_acceptance", "acceptance_in_progress"}:
                    _require_device_package(item)
            item["execution_observation"] = status
            item["evidence"] = sorted(set(item.get("evidence", []) + [value for value in evidence if value]))
            item["evidence_validity"] = "valid" if status == "succeeded" else item.get("evidence_validity", "unverified")
            item["result"] = result if result is not None else status
            item["last_observed_at"] = now()
            item["updated_at"] = item["last_observed_at"]
            if status == "succeeded":
                item["blocker"] = None
                item["waiting_for"] = "none"
                item["next_action"] = next_action or "Follow the Project Policy successor"
                # Named locks belong to the TaskExecution even when numeric
                # capacity is already accounted for by a linked claim.
                execution_status._release(self.store, db, item)
                item["resources_reserved"] = False
                # The engine is business agnostic.  A successful executor
                # result does not force a merge/candidate/device stage; the
                # Project Policy successor may request one explicitly.
                if next_stage_value:
                    item["delivery_stage"] = next_stage_value
                    item["delivery_stage_label"] = execution_status.STAGE_LABELS[next_stage_value]
                    if next_stage_value == "awaiting_acceptance":
                        execution_status._acquire_acceptance_serial(self.store, db, item)
            else:
                item["blocker"] = {"reason": reason, "next_action": next_action, "updated_at": now()}
                item["waiting_for"] = "resource" if status == "stale" else "external"
                item["next_action"] = next_action
            _put_execution(self.store, db, item)
            self.store.event(db, "task-execution-result", {
                "id": execution_id, "status": status, "evidence": list(evidence),
            })
            return item

    def recover(self, execution_id, reason, next_action):
        if not reason.strip() or not next_action.strip():
            raise WorkflowError("Recovery requires reason and next_action")
        with self.store.transaction() as db:
            self.store.check_coordinator(db, self.owner, self.generation)
            item = self.store.read(db, "execution-status", execution_id)
            if not item:
                raise WorkflowError("Unknown TaskExecution: " + execution_id)
            if item.get("execution_observation") not in {"blocked", "stale", "failed"}:
                raise WorkflowError("TaskExecution is not awaiting recovery")
            blockers = _dependency_blockers(self.store, db, item["ticket"], item.get("dependencies", []))
            blockers += _resource_blockers(self.store, db, item.get("resources", []),
                                            item.get("resource_requirements", {}), execution_id,
                                            item.get("claim_id"))
            if blockers:
                raise WorkflowError("; ".join(blockers))
            item.update(execution_observation="ready", waiting_for="worker", blocker=None,
                        next_action=next_action, updated_at=now(), last_observed_at=now())
            _put_execution(self.store, db, item)
            self.store.event(db, "task-execution-recovered", {"id": execution_id, "reason": reason})
            return item

    def reconcile(self):
        """Plan TaskExecutions and PR duties atomically through the existing gates."""
        import control
        control.validate_thread_id(self.store.root, self.thread_id)
        with self.store.transaction() as db:
            self.store.check_coordinator(db, self.owner, self.generation)
            current = self.store.read(db, "control", "coordinator")
            if current.get("stopping"):
                return {"state": "WAITING_FOR_EVENT", "actions": [], "processed_events": 0,
                        "can_finish": True, "waiting": [], "outcome": "stopping"}
            recovery = control.coordinator_recovery(
                self.store, db, self.owner, self.generation, self.thread_id)
            if recovery:
                return {**recovery, "state": "WAITING_FOR_EVENT" if recovery["can_finish"] else "READY",
                        "processed_events": 0}
            tickets = tracker.load(self.store.root)
            pipeline = control.cycle_obligations(self.store, db, self.owner, self.generation,
                                                 self.thread_id, tickets, include_dispatch=False)
            actions = list(pipeline["actions"])
            waiting = list(pipeline["waiting"])
            device_tickets = {item.get("ticket") for item in pipeline.get("device_work", [])}
            scope = tuple(current.get("efforts", ()))
            pending = [self.store.read(db, "event-receipt", row["id"])
                       for row in self.store.rows(db, "event-receipt")
                       if row.get("status") == "pending" and row.get("thread_id") == self.thread_id]
            handled = set()
            for key, ticket in sorted(tickets.items()):
                if scope and not any(key.startswith(effort + "/issues/") for effort in scope):
                    continue
                if ticket.get("status") != "ready-for-agent":
                    continue
                active = [item for item in _execution_rows(self.store, db)
                          if item.get("ticket") == key and item.get("delivery_stage") not in {"completed", "cancelled"}]
                if not active:
                    # Existing claims and fixed device work already have a
                    # concrete successor in the original pipeline.
                    if key in device_tickets or any(row.get("ticket") == key and
                            row.get("status") != "released" for row in self.store.rows(db, "claim")):
                        continue
                    from control import authorized_ticket
                    if authorized_ticket(self.store, db, key):
                        item = self._admit_without_contract(db, key)
                        active = [item]
                if not active:
                    continue
                item = active[0]
                if item.get("execution_observation") == "ready":
                    handled.add(item["id"])
                    actions = [action for action in actions if not (
                        action.get("action") == "bind_or_reconcile_native" and
                        action.get("claim") == item.get("claim_id"))]
                    actions.append({"action": "bind_executor", "execution_id": item["id"], "ticket": key,
                                    "next_step": item.get("next_action")})
                elif item.get("execution_observation") == "blocked":
                    if item.get("waiting_for") in {"user", "external", "device", "review"}:
                        continue
                    blockers = _dependency_blockers(self.store, db, key, item.get("dependencies", []))
                    blockers += _resource_blockers(self.store, db, item.get("resources", []),
                                                    item.get("resource_requirements", {}), item["id"],
                                                    item.get("claim_id"))
                    if not blockers:
                        if item.get("contract") and not item.get("claim_id"):
                            claim = coordinator.claim_in_transaction(
                                self.store, db, self.owner, self.generation,
                                item["contract"], execution_id=item["id"])
                            item.update(claim_id=claim["id"], executor=claim["owner"],
                                        worktree=claim["worktree"], branch=claim["branch"],
                                        commit=claim["baseline"])
                        item.update(execution_observation="ready", waiting_for="worker", blocker=None,
                                    updated_at=now(), last_observed_at=now(),
                                    next_action="Bind a native executor")
                        _put_execution(self.store, db, item)
                        self.store.event(db, "task-execution-ready", {"id": item["id"], "ticket": key})
                        actions.append({"action": "bind_executor", "execution_id": item["id"], "ticket": key,
                                        "next_step": item["next_action"]})
                        handled.add(item["id"])
                elif item.get("execution_observation") == "succeeded":
                    handled.add(item["id"])
                    actions.append({"action": "follow_success", "execution_id": item["id"], "ticket": key,
                                    "next_step": item.get("next_action")})
            for item in _execution_rows(self.store, db):
                if item["id"] in handled or item.get("delivery_stage") in {"completed", "cancelled"}:
                    continue
                context = {"execution_id": item["id"], "ticket": item["ticket"],
                           "next_step": item.get("next_action")}
                observation = item.get("execution_observation")
                if item.get("delivery_stage") == "paused" or observation == "blocked":
                    waiting.append({**context, "reason": item.get("blocker") or "TaskExecution paused",
                                    "waiting_for": item.get("waiting_for")})
                elif observation in {"stale", "failed"}:
                    actions.append({**context, "action": "recover_task_execution",
                                    "reason": item.get("blocker")})
                elif observation == "running":
                    actions.append({**context, "action": "follow_task_execution",
                                    "native_binding": item.get("native_binding")})
                else:
                    actions.append({**context, "action": "reconcile_task_execution",
                                    "delivery_stage": item.get("delivery_stage")})
            publication_actions, publication_waiting = control.delivery_obligations(
                self.store, db, current, self.thread_id)
            actions.extend(publication_actions)
            waiting.extend(publication_waiting)
            for receipt in pending:
                receipt["status"] = "processed"
                receipt["processed_at"] = now()
                self.store.put(db, "event-receipt", receipt["id"], receipt)
                self.store.event(db, "wake-event-processed", {"id": receipt["id"],
                                                                "event_kind": receipt.get("event_kind")})
            return {"state": "READY" if actions else "WAITING_FOR_EVENT", "actions": actions,
                    "waiting": waiting, "can_finish": not actions, "processed_events": len(pending),
                    "outcome": "action_required" if actions else "waiting" if waiting else "complete"}

    def _admit_without_contract(self, db, ticket, claim=None):
        execution_id = new_id("execution")
        key, _ = _ticket(self.store, ticket)
        _assert_acyclic(_execution_rows(self.store, db), execution_id, [])
        blockers = _dependency_blockers(self.store, db, key, [])
        requirements = dict(claim.get("resources", {})) if claim else dict(DEFAULT_REQUIREMENTS)
        lane = "integration" if claim and claim.get("kind") == "integration" else "host"
        blockers += ([] if claim else _resource_blockers(self.store, db, [], requirements))
        item = _new_execution(self.store, db, self.owner, self.generation, execution_id, key,
                              lane, [], requirements, [], sorted(set(blockers)),
                              executor=claim.get("owner") if claim else None, package=claim)
        if claim:
            item.update(claim_id=claim["id"], executor=claim.get("owner"),
                        worktree=claim.get("worktree"), branch=claim.get("branch"),
                        commit=claim.get("baseline"), resources_reserved=False)
            _put_execution(self.store, db, item)
            self.store.event(db, "task-execution-reconciled", {
                "id": execution_id, "claim_id": claim["id"], "ticket": key,
            })
        return item

    def close_cycle(self):
        return self.reconcile()

    def scheduler_loop(self):
        """Run one Scheduler Loop iteration; idle work is WAITING_FOR_EVENT."""
        return self.reconcile()


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--owner", required=True)
    parser.add_argument("--generation", required=True, type=int)
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("ingest")
    ingest.add_argument("--id", required=True); ingest.add_argument("--kind", required=True)
    ingest.add_argument("--thread-id", default="workflow-engine"); ingest.add_argument("--payload", required=True)
    sub.add_parser("reconcile")
    sub.choices["reconcile"].add_argument("--thread-id", required=True)
    admit = sub.add_parser("admit")
    admit.add_argument("--ticket", required=True); admit.add_argument("--lane", choices=sorted(LANES), default="host")
    admit.add_argument("--dependency", action="append", default=[]); admit.add_argument("--resource", action="append", default=[])
    admit.add_argument("--id"); admit.add_argument("--requirements", default="{}")
    bind = sub.add_parser("bind")
    bind.add_argument("--id", required=True); bind.add_argument("--executor", required=True); bind.add_argument("--evidence", required=True)
    result = sub.add_parser("result")
    result.add_argument("--id", required=True); result.add_argument("--status", required=True)
    result.add_argument("--evidence", action="append", default=[]); result.add_argument("--reason", default=""); result.add_argument("--next-action", default=""); result.add_argument("--next-stage")
    result.add_argument("--candidate"); result.add_argument("--device-task")
    recover = sub.add_parser("recover")
    recover.add_argument("--id", required=True); recover.add_argument("--reason", required=True); recover.add_argument("--next-action", required=True)
    return parser


def main(argv=None):
    args = _parser().parse_args(sys.argv[1:] if argv is None else argv)
    if not workflow_engine_enabled(args.root):
        print(json.dumps({
            "state": "DISABLED",
            "mode": "manual-matt-github",
            "actions": [],
            "message": "Workflow Engine is disabled; no events, claims, dispatch, or bindings were changed",
        }, ensure_ascii=False, indent=2))
        return 0
    try:
        engine = WorkflowEngine(Store(args.root), args.owner, args.generation,
                                getattr(args, "thread_id", "workflow-engine"))
        if args.command == "ingest":
            value = engine.ingest_event(args.id, args.kind, json.loads(args.payload), args.thread_id)
        elif args.command == "reconcile":
            value = engine.reconcile()
        elif args.command == "admit":
            value = engine.admit_task_execution(args.ticket, args.lane, args.dependency, args.resource,
                                                json.loads(args.requirements), args.id)
        elif args.command == "bind":
            value = engine.bind_executor(args.id, args.executor, json.loads(Path(args.evidence).read_text()))
        elif args.command == "result":
            value = engine.record_result(args.id, args.status, evidence=args.evidence,
                                         reason=args.reason, next_action=args.next_action, next_stage=args.next_stage,
                                         candidate_id=args.candidate, device_task_id=args.device_task)
        else:
            value = engine.recover(args.id, args.reason, args.next_action)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    except (WorkflowError, OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
