#!/usr/bin/env python3
"""Fixed deliveries, independently executed checks and immutable build batches.

The journal records execution facts. These commands never close a Matt ticket,
waive its acceptance conditions, deploy an image or assert physical acceptance.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shlex
import signal
import shutil
import subprocess
import sys
import threading
import uuid

from state import Store, WorkflowError, canonical_json, git, new_id, now


CHECK_RESOURCES = {"workers": 1, "cpu": 1, "memory_mb": 512, "disk_mb": 1024}
SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def required(value, name):
    if not value:
        raise WorkflowError(f"Missing {name}")
    return value


def texts(value, name):
    if not isinstance(value, list) or not value or any(not isinstance(item, str) or not item.strip() for item in value):
        raise WorkflowError(f"{name} must be a nonempty list of text")
    return value


def closed_slice(metadata):
    """Validate and normalize the immutable vertical-slice admission contract."""
    value = metadata.get("closure") if isinstance(metadata, dict) else None
    if not isinstance(value, dict):
        raise WorkflowError("Closed-slice metadata is required before freezing or acceptance")
    if value.get("kind") != "vertical-slice":
        raise WorkflowError("Closed-slice kind must be vertical-slice")
    result = {"kind": "vertical-slice"}
    for key in ("scope", "automated_acceptance", "failure_paths"):
        result[key] = [item.strip() for item in texts(value.get(key), "closed-slice " + key)]
    for key in ("behavior", "rollback"):
        if not isinstance(value.get(key), str) or not value[key].strip():
            raise WorkflowError(f"Closed-slice {key} must be nonempty text")
        result[key] = value[key].strip()
    human_boundary = value.get("human_boundary")
    if not isinstance(human_boundary, list) or any(
            not isinstance(item, str) or not item.strip() for item in human_boundary):
        raise WorkflowError("Closed-slice human_boundary must be an explicit list of text")
    result["human_boundary"] = [item.strip() for item in human_boundary]
    return result


def commands(value):
    if not isinstance(value, list) or not value:
        raise WorkflowError("At least one executable check command is required")
    normalized = []
    for item in value:
        argv = shlex.split(item) if isinstance(item, str) else item
        texts(argv, "command argv")
        normalized.append(argv)
    return normalized


def path_name(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts or str(path) != value or value == ".":
        raise WorkflowError(f"Unsafe relative path: {value}")
    return path


def commit_id(worktree, commit):
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise WorkflowError("Use a complete immutable commit ID")
    if git(worktree, "rev-parse", commit + "^{commit}") != commit:
        raise WorkflowError("Commit identity does not match")
    return commit


def clean_worktree(store, worktree, commit=None, branch=None):
    worktree = Path(worktree).resolve()
    if Path(git(worktree, "rev-parse", "--show-toplevel")).resolve() != worktree:
        raise WorkflowError("Expected the root of a real Git worktree")
    if Path(git(worktree, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve() != Path(
        git(store.root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    ).resolve():
        raise WorkflowError("Worktree belongs to another repository")
    head = git(worktree, "rev-parse", "HEAD")
    if commit and head != commit_id(worktree, commit):
        raise WorkflowError("Worktree input commit drift")
    if branch and git(worktree, "symbolic-ref", "--short", "HEAD") != branch:
        raise WorkflowError("Worktree branch differs from its claim")
    if git(worktree, "status", "--porcelain=v1", "--untracked-files=all"):
        raise WorkflowError("Worktree must be clean, including untracked files")
    return worktree, head


def ancestor(worktree, older, newer):
    result = subprocess.run(["git", "-C", str(worktree), "merge-base", "--is-ancestor", older, newer],
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise WorkflowError(f"Required ancestry is missing: {older} -> {newer}")


def changed_files(worktree, baseline, commit):
    raw = subprocess.check_output(["git", "-C", str(worktree), "diff", "--no-renames", "--name-only", "-z", baseline, commit])
    return sorted(part.decode("utf-8") for part in raw.split(b"\0") if part)


def within_scope(files, scopes):
    if not scopes:
        raise WorkflowError("Claim has no write scope")
    normalized = ["." if scope == "." else str(path_name(scope.rstrip("/"))) for scope in scopes]
    for name in files:
        path_name(name)
        if "." not in normalized and not any(name == scope or name.startswith(scope + "/") for scope in normalized):
            raise WorkflowError(f"Actual diff escapes claimed scope: {name}")


def active_claim(store, db, owner, generation, claim_id, token):
    store.check_coordinator(db, owner, generation)
    claim = required(store.read(db, "claim", claim_id), "claim")
    if claim["status"] != "active" or claim["coordinator_generation"] != generation or claim["token"] != token:
        raise WorkflowError("Claim is inactive, fenced or has a stale token")
    if claim.get("ticket_sha256"):
        ticket = store.root / path_name(claim["ticket"])
        if (not ticket.is_file() or ticket.is_symlink() or not ticket.resolve().is_relative_to(store.root)
                or digest(ticket) != claim["ticket_sha256"]):
            raise WorkflowError("Authoritative ticket changed since the claim; reconcile scope and acceptance first")
    return claim


def immutable(store, db, kind, identifier):
    record = required(store.read(db, kind, identifier), f"{kind} {identifier}")
    path = Path(record["record_path"])
    if not path.is_file() or path.is_symlink() or digest(path) != record["record_sha256"]:
        raise WorkflowError(f"Immutable {kind} record was changed or removed")
    saved = json.loads(path.read_text())
    if saved != {key: value for key, value in record.items() if key not in ("record_path", "record_sha256")}:
        raise WorkflowError(f"Indexed {kind} disagrees with immutable bytes")
    return record


def verify_logs(attempt):
    for result in attempt.get("results", []):
        path = Path(result["log_path"])
        if not path.is_file() or path.is_symlink() or digest(path) != result["log_sha256"]:
            raise WorkflowError("Executed command log changed or disappeared")


def deliver(store, owner, generation, claim_id, token, commit, metadata):
    """Owner handoff is provenance, not an executable acceptance gate."""
    with store.transaction() as db:
        claim = active_claim(store, db, owner, generation, claim_id, token)
        return submit_delivery(store, db, claim, commit, metadata)


def reconcile_delivery(store, owner, generation, claim_id, token, commit, metadata, reason, ticket_sha256):
    """Recover fixed provenance after a delivered release, without reviving its lease."""
    if not isinstance(reason, str) or not reason.strip():
        raise WorkflowError("Delivery reconciliation requires a reason")
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        claim = required(store.read(db, "claim", claim_id), "claim")
        if (claim["status"] != "released" or claim.get("result") != "delivered" or
                not claim.get("ended_at") or claim["coordinator_generation"] != generation or claim["token"] != token):
            raise WorkflowError("Reconciliation requires a delivered release in the current generation with its token")
        if any(item["status"] != "released" and
               (item["ticket"] == claim["ticket"] or item["worktree"] == claim["worktree"])
               for item in store.rows(db, "claim")):
            raise WorkflowError("Reconcile the active replacement claim before recovering this delivery")
        ticket = store.root / path_name(claim["ticket"])
        if (not ticket.is_file() or ticket.is_symlink() or not ticket.resolve().is_relative_to(store.root)
                or digest(ticket) != ticket_sha256):
            raise WorkflowError("Reconciliation must acknowledge the actual current ticket SHA-256")
        existing = [item for item in store.rows(db, "delivery") if item["claim_id"] == claim_id]
        if existing:
            latest = immutable(store, db, "delivery", max(existing, key=lambda item: item["revision"])["id"])
            if latest["commit"] != commit or latest["metadata"] != metadata:
                raise WorkflowError("Released claim already has a different fixed delivery; reconcile its existing record")
            return latest
        return submit_delivery(store, db, claim, commit, metadata, reconciliation={
            "reason": reason, "coordinator_owner": owner, "coordinator_generation": generation,
            "released_at": claim["ended_at"], "original_ticket_sha256": claim.get("ticket_sha256"),
            "current_ticket_sha256": ticket_sha256,
        })


def submit_delivery(store, db, claim, commit, metadata, reconciliation=None):
    """Shared fixed-input validation; callers provide the appropriate admission fence."""
    source, _ = clean_worktree(store, claim["worktree"], commit, claim["branch"])
    baseline = commit_id(source, claim["baseline"])
    ancestor(source, baseline, commit)
    files = changed_files(source, baseline, commit)
    if not files:
        raise WorkflowError("A code delivery must contain an actual diff")
    within_scope(files, claim["scopes"])
    checks = required(metadata.get("checks"), "Owner check evidence")
    if not isinstance(checks, list):
        raise WorkflowError("Owner checks must be a list")
    for check in checks:
        commands([check.get("argv")])
        if type(check.get("exit_code")) is not int:
            raise WorkflowError("Owner check needs an actual exit code")
        if not isinstance(check.get("environment"), dict) or not check["environment"]:
            raise WorkflowError("Owner check environment is required")
        texts(check.get("limitations"), "Owner check limitations")
    declared = commands(claim.get("check_commands"))
    if any(command not in [item["argv"] for item in checks] for command in declared):
        raise WorkflowError("Owner evidence is missing a task-package check")
    texts(metadata.get("limitations"), "handoff limitations")
    for field in ("resource_changes", "migration", "rollback"):
        required(metadata.get(field), field)
    identifier = new_id("delivery")
    revision = 1 + sum(item.get("claim_id") == claim["id"] for item in store.rows(db, "delivery"))
    return store.save_record(db, "delivery", identifier, {
        "id": identifier, "revision": revision, "created_at": now(), "claim_id": claim["id"],
        "claim_generation": claim["generation"], "author": claim["owner"],
        "ticket": claim["ticket"], "ticket_sha256": claim.get("ticket_sha256"), "acceptance_ref": required(claim.get("acceptance_ref"), "acceptance reference"),
        "baseline": baseline, "commit": commit, "tree": git(source, "rev-parse", commit + "^{tree}"),
        "worktree": str(source), "branch": claim["branch"], "files": files,
        "required_commands": declared, "metadata": metadata, "status": "submitted",
        "deployed": False, "physical_validation": False,
        **({"reconciliation": reconciliation} if reconciliation else {}),
    })


def environment_info(overrides):
    selected = {name: os.environ[name] for name in ("PATH", "CXX", "IDF_PATH", "NODE_PATH") if name in os.environ}
    selected.update(overrides)
    return {"overrides_and_tool_paths": selected, "python": sys.version, "platform": platform.platform()}


def execute(argv, cwd, env, log_path, timeout, *, pass_fds=()):
    """Capture real results, retaining interrupted failures and killing descendants."""
    result = {"argv": argv, "started_at": now(), "log_path": str(log_path), "exit_code": None}
    child = None
    cleanup_errors = []
    main_thread = threading.current_thread() is threading.main_thread()
    previous_handler = signal.getsignal(signal.SIGTERM)

    def interrupted(signum, frame):
        raise KeyboardInterrupt

    def stop_group():
        if child is None:
            return
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except BaseException as error:
            cleanup_errors.append(f"SIGTERM: {error}")
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        except BaseException as error:
            cleanup_errors.append(f"wait: {error}")
        # The leader may have exited while a descendant ignored SIGTERM.
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except BaseException as error:
            cleanup_errors.append(f"SIGKILL: {error}")
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired as error:
            cleanup_errors.append(f"final wait timeout: {error}")
        except BaseException as error:
            cleanup_errors.append(f"final wait: {error}")

    with log_path.open("xb") as stream:
        if main_thread:
            signal.signal(signal.SIGTERM, interrupted)
        try:
            child = subprocess.Popen(argv, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                     start_new_session=True, pass_fds=pass_fds)
            try:
                result["exit_code"] = child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                result["timed_out"] = True
                stop_group()
                result["exit_code"] = child.returncode
            except KeyboardInterrupt:
                result["interrupted"] = True
                stop_group()
                result["exit_code"] = child.returncode
        except OSError as error:
            result["error"] = str(error)
            stream.write(str(error).encode())
        finally:
            try:
                stop_group()
            finally:
                if main_thread:
                    signal.signal(signal.SIGTERM, previous_handler)
    if cleanup_errors:
        # Cleanup failures are execution evidence of uncertain descendant
        # ownership.  Preserve them separately from the command's result.
        result["cleanup_error"] = "; ".join(cleanup_errors)
        result["cleanup_unknown"] = True
    # Always materialize terminal log metadata, even if cleanup was denied.
    result.update(ended_at=now(), log_sha256=digest(log_path), log_bytes=log_path.stat().st_size)
    return result


def is_unified_check(argv):
    return (len(argv) >= 2 and re.fullmatch(r"python(?:3(?:\.\d+)?)?", Path(argv[0]).name) is not None
            and argv[1] == "scripts/check.py" and argv[2:] in ([], ["--diagrams"]))


def _copy_verified_tree(origin, target, expected, key):
    """Copy one locked tree and verify source and destination identities."""
    origin = Path(origin); target = Path(target)
    def inventory(root):
        entries = []
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                raise WorkflowError(f"Symlink in ignored dependency: {path}")
            if path.is_file():
                entries.append([path.relative_to(root).as_posix(), digest(path), path.stat().st_size])
        return entries
    before = inventory(origin)
    if before != expected.get("files"):
        raise WorkflowError(f"Ignored dependency inventory/hash mismatch: {key}")
    manifest = hashlib.sha256()
    for name, file_hash, size in before:
        manifest.update(name.encode()); manifest.update(b"\0"); manifest.update(file_hash.encode()); manifest.update(b"\0")
    if manifest.hexdigest() != expected.get("manifest_sha256"):
        raise WorkflowError(f"Ignored dependency manifest mismatch: {key}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(origin, target, dirs_exist_ok=True, symlinks=False)
    after_source = inventory(origin)
    after_target = inventory(target)
    if after_source != before or after_target != before:
        raise WorkflowError(f"Ignored dependency changed while copying: {key}")
    return {"path": key, "manifest_sha256": manifest.hexdigest(), "files": len(before), "bytes": sum(item[2] for item in before)}


def materialize_ignored_dependencies(source, snapshot):
    """Copy versioned ignored inputs and verify both sides after the copy."""
    lock_path = Path(__file__).with_name("ignored-dependencies.lock.json")
    if not lock_path.is_file():
        raise WorkflowError("Ignored dependency lock is missing")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    copied = []
    for relative in (Path("firmware/managed_components"), Path("firmware/components/gen_bmgr_codes")):
        key = relative.as_posix(); expected = lock.get(key)
        if not isinstance(expected, dict):
            raise WorkflowError(f"Ignored dependency lock entry missing: {key}")
        origin = Path(source) / relative
        target = Path(snapshot) / relative
        if not origin.is_dir() or origin.is_symlink():
            raise WorkflowError(f"Locked ignored dependency is missing: {key}")
        copied.append(_copy_verified_tree(origin, target, expected, key))
    return copied


def check(store, owner, generation, checker, command_list, limitations, *, delivery_id=None,
          worktree=None, commit=None, environment=None, timeout=900, disk_mb=1024, extra_disk_mb=0, memory_mb=512):
    """Execute checks on a new detached snapshot; attempts and failures are write-once."""
    command_list = commands(command_list)
    texts(limitations, "check limitations")
    required(checker, "checker identity")
    if timeout <= 0:
        raise WorkflowError("Timeout must be positive")
    overrides = {"PYTHONDONTWRITEBYTECODE": "1", **(environment or {})}
    if any(not isinstance(key, str) or not isinstance(value, str) for key, value in overrides.items()):
        raise WorkflowError("Environment overrides must map text names to text values")
    if type(disk_mb) is not int or disk_mb < CHECK_RESOURCES['disk_mb']:
        raise WorkflowError("Check disk peak must be an integer at least 1024 MiB")
    if type(extra_disk_mb) is not int or extra_disk_mb < 0:
        raise WorkflowError("Extra disk peak must be a nonnegative integer MiB")
    if type(memory_mb) is not int or memory_mb < CHECK_RESOURCES["memory_mb"]:
        raise WorkflowError("Check memory peak must be an integer at least 512 MiB")
    checker_provenance = None
    identifier = new_id("check")
    snapshot = store.runtime_dir / "snapshots" / identifier
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        if delivery_id:
            delivery = immutable(store, db, "delivery", delivery_id)
            source_claim = store.read(db, "claim", delivery["claim_id"])
            if (source_claim and source_claim["status"] != "released"
                    and source_claim["coordinator_generation"] != generation):
                raise WorkflowError("Reconcile the nonreleased claim from the earlier coordinator generation before recheck")
            checker_provenance = require_independent_identity(store, db, checker, delivery, "checker")
            worktree, commit = delivery["worktree"], delivery["commit"]
            if any(item not in command_list for item in delivery["required_commands"]):
                raise WorkflowError("Independent check is missing a declared task-package command")
        elif not any(is_unified_check(item) for item in command_list):
            raise WorkflowError("Combined integration checks must execute scripts/check.py")
        source, commit = clean_worktree(store, required(worktree, "source worktree"), required(commit, "commit"))
        tree = git(source, "rev-parse", commit + "^{tree}")
        operation = store.reserve_operation(db, owner, generation, {**CHECK_RESOURCES, "disk_mb": disk_mb, "memory_mb": memory_mb}, "Independent check of " + commit,
                                            extra_disk_mb=extra_disk_mb)
        operation["rebuildable_snapshot"] = {"path": str(snapshot), "commit": commit, "check_id": identifier}
        store.put(db, "operation", operation["id"], operation)
    directory = store.runtime_dir / "artifacts" / identifier
    results, error, ignored_dependencies = [], None, []
    try:
        directory.mkdir(parents=True, exist_ok=False)
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        git(store.root, "worktree", "add", "--quiet", "--detach", str(snapshot), commit)
        if overrides.get("ESPocket_PREPARE_IGNORED") == "true":
            ignored_dependencies = materialize_ignored_dependencies(source, snapshot)
            with store.transaction() as db:
                store.check_coordinator(db, owner, generation)
                operation['rebuildable_snapshot']['ignored_dependencies'] = ignored_dependencies
                store.put(db, 'operation', operation['id'], operation)
        actual_env = {**os.environ, **overrides, "AGENT_ATTEMPT_DIR": str(directory)}
        for index, argv in enumerate(command_list):
            results.append(execute(argv, snapshot, actual_env, directory / f"command-{index + 1}.log", timeout))
            if results[-1].get("interrupted"):
                break
        clean_worktree(store, snapshot, commit)
        clean_worktree(store, source, commit)
    except (WorkflowError, OSError, subprocess.SubprocessError) as failure:
        error = str(failure)
    cleanup_unknown = any(item.get("cleanup_unknown") for item in results)
    passed = not error and not cleanup_unknown and len(results) == len(command_list) and all(
        item["exit_code"] == 0 and not item.get("timed_out") and not item.get("interrupted") and
        not item.get("error") and not item.get("cleanup_error") for item in results)
    if cleanup_unknown and not error:
        error = "Command cleanup could not confirm descendant termination; operation remains reserved"
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        record = store.save_record(db, "check", identifier, {
            "id": identifier, "operation_id": operation["id"], "created_at": now(), "checker": checker,
            "checker_provenance": checker_provenance, "delivery_id": delivery_id,
            "target_kind": "delivery" if delivery_id else "integration", "target_id": delivery_id or commit, "commit": commit,
            "tree": tree, "source_worktree": str(source),
            "snapshot_worktree": str(snapshot), "environment": environment_info(overrides), "ignored_dependencies": ignored_dependencies,
            "commands": command_list, "results": results, "limitations": limitations,
            "status": "passed" if passed else "failed", "error": error,
            "cleanup_unknown": cleanup_unknown,
            "deployed": False, "physical_validation": False,
        })
        if cleanup_unknown:
            operation.update(status="unknown", result={"check_id": identifier,
                "status": "unknown", "reason": "Descendant termination was not confirmed"}, ended_at=now())
            store.put(db, "operation", operation["id"], operation)
            store.event(db, "operation-unknown", {"id": operation["id"], "check_id": identifier})
        else:
            store.finish_operation(db, operation["id"], {"check_id": identifier, "status": record["status"]})
        return record


def verified_check(store, db, identifier, *, delivery=None, commit=None):
    attempt = immutable(store, db, "check", identifier)
    verify_logs(attempt)
    if delivery:
        # An alias bound after execution cannot identify the historical executor.
        provenance = attempt.get("checker_provenance")
        if (not isinstance(provenance, dict) or not isinstance(provenance.get("claim_id"), str)
                or not provenance["claim_id"].strip()):
            raise WorkflowError("Check attempt lacks execution-time checker provenance; run a fresh check")
        current = require_independent_identity(store, db, attempt.get("checker"), delivery,
                                               "checker", claim_id=provenance["claim_id"])
        # Observations may refresh while the claim and native executor stay the
        # same. Preserve that identity, and validate the original pinned evidence
        # independently so a fresh observation cannot conceal its loss or tampering.
        identity_fields = ("claim_id", "owner", "native_thread_id")
        if (any(current[field] != provenance.get(field) for field in identity_fields)
                or _native_identity(provenance) != current["native_thread_id"]):
            raise WorkflowError("Check attempt checker provenance does not match its execution claim or historical evidence")
    if attempt["status"] != "passed" or not attempt["results"] or any(
        result["exit_code"] != 0 or result.get("timed_out") or result.get("interrupted") or
        result.get("error") or result.get("cleanup_error") or result.get("cleanup_unknown")
        for result in attempt["results"]
    ):
        raise WorkflowError("A successful independently executed check attempt is required")
    if attempt.get("commands") != [result["argv"] for result in attempt["results"]]:
        raise WorkflowError("Executed command results do not cover the declared check commands")
    if delivery and (attempt["target_kind"] != "delivery" or any(
        command not in attempt["commands"] for command in delivery["required_commands"]
    ) or attempt["tree"] != delivery["tree"]):
        raise WorkflowError("Executed attempt does not cover this fixed delivery's required checks and tree")
    if commit and attempt["commit"] != commit:
        raise WorkflowError("Check attempt belongs to a different commit")
    if delivery and (attempt["delivery_id"] != delivery["id"] or attempt["checker"] == delivery["author"]):
        raise WorkflowError("Check attempt is not an independent recheck of this fixed delivery")
    return attempt


def _native_identity(claim):
    """Return a claim's verified native thread identity, if present."""
    if not isinstance(claim, dict):
        return None
    identity = claim.get("native_thread_id")
    evidence = claim.get("native_evidence")
    thread = evidence.get("thread") if isinstance(evidence, dict) else None
    try:
        native_uuid = uuid.UUID(identity) if isinstance(identity, str) else None
    except (AttributeError, TypeError, ValueError):
        native_uuid = None
    if (native_uuid is None or str(native_uuid) != identity.lower() or
            not isinstance(thread, dict) or thread.get("id") != identity or
            thread.get("hostId") != "local"):
        return None
    evidence_path = evidence.get("evidence_path") if isinstance(evidence, dict) else None
    evidence_sha256 = evidence.get("evidence_sha256") if isinstance(evidence, dict) else None
    observed_at = evidence.get("observed_at") if isinstance(evidence, dict) else None
    if (not isinstance(evidence_path, str) or not evidence_path.strip() or
            not Path(evidence_path).is_absolute() or Path(evidence_path).is_symlink() or
            not Path(evidence_path).is_file() or not isinstance(evidence_sha256, str) or
            not SHA.fullmatch(evidence_sha256) or not isinstance(observed_at, str) or
            not observed_at.strip()):
        return None
    try:
        if digest(evidence_path) != evidence_sha256:
            return None
        raw = json.loads(Path(evidence_path).read_text())
    except (OSError, UnicodeError, ValueError):
        return None
    raw_thread = ((raw.get("snapshot") or {}).get("thread")
                  if isinstance(raw, dict) else None)
    if (not isinstance(raw_thread, dict) or raw_thread.get("id") != identity or
            raw_thread.get("hostId") != "local"):
        return None
    return identity


def require_independent_identity(store, db, identity, delivery, role, *, claim_id=None):
    """Require an independent identity and return its execution provenance.

    A free-form checker string is insufficient: an author could otherwise
    rename itself and satisfy the independent gate.  The identity must point
    to a released/active review or test claim with verified native evidence,
    and its native thread must differ from the delivery author's thread.
    A pinned claim_id must match that exact claim, not a later owner alias.
    """
    if not isinstance(identity, str) or not identity.strip():
        raise WorkflowError(f"{role.capitalize()} identity is required")
    source_claim = store.read(db, "claim", delivery.get("claim_id"))
    source_native = _native_identity(source_claim)
    if not source_native:
        raise WorkflowError("Delivery author lacks verified native execution identity")
    candidates = [item for item in store.rows(db, "claim")
                  if item.get("owner") == identity and item.get("kind") in {"review", "test"}
                  and item.get("status") in {"active", "released"}]
    verified = [(item, _native_identity(item)) for item in candidates]
    identities = {native for _, native in verified}
    identities.discard(None)
    if source_native in identities:
        raise WorkflowError(f"{role.capitalize()} uses the same native execution owner as the delivery author")
    if not identities:
        raise WorkflowError(f"{role.capitalize()} requires a verified native reviewer identity")
    if claim_id is not None:
        verified = [(item, native) for item, native in verified if item.get("id") == claim_id]
    verified = [(item, native) for item, native in verified if native]
    if not verified:
        raise WorkflowError("Check attempt checker provenance does not match a verified execution claim")
    claim, native = verified[0]
    return {"claim_id": claim["id"], "owner": claim["owner"],
            "native_thread_id": native, "native_evidence": claim["native_evidence"]}


def accept(store, owner, generation, delivery_id, attempt_id, reviewer, notes):
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        delivery = immutable(store, db, "delivery", delivery_id)
        require_independent_identity(store, db, reviewer, delivery, "reviewer")
        verified_check(store, db, attempt_id, delivery=delivery, commit=delivery["commit"])
        identifier = new_id("review")
        return store.save_record(db, "review", identifier, {
            "id": identifier, "created_at": now(), "delivery_id": delivery_id,
            "check_id": attempt_id, "reviewer": reviewer, "status": "accepted",
            "notes": required(notes, "review rationale"), "physical_validation": False,
        })


def accepted_delivery(store, db, identifier):
    delivery = immutable(store, db, "delivery", identifier)
    reviews = [item for item in store.rows(db, "review") if item["delivery_id"] == identifier and item["status"] == "accepted"]
    if not reviews:
        raise WorkflowError("Delivery has no accepted independent review: " + identifier)
    review = reviews[-1]
    # The record key is returned as record_path; old versions are never overwritten.
    immutable(store, db, "review", Path(review["record_path"]).stem)
    require_independent_identity(store, db, review.get("reviewer"), delivery, "reviewer")
    verified_check(store, db, review["check_id"], delivery=delivery, commit=delivery["commit"])
    return delivery


@contextlib.contextmanager
def integration_writer(store):
    """One process owns Git writes; never hold SQLite while a Git child runs."""
    with (store.runtime_dir / "integration-writer.lock").open("a+b") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise WorkflowError("Another integration process holds the repository writer lock") from error
        try:
            yield stream
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def integration_fence(store, db, owner, generation, claim_id, token):
    claim = active_claim(store, db, owner, generation, claim_id, token)
    if claim["kind"] != "integration" or claim["resources"].get("integration", 0) < 1:
        raise WorkflowError("An active integration claim with a reserved integration resource is required")
    if store.check_coordinator(db, owner, generation).get("stopping"):
        raise WorkflowError("Coordinator requested stop; no further integration writes")
    return claim


def integrate(store, owner, generation, claim_id, token, delivery_ids):
    """Serialize Git writes while allowing device fencing, status and heartbeats."""
    texts(delivery_ids, "delivery IDs")
    identifier = new_id("integration")
    with integration_writer(store) as writer:
        # The durable integration claim already reserves worker/writer capacity.
        # Its file lock lasts through Git execution; DB transactions stay short.
        with store.transaction() as db:
            claim = integration_fence(store, db, owner, generation, claim_id, token)
            source, initial = clean_worktree(store, claim["worktree"], branch=claim["branch"])
            deliveries = [accepted_delivery(store, db, item) for item in delivery_ids]
            for delivery in deliveries:
                ancestor(source, delivery["baseline"], initial)
                within_scope(delivery["files"], claim["scopes"])
            store.event(db, "integration-start", {"id": identifier, "claim_id": claim_id,
                        "commit": initial, "delivery_ids": delivery_ids})
        directory = store.runtime_dir / "artifacts" / identifier
        directory.mkdir(parents=True, exist_ok=False)
        inputs = {"id": identifier, "claim_id": claim_id, "coordinator_owner": owner,
                  "coordinator_generation": generation, "worktree": str(source),
                  "initial_commit": initial, "delivery_ids": delivery_ids, "started_at": now()}
        with (directory / "inputs.json").open("x") as stream:
            stream.write(canonical_json(inputs) + "\n")
        results, error, final = [], None, initial
        status = "integrated"
        try:
            for index, delivery in enumerate(deliveries):
                with store.transaction() as db:
                    integration_fence(store, db, owner, generation, claim_id, token)
                clean_worktree(store, source, final, claim["branch"])
                argv = ["git", "merge", "--no-ff", "--no-edit", delivery["commit"]]
                result = execute(argv, source, os.environ.copy(), directory / f"merge-{index + 1}.log", 120,
                                 pass_fds=(writer.fileno(),))
                result["delivery_id"] = delivery["id"]
                results.append(result)
                final = git(source, "rev-parse", "HEAD")
                # Check the fence after every child and before admitting the next.
                with store.transaction() as db:
                    integration_fence(store, db, owner, generation, claim_id, token)
                    store.event(db, "integration-merge", {"id": identifier, "delivery_id": delivery["id"],
                                "commit": final, "exit_code": result["exit_code"]})
                if (result["exit_code"] != 0 or result.get("interrupted") or result.get("timed_out") or
                        result.get("error") or result.get("cleanup_error") or result.get("cleanup_unknown")):
                    status = "needs-owner-resolution"
                    break
                clean_worktree(store, source, final, claim["branch"])
                ancestor(source, delivery["commit"], final)
            if len(results) != len(deliveries):
                status = "needs-owner-resolution"
        except (WorkflowError, OSError, subprocess.SubprocessError) as failure:
            status, error = "needs-owner-resolution", str(failure)
        payload = {**inputs, "created_at": now(), "commit": final, "results": results,
                   "status": status, "error": error,
                   "next_step": "Run combined checks before freezing" if status == "integrated" else
                       "Implementation Owner must reconcile the retained Git state and evidence before further integration"}
        try:
            with store.transaction() as db:
                store.check_coordinator(db, owner, generation)
                if status == "integrated":
                    integration_fence(store, db, owner, generation, claim_id, token)
                    clean_worktree(store, source, final, claim["branch"])
                return store.save_record(db, "integration", identifier, payload)
        except WorkflowError as failure:
            # A fenced executor may retain its own bytes, but cannot append to
            # or release the successor's shared journal or claim. Reconcile it.
            payload.update(status="fenced", error=str(failure), journaled=False,
                           next_step="Current coordinator must reconcile this retained local integration attempt")
            path = directory / "fenced-result.json"
            with path.open("x") as stream:
                stream.write(canonical_json(payload) + "\n")
            return {**payload, "record_path": str(path), "record_sha256": digest(path)}


def validate_successor(store, db, predecessors, current_id, attempt_id, *, historical=False):
    """Revalidate explicit lineage facts; ancestry alone never creates an edge."""
    texts(predecessors, "predecessor integration IDs")
    if len(set(predecessors)) != len(predecessors) or current_id in predecessors:
        raise WorkflowError("Duplicate or cyclic integration successor")
    current = immutable(store, db, "integration", current_id)
    older = [immutable(store, db, "integration", identifier) for identifier in predecessors]
    for item in [*older, current]:
        if item.get("status") != "integrated":
            raise WorkflowError("Successful immutable integrations required")
        claim = required(store.read(db, "claim", item.get("claim_id")), "integration writer claim")
        released = any(json.loads(row[0]).get("id") == claim["id"] for row in
                       db.execute("SELECT payload FROM events WHERE kind='release'"))
        if claim.get("status") != "released" or claim.get("result") != "delivered" or not released:
            raise WorkflowError("Integration writers must be stopped and legally released")
        for writer in store.rows(db, "claim"):
            if (writer.get("status") != "released" and writer.get("worktree") and
                    Path(writer["worktree"]).resolve() == Path(item["worktree"]).resolve()):
                raise WorkflowError("Integration workspace has an active or unknown writer")
        for operation in store.rows(db, "operation"):
            if (operation.get("status") != "released" and
                    (operation.get("claim_id") == claim["id"] or
                     operation.get("description") == "Independent check of " + item["commit"])):
                raise WorkflowError("Integration operation remains active or unknown")
    if historical:
        # Replaying an immutable receipt must survive legitimate reuse of the
        # released worktree. Validate the pinned Git object/tree instead of its
        # present HEAD or cleanliness. New registration still uses the strict
        # clean_worktree path below.
        commit = commit_id(store.root, current["commit"])
        source = Path(current["worktree"]).resolve()
    else:
        source, commit = clean_worktree(store, current["worktree"], current["commit"])
    attempt = verified_check(store, db, attempt_id, commit=commit)
    if (attempt.get("target_kind") != "integration" or attempt.get("delivery_id") or
            attempt.get("target_id") not in {current_id, commit} or
            Path(attempt.get("source_worktree", "")).resolve() != source or
            attempt.get("tree") != git(store.root if historical else source, "rev-parse", commit + "^{tree}") or
            attempt.get("cleanup_unknown") or attempt.get("error") or
            not any(is_unified_check(argv) for argv in attempt["commands"])):
        raise WorkflowError("Exact current combination unified check required")
    # Inputs of the new combination must retain their independent acceptance.
    if not current.get("delivery_ids"):
        raise WorkflowError("Current combination requires independently accepted inputs")
    for identifier in current["delivery_ids"]:
        delivery = accepted_delivery(store, db, identifier)
        ancestor(store.root if historical else source, delivery["commit"], commit)
    for item in older:
        ancestor(store.root if historical else source, item["commit"], commit)
        for identifier in item.get("delivery_ids", []):
            delivery = immutable(store, db, "delivery", identifier)
            ancestor(store.root if historical else source, delivery["commit"], commit)
    return current, older, attempt


def reconcile_successor(store, owner, generation, predecessors, current_id, attempt_id,
                        reason, confirmed_stopped=False):
    if not confirmed_stopped or not isinstance(reason, str) or not reason.strip():
        raise WorkflowError("Confirm stopped writers/descendants and explain explicit successor")
    with integration_writer(store), store.transaction() as db:
        if store.check_coordinator(db, owner, generation).get("stopping"):
            raise WorkflowError("Coordinator stopping; successor remains unrecorded")
        current, older, attempt = validate_successor(store, db, predecessors, current_id, attempt_id)
        edges = {}
        for row in store.rows(db, "integration-successor"):
            receipt = immutable(store, db, "integration-successor", row["id"])
            for identifier in receipt["predecessors"]:
                edges[identifier] = receipt["current"]
        for identifier in predecessors:
            if identifier in edges:
                raise WorkflowError("Predecessor already has an explicit successor")
            seen, cursor = {identifier}, current_id
            while cursor in edges:
                if cursor in seen:
                    raise WorkflowError("Cyclic integration successor")
                seen.add(cursor)
                cursor = edges[cursor]
            if cursor in seen:
                raise WorkflowError("Cyclic integration successor")
        identifier = new_id("successor")
        return store.save_record(db, "integration-successor", identifier, {
            "id": identifier, "created_at": now(), "owner": owner,
            "coordinator_generation": generation, "predecessors": predecessors,
            "current": current_id, "check_id": attempt_id, "reason": reason,
            "commit": current["commit"], "tree": attempt["tree"],
            "limitations": ["Combined checks retain existing checker provenance semantics; no native identity is invented.",
                            "Historical attempts, acceptance, publication and device gates remain separate."],
        })


def successor_edges(store, db):
    """Fail closed on stale/tampered receipts, retaining every original frontier."""
    edges, diagnostics = {}, []
    for row in store.rows(db, "integration-successor"):
        try:
            receipt = immutable(store, db, "integration-successor", row["id"])
            current, _older, attempt = validate_successor(
                store, db, receipt["predecessors"], receipt["current"], receipt["check_id"],
                historical=True)
            if (receipt.get("commit") != current.get("commit") or
                    receipt.get("tree") != attempt.get("tree")):
                raise WorkflowError("Successor receipt Git object/tree disagrees with its immutable inputs")
            for identifier in receipt["predecessors"]:
                if identifier in edges:
                    raise WorkflowError("Ambiguous successor records")
                edges[identifier] = receipt["current"]
        except (WorkflowError, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            diagnostics.append({"receipt": row["id"], "reason": str(error)})
    if diagnostics:
        return {}, diagnostics
    for identifier in edges:
        seen, cursor = set(), identifier
        while cursor in edges:
            if cursor in seen:
                return {}, [{"reason": "Cyclic successor records"}]
            seen.add(cursor)
            cursor = edges[cursor]
    return edges, diagnostics


def file_input(path, source, directory, index):
    path = Path(path)
    original = (source / path).absolute() if not path.is_absolute() else path.absolute()
    if not original.is_file() or original.is_symlink():
        raise WorkflowError("Missing or unsafe frozen input: " + str(original))
    content = original.read_bytes()
    target = directory / f"input-{index}"
    with target.open("xb") as stream:
        stream.write(content)
    return {"path": str(original.resolve()), "snapshot_path": str(target), "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}


def verify_file_input(item):
    for name in ("path", "snapshot_path"):
        path = Path(item[name])
        if not path.is_file() or path.is_symlink() or digest(path) != item["sha256"] or path.stat().st_size != item["bytes"]:
            raise WorkflowError("Frozen configuration/profile input drift: " + str(path))


def freeze(store, owner, generation, worktree, commit, delivery_ids, attempt_id, metadata):
    closure = closed_slice(metadata)
    texts(delivery_ids, "delivery IDs")
    if len(set(delivery_ids)) != len(delivery_ids):
        raise WorkflowError("Batch delivery IDs must be unique")
    texts(metadata.get("configuration"), "configuration file paths")
    texts(metadata.get("profiles"), "test/profile file paths")
    texts(metadata.get("prerequisites"), "prerequisites")
    texts(metadata.get("limitations"), "batch limitations")
    if not isinstance(metadata.get("data"), dict) or not metadata["data"]:
        raise WorkflowError("Explicit data conditions are required")
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        source, commit = clean_worktree(store, worktree, commit)
        deliveries = [accepted_delivery(store, db, item) for item in delivery_ids]
        for delivery in deliveries:
            ancestor(source, delivery["commit"], commit)
        attempt = verified_check(store, db, attempt_id, commit=commit)
        if attempt["target_kind"] != "integration" or not any(is_unified_check(item) for item in attempt["commands"]):
            raise WorkflowError("Batch requires actual combined scripts/check.py execution")
        operation = store.reserve_operation(db, owner, generation, {"integration": 1}, "Freeze integration batch " + commit)
        identifier = new_id("batch")
        directory = store.runtime_dir / "artifacts" / identifier
        directory.mkdir(parents=True, exist_ok=False)
        try:
            inputs = {}
            index = 0
            for category in ("configuration", "profiles"):
                inputs[category] = []
                for name in metadata[category]:
                    inputs[category].append(file_input(name, source, directory, index))
                    index += 1
            for items in inputs.values():
                for item in items:
                    verify_file_input(item)
            clean_worktree(store, source, commit)
            record = store.save_record(db, "batch", identifier, {
                "id": identifier, "created_at": now(), "commit": commit,
                "tree": git(source, "rev-parse", commit + "^{tree}"), "worktree": str(source),
                "delivery_ids": delivery_ids, "check_id": attempt_id,
                "ticket_map": {item["id"]: {"ticket": item["ticket"], "acceptance_ref": item["acceptance_ref"]} for item in deliveries},
                **inputs, "data": metadata["data"], "prerequisites": metadata["prerequisites"],
                "limitations": metadata["limitations"], "closure": closure, "status": "frozen",
                "deployed": False, "physical_validation": False,
            })
            store.finish_operation(db, operation["id"], {"batch_id": identifier})
            return record
        except BaseException:
            # Transaction rollback retains unindexed bytes for investigation.
            raise


IMAGE_KINDS = {"product_candidate": "built_candidate", "test_image": "built_test_image"}


def _image_identity(manifest):
    """Return the identity payload without including the self-referential manifest hash."""
    return {key: manifest.get(key) for key in
            ("image_kind", "input_fingerprint", "patch_set", "reliability_fixture")}


def _image_manifest(directory, expected_kind):
    """Validate one immutable archive; missing identity is a blocked input, never a PASS."""
    directory = Path(directory)
    if directory.is_symlink():
        raise WorkflowError("Image directory cannot be a symlink")
    directory = directory.resolve()
    manifest_path = directory / "manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise WorkflowError("Image manifest is missing; status BLOCKED")
    manifest = json.loads(manifest_path.read_text())
    if (type(manifest.get("schema_version")) is not int or manifest.get("schema_version") != 1 or
            manifest.get("status") != IMAGE_KINDS[expected_kind] or
            manifest.get("deployed") is not False or manifest.get("physical_validation") is not False):
        raise WorkflowError("Expected an undeployed production Build Candidate")
    if manifest.get("image_kind") != expected_kind:
        raise WorkflowError("Image identity kind mismatch")
    identity = manifest.get("image_identity")
    if (not isinstance(identity, str) or not re.fullmatch(r"[0-9a-f]{64}", identity) or
            not isinstance(manifest.get("input_fingerprint"), str) or
            not re.fullmatch(r"[0-9a-f]{64}", manifest["input_fingerprint"]) or
            not isinstance(manifest.get("patch_set"), str) or not manifest["patch_set"].strip() or
            identity != hashlib.sha256(json.dumps(_image_identity(manifest), sort_keys=True,
                                                   separators=(",", ":")).encode()).hexdigest()):
        raise WorkflowError("Image identity is missing or does not match manifest")
    if expected_kind == "product_candidate" and manifest.get("reliability_fixture") is not None:
        raise WorkflowError("Test Image cannot be used as Product Candidate evidence")
    if expected_kind == "test_image" and not manifest.get("reliability_fixture"):
        raise WorkflowError("Test Image must declare its diagnostic fixture")
    artifacts = required(manifest.get("artifacts"), expected_kind + " artifacts")
    for name in ("configuration/sdkconfig", "configuration/dependencies.lock", "flasher_args.json",
                 "flash_args", "project_description.json", "inputs/input-snapshot.json", "inputs/sdkconfig.original"):
        required(artifacts.get(name), "candidate artifact " + name)
    for name, identity in artifacts.items():
        path_name(name)
        path = directory / name
        if (not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(directory) or
            type(identity.get("bytes")) is not int or path.stat().st_size != identity.get("bytes") or digest(path) != identity.get("sha256")):
            raise WorkflowError("Candidate artifact identity mismatch: " + name)
    flash = required(manifest.get("flash_files"), "flash image map")
    if not isinstance(flash, dict):
        raise WorkflowError("Flash image map must be an object")
    for offset, name in flash.items():
        try:
            address = int(offset, 0)
        except (ValueError, TypeError):
            raise WorkflowError("Invalid flash image offset") from None
        if address < 0 or name not in artifacts or path_name(name).suffix != ".bin":
            raise WorkflowError("Invalid flash image artifact")
    if json.loads((directory / "flasher_args.json").read_text()).get("flash_files") != flash:
        raise WorkflowError("Flash image map disagrees with archived flasher arguments")
    project = json.loads((directory / "project_description.json").read_text()).get("project_name")
    if not isinstance(project, str) or str(path_name(project + ".elf")) not in artifacts:
        raise WorkflowError("Build Candidate lacks its exact project ELF")
    snapshot = json.loads((directory / "inputs/input-snapshot.json").read_text())
    fingerprint = snapshot.pop("input_fingerprint", None)
    actual = hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if fingerprint != actual or manifest.get("input_fingerprint") != actual:
        raise WorkflowError("Build Candidate input fingerprint mismatch")
    return {"directory": str(directory), "manifest_path": str(manifest_path),
            "manifest_sha256": digest(manifest_path), "image_kind": manifest["image_kind"],
            "image_identity": manifest["image_identity"], "patch_set": manifest["patch_set"],
            "input_fingerprint": fingerprint,
            "artifacts": artifacts, "flash_files": flash}


def candidate_manifest(directory):
    return _image_manifest(directory, "product_candidate")


def test_image_manifest(directory):
    return _image_manifest(directory, "test_image")


def image_manifest(directory):
    manifest_path = Path(directory) / "manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise WorkflowError("Image manifest is missing; status BLOCKED")
    kind = json.loads(manifest_path.read_text()).get("image_kind")
    if kind not in IMAGE_KINDS:
        raise WorkflowError("Image identity is missing or unknown; status BLOCKED")
    return _image_manifest(directory, kind)


def build(store, owner, generation, batch_id, workspace, sdkconfig, *, timeout=7200, environment=None,
          disk_mb=1024, extra_disk_mb=0, memory_mb=512, managed_components=None):
    if timeout <= 0:
        raise WorkflowError("Timeout must be positive")
    if type(disk_mb) is not int or disk_mb < CHECK_RESOURCES['disk_mb']:
        raise WorkflowError("Build disk reservation must retain the 1024MiB minimum")
    if type(extra_disk_mb) is not int or extra_disk_mb < 0:
        raise WorkflowError("Extra build disk peak must be a nonnegative integer MiB")
    if type(memory_mb) is not int or memory_mb < CHECK_RESOURCES["memory_mb"]:
        raise WorkflowError("Build memory peak must be an integer at least 512 MiB")
    workspace = Path(workspace).absolute()
    sdkconfig = Path(sdkconfig).resolve()
    if managed_components is not None:
        managed_components = Path(managed_components).resolve()
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        batch = immutable(store, db, "batch", batch_id)
        source, _ = clean_worktree(store, batch["worktree"], batch["commit"])
        verified_check(store, db, batch["check_id"], commit=batch["commit"])
        for delivery_id in batch["delivery_ids"]:
            accepted_delivery(store, db, delivery_id)
        for category in ("configuration", "profiles"):
            for item in batch[category]:
                verify_file_input(item)
        configuration = [item for item in batch["configuration"] if Path(item["path"]) == sdkconfig]
        if not configuration:
            raise WorkflowError("sdkconfig must be one of the batch's exact frozen configuration inputs")
        if workspace.exists() or workspace.is_symlink():
            raise WorkflowError("Full builds require a nonexistent new workspace")
        workspace = workspace.resolve()
        for root in (source, store.root):
            if workspace == root or root in workspace.parents or workspace in root.parents:
                raise WorkflowError("Build workspace must be outside source checkouts")
        operation = store.reserve_operation(db, owner, generation,
            {**CHECK_RESOURCES, "disk_mb": disk_mb, "memory_mb": memory_mb, "builds": 1}, "Production build of " + batch_id,
            extra_disk_mb=extra_disk_mb)
    identifier = new_id("build")
    directory = store.runtime_dir / "artifacts" / identifier
    argv = [sys.executable, str(source / "scripts/firmware/build_patched_firmware.py"),
            "--workspace", str(workspace), "--sdkconfig", configuration[0]["snapshot_path"], "--patch-set", "production"]
    if managed_components is not None:
        argv.extend(["--managed-components", str(managed_components)])
    candidate, error, result = None, None, None
    try:
        directory.mkdir(parents=True, exist_ok=False)
        result = execute(argv, source, {**os.environ, **(environment or {})}, directory / "build.log", timeout)
        if (result["exit_code"] != 0 or result.get("timed_out") or result.get("interrupted") or
                result.get("error") or result.get("cleanup_error") or result.get("cleanup_unknown")):
            raise WorkflowError("Production build did not finish successfully")
        clean_worktree(store, source, batch["commit"])
        for category in ("configuration", "profiles"):
            for item in batch[category]:
                verify_file_input(item)
        candidate = candidate_manifest(workspace / "candidate")
        if candidate["artifacts"]["inputs/sdkconfig.original"]["sha256"] != configuration[0]["sha256"]:
            raise WorkflowError("Builder archived a different original sdkconfig than the frozen batch")
    except (WorkflowError, OSError, ValueError, subprocess.SubprocessError) as failure:
        candidate, error = None, str(failure)
    cleanup_unknown = bool(result and (result.get("cleanup_unknown") or result.get("cleanup_error")))
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        record = store.save_record(db, "build", identifier, {
            "id": identifier, "created_at": now(), "batch_id": batch_id, "commit": batch["commit"],
            "ticket_map": batch["ticket_map"], "workspace": str(workspace), "patch_set": "production",
            "environment": environment_info(environment or {}), "results": [result] if result else [], "candidate": candidate,
            "status": "built_candidate" if candidate else "failed", "error": error,
            "cleanup_unknown": cleanup_unknown,
            "operation_id": operation["id"], "resources": operation["resources"],
            "storage_admission": operation.get("storage_admission"),
            "limitations": ["Build only; deployment, data migration and physical acceptance remain separate"],
            "deployed": False, "physical_validation": False,
        })
        if cleanup_unknown:
            operation.update(status="unknown", result={"build_id": identifier,
                "status": "unknown", "reason": "Descendant termination was not confirmed"}, ended_at=now())
            store.put(db, "operation", operation["id"], operation)
            store.event(db, "operation-unknown", {"id": operation["id"], "build_id": identifier})
        else:
            store.finish_operation(db, operation["id"], {"build_id": identifier, "status": record["status"]})
        return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--owner", required=True)
    parser.add_argument("--generation", required=True, type=int)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("deliver", "reconcile-delivery"):
        p = sub.add_parser(action)
        p.add_argument("--claim", required=True)
        p.add_argument("--token", required=True)
        p.add_argument("--commit", required=True)
        p.add_argument("--metadata", type=Path, required=True)
        if action == "reconcile-delivery":
            p.add_argument("--reason", required=True)
            p.add_argument("--ticket-sha256", required=True,
                           help="Current authoritative ticket SHA-256; acknowledge drift without changing the old claim")
    p = sub.add_parser("check")
    p.add_argument("--delivery")
    p.add_argument("--worktree", type=Path)
    p.add_argument("--commit")
    p.add_argument("--checker", required=True)
    p.add_argument("--commands", type=Path, required=True, help="JSON array of argv arrays; never interpreted by a shell")
    p.add_argument("--environment", type=Path)
    p.add_argument("--limitation", action="append", required=True)
    p.add_argument("--timeout", type=float, default=900)
    p.add_argument("--memory-mb", type=int, default=512, help="Declared memory peak, minimum 512 MiB; one operation")
    p.add_argument("--disk-mb", type=int, default=1024, help="Declared check peak, minimum 1024 MiB")
    p.add_argument("--extra-disk-mb", type=int, default=0, help="Additional filesystem headroom above declared peak")
    p = sub.add_parser("accept")
    p.add_argument("--delivery", required=True)
    p.add_argument("--attempt", required=True)
    p.add_argument("--reviewer", required=True)
    p.add_argument("--notes", required=True)
    p = sub.add_parser("integrate")
    p.add_argument("--claim", required=True)
    p.add_argument("--token", required=True)
    p.add_argument("--delivery", action="append", required=True)
    p = sub.add_parser("reconcile-successor")
    p.add_argument("--predecessor", action="append", required=True)
    p.add_argument("--current", required=True)
    p.add_argument("--attempt", required=True)
    p.add_argument("--reason", required=True)
    p.add_argument("--confirmed-stopped", action="store_true")
    p = sub.add_parser("freeze")
    p.add_argument("--worktree", required=True, type=Path)
    p.add_argument("--commit", required=True)
    p.add_argument("--delivery", action="append", required=True)
    p.add_argument("--attempt", required=True)
    p.add_argument("--metadata", type=Path, required=True)
    p = sub.add_parser("build")
    p.add_argument("--batch", required=True)
    p.add_argument("--workspace", type=Path, required=True)
    p.add_argument("--sdkconfig", type=Path, required=True)
    p.add_argument("--managed-components", type=Path, help="Separate pristine input directory; builder validates inventory and source")
    p.add_argument("--environment", type=Path)
    p.add_argument("--timeout", type=float, default=7200)
    p.add_argument("--memory-mb", type=int, default=512, help="Declared memory peak, minimum 512 MiB; one operation")
    p.add_argument("--disk-mb", type=int, default=1024, help="Future build peak reservation; 1024 is only the compatibility minimum")
    p.add_argument("--extra-disk-mb", type=int, default=0, help="Measured additional SDK/copy/artifact peak, including safety margin")
    p = sub.add_parser("release-freeze")
    for name in ("batch", "build", "worktree", "branch", "repository", "main-base", "profile"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--predecessor")
    for name in ("release-plan", "release-publish"):
        p = sub.add_parser(name)
        p.add_argument("--release", required=True)
        p.add_argument("--evidence", required=True, type=Path, help="JSON criterion references to immutable attempts")
        if name == "release-publish":
            p.add_argument("--title", required=True)
            p.add_argument("--body-file", required=True, type=Path)
    p = sub.add_parser("release-observe")
    p.add_argument("--publication", required=True)
    args = parser.parse_args(argv)
    try:
        store = Store(args.root)
        shared = (store, args.owner, args.generation)
        load = lambda path: json.loads(path.read_text())
        if args.action.startswith("release-"):
            import release_promotion
            if args.action == "release-freeze":
                record = release_promotion.freeze(*shared, args.batch, args.build, args.worktree,
                    args.branch, args.repository, args.main_base, args.profile, predecessor=args.predecessor)
            else:
                # The API remains the repository's sole REST transport; no second client.
                sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
                from github_api import GitHubAPI
                with store.transaction() as db:
                    if args.action == "release-observe":
                        publication = immutable(store, db, "release-publication", args.publication)
                        release = immutable(store, db, "release", publication["release_id"])
                    else:
                        release = immutable(store, db, "release", args.release)
                api = GitHubAPI(*release["repository"].split("/"))
                if args.action == "release-observe":
                    record = release_promotion.observe_merge(*shared, args.publication, api)
                elif args.action == "release-plan":
                    record = release_promotion.plan(*shared, args.release, load(args.evidence), api)
                else:
                    record = release_promotion.publish(*shared, args.release, load(args.evidence), api,
                        args.title, args.body_file.read_text())
        elif args.action == "deliver":
            record = deliver(*shared, args.claim, args.token, args.commit, load(args.metadata))
        elif args.action == "reconcile-delivery":
            record = reconcile_delivery(*shared, args.claim, args.token, args.commit, load(args.metadata),
                                        args.reason, args.ticket_sha256)
        elif args.action == "check":
            record = check(*shared, args.checker, load(args.commands), args.limitation,
                           delivery_id=args.delivery, worktree=args.worktree, commit=args.commit,
                           environment=load(args.environment) if args.environment else None, timeout=args.timeout,
                           disk_mb=args.disk_mb, extra_disk_mb=args.extra_disk_mb, memory_mb=args.memory_mb)
        elif args.action == "accept":
            record = accept(*shared, args.delivery, args.attempt, args.reviewer, args.notes)
        elif args.action == "integrate":
            record = integrate(*shared, args.claim, args.token, args.delivery)
        elif args.action == "reconcile-successor":
            record = reconcile_successor(*shared, args.predecessor, args.current, args.attempt,
                                         args.reason, args.confirmed_stopped)
        elif args.action == "freeze":
            record = freeze(*shared, args.worktree, args.commit, args.delivery, args.attempt, load(args.metadata))
        else:
            record = build(*shared, args.batch, args.workspace, args.sdkconfig, timeout=args.timeout,
                           environment=load(args.environment) if args.environment else None,
                           disk_mb=args.disk_mb, extra_disk_mb=args.extra_disk_mb, memory_mb=args.memory_mb,
                           managed_components=args.managed_components)
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 1 if record.get("status") in ("failed", "needs-owner-resolution", "fenced", "blocked") else 0
    except (WorkflowError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Integration admission failed: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
