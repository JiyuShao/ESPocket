"""Single-host device leases. Reports are evidence declarations, never physical PASS.

Only this runner owns the serial access interval. External tools can bypass this
cooperative boundary; their port ownership blocks managed commands instead of
being forcibly stolen. A stale lease never expires automatically. Recovery uses
run --recovery --stage restore/monitor without releasing occupancy, followed by
recover --attempt <immutable-restore-id>; hand-written reports cannot release it.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import re
import subprocess
import sys
import time
import threading

try:
    from .state import Store, WorkflowError, new_id, now
except ImportError:
    from state import Store, WorkflowError, new_id, now

NATIVE_THREAD_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)
MAX_OBSERVATION_AGE = 300


def instant(value):
    if not isinstance(value, str):
        raise WorkflowError("Evidence timestamps must be ISO strings")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise WorkflowError("Evidence timestamps must include a timezone")
    return result.astimezone(timezone.utc)


def validate_thread_id(root, thread_id):
    if NATIVE_THREAD_ID.fullmatch(thread_id):
        return
    known = set()
    for path in (Path(root) / ".agent-runtime").glob("native-*.json"):
        try:
            identifier = json.loads(path.read_text()).get("snapshot", {}).get("thread", {}).get("id")
            if isinstance(identifier, str):
                known.add(identifier)
        except (OSError, ValueError, TypeError):
            continue
    if known:
        raise WorkflowError("thread-id must be the bound native chat ID, not an automation identifier")


def completed_device_observer(path, report_sha256, thread_id, at=None):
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
    if not any(item.get("type") == "commandExecution" and item.get("status") == "completed"
               and type(item.get("exitCode")) is int and item["exitCode"] == 0
               and marker in (item.get("output") or {}).get("text", "").splitlines()
               for item in turn.get("items", [])):
        raise WorkflowError("Completed Device Operator command does not bind this report fingerprint")
    return native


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
                                  if item.get("type") == "commandExecution" and item.get("status") == "completed"
                                  and isinstance(item.get("cwd"), str)})
    finished = [item for item in turns if item.get("status") in {"completed", "failed", "interrupted"}]
    completed = summary(max(finished, key=lambda item: item.get("startedAt") or 0)) if finished else None
    return {"thread": {key: thread.get(key) for key in ("id", "hostId", "cwd", "status")},
            "turn": turn, "finished_turn": completed, "command_worktrees": working_directories,
            "observed_at": evidence["observed_at"], "evidence_sha256": hashlib.sha256(raw).hexdigest(),
            "evidence_path": str(Path(path).resolve())}


STAGES = ("preflight", "deploy", "monitor", "security-monitor", "backup", "verify", "test", "screenshot", "manual", "restore")
SECURITY_MONITOR_TASK = "stub-backup-once-20261107-f31185aa"
SECURITY_MONITOR_DEVICE = "espocket-s3-a0f262e30b68"
SECURITY_MONITOR_OPERATION = "operation-2b02d9a639d747568943dd1ca4b20b57"
SECURITY_MONITOR_GENERATION = 12
FINAL_CHECKS = ("input_cleared", "screenshot_released", "settings_restored", "serial_closed", "cleanup_verified")
RESOURCES = dict(workers=1, cpu=1, memory_mb=256, disk_mb=256)
_CONNECTIONS = {}
_GATE = """import os,pathlib,sys,time
p=pathlib.Path(sys.argv[1])
for _ in range(300):
 if p.exists(): break
 time.sleep(.01)
else: sys.exit(125)
p.unlink()
os.execvpe(sys.argv[2],sys.argv[2:],os.environ)
"""


def validate_security_monitor_binding(binding):
    """Validate the retained security-monitor fence without opening serial."""
    if not isinstance(binding, dict) or binding.get("task_id") != SECURITY_MONITOR_TASK:
        raise WorkflowError("Security monitor task binding mismatch")
    if (binding.get("device_id") != SECURITY_MONITOR_DEVICE or
            binding.get("device_generation") != SECURITY_MONITOR_GENERATION):
        raise WorkflowError("Security monitor generation/device mismatch")
    if (binding.get("device_operation") != SECURITY_MONITOR_OPERATION or
            not binding.get("token_sha256")):
        raise WorkflowError("Security monitor recovery lease/token missing")
    if binding.get("device_go") is not False:
        raise WorkflowError("Security monitor requires device_go=false")
    return binding


def security_monitor_descriptor(binding, runner):
    """Admit only a declarative, no-follow-up runner contract."""
    validate_security_monitor_binding(binding)
    if not isinstance(runner, dict) or runner.get("kind") != "managed-security-monitor-v1":
        raise WorkflowError("Managed security-monitor runner descriptor required")
    if runner.get("query_count") != 1 or runner.get("close_count") != 1:
        raise WorkflowError("Security monitor requires exactly one query and one close")
    followups = ("spi_attach_count", "geometry_count", "rdid_count", "ram_load_count",
                 "stub_load_count", "collector_count", "hello_count", "rtc_rts_count")
    if any(runner.get(key) != 0 for key in followups):
        raise WorkflowError("Security monitor descriptor permits no follow-up actions")
    return {"status": "BLOCKED", "reason": "managed runner injection required; no device action",
            "device_go": False, "restore_ok": False, "final_settings": "UNKNOWN",
            "final_runtime_mode_after_close": "UNKNOWN", "postboot_data_equality": "UNKNOWN",
            "monitor_only": True, "hold": True}


def closure_id(device_id, generation):
    """Stable key for one finalized generation in the existing immutable journal."""
    identity = json.dumps([device_id, generation], separators=(",", ":")).encode()
    return "device-closure-" + hashlib.sha256(identity).hexdigest()


def _required(value, key):
    if not value.get(key):
        raise WorkflowError(f"Missing {key}")
    return value[key]


def _reference(value):
    if not isinstance(value, dict) or set(value) != {"path", "sha256"}:
        raise WorkflowError("Candidate/profile requires exact path and sha256")
    path = Path(value["path"]).resolve()
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != value["sha256"]:
        raise WorkflowError(f"Input fingerprint changed or missing: {path}")
    return {"path": str(path), "sha256": value["sha256"]}


def _managed_read_only_evidence(value, *, kind, lease, store, db):
    """Validate an immutable, read-only device evidence declaration.

    Recovery evidence is supplied by Device Lab, but the transition gate must
    still bind it to this exact device reservation.  A declaration is useful
    only when its file is present and fingerprinted; callers cannot satisfy the
    gate with a hand-written PASS value or evidence from another lease.
    """
    if not isinstance(value, dict) or value.get("kind") != kind:
        raise WorkflowError(f"Managed {kind} evidence is required")
    for key in ("attempt_id", "device_id", "lease_generation", "coordinator_generation", "cleanup_ok",
                "bytes", "sha256", "path"):
        if key not in value:
            raise WorkflowError(f"Managed {kind} evidence missing {key}")
    if value["device_id"] != lease["device_id"] or value["lease_generation"] != lease["generation"]:
        raise WorkflowError(f"Managed {kind} evidence belongs to another device lease")
    if value["coordinator_generation"] != lease["coordinator_generation"] or value["cleanup_ok"] is not True:
        raise WorkflowError(f"Managed {kind} evidence is not from this coordinator or was not cleaned up")
    if not isinstance(value["bytes"], int) or value["bytes"] <= 0:
        raise WorkflowError(f"Managed {kind} evidence must contain a non-empty read-only image")
    path = Path(value["path"]).resolve()
    if not path.is_file() or path.is_symlink() or path.stat().st_size != value["bytes"]:
        raise WorkflowError(f"Managed {kind} evidence file is missing or changed")
    if hashlib.sha256(path.read_bytes()).hexdigest() != value["sha256"]:
        raise WorkflowError(f"Managed {kind} evidence fingerprint changed")
    attempt = store.read(db, "device_attempt", value["attempt_id"])
    if not attempt or value["attempt_id"] not in lease.get("attempts", []) or attempt.get("id") != value["attempt_id"]:
        raise WorkflowError(f"Managed {kind} evidence attempt is missing")
    if (attempt.get("device_id") != lease["device_id"] or
            attempt.get("lease_generation") != lease["generation"] or
            attempt.get("coordinator_generation") != lease["coordinator_generation"] or
            attempt.get("stage") != kind or
            attempt.get("status") not in ("RECORDED", "PASS") or
            attempt.get("cleanup_ok") is not True):
        raise WorkflowError(f"Managed {kind} evidence attempt is not a successful cleaned-up attempt")
    exit_code = attempt.get("exit_code", attempt.get("command_exit_code", attempt.get("returncode")))
    if exit_code != 0:
        raise WorkflowError(f"Managed {kind} evidence command did not exit successfully")
    report_path = attempt.get("report_path")
    recorded = attempt.get("report")
    if report_path:
        report_ref = Path(report_path)
        report_file = report_ref.resolve()
        if (report_ref.is_symlink() or not report_file.is_file() or not attempt.get("report_sha256") or
                hashlib.sha256(report_file.read_bytes()).hexdigest() != attempt["report_sha256"]):
            raise WorkflowError(f"Managed {kind} evidence attempt report changed or is missing")
        try:
            file_report = json.loads(report_file.read_text())
        except (OSError, json.JSONDecodeError) as error:
            raise WorkflowError(f"Managed {kind} evidence report is invalid") from error
        if isinstance(recorded, dict) and file_report != recorded:
            raise WorkflowError(f"Managed {kind} evidence report differs from immutable record")
        recorded = file_report
    if not isinstance(recorded, dict):
        raise WorkflowError(f"Managed {kind} evidence attempt lacks immutable report")
    if (not isinstance(recorded.get("path"), str) or Path(recorded["path"]).resolve() != path):
        raise WorkflowError(f"Managed {kind} evidence differs from its immutable attempt report")
    for key in ("sha256", "bytes"):
        if recorded.get(key) != value[key]:
            raise WorkflowError(f"Managed {kind} evidence differs from its immutable attempt report")
    if kind == "verify":
        for key in ("digest_matched", "backup_sha256", "backup_bytes"):
            if recorded.get(key) != value.get(key):
                raise WorkflowError("Managed verify evidence differs from its immutable attempt report")
    if kind == "verify" and value.get("digest_matched") is not True:
        raise WorkflowError("Independent verify evidence must record a matching digest")
    return {**value, "path": str(path)}


def _process_stamp(pid):
    if not pid:
        return None
    try:
        result = subprocess.run(["ps", "-p", str(pid), "-o", "lstart="], text=True, capture_output=True)
    except OSError as error:
        raise WorkflowError("Process identity inspection unavailable; cannot prove cleanup") from error
    if result.returncode not in (0, 1) or result.stderr.strip():
        raise WorkflowError("Process identity inspection unavailable; cannot prove cleanup")
    return result.stdout.strip() if result.returncode == 0 else None


def device_status(store):
    """Project dead executors/takeovers as recovery without silently freeing them."""
    result = []
    for lease in store.list("device"):
        lease = dict(lease)
        command = lease.get("command") or {}
        stale = False
        inspection_unknown = False
        try:
            dead = bool(command) and _process_stamp(command.get("manager_pid")) != command.get("manager_stamp")
        except WorkflowError:
            dead, inspection_unknown = True, True
        lease["recorded_state"] = lease["state"]
        if lease["state"] != "released" and (stale or dead):
            lease.update(state="recovery", recovery_reason="Coordinator changed" if stale else
                         "Process inspection unavailable" if inspection_unknown else "Runner process stopped")
        result.append(lease)
    return result


def _group_alive(pgid):
    if not pgid:
        return False
    # Zombies cannot retain serial handles. killpg(0) alone includes zombies.
    try:
        result = subprocess.run(["ps", "-axo", "pid=,pgid=,stat="], text=True, capture_output=True)
    except OSError:
        return True
    if result.returncode or result.stderr.strip():
        return True  # inability to inspect is not evidence of cleanup
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[1] == str(pgid) and not fields[2].startswith("Z"):
            return True
    return False


def _stop_group(pgid):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if not _group_alive(pgid):
            return True
        with contextlib.suppress(ProcessLookupError):
            os.killpg(pgid, sig)
        deadline = time.monotonic() + .5
        while time.monotonic() < deadline:
            if not _group_alive(pgid):
                return True
            time.sleep(.02)
    return not _group_alive(pgid)


def _port_blocker(port):
    """Read-only check; never kill another port owner or reset the device."""
    result = subprocess.run(["lsof", "-t", "--", port], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        return "external port ownership: pid " + ",".join(result.stdout.split())
    if result.returncode not in (0, 1) or result.stderr.strip():
        return "cannot verify external port ownership: " + result.stderr.strip()
    return None


MAX_ABSENCE_WAIT = 600


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _immutable(record):
    """Check both Store's immutable file and its indexed payload; never follow symlinks."""
    path = Path(record["record_path"])
    if any(part.is_symlink() for part in (path, *path.parents)) or not path.is_file():
        raise WorkflowError("Immutable absence evidence missing or symlinked")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["record_sha256"]:
        raise WorkflowError("Immutable absence evidence changed")
    payload = {key: value for key, value in record.items() if key not in ("record_path", "record_sha256")}
    if json.loads(raw) != payload:
        raise WorkflowError("Immutable absence evidence differs from Store")


def _absence_binding(store, db, lease, *, historical_unknown=False):
    if lease.get("state") not in ("held", "recovery") or lease.get("restore_ok") is not False:
        raise WorkflowError("Absence wait requires an unreleased, unrestored device")
    operation = store.read(db, "operation", lease["operation_id"])
    if (not operation or operation.get("status") != "active" or
            operation.get("description") != "device:" + lease["device_id"]):
        raise WorkflowError("Absence wait requires the exact held device operation")
    attempts = []
    for identifier in lease.get("attempts", []):
        attempt = store.read(db, "device_attempt", identifier)
        if not attempt:
            raise WorkflowError("Device attempt history is incomplete")
        if "record_path" in attempt:
            _immutable(attempt)
        attempts.append(attempt)
    command = lease.get("command")
    if command and not historical_unknown:
        # The managed runner audits its old group, not a complete descendant
        # closure. A detached child can exec another binary and shed all markers.
        raise WorkflowError("Retained command has no trusted descendant closure; strict absence wait denied")
    if command:
        retained = next((item for item in attempts if item.get("id") == command.get("attempt")), None)
        if (not retained or retained.get("status") not in ("FAIL", "RECORDED", "PASS") or
                retained.get("cleanup_ok") is not True or retained.get("command") != command.get("argv") or
                retained.get("process_group") != command.get("pgid")):
            raise WorkflowError("Unresolved device execution/child cleanup cannot wait")
    return {"lease_sha256": _digest(lease), "token_sha256": _digest(lease["token"]),
            "operation_id": operation["id"], "operation_sha256": _digest(operation),
            "attempts_sha256": _digest(attempts)}


def historical_observation_input(store, db, device_id):
    """Read-only report input from exact recorded rows, never status projections.

    The caller owns an existing Store transaction. No row/event/file is written,
    and the lease token is represented only by its SHA-256 digest.
    """
    lease = store.read(db, "device", device_id)
    if not lease or not lease.get("command") or lease.get("state") != "recovery":
        raise WorkflowError("Historical unknown accounting requires a retained recovery command")
    return {"device_id": device_id, "lease_generation": lease["generation"],
            "token_sha256": hashlib.sha256(lease["token"].encode()).hexdigest(),
            "binding": _absence_binding(store, db, lease, historical_unknown=True)}


# Collect provider provenance in the same passive enumeration subprocess. A
# name alone cannot distinguish an OS virtual port from an unexpected USB node.
_PORT_ENUMERATION = """from serial.tools import list_ports
import json,sys
ports=list(list_ports.comports())
providers={}
if ports and sys.platform == 'darwin':
 from serial.tools import list_ports_osx as m
 for service in m.GetIOServicesByType('IOSerialBSDClient'):
  name=m.get_string_property(service,'IOCalloutDevice')
  usb=m.GetParentDeviceByType(service,'IOUSBHostDevice') or m.GetParentDeviceByType(service,'IOUSBDevice')
  parent=m.GetParentDeviceByType(service,'IOUserSerial')
  uart=m.GetParentDeviceByType(service,'AppleSimpleUARTSync')
  providers[name]=dict(usb=bool(usb),driver=m.get_string_property(parent,'CFBundleIdentifier') if parent else None,user_class=m.get_string_property(parent,'IOUserClass') if parent else None,uart_name=m.IORegistryEntryGetName(uart) if uart else None)
print(json.dumps([dict(device=p.device,vid=p.vid,pid=p.pid,serial_number=p.serial_number,location=p.location,provider=providers.get(p.device)) for p in ports]))
"""


def _virtual_endpoint(endpoint):
    if not isinstance(endpoint, dict) or not endpoint.get("device"):
        raise WorkflowError("Invalid endpoint inspection")
    if any(endpoint.get(key) is not None for key in ("vid", "pid", "serial_number", "location")):
        return None
    provider = endpoint.get("provider")
    if not isinstance(provider, dict) or provider.get("usb") is not False:
        return None
    if (provider.get("driver") == "com.apple.IOUserBluetoothSerialDriver" and
            provider.get("user_class") == "IOUserPseudoSerial" and provider.get("uart_name") is None):
        return "Apple Bluetooth pseudo serial provider; no USB identity"
    if (endpoint["device"] == "/dev/cu.debug-console" and provider.get("uart_name") == "debug-console"
            and provider.get("driver") is None and provider.get("user_class") is None):
        return "AppleSimpleUARTSync onboard debug console; no USB identity"
    return None


def _absence_probe(lease, interpreter, *, known_descendants=()):
    """Passive enumeration and complete process table only: no serial open or signal."""
    executable = Path(interpreter)
    if not executable.is_absolute() or not executable.is_file():
        raise WorkflowError("An absolute, available probe Python is required")
    executable_sha256 = hashlib.sha256(executable.read_bytes()).hexdigest()
    enumeration = _PORT_ENUMERATION
    try:
        ports = subprocess.run([str(executable), "-B", "-c", enumeration], capture_output=True,
                               text=True, timeout=10)
        processes = subprocess.run(["ps", "-axo", "pid=,ppid=,pgid=,stat=,command="],
                                   capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise WorkflowError("Passive absence inspection unavailable") from error
    if ports.returncode or ports.stderr.strip() or processes.returncode or processes.stderr.strip():
        raise WorkflowError("Passive absence inspection failed; absence is unknown")
    try:
        endpoints = json.loads(ports.stdout)
    except ValueError as error:
        raise WorkflowError("Passive port enumeration is invalid") from error
    if not isinstance(endpoints, list):
        raise WorkflowError("Passive port enumeration is invalid")
    excluded = []
    for endpoint in endpoints:
        reason = _virtual_endpoint(endpoint)
        if not reason:
            raise WorkflowError("Serial endpoint visible/unknown; device identity reconciliation required")
        excluded.append({"endpoint": endpoint, "reason": reason})
    rows = []
    for line in processes.stdout.splitlines():
        fields = line.split(None, 4)
        if len(fields) != 5 or not all(value.isdecimal() for value in fields[:3]) or not fields[3]:
            raise WorkflowError("Incomplete process table; cleanup is unknown")
        rows.append(fields)
    if not rows:
        raise WorkflowError("Empty process table; cleanup is unknown")
    command = lease.get("command") or {}
    if command and any(type(command.get(key)) is not int or command[key] <= 0
                       for key in ("manager_pid", "pgid")):
        raise WorkflowError("Retained command process identity is unknown")
    signatures = []
    if command:
        argv = command.get("argv")
        if not isinstance(argv, list) or not argv or any(not isinstance(arg, str) or not arg for arg in argv):
            raise WorkflowError("Retained command identity is unknown")
        generic = re.compile(r"^(python(?:[0-9.]+)?|sh|bash|zsh|env)$")
        if not generic.fullmatch(Path(argv[0]).name):
            signatures.append(Path(argv[0]).name)
        signatures.extend(arg for arg in argv[1:] if not arg.startswith("-") and
                          ("/" in arg or arg.endswith((".py", ".sh"))))
        if "-c" in argv and argv.index("-c") + 1 < len(argv):
            signatures.append(argv[argv.index("-c") + 1])
        if not signatures:
            raise WorkflowError("Retained command has no specific child identity to audit")
        descendants = command.get("descendants", [])
        if not isinstance(descendants, list) or any(type(pid) is not int or pid <= 0 for pid in descendants):
            raise WorkflowError("Recorded child identity is unknown")
    else:
        descendants = []
    for pid, ppid, pgid, status, argv in rows:
        if (command and (int(pid) == command["manager_pid"] or int(pgid) == command["pgid"] or
                         int(ppid) == command["manager_pid"] or int(pid) in descendants or
                         int(pid) in known_descendants)):
            raise WorkflowError("Retained device manager/process group still exists")
        if any(signature in argv for signature in signatures):
            raise WorkflowError("Possible detached retained-command child remains")
        if lease["port"] in argv:
            raise WorkflowError("Possible device child/port owner remains")
    return {"python": str(executable), "python_sha256": executable_sha256, "excluded_virtual_ports": excluded,
            "ports": {"argv": [str(executable), "-B", "-c", enumeration],
                      "stdout": ports.stdout, "stderr": ports.stderr, "exit_code": ports.returncode},
            "processes": {"argv": ["ps", "-axo", "pid=,ppid=,pgid=,stat=,command="],
                          "stdout": processes.stdout, "stderr": processes.stderr,
                          "exit_code": processes.returncode}, "observed_at": now()}


def _bound_thread(store, db, owner, generation, thread_id):
    validate_thread_id(store.root, thread_id)
    receipts = store.rows(db, "instruction")
    bound = any(item.get("coordinator_owner") == owner and item.get("coordinator_generation") == generation
                and item.get("instruction", {}).get("target_thread_id") == thread_id for item in receipts)
    recovery = store.read(db, "recovery", f"{thread_id}:{generation}") or {}
    if not bound and not (recovery.get("thread_id") == thread_id and
                          recovery.get("coordinator_generation") == generation and recovery.get("native_evidence")):
        raise WorkflowError("Absence wait requires an existing bound coordinator thread")


def _file_reference(path):
    candidate = Path(path)
    if candidate.is_symlink() or not candidate.is_file():
        raise WorkflowError("Observation file missing or symlinked")
    raw = candidate.read_bytes()
    return {"path": str(candidate.resolve()), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def _verified_reference(reference):
    if _file_reference(reference["path"]) != reference:
        raise WorkflowError("Observation file fingerprint changed")
    return json.loads(Path(reference["path"]).read_text())


def _historical_operator(store, db, lease, native_ref, report_ref, operator_thread_id,
                         *, at=None, native_observations=None):
    validate_thread_id(store.root, operator_thread_id)
    report = _verified_reference(report_ref)
    _verified_reference(native_ref)
    native = completed_device_observer(native_ref["path"], report_ref["sha256"], operator_thread_id, at)
    expected = historical_observation_input(store, db, lease["device_id"])
    for key, value in expected.items():
        if report.get(key) != value:
            raise WorkflowError("Device Operator report binding drifted: " + key)
    if (type(report.get("schema_version")) is not int or report["schema_version"] != 1 or
            report.get("role") != "device_operator" or report.get("thread_id") != operator_thread_id or
            report.get("owner") != lease["coordinator_owner"] or
            type(report.get("coordinator_generation")) is not int or
            report["coordinator_generation"] != lease["coordinator_generation"] or
            report.get("execution_closure") != "unknown" or
            not isinstance(report.get("reason"), str) or not report["reason"].strip()):
        raise WorkflowError("Historical unknown report has invalid observer/context semantics")
    clock = instant(at or datetime.now(timezone.utc).isoformat())
    observed = instant(report["observed_at"])
    if not -5 <= (clock - observed).total_seconds() <= 300:
        raise WorkflowError("Refresh stale/future Device Operator report")
    attempt = store.read(db, "device_attempt", lease["command"]["attempt"])
    if observed < instant(attempt["ended_at"]):
        raise WorkflowError("Device Operator observation predates historical execution")
    outputs = report.get("passive_outputs")
    if not isinstance(outputs, list) or not outputs:
        raise WorkflowError("Device Operator passive raw evidence references required")
    for reference in outputs:
        if (not isinstance(reference, dict) or set(reference) != {"path", "bytes", "sha256"} or
                not isinstance(reference["path"], str) or type(reference["bytes"]) is not int or
                reference["bytes"] < 0 or not isinstance(reference["sha256"], str) or
                not re.fullmatch(r"[0-9a-f]{64}", reference["sha256"])):
            raise WorkflowError("Invalid passive evidence reference")
        if _file_reference(reference["path"]) != reference:
            raise WorkflowError("Device Operator passive evidence changed")
    descendants = report.get("known_descendants")
    if not isinstance(descendants, list) or any(not isinstance(item, dict) or
            type(item.get("pid")) is not int or item["pid"] <= 0 or "start_stamp" not in item or
            (item["start_stamp"] is not None and not isinstance(item["start_stamp"], str)) for item in descendants):
        raise WorkflowError("Known descendant identities must be explicit, not a closure assertion")
    # A newer available observation invalidates this receipt even if idle: it
    # needs a new report/receipt. No claim is made that offline CLI sees new host turns.
    latest = (list(native_observations.values()) if isinstance(native_observations, dict)
              else list(native_observations or ()))
    latest += [item.get("native_evidence", {}) for kind in ("claim", "recovery") for item in store.rows(db, kind)]
    for current in latest:
        if (current.get("thread", {}).get("id") == operator_thread_id and
                instant(current["observed_at"]) >= instant(native["observed_at"]) and
                current.get("evidence_sha256") != native["evidence_sha256"]):
            raise WorkflowError("New Device Operator native evidence requires reconciliation")
    return {"native": native, "known_descendants": [item["pid"] for item in descendants],
            "fresh_until": min(observed, instant(native["observed_at"])) + timedelta(seconds=300)}


def absence_waits(store, db, owner, generation, thread_id, at=None, *, native_observations=None):
    """Fail closed on every use; receipts do not extend or release a lease."""
    result = {}
    receipts = {}
    for item in store.rows(db, "device-absence-wait") + store.rows(db, "device-historical-unknown-wait"):
        key = item.get("device_id")
        if key not in receipts or item.get("observed_at", "") > receipts[key].get("observed_at", ""):
            receipts[key] = item
    for receipt in receipts.values():
        try:
            if store.read(db, "device-absence-invalid", receipt["id"]):
                continue
            historical_unknown = receipt.get("kind") == "device-historical-unknown-wait"
            kind = "device-historical-unknown-wait" if historical_unknown else "device-absence-wait"
            expected_path = store.runtime_dir / "records" / kind / (receipt["id"] + ".json")
            if Path(receipt["record_path"]) != expected_path:
                raise WorkflowError("Absence receipt belongs to another Store")
            _immutable(receipt)
            if (receipt["owner"], receipt["coordinator_generation"], receipt["thread_id"]) != (owner, generation, thread_id):
                continue
            _bound_thread(store, db, owner, generation, thread_id)
            clock = datetime.fromisoformat(at) if at else datetime.now(timezone.utc)
            observed = datetime.fromisoformat(receipt["observed_at"])
            deadline = datetime.fromisoformat(receipt["next_probe_by"])
            if not observed <= clock < deadline or not 0 < (deadline - observed).total_seconds() <= MAX_ABSENCE_WAIT:
                continue
            lease = store.read(db, "device", receipt["device_id"])
            if _absence_binding(store, db, lease, historical_unknown=historical_unknown) != receipt["binding"]:
                raise WorkflowError("Device/operation/attempt binding drifted")
            observer = None
            if historical_unknown:
                observer = _historical_operator(store, db, lease, receipt["native"], receipt["operator_report"],
                    receipt["operator_thread_id"], at=at, native_observations=native_observations)
                if receipt.get("execution_closure") != "unknown":
                    raise WorkflowError("Historical accounting cannot assert execution closure")
            manager = DeviceManager(store, owner, generation)
            with manager._lock(lease["device_id"]):
                probe = (_absence_probe(lease, receipt["probe"]["python"], known_descendants=observer["known_descendants"])
                         if observer else _absence_probe(lease, receipt["probe"]["python"]))
            if probe["python_sha256"] != receipt["probe"]["python_sha256"]:
                raise WorkflowError("Probe Python fingerprint drifted")
            endpoints = lambda evidence: sorted(json.loads(evidence["ports"]["stdout"]),
                                                 key=lambda endpoint: endpoint["device"])
            if endpoints(probe) != endpoints(receipt["probe"]):
                raise WorkflowError("Host endpoint inventory changed; observe again")
            result[lease["device_id"]] = {"device": lease["device_id"], "operation": lease["operation_id"],
                "reason": "historical_execution_unknown" if historical_unknown else "device_absent",
                "external": True, "receipt": receipt["id"],
                **({"execution_closure": "unknown", "operator_thread_id": receipt["operator_thread_id"]}
                   if historical_unknown else {}),
                "next_probe_by": receipt["next_probe_by"], "physical_verified": False,
                "rechecked_at": probe["observed_at"],
                "process_audit_sha256": _digest(probe["processes"]),
                "port_audit_sha256": _digest(probe["ports"]),
                "recovery_condition": receipt["recovery_condition"]}
        except (WorkflowError, OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            # Reconnection/unknown evidence revokes this receipt permanently.
            # A new observation needs a new immutable receipt, never a refreshed deadline.
            if receipt.get("id") and not store.read(db, "device-absence-invalid", receipt["id"]):
                store.save_record(db, "device-absence-invalid", receipt["id"],
                                  {"id": receipt["id"], "invalidated_at": now(), "reason": str(error)})
            continue
    return result


class DeviceManager:
    def __init__(self, store, owner, coordinator_generation):
        self.store, self.owner, self.coordinator_generation = store, owner, coordinator_generation

    def _lease(self, db, device_id, token, generation, *, recovery=False):
        lease = self.store.read(db, "device", device_id)
        if not lease or lease.get("token") != token or lease.get("generation") != generation:
            raise WorkflowError("Device token/generation is stale")
        if lease["state"] != ("recovery" if recovery else "held"):
            raise WorkflowError(f"Device requires {lease['state']} handling")
        if (lease["coordinator_owner"], lease["coordinator_generation"]) != (self.owner, self.coordinator_generation):
            raise WorkflowError("Device belongs to an old coordinator; explicit recovery required")
        return lease

    def _pipeline(self, db, request):
        purpose = request.get("purpose", "acceptance")
        if purpose == "diagnostic":
            _required(request, "diagnostic_reason")
            return
        if purpose != "acceptance":
            raise WorkflowError("Purpose must be acceptance or explicit diagnostic")
        try:
            from . import integration
        except ImportError:
            import integration
        batch = integration.immutable(self.store, db, "batch", request["batch"])
        # Legacy batches remain immutable; acceptance requires a closed vertical slice.
        integration.closed_slice(batch)
        build = integration.immutable(self.store, db, "build", _required(request, "build_id"))
        if (batch.get("status") != "frozen" or build.get("status") != "built_candidate" or
                build.get("patch_set") != "production" or build.get("batch_id") != batch["id"] or
                build.get("commit") != batch.get("commit") or not build.get("results") or
                any(item.get("exit_code") != 0 or item.get("timed_out") or item.get("interrupted") or
                    item.get("error") for item in build["results"])):
            raise WorkflowError("Acceptance requires the exact frozen batch and successful production build")
        integration.verify_logs(build)
        candidate = integration.candidate_manifest(build["candidate"]["directory"])
        if candidate != build["candidate"] or candidate.get("identity_kind") != "product-candidate":
            raise WorkflowError("Candidate manifest is not an immutable Product Candidate")
        request["candidate_identity_kind"] = candidate["identity_kind"]
        request["candidate_manifest_path"] = candidate["manifest_path"]
        request["candidate_manifest_sha256"] = candidate["manifest_sha256"]
        request["candidate_artifact_sha256"] = request["candidate"]["sha256"]
        directory = Path(candidate["directory"])
        artifacts = candidate["artifacts"]
        names = [name for name in candidate["flash_files"].values()
                 if str((directory / name).resolve()) == request["candidate"]["path"] and
                 artifacts[name]["sha256"] == request["candidate"]["sha256"]]
        if not names:
            raise WorkflowError("Requested candidate is not a validated deployment artifact")
        # USB protocol currently identifies firmware by its ELF SHA prefix.
        project = json.loads((directory / "project_description.json").read_text())["project_name"]
        if request["expected_image"] != artifacts[project + ".elf"]["sha256"][:9]:
            raise WorkflowError("Expected hello image differs from the validated build ELF")
        matched_profile = False
        for category in ("configuration", "profiles"):
            for item in batch.get(category, []):
                snapshot = Path(item["snapshot_path"])
                if (not snapshot.is_file() or snapshot.is_symlink() or snapshot.stat().st_size != item["bytes"] or
                        hashlib.sha256(snapshot.read_bytes()).hexdigest() != item["sha256"]):
                    raise WorkflowError("Frozen configuration/profile snapshot drift")
                if category == "profiles" and request["profile"]["sha256"] == item["sha256"] and request["profile"]["path"] in (
                        str(Path(item["path"]).resolve()), str(snapshot.resolve())):
                    matched_profile = True
        if not matched_profile:
            raise WorkflowError("Profile does not match the frozen batch")
        if not any(item["sha256"] == artifacts["inputs/sdkconfig.original"]["sha256"]
                   for item in batch.get("configuration", [])):
            raise WorkflowError("Candidate configuration differs from frozen batch")
        if batch.get("data") != request["data_conditions"]:
            raise WorkflowError("Data conditions differ from frozen batch")

    def external_wait(self, device_id, token, generation, thread_id, *, seconds=600,
                      probe_python=sys.executable):
        if type(seconds) is not int or not 0 < seconds <= MAX_ABSENCE_WAIT:
            raise WorkflowError("Absence wait must be between 1 and 600 seconds")
        with self._lock(device_id), self.store.transaction() as db:
            _bound_thread(self.store, db, self.owner, self.coordinator_generation, thread_id)
            lease = self.store.read(db, "device", device_id)
            if not lease or lease.get("token") != token or lease.get("generation") != generation:
                raise WorkflowError("Device token/generation is stale")
            binding = _absence_binding(self.store, db, lease)
            probe = _absence_probe(lease, probe_python)
            observed = datetime.now(timezone.utc)
            receipt = {"id": new_id("device-absence"), "owner": self.owner,
                "coordinator_generation": self.coordinator_generation, "thread_id": thread_id,
                "device_id": device_id, "binding": binding, "probe": probe,
                "observed_at": observed.isoformat(),
                "next_probe_by": (observed + timedelta(seconds=seconds)).isoformat(),
                "physical_verified": False, "acceptance_eligible": False, "never_flash": True,
                "recovery_condition": "Reprobe by deadline; any endpoint, probe error or state drift resumes device reconciliation. Retain lease/resources and original restoration target; never auto-flash/release."}
            return self.store.save_record(db, "device-absence-wait", receipt["id"], receipt)

    def historical_unknown_wait(self, device_id, token, generation, thread_id, *, native_path,
                                operator_report, operator_thread_id, reason, seconds=300,
                                probe_python=sys.executable):
        if type(seconds) is not int or not 0 < seconds <= MAX_ABSENCE_WAIT or not reason.strip():
            raise WorkflowError("Historical unknown wait needs a reason and 1..600 second bound")
        with self._lock(device_id), self.store.transaction() as db:
            _bound_thread(self.store, db, self.owner, self.coordinator_generation, thread_id)
            lease = self.store.read(db, "device", device_id)
            if not lease or lease.get("token") != token or lease.get("generation") != generation:
                raise WorkflowError("Device token/generation is stale")
            if (lease.get("coordinator_owner"), lease.get("coordinator_generation")) != (self.owner, self.coordinator_generation):
                raise WorkflowError("Historical accounting cannot take over an old coordinator lease")
            context = historical_observation_input(self.store, db, device_id)
            native_ref, report_ref = _file_reference(native_path), _file_reference(operator_report)
            observer = _historical_operator(self.store, db, lease, native_ref, report_ref, operator_thread_id)
            probe = _absence_probe(lease, probe_python, known_descendants=observer["known_descendants"])
            observed = datetime.now(timezone.utc)
            receipt = {"id": new_id("device-historical-unknown"), "kind": "device-historical-unknown-wait",
                "owner": self.owner, "coordinator_generation": self.coordinator_generation, "thread_id": thread_id,
                "device_id": device_id, "binding": context["binding"], "probe": probe,
                "native": native_ref, "operator_report": report_ref, "operator_thread_id": operator_thread_id,
                "execution_closure": "unknown", "reason": reason, "observed_at": observed.isoformat(),
                "next_probe_by": min(observed + timedelta(seconds=seconds), observer["fresh_until"]).isoformat(),
                "physical_verified": False, "acceptance_eligible": False, "never_flash": True,
                "recovery_condition": "Historical descendant closure remains UNKNOWN. Refresh passive/native evidence by deadline; any known live execution, native observation change, endpoint or state drift resumes follow/reconciliation. Keep all occupancy, failed history and original restore target; never redispatch/flash/release."}
            return self.store.save_record(db, "device-historical-unknown-wait", receipt["id"], receipt)

    @staticmethod
    def _request_fields(request):
        """Normalize only optional diagnostic data; validate before command intent.

        Recovery deliberately does not fingerprint candidate/profile files here:
        restoring an existing lease must not depend on old source availability.
        """
        if not isinstance(request, dict):
            raise WorkflowError("Device request must be an object")
        request = {"purpose": "acceptance", **request}
        for key in ("device_id", "port", "holder", "batch", "expected_image", "purpose"):
            if not isinstance(request.get(key), str) or not request[key].strip():
                raise WorkflowError("Device request needs nonempty text: " + key)
        if request["purpose"] not in ("acceptance", "diagnostic"):
            raise WorkflowError("Purpose must be acceptance or explicit diagnostic")
        if not isinstance(request.get("identity"), dict) or not request["identity"]:
            raise WorkflowError("Stable hardware identity must be a nonempty object")
        if request["device_id"].startswith("/dev/"):
            raise WorkflowError("Device inventory ID must not be a serial port")
        if request["purpose"] == "diagnostic":
            reason = request.get("diagnostic_reason")
            if not isinstance(reason, str) or not reason.strip():
                raise WorkflowError("Explicit diagnostic_reason text is required")
            request.setdefault("data_conditions", {})
        conditions = request.get("data_conditions", {})
        if not isinstance(conditions, dict):
            raise WorkflowError("data_conditions must be an object")
        if request["purpose"] == "acceptance":
            if conditions.get("mode") not in ("preserve", "migrate", "erase-approved"):
                raise WorkflowError("Explicit preserve/migrate/erase-approved data mode required")
            if not conditions.get("backup") or not conditions.get("rollback"):
                raise WorkflowError("Backup and rollback inputs are required")
            if conditions["mode"] == "erase-approved" and conditions.get("erase_authorized") is not True:
                raise WorkflowError("Data erase requires explicit recorded authorization")
        recovery = request.get("recovery_conditions")
        if (not isinstance(recovery, dict) or not isinstance(recovery.get("final_image"), str) or
                not recovery["final_image"].strip()):
            raise WorkflowError("Recovery conditions require final_image text")
        for key in ("candidate", "profile"):
            ref = request.get(key)
            if (not isinstance(ref, dict) or set(ref) != {"path", "sha256"} or
                    any(not isinstance(ref[field], str) or not ref[field].strip() for field in ("path", "sha256"))):
                raise WorkflowError("Candidate/profile requires exact path and sha256 text")
        resources = request.get("resources", RESOURCES)
        if (not isinstance(resources, dict) or set(resources) != set(RESOURCES) or
                any(type(resources[k]) is not int or resources[k] < RESOURCES[k] for k in RESOURCES) or
                resources["workers"] != 1):
            raise WorkflowError("Device resources must retain one worker and the existing resource minimum")
        return request

    def _validated_request(self, request):
        request = self._request_fields(request)
        request["candidate"] = _reference(request["candidate"])
        request["profile"] = _reference(request["profile"])
        return request

    def _inventory(self, db, request):
        previous = self.store.read(db, "device", request["device_id"])
        if previous and previous["state"] != "released":
            raise WorkflowError(f"Device already {previous['state']}; TTL does not reissue it")
        if previous and previous.get("accepted_release_id"):
            try:
                from .device_accepted_release import verify_receipt
            except ImportError:
                from device_accepted_release import verify_receipt
            verify_receipt(self, db, previous)
        if previous and previous["identity"] != request["identity"]:
            raise WorkflowError("Inventory hardware identity changed; reconcile the inventory")
        for other in self.store.rows(db, "device"):
            if other["device_id"] == request["device_id"]:
                continue
            if other["identity"] == request["identity"]:
                raise WorkflowError("Hardware identity already has a different inventory ID")
            if other["state"] != "released":
                raise WorkflowError("Only one physical device is configured; another inventory lease is active")
        return previous

    def acquire(self, request):
        request = self._validated_request(request)
        if any(key in request for key in ("runtime_data_conditions", "transitioned_at",
                "backup_evidence", "verify_evidence", "diagnostic_recovery_conditions")):
            raise WorkflowError("Runtime data conditions require managed diagnostic promotion")
        with self.store.transaction() as db:
            self._pipeline(db, request)
            previous = self._inventory(db, request)
            operation = self.store.reserve_operation(db, self.owner, self.coordinator_generation,
                                                     request.get("resources", RESOURCES), "device:" + request["device_id"])
            lease = {**request, "state": "held", "generation": previous["generation"] + 1 if previous else 1,
                     "token": new_id("device-token"), "coordinator_owner": self.owner,
                     "coordinator_generation": self.coordinator_generation, "operation_id": operation["id"],
                     "acquired_at": now(), "updated_at": now(), "command": None,
                     "preflight_ok": False, "candidate_verified": False, "restore_ok": False,
                     "attempts": [], "physical_verified": False}
            self.store.put(db, "device", request["device_id"], lease)
            self.store.event(db, "device-acquired", {"device_id": request["device_id"], "generation": lease["generation"],
                **({"control_work_item": request["control_work_item"]} if "control_work_item" in request else {})})
            return lease

    @contextlib.contextmanager
    def _lock(self, device_id):
        name = hashlib.sha256(device_id.encode()).hexdigest() + ".lock"
        with (self.store.runtime_dir / name).open("a+b") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise WorkflowError("Another command is using this device lease") from error
            yield

    def _prepare_recovery(self, db, device_id, token, generation, *, confirmed_stopped, stop_old):
        lease = self.store.read(db, "device", device_id)
        if (not lease or lease.get("token") != token or lease.get("generation") != generation or
                lease.get("state") not in ("held", "recovery")):
            raise WorkflowError("Recovery requires the existing unreleased token/generation")
        current = lease["coordinator_generation"]
        if (self.coordinator_generation < current or
                (self.coordinator_generation == current and self.owner != lease["coordinator_owner"])):
            raise WorkflowError("Recovery coordinator owner/generation is stale")
        if not confirmed_stopped:
            raise WorkflowError("Confirm old executors stopped before recovery commands")
        if lease.get("purpose") == "acceptance" and lease.get("transitioned_at"):
            # Recovery validates the promoted policy structurally, without requiring
            # old candidate or backup files to remain available before cleanup.
            frozen_data = lease["data_conditions"]
            lease = self._request_fields({**lease, "data_conditions": lease.get("runtime_data_conditions")})
            lease["data_conditions"] = frozen_data
        else:
            lease = self._request_fields(lease)
        abandoned = lease.get("command") or {}
        pgid = abandoned.get("pgid")
        if _group_alive(pgid):
            if not stop_old:
                raise WorkflowError("Old process group is still active; stop/reconcile explicitly")
            stamp = abandoned.get("process_stamp")
            if not stamp or _process_stamp(pgid) != stamp:
                raise WorkflowError("Cannot prove old process group identity; reconcile cleanup externally")
            if not _stop_group(pgid):
                raise WorkflowError("Old process group cleanup could not be verified")
        abandoned_id = abandoned.get("attempt")
        if abandoned_id and not self.store.read(db, "device_attempt", abandoned_id):
            self.store.save_record(db, "device_attempt", abandoned_id,
                {"id": abandoned_id, "device_id": device_id, "lease_generation": generation,
                 "batch": lease["batch"], "stage": abandoned.get("stage"), "command": abandoned.get("argv"),
                 "status": "FAIL", "error": "Runner stopped without final evidence; reconciled explicitly",
                 "physical_verified": False, "ended_at": now()})
            lease["attempts"].append(abandoned_id)
        lease.update(state="recovery", command=None, coordinator_owner=self.owner,
                     coordinator_generation=self.coordinator_generation)
        # Reservation, token, lease generation and operation are deliberately retained.
        return lease

    @staticmethod
    def _report(lease, stage, report, *, recovery=False):
        if isinstance(report, dict) and report.get("test_only"):
            raise WorkflowError("Test-only reports cannot serve as device evidence")
        if not isinstance(report, dict) or report.get("status") not in ("PASS", "pass"):
            raise WorkflowError("A successful, explicit command report is required")
        if report.get("device_identity") != lease["identity"]:
            raise WorkflowError("Hardware identity mismatch; recovery required")
        if (lease.get("purpose") == "acceptance" and not recovery and
                (lease.get("candidate_identity_kind") != "product-candidate" or
                 not lease.get("candidate_manifest_sha256") or
                 report.get("identity_kind") != "product-candidate" or
                 report.get("candidate_manifest_sha256") != lease["candidate_manifest_sha256"] or
                 report.get("artifact_sha256") != lease.get("candidate_artifact_sha256"))):
            raise WorkflowError("Acceptance report is not bound to the Product Candidate")
        if stage == "preflight":
            if lease.get("recovery_preflight"):
                for key in ("bootloader_identity", "partition_table_sha256", "backup_sha256", "readback_sha256"):
                    if not report.get(key):
                        raise WorkflowError(f"Recovery preflight missing {key}")
                backup = lease.get("backup_evidence") or {}
                verify = lease.get("verify_evidence") or {}
                if (report["backup_sha256"] != backup.get("sha256") or
                        report["readback_sha256"] != verify.get("sha256")):
                    raise WorkflowError("Recovery preflight does not match managed backup/verify")
                lease["preflight_ok"], lease["candidate_verified"] = True, False
                lease["partition_table_sha256"] = report["partition_table_sha256"]
                lease["bootloader_identity"] = report["bootloader_identity"]
                return
            for key in ("data_conditions_checked", "backup_ready", "rollback_ready", "external_port_free"):
                if report.get(key) is not True:
                    raise WorkflowError(f"Preflight missing {key}")
            if not report.get("hello_image") or not report.get("partition_table_sha256"):
                raise WorkflowError("Preflight must record hello and partition identity")
            lease["preflight_ok"] = True
            lease["observed_image"] = report["hello_image"]
            lease["candidate_verified"] = (report["hello_image"] == lease["expected_image"] and
                report.get("deployed_artifact_sha256") == lease["candidate"]["sha256"])
        elif stage == "deploy":
            if (report.get("hello_image") != lease["expected_image"] or
                    report.get("deployed_artifact_sha256") != lease["candidate"]["sha256"]):
                raise WorkflowError("Deployment hello/artifact fingerprint mismatch")
            if report.get("filesystem_action") not in ("preserve", "migrate", "erase-approved"):
                raise WorkflowError("Deployment must record filesystem action; fresh LittleFS is not migration")
            conditions = lease.get("runtime_data_conditions") or lease["data_conditions"]
            if report["filesystem_action"] != conditions.get("mode"):
                raise WorkflowError("Deployment data conditions differ from approved mode")
            lease["candidate_verified"], lease["observed_image"] = True, report["hello_image"]
        elif stage == "restore":
            for key in FINAL_CHECKS:
                if report.get(key) is not True:
                    raise WorkflowError(f"Final state missing {key}")
            if report.get("hello_image") != lease["recovery_conditions"]["final_image"]:
                raise WorkflowError("Final restore image mismatch")
            lease["restore_ok"], lease["final_state"] = True, report
        elif recovery and stage in ("backup", "verify"):
            for key in ("partition_table_sha256", "backup_sha256", "backup_bytes", "readback_sha256"):
                if key not in report:
                    raise WorkflowError(f"Recovery {stage} report missing {key}")
            if report.get("backup_bytes", 0) <= 0:
                raise WorkflowError("Recovery backup must contain a non-empty image")
            if stage == "verify" and report.get("digest_matched") is not True:
                raise WorkflowError("Recovery verify report must record a matching digest")
        elif recovery and stage == "monitor":
            if not report.get("hello_image"):
                raise WorkflowError("Recovery diagnostics require observed hello identity")
            lease["observed_image"] = report["hello_image"]
        elif recovery and stage == "security-monitor":
            # Security-only ROM diagnostics deliberately do not claim a
            # firmware hello or restore.  They record one 20-byte query and
            # retain the lease's UNKNOWN/restore state.
            if report.get("security_bytes") != 20:
                raise WorkflowError("Security monitor requires one 20-byte response")
            followups = ("spi_attach_count", "geometry_count", "rdid_count", "ram_load_count",
                         "stub_load_count", "collector_count", "hello_count", "rtc_rts_count")
            if any(report.get(key) != 0 for key in followups):
                raise WorkflowError("Security monitor report contains a forbidden follow-up")
            if report.get("restore_ok") is not False or report.get("final_settings") != "UNKNOWN":
                raise WorkflowError("Security monitor cannot claim restore or final settings")
        elif report.get("hello_image") != lease["expected_image"]:
            raise WorkflowError("Command hello image mismatch")

    def _command_request(self, db, lease):
        """Validate a fenced promoted lease without rewriting its frozen data."""
        if lease.get("purpose") != "acceptance" or not lease.get("transitioned_at"):
            return self._request_fields(lease)
        if lease.get("historical_execution_unknown"):
            raise WorkflowError("Historical execution remains UNKNOWN; reconcile before commands")
        backup = _managed_read_only_evidence(lease.get("backup_evidence"), kind="backup",
                                            lease=lease, store=self.store, db=db)
        verify = _managed_read_only_evidence(lease.get("verify_evidence"), kind="verify",
                                            lease=lease, store=self.store, db=db)
        if (backup["attempt_id"] == verify["attempt_id"] or backup["path"] == verify["path"] or
                verify.get("backup_sha256") != backup["sha256"] or
                verify.get("backup_bytes") != backup["bytes"] or
                verify["bytes"] != backup["bytes"] or verify["sha256"] != backup["sha256"]):
            raise WorkflowError("Promoted commands require matching independent backup and readback")
        conditions = lease.get("runtime_data_conditions")
        if not isinstance(conditions, dict):
            raise WorkflowError("Promoted commands require runtime data conditions")
        validated = self._request_fields({**lease, "data_conditions": conditions})
        if conditions["backup"] != backup["sha256"] or conditions.get("readback") != verify["sha256"]:
            raise WorkflowError("Runtime data conditions must bind backup and independent readback evidence")
        if conditions["rollback"] != backup["sha256"]:
            raise WorkflowError("Runtime rollback must bind the verified current backup")
        if (lease["data_conditions"].get("mode") == "preserve-current-user-data" and
                conditions["mode"] != "preserve"):
            raise WorkflowError("Frozen current user data must remain preserved")
        if conditions["mode"] == "migrate":
            migration = conditions.get("migration_manifest")
            if not isinstance(migration, dict):
                raise WorkflowError("Migration requires an immutable migration manifest")
            _reference(migration)
        # _pipeline and immutable attempts must still see the exact frozen batch data.
        return {**validated, "data_conditions": lease["data_conditions"]}

    def run(self, device_id, token, generation, command, *, stage, report_path, timeout=None,
            port_check=_port_blocker, recovery=False, confirmed_stopped=False, stop_old=False):
        """Execute one fenced command; recovery retains occupancy and permits only cleanup/reads.

        Recovery requires explicit old-executor reconciliation. A successful restore
        creates immutable evidence; recover() consumes that attempt before release.
        """
        if recovery and stage not in ("restore", "monitor", "security-monitor", "backup", "verify"):
            raise WorkflowError("Recovery commands only allow restore, backup, verify, or diagnostic monitor")
        if stage == "security-monitor" and not recovery:
            raise WorkflowError("Security monitor requires the existing recovery lease")
        if (confirmed_stopped or stop_old) and not recovery:
            raise WorkflowError("Old-executor reconciliation options require --recovery")
        if timeout is not None and timeout <= 0:
            raise WorkflowError("Timeout must be positive")
        if (stage not in STAGES or not isinstance(command, (list, tuple)) or not command or
                any(not isinstance(arg, str) or not arg or "\0" in arg for arg in command)):
            raise WorkflowError("Explicit stage and nonempty command argv text are required")
        report_path = Path(report_path).resolve()
        if report_path.exists():
            raise WorkflowError("Report path must be new for every attempt")
        with self._lock(device_id):
            with self.store.transaction() as db:
                if recovery:
                    lease = self._prepare_recovery(db, device_id, token, generation,
                                                   confirmed_stopped=confirmed_stopped, stop_old=stop_old)
                else:
                    lease = self._command_request(db, self._lease(db, device_id, token, generation))
                    if lease["command"]:
                        raise WorkflowError("Unreconciled prior command; recover before continuing")
                    self._pipeline(db, lease)
                    if lease["purpose"] == "diagnostic" and stage in ("test", "manual"):
                        raise WorkflowError("Diagnostic leases cannot perform acceptance tests or manual acceptance")
                    if stage != "preflight" and not lease["preflight_ok"]:
                        raise WorkflowError("Preflight report is required")
                    if stage in ("test", "screenshot", "manual") and not lease["candidate_verified"]:
                        raise WorkflowError("Candidate deployment/hello has not been verified")
                    _reference(lease["candidate"])
                    _reference(lease["profile"])
                attempt_id = new_id("device-attempt")
                lease["command"] = {"attempt": attempt_id, "manager_pid": os.getpid(), "pgid": None,
                                    "stage": stage, "recovery": recovery, "argv": list(command), "started_at": now(),
                                    "manager_stamp": _process_stamp(os.getpid())}
                lease["restore_ok"] = False
                lease["updated_at"] = now()
                self.store.put(db, "device", device_id, lease)
            result = {"id": attempt_id, "device_id": device_id, "lease_generation": generation,
                      "coordinator_generation": self.coordinator_generation, "batch": lease["batch"],
                      "expected_image": lease["expected_image"], "candidate": lease["candidate"],
                      "candidate_identity_kind": lease.get("candidate_identity_kind"),
                      "candidate_manifest_sha256": lease.get("candidate_manifest_sha256"),
                      "candidate_artifact_sha256": lease.get("candidate_artifact_sha256"),
                      "profile": lease["profile"], "data_conditions": lease["data_conditions"],
                      "purpose": lease["purpose"], "recovery": recovery,
                      "acceptance_eligible": lease["purpose"] == "acceptance" and not recovery,
                      "stage": stage, "command": list(command), "started_at": now(),
                      "physical_verified": False, "status": "FAIL", "report_path": str(report_path)}
            process, cleanup_ok = None, True
            gate = self.store.runtime_dir / (attempt_id + ".gate")
            try:
                blocker = port_check(lease["port"])
                if blocker:
                    raise WorkflowError(blocker)
                env = {**os.environ, "ESPOCKET_DEVICE_ROOT": str(self.store.root),
                       "ESPOCKET_DEVICE_ID": device_id, "ESPOCKET_DEVICE_TOKEN": token,
                       "ESPOCKET_DEVICE_GENERATION": str(generation),
                       "ESPOCKET_DEVICE_PORT": lease["port"],
                       "ESPOCKET_DEVICE_IDENTITY": json.dumps(lease["identity"]),
                       "ESPOCKET_DEVICE_IDENTITY_KIND": lease.get("candidate_identity_kind", "product-candidate"),
                       "ESPOCKET_DEVICE_MANIFEST_PATH": lease.get("candidate_manifest_path", ""),
                       "ESPOCKET_DEVICE_MANIFEST_SHA256": lease.get("candidate_manifest_sha256", ""),
                       "ESPOCKET_DEVICE_ARTIFACT_SHA256": lease.get("candidate_artifact_sha256", ""),
                       "ESPOCKET_DEVICE_REPORT": str(report_path)}
                process = subprocess.Popen([sys.executable, "-c", _GATE, str(gate), *command],
                                           env=env, start_new_session=True)
                with self.store.transaction() as db:
                    current = self._lease(db, device_id, token, generation, recovery=recovery)
                    current["command"]["pgid"] = process.pid
                    current["command"]["process_stamp"] = _process_stamp(process.pid)
                    self.store.put(db, "device", device_id, current)
                gate.touch(exist_ok=False)
                deadline = time.monotonic() + timeout if timeout else None
                while process.poll() is None:
                    with self.store.transaction() as db:
                        self._lease(db, device_id, token, generation, recovery=recovery)
                    if deadline and time.monotonic() >= deadline:
                        raise WorkflowError("Command timed out; explicit recovery required")
                    time.sleep(.05)
                result["returncode"] = process.returncode
                if _group_alive(process.pid):
                    raise WorkflowError("Command left descendants running; explicit recovery required")
                if process.returncode:
                    raise WorkflowError(f"Command failed with exit {process.returncode}")
                content = report_path.read_bytes()
                report = json.loads(content)
                self._report(lease, stage, report, recovery=recovery)
                result.update(status="RECORDED", report=report,
                              report_sha256=hashlib.sha256(content).hexdigest())
            except BaseException as error:
                result["error"] = f"{type(error).__name__}: {error}"
                if process:
                    cleanup_ok = _stop_group(process.pid)
                    with contextlib.suppress(subprocess.TimeoutExpired):
                        process.wait(timeout=1)
                if not isinstance(error, Exception) and not isinstance(error, KeyboardInterrupt):
                    raise
            finally:
                gate.unlink(missing_ok=True)
                result.update(ended_at=now(), process_group=process.pid if process else None, cleanup_ok=cleanup_ok)
                if not cleanup_ok:
                    result.update(status="FAIL", error="Process cleanup could not be verified")
                with self.store.transaction() as db:
                    # Immutable failure evidence survives coordinator takeover. A stale
                    # executor cannot mutate or free the resource owned by its successor.
                    reference = self.store.save_record(db, "device_attempt", attempt_id, result)
                    try:
                        current = self._lease(db, device_id, token, generation, recovery=recovery)
                    except WorkflowError:
                        pass
                    else:
                        if result["status"] == "RECORDED":
                            for key in ("preflight_ok", "candidate_verified", "observed_image", "restore_ok", "final_state"):
                                if key in lease:
                                    current[key] = lease[key]
                            current["command"] = None
                        else:
                            current.update(state="recovery", recovery_reason=result.get("error"))
                        current["attempts"].append(attempt_id)
                        current["updated_at"] = now()
                        self.store.put(db, "device", device_id, current)
                        self.store.event(db, "device-command-ended", {"device_id": device_id, "attempt": attempt_id,
                                                                       "status": result["status"]})
            return reference

    def _save_closure(self, db, lease, restore_attempt):
        """Both legal finalizers retain the same per-generation provenance."""
        try:
            from . import integration
        except ImportError:
            import integration
        operation = self.store.read(db, "operation", lease["operation_id"])
        if (lease.get("state") != "released" or lease.get("command") or not lease.get("restore_ok")
                or lease.get("historical_execution_unknown") or not operation or operation.get("status") != "released"):
            raise WorkflowError("Finalized lease closure is unproven or UNKNOWN")
        attempts = {key: integration.immutable(self.store, db, "device_attempt", key)
                    for key in lease["attempts"]}
        identifier = closure_id(lease["device_id"], lease["generation"])
        return self.store.save_record(db, "device-closure", identifier,
            {"id": identifier, "lease": lease, "operation": operation, "restore_attempt": restore_attempt,
             "attempts": {key: value["record_sha256"] for key, value in attempts.items()},
             "physical_verified": False})

    def release(self, device_id, token, generation):
        with self._lock(device_id), self.store.transaction() as db:
            lease = self._lease(db, device_id, token, generation)
            if lease["command"] or not lease["restore_ok"] or lease.get("historical_execution_unknown"):
                raise WorkflowError("Verified final restore and no active command or UNKNOWN history are required")
            try:
                from . import integration
            except ImportError:
                import integration
            attempts = {key: integration.immutable(self.store, db, "device_attempt", key)
                        for key in lease["attempts"]}
            final = attempts.get(lease["attempts"][-1]) if lease["attempts"] else None
            if (not final or final.get("stage") != "restore" or final.get("status") != "RECORDED"
                    or final.get("returncode") != 0 or final.get("cleanup_ok") is not True
                    or final.get("device_id") != device_id or final.get("lease_generation") != generation
                    or final.get("coordinator_generation") != self.coordinator_generation
                    or final.get("report") != lease.get("final_state")):
                raise WorkflowError("Final managed restore attempt is required before release")
            content = Path(final["report_path"]).read_bytes()
            if hashlib.sha256(content).hexdigest() != final.get("report_sha256") or json.loads(content) != final["report"]:
                raise WorkflowError("Final managed restore report changed before release")
            self._report(lease, "restore", final["report"])
            lease.update(state="released", released_at=now(), updated_at=now())
            self.store.finish_operation(db, lease["operation_id"], {"status": "released"})
            self._save_closure(db, lease, final["id"])
            self.store.put(db, "device", device_id, lease)
            self.store.event(db, "device-released", {"device_id": device_id, "generation": generation})
            return lease

    def transition_to_acceptance(self, device_id, token, generation, request, *, backup, verify):
        """Upgrade one diagnostic recovery lease into acceptance in place.

        This is deliberately separate from ``recover``: recovery consumes a
        restore attempt and releases the reservation, while this transition
        retains the same token and lease generation for the production run.
        It is valid only after managed, independent read-only backup/verify
        evidence and an explicit old-process cleanup have been recorded.
        """
        try:
            from . import integration
        except ImportError:
            import integration
        with self._lock(device_id), self.store.transaction() as db:
            lease = self._lease(db, device_id, token, generation, recovery=True)
            if lease.get("purpose") != "diagnostic":
                raise WorkflowError("Only a diagnostic lease can transition to acceptance")
            if lease.get("command"):
                raise WorkflowError("Recovery command is still active; reconcile it first")
            if lease.get("coordinator_owner") != self.owner or lease.get("coordinator_generation") != self.coordinator_generation:
                raise WorkflowError("Recovery lease belongs to another coordinator")
            backup = _managed_read_only_evidence(backup, kind="backup", lease=lease, store=self.store, db=db)
            verify = _managed_read_only_evidence(verify, kind="verify", lease=lease, store=self.store, db=db)
            if verify.get("backup_sha256") != backup["sha256"]:
                raise WorkflowError("Independent verify evidence does not match the backup")
            if verify.get("backup_bytes") != backup["bytes"]:
                raise WorkflowError("Independent verify evidence covers a different backup size")
            if verify["bytes"] != backup["bytes"]:
                raise WorkflowError("Independent readback covers a different backup size")
            if verify["sha256"] != backup["sha256"]:
                raise WorkflowError("Independent readback fingerprint does not match the backup")
            if not isinstance(request, dict) or request.get("purpose") != "acceptance":
                raise WorkflowError("An explicit acceptance request is required")
            for key in ("device_id", "identity", "port", "holder", "batch", "build_id",
                        "candidate", "profile", "expected_image", "data_conditions",
                        "recovery_conditions", "partition"):
                _required(request, key)
            for key in ("device_id", "identity", "port", "holder"):
                if request[key] != lease[key]:
                    raise WorkflowError(f"Acceptance {key} differs from the diagnostic lease")
            runtime_conditions = request.get("runtime_data_conditions")
            if not isinstance(runtime_conditions, dict) or runtime_conditions.get("mode") not in ("preserve", "migrate", "erase-approved"):
                raise WorkflowError("Runtime data conditions must explicitly preserve, migrate, or erase-approved")
            if runtime_conditions.get("mode") == "erase-approved" and runtime_conditions.get("erase_authorized") is not True:
                raise WorkflowError("Data erase requires explicit recorded authorization")
            if runtime_conditions.get("backup") != backup["sha256"] or runtime_conditions.get("readback") != verify["sha256"]:
                raise WorkflowError("Runtime data conditions must bind backup and independent readback evidence")
            if runtime_conditions.get("mode") == "migrate":
                migration = runtime_conditions.get("migration_manifest")
                if not isinstance(migration, dict):
                    raise WorkflowError("Migration requires an immutable migration manifest")
                runtime_conditions = {**runtime_conditions, "migration_manifest": _reference(migration)}
            self._request_fields({**request, "data_conditions": runtime_conditions})
            if runtime_conditions["rollback"] != backup["sha256"]:
                raise WorkflowError("Runtime rollback must bind the verified current backup")
            if (request["data_conditions"].get("mode") == "preserve-current-user-data" and
                    runtime_conditions["mode"] != "preserve"):
                raise WorkflowError("Frozen current user data must remain preserved")
            if not request["recovery_conditions"].get("final_image"):
                raise WorkflowError("Acceptance recovery conditions require the candidate final image")
            request = {**request, "candidate": _reference(request["candidate"]),
                       "profile": _reference(request["profile"])}
            self._pipeline(db, request)
            # The frozen batch is authoritative. Diagnostic leases may carry
            # placeholders and are intentionally replaced only after the
            # immutable production pipeline has accepted this exact batch.
            frozen_batch = integration.immutable(self.store, db, "batch", request["batch"])
            lease.update({"state": "held", "purpose": "acceptance", "build_id": request["build_id"],
                          "batch": request["batch"], "candidate": request["candidate"],
                          "candidate_identity_kind": request.get("candidate_identity_kind"),
                          "candidate_manifest_path": request.get("candidate_manifest_path"),
                          "candidate_manifest_sha256": request.get("candidate_manifest_sha256"),
                          "candidate_artifact_sha256": request.get("candidate_artifact_sha256"),
                          "profile": request["profile"], "expected_image": request["expected_image"],
                          "partition": request["partition"], "data_conditions": frozen_batch["data"],
                          "diagnostic_recovery_conditions": lease.get("recovery_conditions"),
                          "recovery_conditions": request["recovery_conditions"],
                          "backup_evidence": backup,
                          "verify_evidence": verify, "transitioned_at": now(),
                          "runtime_data_conditions": runtime_conditions,
                          "updated_at": now(), "preflight_ok": False,
                          "candidate_verified": False, "recovery_preflight": True, "restore_ok": False})
            self.store.put(db, "device", device_id, lease)
            self.store.event(db, "device-transitioned-to-acceptance", {
                "device_id": device_id, "generation": generation,
                "backup_sha256": backup["sha256"], "verify_sha256": verify["sha256"]})
            return lease

    # Short CLI/task-package spelling retained as an explicit alias.
    promote_recovery = transition_to_acceptance

    def recover(self, device_id, report=None, *, attempt_id=None):
        """Consume an immutable managed recovery-restore attempt and release once.

        A hand-authored PASS/cleanup declaration cannot replace command execution.
        Optional report bytes must equal the recorded managed output exactly.
        """
        try:
            from . import integration
        except ImportError:
            import integration
        with self._lock(device_id), self.store.transaction() as db:
            lease = self.store.read(db, "device", device_id)
            if not lease or lease["state"] != "recovery":
                raise WorkflowError("A recovery lease and managed restore attempt are required")
            if (lease["coordinator_owner"], lease["coordinator_generation"]) != (self.owner, self.coordinator_generation):
                raise WorkflowError("Recovery coordinator owner/generation is stale")
            if lease.get("historical_execution_unknown"):
                raise WorkflowError("Historical execution remains UNKNOWN; reconcile before finalization")
            if lease.get("command"):
                raise WorkflowError("Old or failed command remains; run managed recovery restore first")
            if not attempt_id:
                raise WorkflowError("An immutable managed recovery restore --attempt is required")
            attempt = integration.immutable(self.store, db, "device_attempt", attempt_id)
            if (attempt_id not in lease["attempts"] or attempt.get("device_id") != device_id or
                    attempt.get("lease_generation") != lease["generation"] or
                    attempt.get("coordinator_generation") != self.coordinator_generation or
                    attempt.get("status") != "RECORDED" or attempt.get("stage") != "restore" or
                    attempt.get("recovery") is not True or attempt.get("cleanup_ok") is not True):
                raise WorkflowError("A successful managed recovery restore attempt for this lease is required")
            # Later monitor/failure/condition changes invalidate the older restore.
            if lease["attempts"][-1] != attempt_id or not lease.get("restore_ok"):
                raise WorkflowError("Restore attempt is no longer the final verified device state")
            path = Path(attempt["report_path"])
            content = path.read_bytes()
            if hashlib.sha256(content).hexdigest() != attempt.get("report_sha256"):
                raise WorkflowError("Managed restore report changed or lacks its fingerprint")
            recorded = json.loads(content)
            if recorded != attempt.get("report") or (report is not None and report != recorded):
                raise WorkflowError("Restore report differs from the managed command output")
            self._report(lease, "restore", recorded, recovery=True)
            recovery_id = new_id("device-recovery")
            self.store.save_record(db, "device_attempt", recovery_id,
                {"id": recovery_id, "device_id": device_id, "lease_generation": lease["generation"],
                 "batch": lease["batch"], "stage": "recovery", "status": "RECORDED",
                 "restore_attempt": attempt_id, "report": recorded, "at": now(), "physical_verified": False})
            lease.update(state="released", command=None, released_at=now(), updated_at=now())
            lease["attempts"].append(recovery_id)
            self.store.finish_operation(db, lease["operation_id"], {"status": "recovered", "restore_attempt": attempt_id})
            self._save_closure(db, lease, attempt_id)
            self.store.put(db, "device", device_id, lease)
            self.store.event(db, "device-recovered", {"device_id": device_id, "attempt": recovery_id})
            return lease


# Candidate only. Production admission is unchanged until a separate review/GO.
_BACKUP_PORT_CANDIDATE_ENABLED = False


def _candidate_backup_port(lease, command, port, observation, token, generation, *, clock=time.time):
    """Pure candidate check; caller must already pass the original lease/process fences.

    Does not enumerate, open, amend lease.port or persist an observation. Freshness
    must be obtained by a future authorized Device Operator, not this candidate.
    """
    if not _BACKUP_PORT_CANDIDATE_ENABLED:
        raise WorkflowError("Fresh-port backup candidate is disabled")
    if command.get("recovery") is not True or command.get("stage") not in ("backup", "verify"):
        raise WorkflowError("Fresh-port candidate only permits recovery backup/verify")
    if not isinstance(observation, dict):
        raise WorkflowError("Missing fresh bound port observation")
    expected = {"device_id": lease["device_id"], "identity": lease["identity"],
                "generation": generation, "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                "operation_id": lease["operation_id"], "pgid": command.get("pgid"), "port": port}
    if any(observation.get(k) != v for k, v in expected.items()):
        raise WorkflowError("Fresh port observation binding differs")
    observed = observation.get("observed_at_epoch")
    if (type(observed) not in (int, float) or not 0 <= clock()-observed <= 60
            or observation.get("provider") != "reviewed-passive-inventory"
            or observation.get("unique_identity_match") is not True):
        raise WorkflowError("Fresh port observation stale, future or unproven")
    return True


def require_managed(port, *, expected_image=None, device_id=None, profile=None, stages=None, recovery_allowed=False, candidate_observation=None,
                    screenshot_candidate=None):
    """Fail closed before serial/esptool access; usable from existing USB CLIs."""
    try:
        root = os.environ["ESPOCKET_DEVICE_ROOT"]
        inventory = os.environ["ESPOCKET_DEVICE_ID"]
        token = os.environ["ESPOCKET_DEVICE_TOKEN"]
        generation = int(os.environ["ESPOCKET_DEVICE_GENERATION"])
    except (KeyError, ValueError) as error:
        raise WorkflowError("Use scripts/agents/device.py with an active managed device lease") from error
    store = Store(root)
    with store.transaction() as db:
        lease = store.read(db, "device", inventory)
        if not lease:
            raise WorkflowError("Device lease does not exist")
        manager = DeviceManager(store, lease["coordinator_owner"], lease["coordinator_generation"])
        command = lease.get("command") or {}
        recovery = command.get("recovery") is True
        if recovery and (not recovery_allowed or command.get("stage") not in ("restore", "backup", "verify", "monitor", "security-monitor")):
            raise WorkflowError("This serial entry point is not explicitly allowed during recovery")
        manager._lease(db, inventory, token, generation, recovery=recovery)
        if not command.get("pgid") or os.getpgrp() != command["pgid"]:
            raise WorkflowError("Serial access must run inside the managed process group")
        if stages and command.get("stage") not in stages:
            raise WorkflowError("This serial entry point is not allowed in the managed command stage")
        if lease["purpose"] == "diagnostic" and command.get("stage") in ("test", "manual"):
            raise WorkflowError("Diagnostic leases cannot perform acceptance tests or manual acceptance")
        if device_id and device_id != inventory:
            raise WorkflowError("Port/inventory identity differs from the device lease")
        if port != lease["port"]:
            _candidate_backup_port(lease, command, port, candidate_observation, token, generation)
        target_image = lease["recovery_conditions"]["final_image"] if recovery else lease["expected_image"]
        if expected_image and expected_image != target_image:
            raise WorkflowError("Expected image differs from the frozen lease")
        if not recovery:
            _reference(lease["candidate"])
            _reference(lease["profile"])
        if profile and Path(profile).resolve() != Path(lease["profile"]["path"]):
            raise WorkflowError("Profile differs from the frozen lease")
        if screenshot_candidate is not None:
            if (recovery or command.get("stage") != "screenshot" or lease["purpose"] != "acceptance"
                    or not lease.get("candidate_verified")):
                raise WorkflowError("Screenshot requires a verified acceptance deployment")
            try:
                from . import integration
            except ImportError:
                import integration
            build = integration.immutable(store, db, "build", _required(lease, "build_id"))
            if build.get("candidate") != screenshot_candidate:
                raise WorkflowError("Screenshot candidate differs from the immutable build for this lease")
        # Different scripts inside one managed command can also race. Retain a
        # second connection lock until process exit; repeated checks in the same
        # thread (reset helper / report publishing) reuse their own lock.
        key = (os.getpid(), threading.get_ident(), str(store.root), inventory)
        if key not in _CONNECTIONS:
            path = store.runtime_dir / ("connection-" + hashlib.sha256(inventory.encode()).hexdigest() + ".lock")
            stream = path.open("a+b")
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                stream.close()
                raise WorkflowError("Another script already holds the managed serial connection") from error
            _CONNECTIONS[key] = stream
        return lease



def publish_managed_report(report, *, port, expected_image=None, device_id=None, profile=None):
    """Bridge a native report only when its image identity is explicit."""
    lease = require_managed(port, expected_image=expected_image, device_id=device_id, profile=profile)
    identity = report.get("identity") or {}
    if lease.get("purpose") == "acceptance":
        if (not isinstance(report, dict) or report.get("identity_kind") != "product-candidate" or
                report.get("candidate_manifest_sha256") != lease.get("candidate_manifest_sha256") or
                report.get("artifact_sha256") != lease.get("candidate_artifact_sha256")):
            raise WorkflowError("Managed report requires the exact Product Candidate identity")
    elif not isinstance(report, dict):
        raise WorkflowError("Managed report must be an object")
    identity_kind = report.get("identity_kind")
    manifest_sha256 = report.get("candidate_manifest_sha256")
    wrapped = {"status": report.get("status"), "identity_kind": identity_kind,
               "candidate_manifest_sha256": manifest_sha256,
               "artifact_sha256": report.get("artifact_sha256"),
               "hello_image": identity.get("image_identity"),
               "device_identity": lease["identity"], "device_identity_source": "operator-inventory",
               "physical_verified": False, "native_report": report}
    path = Path(os.environ["ESPOCKET_DEVICE_REPORT"])
    with path.open("x") as stream:
        json.dump(wrapped, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--owner")
    parser.add_argument("--coordinator-generation", type=int)
    sub = parser.add_subparsers(dest="action", required=True)
    acquire = sub.add_parser("acquire")
    acquire.add_argument("--request", type=Path, required=True)
    for action in ("run", "release"):
        item = sub.add_parser(action)
        item.add_argument("--device-id", required=True)
        item.add_argument("--token", required=True)
        item.add_argument("--generation", type=int, required=True)
        if action == "run":
            item.add_argument("--stage", choices=STAGES, required=True)
            item.add_argument("--report", type=Path, required=True)
            item.add_argument("--timeout", type=float)
            item.add_argument("--recovery", action="store_true", help="Retain lease/operation and run only restore or diagnostic monitor")
            item.add_argument("--confirmed-stopped", action="store_true", help="Confirm old executors stopped before managed recovery")
            item.add_argument("--stop-old-processes", action="store_true", help="Explicitly stop the identity-checked old process group before recovery")
            item.add_argument("command", nargs=argparse.REMAINDER)
    wait = sub.add_parser("external-wait", help="Record bounded passive absence; retain all recovery occupancy")
    wait.add_argument("--device-id", required=True)
    wait.add_argument("--token", required=True)
    wait.add_argument("--generation", type=int, required=True)
    wait.add_argument("--thread-id", required=True)
    wait.add_argument("--seconds", type=int, default=600)
    wait.add_argument("--probe-python", default=sys.executable, help="Absolute Python with pyserial; import/probe errors deny waiting")
    unknown = sub.add_parser("historical-unknown-wait", help="Explicitly account for unknown historical execution; never prove cleanup")
    unknown.add_argument("--device-id", required=True)
    unknown.add_argument("--token", required=True)
    unknown.add_argument("--generation", type=int, required=True)
    unknown.add_argument("--thread-id", required=True)
    unknown.add_argument("--native", type=Path, required=True)
    unknown.add_argument("--operator-report", type=Path, required=True)
    unknown.add_argument("--operator-thread-id", required=True)
    unknown.add_argument("--reason", required=True)
    unknown.add_argument("--seconds", type=int, default=300)
    unknown.add_argument("--probe-python", default=sys.executable)
    for action in ("accepted-release-input", "accepted-release"):
        item = sub.add_parser(action, help="Explicit user-accepted restoration; historical UNKNOWN retained")
        item.add_argument("--device-id", required=True)
        item.add_argument("--token", required=True)
        item.add_argument("--generation", type=int, required=True)
        item.add_argument("--thread-id", required=True)
        item.add_argument("--operator-thread-id", required=True)
        item.add_argument("--probe-python", default=sys.executable)
        if action == "accepted-release":
            item.add_argument("--request", type=Path, required=True)
            item.add_argument("--native", type=Path, required=True)
            item.add_argument("--operator-report", type=Path, required=True)
    recover = sub.add_parser("recover")
    recover.add_argument("--device-id", required=True)
    recover.add_argument("--attempt", required=True, help="Successful immutable attempt from the managed recovery command")
    recover.add_argument("--report", type=Path, help="Optional exact copy of that managed restore report; cannot replace execution")
    promote = sub.add_parser("promote", help="Upgrade a diagnostic recovery lease to acceptance after managed backup/verify")
    promote.add_argument("--device-id", required=True)
    promote.add_argument("--token", required=True)
    promote.add_argument("--generation", type=int, required=True)
    promote.add_argument("--request", type=Path, required=True)
    promote.add_argument("--backup", type=Path, required=True)
    promote.add_argument("--verify", type=Path, required=True)
    sub.add_parser("status")
    args = parser.parse_args(argv)
    try:
        store = Store(args.root)
        if args.action == "status":
            print(json.dumps(device_status(store), ensure_ascii=False, indent=2))
            return 0
        if not args.owner or args.coordinator_generation is None:
            raise WorkflowError("Current --owner and --coordinator-generation are required")
        manager = DeviceManager(store, args.owner, args.coordinator_generation)
        if args.action == "acquire":
            result = manager.acquire(json.loads(args.request.read_text()))
        elif args.action == "external-wait":
            result = manager.external_wait(args.device_id, args.token, args.generation, args.thread_id,
                                           seconds=args.seconds, probe_python=args.probe_python)
        elif args.action == "historical-unknown-wait":
            result = manager.historical_unknown_wait(args.device_id, args.token, args.generation, args.thread_id,
                native_path=args.native, operator_report=args.operator_report, operator_thread_id=args.operator_thread_id,
                reason=args.reason, seconds=args.seconds, probe_python=args.probe_python)
        elif args.action in ("accepted-release-input", "accepted-release"):
            try:
                from . import device_accepted_release
            except ImportError:
                import device_accepted_release
            arguments = (manager, args.device_id, args.token, args.generation,
                         args.thread_id, args.operator_thread_id)
            if args.action == "accepted-release-input":
                result = device_accepted_release.collect(*arguments, probe_python=args.probe_python)
            else:
                result = device_accepted_release.release(*arguments, request_path=args.request,
                    native_path=args.native, operator_report=args.operator_report, probe_python=args.probe_python)
        elif args.action == "recover":
            result = manager.recover(args.device_id, json.loads(args.report.read_text()) if args.report else None,
                                     attempt_id=args.attempt)
        elif args.action == "promote":
            result = manager.transition_to_acceptance(
                args.device_id, args.token, args.generation,
                json.loads(args.request.read_text()),
                backup=json.loads(args.backup.read_text()), verify=json.loads(args.verify.read_text()))
        elif args.action == "release":
            result = manager.release(args.device_id, args.token, args.generation)
        else:
            command = args.command[1:] if args.command[:1] == ["--"] else args.command
            result = manager.run(args.device_id, args.token, args.generation, command,
                                 stage=args.stage, report_path=args.report, timeout=args.timeout, recovery=args.recovery,
                                 confirmed_stopped=args.confirmed_stopped, stop_old=args.stop_old_processes)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result.get("status") == "FAIL" else 0
    except (WorkflowError, OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
