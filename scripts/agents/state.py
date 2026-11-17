"""One local transactional execution journal shared by every Git worktree.

Matt Markdown owns requirements and acceptance. This database only owns leases,
resource occupancy, immutable record references, and coordination events.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import uuid

try:
    from . import storage
except ImportError:
    import storage


class WorkflowError(ValueError):
    """An admission or fencing condition was not satisfied."""


CONTROL_TYPES = {"coordinator", "policy", "budget"}


def control_type(key):
    """Return the explicit type assigned to a known control record key."""
    return {"coordinator": "coordinator", "budget": "budget",
            "managed-efforts": "policy", "admission-inputs": "policy"}.get(key)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def primary_root(root):
    """Resolve linked worktrees through the shared Git directory, never CWD."""
    common = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    candidate = common.parent
    if candidate.joinpath(".git").resolve() != common:
        raise WorkflowError("A non-bare primary checkout is required")
    return candidate


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class _TransactionConnection(sqlite3.Connection):
    """Own rollback cleanup for all authorities sharing this journal lock."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rollback_callbacks = []

    def on_rollback(self, callback):
        self.rollback_callbacks.append(callback)


class Store:
    def __init__(self, root):
        self.root = primary_root(root)
        self.runtime_dir = self.root / ".agent-runtime"
        self.runtime_dir.mkdir(exist_ok=True, mode=0o700)
        self.db_path = self.runtime_dir / "state.sqlite3"
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS objects (
                kind TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(kind, id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL,
                kind TEXT NOT NULL, payload TEXT NOT NULL)""")
            # Migrate journals written before control records carried an
            # explicit type.  Only stable keys are used; payload shape is
            # never inspected to guess a type.
            for key, kind in (("coordinator", "coordinator"),
                              ("budget", "budget"),
                              ("managed-efforts", "policy")):
                row = db.execute("SELECT payload FROM objects WHERE kind='control' AND id=?", (key,)).fetchone()
                if row:
                    payload = json.loads(row["payload"])
                    if payload.get("type") != kind:
                        payload["type"] = kind
                        db.execute("UPDATE objects SET payload=? WHERE kind='control' AND id=?",
                                   (canonical_json(payload), key))

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.db_path, timeout=15, isolation_level=None,
                             factory=_TransactionConnection)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException as error:
            # Cleanup must precede rollback: rollback releases the lock and a
            # retry could then adopt the same content-addressed artifact.
            # If SQLite has already committed/ended the transaction, preserve
            # artifacts because the outcome is no longer rollback-capable.
            if db.in_transaction:
                for callback in reversed(db.rollback_callbacks):
                    try:
                        callback()
                    except BaseException as cleanup_error:
                        error.add_note("Rollback cleanup failed: " + repr(cleanup_error))
            elif db.rollback_callbacks:
                error.add_note("Transaction already ended; rollback artifacts retained")
            try:
                db.rollback()
            except BaseException as rollback_error:
                error.add_note("Journal rollback failed: " + repr(rollback_error))
            raise
        finally:
            db.close()

    @staticmethod
    def read(db, kind, key):
        row = db.execute("SELECT payload FROM objects WHERE kind=? AND id=?", (kind, key)).fetchone()
        return json.loads(row["payload"]) if row else None

    @staticmethod
    def rows(db, kind):
        return [json.loads(row["payload"]) for row in db.execute(
            "SELECT payload FROM objects WHERE kind=? ORDER BY id", (kind,))]

    @staticmethod
    def put(db, kind, key, payload):
        if kind == "control":
            expected = control_type(key)
            if expected:
                payload = dict(payload)
                actual = payload.get("type", expected)
                if actual != expected:
                    raise WorkflowError(f"Control record {key} must have type={expected}")
                payload["type"] = expected
            elif payload.get("type") not in CONTROL_TYPES:
                raise WorkflowError("Control records require type=coordinator, policy or budget")
        db.execute("INSERT INTO objects VALUES(?,?,?) ON CONFLICT(kind,id) DO UPDATE SET payload=excluded.payload",
                   (kind, key, canonical_json(payload)))

    @staticmethod
    def event(db, kind, payload):
        db.execute("INSERT INTO events(at,kind,payload) VALUES(?,?,?)", (now(), kind, canonical_json(payload)))

    def get(self, kind, key):
        with self.transaction() as db:
            return self.read(db, kind, key)

    def list(self, kind):
        with self.transaction() as db:
            return self.rows(db, kind)

    def events(self, limit=40):
        with self.transaction() as db:
            return [dict(row, payload=json.loads(row["payload"])) for row in db.execute(
                "SELECT * FROM events ORDER BY seq DESC LIMIT ?", (limit,))]

    def check_coordinator(self, db, owner, generation):
        current = self.read(db, "control", "coordinator")
        if not current or current["owner"] != owner or current["generation"] != generation:
            raise WorkflowError("Coordinator owner/generation is stale; reconcile before takeover")
        return current

    def check_capacity(self, db, resources, *, extra_disk_mb=0):
        budget = self.read(db, "control", "budget")
        if not budget:
            raise WorkflowError("Initialize coordinator and budgets first")
        allowed = {"workers", "cpu", "memory_mb", "disk_mb", "builds", "integration"}
        if not resources or set(resources) - allowed or any(
            type(value) is not int or value < 0 for value in resources.values()
        ):
            raise WorkflowError("Resource quantities must be nonnegative integers with known names")
        if type(extra_disk_mb) is not int or extra_disk_mb < 0:
            raise WorkflowError("Extra disk peak must be a nonnegative integer MiB")
        occupied = {key: 0 for key in allowed}
        retained_bytes, retained_unknown, extra_reserved_mb = 0, 0, 0
        for kind in ("claim", "operation"):
            for item in self.rows(db, kind):
                cleanup = item.get("storage_cleanup")
                if cleanup:
                    measured = cleanup.get("retained_bytes")
                    if measured is None:
                        retained_unknown += 1
                    else:
                        retained_bytes += measured
                if item["status"] != "released":
                    extra_reserved_mb += item.get("storage_admission", {}).get("extra_peak_bytes", 0) // storage.MIB
                    for key, value in item["resources"].items():
                        occupied[key] += value
        limits = {**budget, "workers": min(budget["workers"], budget["runtime_limit"] - 1)}
        for key, value in resources.items():
            if occupied[key] + value > limits[key]:
                raise WorkflowError(f"Capacity waiting: {key} {occupied[key]} + {value} > {limits[key]}")

        try:
            disk = storage.admission(self.runtime_dir, occupied["disk_mb"] + extra_reserved_mb,
                                     resources.get("disk_mb", 0), extra_disk_mb)
        except OSError as error:
            raise WorkflowError("Filesystem space inspection unavailable; admission refused") from error
        # Observations are separate from reservations: these bytes already
        # reduce filesystem free and must not be subtracted a second time.
        # Legacy/unregistered files are also covered by filesystem free.
        disk.update(registered_terminal_retained_bytes=retained_bytes,
                    unmeasured_terminal_snapshots=retained_unknown)
        if not disk["admitted"]:
            raise WorkflowError(f"Capacity waiting: filesystem free {disk['filesystem_free_bytes']} bytes "
                                f"< outstanding + next peak {disk['required_free_bytes']} bytes")
        return disk

    def reserve_operation(self, db, owner, generation, resources, description, *, extra_disk_mb=0):
        current = self.check_coordinator(db, owner, generation)
        if current.get("stopping"):
            raise WorkflowError("Coordinator is stopping; reconcile active work before new admission")
        resources = {"workers": 1, "cpu": 1, "memory_mb": 512, "disk_mb": 256, **resources}
        if resources["workers"] < 1:
            raise WorkflowError("Every operation consumes an Agent slot")
        disk = self.check_capacity(db, resources, extra_disk_mb=extra_disk_mb)
        operation = {"id": new_id("operation"), "owner": owner, "coordinator_generation": generation,
                     "resources": resources, "storage_admission": disk, "description": description, "status": "active", "created_at": now()}
        self.put(db, "operation", operation["id"], operation)
        self.event(db, "operation-start", operation)
        return operation

    def finish_operation(self, db, operation_id, result):
        operation = self.read(db, "operation", operation_id)
        if not operation or operation["status"] == "released":
            raise WorkflowError("Operation is missing or already released")
        operation.update(status="released", result=result, ended_at=now())
        cleanup = storage.cleanup_snapshot(self, operation, db)
        if cleanup is not None:
            operation["storage_cleanup"] = cleanup
            self.event(db, "storage-cleanup", {"operation_id": operation_id, **cleanup})
        self.put(db, "operation", operation_id, operation)
        self.event(db, "operation-end", {"id": operation_id, "result": result})

    def save_record(self, db, kind, key, payload):
        """Write once. A rolled-back transaction may leave an unindexed orphan."""
        if not all(part and part.replace("-", "").replace("_", "").isalnum() for part in (kind, key)):
            raise WorkflowError("Record kind/id must be a simple identifier")
        if self.read(db, kind, key):
            raise WorkflowError("Immutable record already exists")
        directory = self.runtime_dir / "records" / kind
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / (key + ".json")
        content = (canonical_json(payload) + "\n").encode()
        with path.open("xb") as stream:
            stream.write(content)
        reference = {**payload, "record_path": str(path), "record_sha256": hashlib.sha256(content).hexdigest()}
        self.put(db, kind, key, reference)
        self.event(db, kind, {"id": key, "record_path": str(path)})
        return reference


def new_id(prefix):
    return prefix + "-" + uuid.uuid4().hex
