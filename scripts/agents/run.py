#!/usr/bin/env python3
"""Matt-compatible execution coordination. Run --help for admission commands."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from state import Store, WorkflowError, git, new_id, now, primary_root
import tracker
import assigned_inputs


ROOT = Path(__file__).resolve().parents[2]
KINDS = {"developer", "research", "test", "review", "integration", "build"}
DEFAULT_RESOURCES = {"workers": 1, "cpu": 1, "memory_mb": 512, "disk_mb": 256}


def initialize(store, owner, runtime_limit, workers=2, cpu=2, memory_mb=4096, disk_mb=10240, efforts=()):
    budget = dict(type="budget", runtime_limit=runtime_limit, workers=workers, cpu=cpu,
                  memory_mb=memory_mb, disk_mb=disk_mb, builds=1, integration=1)
    validate_budget(budget)
    if not owner or not efforts:
        raise WorkflowError("Coordinator and explicitly authorized effort paths are required")
    normalized = normalize_efforts(store, efforts)
    with store.transaction() as db:
        if store.read(db, "control", "coordinator"):
            raise WorkflowError("Coordinator already exists; use takeover after reconciling old execution")
        current = {"type": "coordinator", "owner": owner, "generation": 1, "efforts": normalized,
                   "created_at": now(), "updated_at": now(), "stopping": False}
        store.put(db, "control", "coordinator", current)
        store.put(db, "control", "budget", budget)
        store.event(db, "initialize", {"coordinator": current, "budget": budget})
    return current


def normalize_efforts(store, efforts):
    normalized = []
    for effort in efforts:
        if assigned_inputs.retired(effort):
            raise WorkflowError("Retired effort cannot authorize new work")
        path = tracker.inside(store.root, effort)
        if path.parent != store.root / ".scratch" or not (path / "spec.md").is_file():
            raise WorkflowError("Authorized scope must name an existing .scratch effort directory")
        relative = path.relative_to(store.root).as_posix()
        if assigned_inputs.retired(relative):
            raise WorkflowError("Retired effort cannot authorize new work")
        normalized.append(relative)
    return sorted(set(normalized))


def authorize_efforts(store, owner, generation, efforts, reason):
    if not efforts or not reason.strip():
        raise WorkflowError("New effort admission requires explicit user authorization and its reason")
    normalized = normalize_efforts(store, efforts)
    with store.transaction() as db:
        current = store.check_coordinator(db, owner, generation)
        if current.get("stopping"):
            raise WorkflowError("New admission stopped")
        previous = current["efforts"]
        current.update(efforts=sorted(set(previous + normalized)), updated_at=now())
        store.put(db, "control", "coordinator", current)
        store.event(db, "authorize-effort", {"previous": previous, "current": current["efforts"], "reason": reason})
        return current


def validate_budget(budget):
    numeric = {key: value for key, value in budget.items() if key != "type"}
    if budget.get("type", "budget") != "budget":
        raise WorkflowError("Budget control record must have type=budget")
    if any(type(value) is not int or value < 1 for value in numeric.values()):
        raise WorkflowError("Budget values must be positive integers")
    if budget["workers"] >= budget["runtime_limit"]:
        raise WorkflowError("Runtime limit includes the coordinator; reserve its slot")
    if budget["builds"] != 1 or budget["integration"] != 1:
        raise WorkflowError("First release supports one full build and one integration writer")


def configure_budget(store, owner, generation, changes, reason):
    if not reason.strip():
        raise WorkflowError("Budget adjustments require a reason and observed runtime capacity")
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        previous = store.read(db, "control", "budget")
        if set(changes) - set(previous):
            raise WorkflowError("Unknown budget field")
        budget = {**previous, **changes}
        budget["type"] = "budget"
        validate_budget(budget)
        store.put(db, "control", "budget", budget)
        store.event(db, "budget", {"previous": previous, "current": budget, "reason": reason})
        return budget


def active(store, db):
    return [claim for claim in store.rows(db, "claim") if claim["status"] != "released"]


def validate_contract(store, contract):
    required = {"ticket", "owner", "kind", "baseline", "worktree", "branch", "scopes",
                "context", "check_commands", "next_step", "environment", "limits"}
    if required - contract.keys():
        raise WorkflowError("Missing task package fields: " + ", ".join(sorted(required - contract.keys())))
    if contract["kind"] not in KINDS or not contract["owner"] or not contract["next_step"]:
        raise WorkflowError("Task kind, executor and next step are required")
    worktree = Path(contract["worktree"])
    if (not worktree.is_absolute() or worktree.is_symlink() or not worktree.is_dir()
            or worktree.resolve() == store.root):
        raise WorkflowError("Executor needs an existing independent absolute worktree")
    if Path(git(worktree, "rev-parse", "--show-toplevel")).resolve() != worktree.resolve():
        raise WorkflowError("Executor directory must be the root of an independent Git worktree")
    if primary_root(worktree) != store.root:
        raise WorkflowError("Task worktree belongs to another repository")
    baseline = git(worktree, "rev-parse", "HEAD")
    branch = git(worktree, "branch", "--show-current")
    if contract["baseline"] != baseline or not branch.startswith("feature/") or branch != contract["branch"]:
        raise WorkflowError("Worktree must match exact baseline and feature/ branch in package")
    ticket = assigned_inputs.file(worktree, contract["ticket"])
    if ticket.parent.name != "issues" or assigned_inputs.retired(contract["ticket"]):
        raise WorkflowError("Task must link an original non-retired Matt ticket")
    if git(worktree, "status", "--porcelain"):
        raise WorkflowError("New task worktree must start clean")
    if not contract["scopes"] or not isinstance(contract["scopes"], list):
        raise WorkflowError("Declare at least one literal write scope")
    scopes = sorted({tracker.scope_path(path) for path in contract["scopes"]})
    for scope in scopes:
        tracker.inside(store.root, scope)
    if not contract["context"] or not isinstance(contract["context"], list):
        raise WorkflowError("List required context documents")
    for context in contract["context"]:
        if not assigned_inputs.file(worktree, context).is_file():
            raise WorkflowError("Missing required context: " + context)
    commands = contract["check_commands"]
    if not isinstance(commands, list) or not commands or any(
        not isinstance(command, list) or not command or any(not isinstance(arg, str) or not arg for arg in command)
        for command in commands
    ):
        raise WorkflowError("Check commands must be nonempty argv arrays")
    if not isinstance(contract["environment"], dict) or not isinstance(contract["limits"], list):
        raise WorkflowError("Environment object and evidence limits list are required")
    resources = {**DEFAULT_RESOURCES, **contract.get("resources", {})}
    if any(type(value) is not int or value < 0 for value in resources.values()) or resources["workers"] != 1 or resources["cpu"] < 1 or resources["memory_mb"] < 1 or resources["disk_mb"] < 1:
        raise WorkflowError("Each executor must reserve a worker, CPU, memory and disk budget")
    if contract["kind"] == "integration":
        resources["integration"] = 1
    if contract["kind"] == "build":
        resources["builds"] = 1
    return {**contract, "ticket": ticket.relative_to(worktree.resolve()).as_posix(), "worktree": str(worktree.resolve()),
            "scopes": scopes, "resources": resources, "acceptance_ref": contract["ticket"] + "#acceptance-criteria"}


def claim_in_transaction(store, db, owner, generation, contract, execution_id=None):
    """Create a fenced claim inside a caller-owned transaction.

    Workflow admission uses this primitive so a claim and its TaskExecution
    are committed together.  The public ``claim`` command keeps the original
    API and simply wraps this helper in one transaction.
    """
    coordinator = store.check_coordinator(db, owner, generation)
    package = validate_contract(store, contract)
    package["assigned_inputs"] = assigned_inputs.validate(store, db, package)
    import work_frontier
    work_frontier.validate_host_launch(store, db, package)
    if coordinator["stopping"]:
        raise WorkflowError("New admission stopped")
    if not any(package["ticket"].startswith(effort + "/issues/") for effort in coordinator["efforts"]):
        raise WorkflowError("Ticket is outside the user-authorized effort scope")
    from control import authorized_ticket
    if not authorized_ticket(store, db, package["ticket"]):
        raise WorkflowError("Ticket is not listed in a received control instruction")
    registered = {item["claim_id"] for item in store.rows(db, "delivery")}
    integration_claims = {item["id"] for item in store.rows(db, "claim") if item["kind"] == "integration"}
    registered.update(item["claim_id"] for item in store.rows(db, "integration")
                      if item.get("status") == "integrated" and item.get("claim_id") in integration_claims)
    if any(item["ticket"] == package["ticket"] and item["status"] == "released" and
           item["kind"] not in {"review", "test"} and
           item.get("result") == "delivered" and item["id"] not in registered
           for item in store.rows(db, "claim")):
        raise WorkflowError("Reconcile the delivered claim's missing delivery before claiming again")
    tickets = tracker.load(store.root)
    waiting = tracker.reasons(store.root, package["ticket"], tickets)
    control = store.read(db, "ticket-control", package["ticket"])
    if control and control.get("state") == "paused":
        waiting.append("Ticket paused: " + control.get("reason", "pause requested"))
    if waiting:
        raise WorkflowError("; ".join(waiting))
    for other in active(store, db):
        if other["ticket"] == package["ticket"]:
            raise WorkflowError("Ticket already claimed by " + other["owner"])
        if other["worktree"] == package["worktree"]:
            raise WorkflowError("Worktree already occupied")
        for left in package["scopes"]:
            for right in other["scopes"]:
                if tracker.overlaps(left, right):
                    raise WorkflowError(f"Write conflict: {left} / {right}, owner {other['owner']}")
    store.check_capacity(db, package["resources"])
    item = {**package, "id": new_id("claim"), "generation": 1, "token": new_id("lease"),
            "coordinator_generation": generation, "status": "active", "created_at": now(), "updated_at": now(),
            "ticket_sha256": tickets[package["ticket"]]["ticket_sha256"],
            "state_path": str(store.db_path), "primary_root": str(store.root)}
    if execution_id:
        item["execution_id"] = execution_id
    record_path = store.runtime_dir / "records" / "task" / (item["id"] + ".json")
    if record_path.exists() or record_path.is_symlink():
        raise WorkflowError("Admission immutable record path already exists")
    if hasattr(db, "on_rollback"):
        db.on_rollback(lambda path=record_path: path.unlink(missing_ok=True))
    reference = store.save_record(db, "task", item["id"], item)
    item["package_path"] = reference["record_path"]
    store.put(db, "claim", item["id"], item)
    store.event(db, "claim", {"id": item["id"], "ticket": item["ticket"], "owner": item["owner"],
                               "execution_id": execution_id})
    return item


def claim(store, owner, generation, contract):
    with store.transaction() as db:
        return claim_in_transaction(store, db, owner, generation, contract)


def set_ticket_state(store, owner, generation, ticket, state, reason):
    """Pause/resume admission for one ticket while preserving active leases."""
    path = tracker.inside(store.root, ticket)
    if path.parent.name != "issues" or not path.is_file():
        raise WorkflowError("Ticket must link an original Matt ticket")
    if state not in {"paused", "resumed"} or not reason.strip():
        raise WorkflowError("Ticket pause/resume requires a reason")
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        key = path.relative_to(store.root).as_posix()
        payload = {"ticket": key, "state": "paused" if state == "paused" else "active",
                   "reason": reason, "updated_at": now(), "owner": owner,
                   "coordinator_generation": generation}
        store.put(db, "ticket-control", key, payload)
        store.event(db, "ticket-" + state, payload)
        return payload


def heartbeat(store, claim_id, token, next_step):
    with store.transaction() as db:
        item = store.read(db, "claim", claim_id)
        coordinator = store.read(db, "control", "coordinator")
        if (not item or item["token"] != token or item["status"] == "released" or
                item["coordinator_generation"] != coordinator["generation"]):
            raise WorkflowError("Old or released task lease")
        path = store.root / item["ticket"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["ticket_sha256"]:
            item.update(status="suspended", next_step="Ticket changed: return to Matt and re-plan")
        elif coordinator["stopping"]:
            item.update(status="suspended", next_step="Stop requested: safely clean up and hand back")
        else:
            ticket_control = store.read(db, "ticket-control", item["ticket"])
            if ticket_control and ticket_control.get("state") == "paused":
                item["next_step"] = "Ticket paused: " + ticket_control.get("reason", "pause requested")
            else:
                item["next_step"] = next_step
        item["updated_at"] = now()
        store.put(db, "claim", claim_id, item)
        store.event(db, "heartbeat", {"id": claim_id, "status": item["status"], "next_step": item["next_step"]})
        return item


def release(store, owner, generation, claim_id, token, result, reason, confirmed_stopped=False):
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        item = store.read(db, "claim", claim_id)
        if not item or item["status"] == "released":
            raise WorkflowError("Missing or released claim")
        if not reason.strip() or not confirmed_stopped:
            raise WorkflowError("Confirm executor and descendants stopped; record the handoff/cleanup reason")
        if item["token"] != token:
            raise WorkflowError("Wrong task lease token")
        controlled = (bool(store.read(db, "ready-authorization", item["ticket"])) or
                      any(item["ticket"] in receipt["instruction"]["tickets"]
                          for receipt in store.rows(db, "instruction")))
        managed = store.read(db, "control", "managed-efforts") or {"efforts": []}
        controlled = controlled or str(Path(item["ticket"]).parents[1]) in managed["efforts"]
        if (result == "delivered" and item["kind"] in {"developer", "research"} and controlled and
                not any(delivery["claim_id"] == claim_id for delivery in store.rows(db, "delivery"))):
            raise WorkflowError("Register the fixed delivery with integration deliver before releasing as delivered")
        item.update(status="released", result=result, reason=reason, ended_at=now(), updated_at=now())
        store.put(db, "claim", claim_id, item)
        store.event(db, "release", {"id": claim_id, "result": result, "reason": reason})
        return item


def takeover(store, owner, previous_generation, reason, confirmed_stopped=False):
    if not confirmed_stopped or not reason.strip():
        raise WorkflowError("Takeover requires verified old coordinator/executors/children stopped and reconciliation reason")
    with store.transaction() as db:
        previous = store.read(db, "control", "coordinator")
        if not previous or previous["generation"] != previous_generation:
            raise WorkflowError("Previous coordinator generation differs")
        if any(device.get("state") != "released" for device in store.rows(db, "device")):
            raise WorkflowError("Device must be recovered/released before coordinator takeover")
        if any(op["status"] != "released" for op in store.rows(db, "operation")):
            raise WorkflowError("Reconcile active operations before takeover")
        current = {**previous, "owner": owner, "generation": previous_generation + 1,
                   "updated_at": now(), "stopping": False}
        current["type"] = "coordinator"
        for item in active(store, db):
            item.update(status="suspended", next_step="Previous generation stopped; explicit release required")
            store.put(db, "claim", item["id"], item)
        store.put(db, "control", "coordinator", current)
        store.event(db, "takeover", {"previous": previous, "current": current, "reason": reason})
        return current


def resume_coordinator(store, owner, generation, reason):
    if not reason.strip():
        raise WorkflowError("Coordinator resume requires a reason")
    with store.transaction() as db:
        current = store.check_coordinator(db, owner, generation)
        if not current.get("stopping"):
            raise WorkflowError("Coordinator is already running")
        current.update(stopping=False, updated_at=now())
        store.put(db, "control", "coordinator", current)
        store.event(db, "resume-coordinator", {"reason": reason})
        return current


def ready(store):
    tickets = tracker.load(store.root)
    current = store.get("control", "coordinator")
    claims = store.list("claim")
    output = []
    with store.transaction() as db:
        queue = {item["ticket"]: item for item in store.rows(db, "queue")}
        for key, ticket in tickets.items():
            current_priority = ticket.get("priority", 1000)
            if key not in queue:
                queue[key] = {"ticket": key, "waiting_since": now(),
                              "priority": current_priority,
                              "sequence": ticket.get("sequence", 10**9)}
                store.put(db, "queue", key, queue[key])
            elif queue[key].get("priority", 1000) != current_priority:
                queue[key]["priority"] = current_priority
                store.put(db, "queue", key, queue[key])
        controls = {item["ticket"]: item for item in store.rows(db, "ticket-control")}
    for key, ticket in tickets.items():
        if assigned_inputs.retired(key):
            continue
        if current and not any(key.startswith(effort + "/issues/") for effort in current["efforts"]):
            continue
        if ticket["status"] in tracker.TERMINAL:
            continue
        waiting = tracker.reasons(store.root, key, tickets)
        from control import authorized_ticket
        with store.transaction() as db:
            if not authorized_ticket(store, db, key):
                waiting.append("Ticket is not listed in a received control instruction")
        control = controls.get(key)
        if control and control.get("state") == "paused":
            waiting.append("Ticket paused: " + control.get("reason", "pause requested"))
        waiting.extend("Claimed by " + item["owner"] for item in claims
                       if item["ticket"] == key and item["status"] != "released")
        if not waiting:
            try:
                with store.transaction() as db:
                    if current and current.get("stopping"):
                        raise WorkflowError("New admission stopped")
                    store.check_capacity(db, DEFAULT_RESOURCES)
            except WorkflowError as error:
                waiting.append(str(error))
        item = queue[key]
        output.append({**ticket, "ready": not waiting, "waiting": waiting,
                       "waiting_since": item["waiting_since"],
                       "selection_reason": ("; ".join(waiting) if waiting else
                                            f"priority={item['priority']}; waiting_since={item['waiting_since']}; sequence={item['sequence']}")})
    return sorted(output, key=lambda item: (item["priority"], item["waiting_since"], item["sequence"], item["ticket"]))


def finish_generic_operation(store, db, operation_id, reason):
    if any(device.get("state") != "released" and device.get("operation_id") == operation_id
           for device in store.rows(db, "device")):
        raise WorkflowError("Device operation must be released through device release/recover")
    store.finish_operation(db, operation_id, reason)


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--root", type=Path, default=ROOT)
    commands = result.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Record known runtime limit including coordinator and authorized scope")
    init.add_argument("--owner", required=True)
    init.add_argument("--runtime-limit", type=int, required=True)
    init.add_argument("--effort", action="append", required=True)
    for name, default in (("workers", 2), ("cpu", 2), ("memory-mb", 4096), ("disk-mb", 10240)):
        init.add_argument("--" + name, type=int, default=default)
    commands.add_parser("ready")
    commands.add_parser("status")
    event = commands.add_parser("event", help="Record an idempotent planner wake event")
    event.add_argument("--owner", required=True)
    event.add_argument("--generation", type=int, required=True)
    event.add_argument("--thread-id", required=True)
    event.add_argument("--id", required=True)
    event.add_argument("--kind", required=True)
    event.add_argument("--payload", required=True, help="JSON object")
    overview = commands.add_parser("overview")
    overview.add_argument("--output", type=Path)
    for command in ("claim", "release", "budget", "stop", "pause", "resume", "reserve-operation", "finish-operation", "authorize-effort"):
        child = commands.add_parser(command)
        child.add_argument("--owner", required=True)
        child.add_argument("--generation", type=int, required=True)
        if command == "claim":
            child.add_argument("--contract", type=Path, required=True)
        elif command in {"pause", "resume"}:
            child.add_argument("--ticket", required=True)
            child.add_argument("--reason", required=True)
        else:
            child.add_argument("--reason", required=True)
        if command == "release":
            child.add_argument("--claim", required=True)
            child.add_argument("--token", required=True)
            child.add_argument("--result", choices=("delivered", "failed", "cancelled"), required=True)
            child.add_argument("--confirmed-stopped", action="store_true")
        if command in {"budget", "reserve-operation"}:
            child.add_argument("--resources", required=True, help="JSON resource object")
        if command == "finish-operation":
            child.add_argument("--operation", required=True)
            child.add_argument("--confirmed-stopped", action="store_true")
        if command == "authorize-effort":
            child.add_argument("--effort", action="append", required=True)
    beat = commands.add_parser("heartbeat")
    beat.add_argument("--claim", required=True)
    beat.add_argument("--token", required=True)
    beat.add_argument("--next-step", required=True)
    take = commands.add_parser("takeover")
    take.add_argument("--owner", required=True)
    take.add_argument("--previous-generation", type=int, required=True)
    take.add_argument("--reason", required=True)
    take.add_argument("--confirmed-stopped", action="store_true")
    resume_coordinator_command = commands.add_parser("resume-coordinator")
    resume_coordinator_command.add_argument("--owner", required=True)
    resume_coordinator_command.add_argument("--generation", type=int, required=True)
    resume_coordinator_command.add_argument("--reason", required=True)
    return result


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # Extension CLIs retain their own help/schema and share the canonical Store.
    extensions = {"integration", "device", "control", "inputs", "execution-status", "workflow-engine"}
    # Keep the extension route independent of the position of the global
    # --root option.  Both ``run.py workflow-engine --root ...`` and
    # ``run.py --root ... workflow-engine`` are documented entry points.
    extension_index = 0
    while extension_index < len(argv):
        value = argv[extension_index]
        if value == "--root":
            extension_index += 2
        elif value.startswith("--root="):
            extension_index += 1
        else:
            break
    if extension_index < len(argv) and argv[extension_index] in extensions:
        extension = argv[extension_index]
        extension_args = argv[:extension_index] + argv[extension_index + 1:]
        import importlib
        module = "execution_status" if extension == "execution-status" else (
            "workflow_engine" if extension == "workflow-engine" else (
                "assigned_inputs" if extension == "inputs" else extension))
        return importlib.import_module(module).main(extension_args)
    args = parser().parse_args(argv)
    try:
        if args.command == "claim":
            runtime_db = primary_root(args.root) / ".agent-runtime/state.sqlite3"
            if not runtime_db.is_file():
                raise WorkflowError("New claims require an initialized fenced coordinator and input policy")
        store = Store(args.root)
        if args.command == "init":
            value = initialize(store, args.owner, args.runtime_limit, args.workers, args.cpu,
                               args.memory_mb, args.disk_mb, args.effort)
        elif args.command == "claim":
            value = claim(store, args.owner, args.generation, json.loads(args.contract.read_text()))
        elif args.command == "heartbeat":
            value = heartbeat(store, args.claim, args.token, args.next_step)
        elif args.command == "release":
            value = release(store, args.owner, args.generation, args.claim, args.token,
                            args.result, args.reason, args.confirmed_stopped)
        elif args.command == "takeover":
            value = takeover(store, args.owner, args.previous_generation, args.reason, args.confirmed_stopped)
        elif args.command == "resume-coordinator":
            value = resume_coordinator(store, args.owner, args.generation, args.reason)
        elif args.command in {"pause", "resume"}:
            value = set_ticket_state(store, args.owner, args.generation, args.ticket,
                                     "paused" if args.command == "pause" else "resumed", args.reason)
        elif args.command == "budget":
            value = configure_budget(store, args.owner, args.generation, json.loads(args.resources), args.reason)
        elif args.command == "authorize-effort":
            value = authorize_efforts(store, args.owner, args.generation, args.effort, args.reason)
        elif args.command == "ready":
            value = ready(store)
        elif args.command == "overview":
            from overview import generate
            value = generate(store, args.output)
        elif args.command == "status":
            from device import device_status
            value = {kind: store.list(kind) for kind in
                     ("control", "claim", "operation", "batch", "build", "execution-status", "task-execution", "execution-lock")}
            value["device"] = device_status(store)
        elif args.command == "event":
            from events import emit
            value = emit(store, args.owner, args.generation, args.thread_id, args.id,
                         args.kind, json.loads(args.payload))
        else:
            with store.transaction() as db:
                current = store.check_coordinator(db, args.owner, args.generation)
                if args.command == "stop":
                    current.update(stopping=True, updated_at=now())
                    store.put(db, "control", "coordinator", current)
                    store.event(db, "stop", {"reason": args.reason})
                    value = current
                elif args.command == "reserve-operation":
                    value = store.reserve_operation(db, args.owner, args.generation, json.loads(args.resources), args.reason)
                else:
                    if not args.confirmed_stopped:
                        raise WorkflowError("Operation and descendants must be confirmed stopped")
                    finish_generic_operation(store, db, args.operation, args.reason)
                    value = {"released": args.operation}
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    except (WorkflowError, OSError, KeyError, TypeError, json.JSONDecodeError, subprocess.SubprocessError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
