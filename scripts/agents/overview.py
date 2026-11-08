"""Read recorded execution observations from an existing journal without initializing it."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import subprocess

try:
    from . import execution_status
    from .state import Store, WorkflowError, now, primary_root
except ImportError:
    import execution_status
    from state import Store, WorkflowError, now, primary_root


class _ReadOnlyJournal:
    """The read interface needed by history; deliberately never calls Store.__init__."""
    read = staticmethod(Store.read)
    rows = staticmethod(Store.rows)

    def __init__(self, root):
        self.root = primary_root(root)
        self.runtime_dir = self.root / ".agent-runtime"
        self.db_path = self.runtime_dir / "state.sqlite3"
        self._active = None
        if not self.db_path.is_file():
            raise WorkflowError("Existing journal required; overview does not initialize a database")

    @contextmanager
    def transaction(self):
        if self._active is not None:
            yield self._active
            return
        db = sqlite3.connect(self.db_path.as_uri() + "?mode=ro", timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            self._active = db
            yield db
        finally:
            self._active = None
            db.close()


def overview(root, execution_id=None):
    journal = _ReadOnlyJournal(root)
    with journal.transaction() as db:
        indexed = journal.rows(db, execution_status.KIND)
        identifiers = set()
        for row in indexed:
            if (not isinstance(row, dict) or not isinstance(row.get("execution_id"), str)
                    or type(row.get("revision")) is not int or row["revision"] < 1):
                raise WorkflowError("Invalid execution record in journal")
            identifiers.add(row["execution_id"])
        if execution_id is not None:
            if execution_id not in identifiers:
                raise WorkflowError("Unknown execution: " + execution_id)
            identifiers = {execution_id}
        summaries = []
        for identifier in sorted(identifiers):
            chain = execution_status.history(journal, identifier)
            if not chain:
                raise WorkflowError("Execution disappeared during overview; retry the query")
            for row in chain:
                if not isinstance(row.get("status"), str) or row["status"] not in execution_status.TRANSITIONS:
                    raise WorkflowError("Unknown recorded execution status")
            latest = chain[-1]
            if (any(not isinstance(latest.get(key), str) or not latest[key].strip()
                    for key in ("ticket", "activity", "created_at", "coordinator_owner"))
                    or latest["activity"] not in execution_status.ACTIVITIES
                    or type(latest.get("coordinator_generation")) is not int
                    or latest["coordinator_generation"] < 1
                    or not isinstance(latest.get("limitations"), list) or not latest["limitations"]
                    or any(not isinstance(item, str) or not item.strip() for item in latest["limitations"])):
                raise WorkflowError("Invalid execution summary fields")
            observation = latest.get("observation") or {}
            summaries.append({"execution_id": identifier, "record_id": latest["id"],
                "revision": latest["revision"], "recorded_status": latest["status"],
                "ticket": latest["ticket"], "activity": latest["activity"],
                "observed_at": observation.get("observed_at", latest["created_at"]),
                "recorded_at": latest["created_at"],
                "coordinator_owner": latest["coordinator_owner"],
                "coordinator_generation": latest["coordinator_generation"],
                "admission": latest.get("admission"), "limitations": latest["limitations"]})
        return {"schema_version": 1, "root": str(journal.root), "read_only": True,
                "queried_at": now(), "interpretation": "Recorded observations; not current live activity",
                "executions": summaries}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path.cwd()), help="Repository/worktree; defaults to current directory")
    parser.add_argument("--execution", help="Select an existing execution; default lists every execution")
    args = parser.parse_args(argv)
    try:
        value = overview(args.root, args.execution)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError,
            KeyError, IndexError, TypeError, AttributeError) as error:
        print(json.dumps({"error": "Cannot read execution overview: " + str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
