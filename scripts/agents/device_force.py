"""Explicit one-shot risk override; never an ordinary recovery or cleanup proof."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

try:
    from . import device
    from .state import WorkflowError, canonical_json, now
except ImportError:
    import device
    from state import WorkflowError, canonical_json, now


def digest(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def observe(interpreter):
    """Enumerate USB without opening a serial endpoint or sending a signal."""
    executable = Path(interpreter)
    if not executable.is_absolute() or not executable.is_file():
        raise WorkflowError("Absolute available probe Python required")
    try:
        result = subprocess.run([str(executable), "-B", "-c", device._PORT_ENUMERATION],
                                capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise WorkflowError("USB observation unavailable") from error
    if result.returncode or result.stderr.strip():
        raise WorkflowError("USB observation failed")
    ports = json.loads(result.stdout)
    if not isinstance(ports, list) or any(not isinstance(port, dict) for port in ports):
        raise WorkflowError("USB observation invalid")
    return {"observed_at": now(), "python": str(executable),
            "python_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
            "argv": result.args, "stdout": result.stdout, "ports": ports}


def force_prepare(manager, device_id, token, generation, *, authorization, request, reason,
                  probe_python):
    """Consume authorization and retain occupancy while explicitly overriding UNKNOWN history."""
    if not isinstance(reason, str) or not reason.strip():
        raise WorkflowError("Independent force reason required")
    auth_input = Path(authorization)
    auth_path = auth_input.resolve()
    if auth_input.is_symlink() or not auth_path.is_file():
        raise WorkflowError("Independent authorization file required")
    auth_bytes = auth_path.read_bytes()
    auth = json.loads(auth_bytes)
    required = {"purpose", "port", "identity", "batch", "build_id", "candidate", "profile",
                "data_conditions", "expected_image", "recovery_conditions", "partition", "runtime_data_conditions"}
    if set(request) != required or request["purpose"] != "acceptance":
        raise WorkflowError("Exact acceptance force request required")
    request = dict(request)
    request["candidate"] = device._reference(request["candidate"])
    request["profile"] = device._reference(request["profile"])
    if request["recovery_conditions"].get("final_image") != request["expected_image"]:
        raise WorkflowError("Force restore target must match accepted candidate")
    with manager._lock(device_id), manager.store.transaction() as db:
        store = manager.store
        coordinator = manager._coordinator(db)
        if coordinator.get("stopping"):
            raise WorkflowError("Coordinator stopped new commands")
        lease = store.read(db, "device", device_id)
        if (not lease or lease.get("state") not in ("held", "recovery") or
                lease.get("token") != token or lease.get("generation") != generation or
                lease.get("coordinator_owner") != manager.owner or
                lease.get("coordinator_generation") != manager.coordinator_generation):
            raise WorkflowError("Existing device owner/token/generation fence failed")
        operation = store.read(db, "operation", lease["operation_id"])
        if (not operation or operation.get("status") != "active" or
                operation.get("owner") != manager.owner or
                operation.get("coordinator_generation") != manager.coordinator_generation):
            raise WorkflowError("Original active operation fence failed")
        expected = {"force_authorized": True, "one_shot": True,
                    "coordinator_owner": manager.owner,
                    "coordinator_generation": manager.coordinator_generation,
                    "device_id": device_id, "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                    "lease_generation": generation, "lease_sha256": digest(lease),
                    "request_sha256": digest(request)}
        if any(type(auth.get(key)) is not type(value) or auth.get(key) != value
               for key, value in expected.items()):
            raise WorkflowError("Force authorization binding mismatch")
        auth_id = auth.get("id")
        if not isinstance(auth_id, str) or not auth_id:
            raise WorkflowError("Force authorization ID required")
        if store.read(db, "device-force-override", auth_id):
            raise WorkflowError("One-shot force authorization already consumed")
        expires = datetime.fromisoformat(auth["expires_at"])
        if expires.tzinfo is None or not 0 < (expires - datetime.now(timezone.utc)).total_seconds() <= 300:
            raise WorkflowError("Force authorization expired or exceeds five-minute window")
        source_ref = device._reference(auth["source"])
        source = json.loads(Path(source_ref["path"]).read_text())
        if (source.get("force_authorized") is not True or source.get("received") is not True or
                source.get("instruction_id") != auth_id or not source.get("user_message")):
            raise WorkflowError("Human force authorization receipt required")
        if request["identity"] != lease["identity"]:
            raise WorkflowError("Force cannot replace inventory hardware identity")
        for key in ("partition",):
            if request[key] != lease.get(key):
                raise WorkflowError("Force must preserve existing " + key)
        backup = device._managed_read_only_evidence(lease.get("backup_evidence"), kind="backup",
            lease=lease, store=store, db=db)
        verify = device._managed_read_only_evidence(lease.get("verify_evidence"), kind="verify",
            lease=lease, store=store, db=db)
        runtime = request["runtime_data_conditions"]
        if (runtime.get("mode") not in ("preserve", "migrate") or
                runtime.get("rollback") != (lease.get("runtime_data_conditions") or {}).get("rollback") or
                runtime.get("backup") != backup["sha256"] or runtime.get("readback") != verify["sha256"] or
                verify.get("backup_sha256") != backup["sha256"] or
                verify.get("backup_bytes") != backup["bytes"] or verify["bytes"] != backup["bytes"] or
                verify["sha256"] != backup["sha256"]):
            raise WorkflowError("Runtime data conditions require matching managed backup/readback")
        if runtime["mode"] == "migrate":
            device._reference(runtime.get("migration_manifest"))
        manager._pipeline(db, request)
        observation = observe(probe_python)
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(observation["observed_at"])).total_seconds()
        if not 0 <= age <= 15:
            raise WorkflowError("Fresh USB observation required")
        identity = lease["identity"]
        try:
            vid, pid = int(identity["vid"]), int(identity["pid"])
            serial = identity["usb_serial"]
        except (KeyError, ValueError, TypeError) as error:
            raise WorkflowError("Exact inventory VID/PID/USB serial required") from error
        matches = [port for port in observation["ports"] if
                   (port.get("vid"), port.get("pid"), port.get("serial_number")) == (vid, pid, serial)]
        if (len(matches) != 1 or matches[0].get("device") != request["port"] or
                not serial or not request["port"].startswith("/dev/")):
            raise WorkflowError("Actual USB endpoint does not match inventory and requested port")
        blocker = device._port_blocker(request["port"])
        if blocker:
            raise WorkflowError("Device port busy: " + str(blocker))
        if datetime.now(timezone.utc) >= expires:
            raise WorkflowError("Force authorization expired during validation")
        # save_record uses exclusive file creation. A crash/rollback leaves a
        # fail-closed orphan, so this authorization cannot be replayed later.
        record = store.save_record(db, "device-force-override", auth_id,
            {"id": auth_id, "created_at": now(), "history_status": "UNKNOWN",
             "cleanup_verified": False, "physical_verified": False,
             "superseded_precondition": "Trusted historical execution closure only; UNKNOWN remains unproven",
             "supersession_scope": "This one-shot accepted candidate preparation under explicit human risk override",
             "reason": reason, "authorization": auth, "authorization_path": str(auth_path),
             "authorization_sha256": hashlib.sha256(auth_bytes).hexdigest(),
             "previous_lease": lease, "previous_operation": operation,
             "request": request, "observation": observation})
        updated = {**lease, **request, "state": "held", "command": None,
                   "preflight_ok": False, "candidate_verified": False, "restore_ok": False,
                   "historical_execution_unknown": True, "physical_verified": False,
                   "updated_at": now(), "force_override_id": auth_id}
        store.put(db, "device", device_id, updated)
        store.event(db, "device-force-prepared", {"device_id": device_id, "override": auth_id,
                                                   "operation_id": lease["operation_id"]})
        return {"status": "FORCE_PREPARED", "lease": updated, "override": record}
