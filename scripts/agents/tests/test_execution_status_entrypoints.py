"""CLI routes for the current Delivery Stage / Execution Observation API."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from scripts.agents.tests import test_execution_status as fixtures


ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / "scripts/agents/run.py"


class EntrypointTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ExecutionStatusTests(methodName="runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.ticket = self.fixture.ticket_name

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(RUN), *args],
            cwd=self.root, capture_output=True, text=True, timeout=15,
        )

    def routed(self, *args):
        return self.cli("--root", str(self.root), "execution-status", *args)

    def snapshot(self):
        with self.fixture.store.transaction() as db:
            rows = list(db.execute("SELECT * FROM objects ORDER BY kind,id"))
            events = list(db.execute("SELECT * FROM events ORDER BY seq"))
        return [tuple(row) for row in rows], [tuple(row) for row in events], self.fixture.ticket.read_bytes()

    def test_root_positions_and_list_are_equivalent_and_read_only(self):
        self.fixture.create(execution_id="listed-task")
        before = self.snapshot()
        leading = self.routed("list")
        trailing = self.cli("execution-status", "--root", str(self.root), "list")
        equals = self.cli("--root=" + str(self.root), "execution-status", "list")
        for result in (leading, trailing, equals):
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(leading.stdout), json.loads(trailing.stdout))
        self.assertEqual(json.loads(leading.stdout), json.loads(equals.stdout))
        self.assertEqual(self.snapshot(), before)

    def test_option_values_named_like_extensions_do_not_route(self):
        import run
        for args in (("--root", "device", "status"), ("--root=device", "status")):
            with mock.patch.object(run, "Store", side_effect=run.WorkflowError("native route reached")):
                self.assertEqual(run.main(args), 2)
        with mock.patch.object(run, "initialize", return_value={}) as initialize:
            with mock.patch.object(run, "Store", return_value=self.fixture.store):
                self.assertEqual(run.main(["init", "--owner", "device", "--runtime-limit", "4",
                                           "--effort", ".scratch/001-demo"]), 0)
            self.assertEqual(initialize.call_args.args[1], "device")

    def test_blocked_observation_keeps_stage_and_resource_lock(self):
        item = self.fixture.create(execution_id="resource-task", resources=["integration-lock"])
        import execution_status
        execution_status.transition(self.fixture.store, "main", 1, item["id"], "in_progress")
        observed = self.routed("observe", "--owner", "main", "--generation", "1",
                               "--id", item["id"], "--observation", "blocked", "--waiting-for", "user",
                               "--reason", "User decision", "--next-action", "Await decision")
        self.assertEqual(observed.returncode, 0, observed.stderr)
        self.assertEqual(json.loads(observed.stdout)["delivery_stage"], "in_progress")
        self.assertEqual(self.fixture.store.list("execution-lock")[0]["status"], "active")
        before = self.snapshot()
        rejected = self.routed("transition", "--owner", "main", "--generation", "1",
                               "--id", item["id"], "--to", "awaiting_merge")
        self.assertEqual(rejected.returncode, 2)
        self.assertEqual(self.snapshot(), before)

    def test_create_preserves_explicit_evidence(self):
        created = self.routed("create", "--owner", "main", "--generation", "1",
                              "--id", "evidence-task", "--ticket", self.ticket, "--lane", "host",
                              "--evidence", "offline-report-1")
        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertIn("offline-report-1", json.loads(created.stdout)["evidence"])

    def test_route_creates_and_observes_current_projection(self):
        created = self.routed(
            "create", "--owner", "main", "--generation", "1",
            "--id", "entrypoint-task", "--ticket", self.ticket, "--lane", "host",
        )
        self.assertEqual(created.returncode, 0, created.stderr)
        item = json.loads(created.stdout)
        self.assertEqual(item["delivery_stage"], "todo")
        self.assertEqual(item["execution_observation"], "planned")

        observed = self.routed(
            "observe", "--owner", "main", "--generation", "1",
            "--id", "entrypoint-task", "--observation", "ready",
        )
        self.assertEqual(observed.returncode, 0, observed.stderr)
        self.assertEqual(json.loads(observed.stdout)["execution_observation"], "ready")

        listed = self.routed("list", "--ticket", self.ticket)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual([row["id"] for row in json.loads(listed.stdout)], ["entrypoint-task"])

    def test_route_enforces_owner_generation_and_preserves_current_state(self):
        created = self.routed(
            "create", "--owner", "main", "--generation", "1",
            "--id", "fenced-task", "--ticket", self.ticket, "--lane", "host",
        )
        self.assertEqual(created.returncode, 0, created.stderr)
        before = json.loads(created.stdout)
        rejected = self.routed(
            "observe", "--owner", "main", "--generation", "2",
            "--id", "fenced-task", "--observation", "running",
        )
        self.assertEqual(rejected.returncode, 2)
        self.assertIn("error", json.loads(rejected.stderr))
        listed = self.routed("list", "--ticket", self.ticket)
        self.assertEqual(json.loads(listed.stdout)[0]["updated_at"], before["updated_at"])

    def test_overview_route_is_readable_after_execution_status_write(self):
        created = self.routed(
            "create", "--owner", "main", "--generation", "1",
            "--id", "overview-task", "--ticket", self.ticket, "--lane", "host",
        )
        self.assertEqual(created.returncode, 0, created.stderr)
        output = self.root / "overview.md"
        result = self.cli("--root", str(self.root), "overview", "--output", str(output))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(Path(payload["path"]).is_file())
        self.assertIn("overview-task", output.read_text())


if __name__ == "__main__":
    unittest.main()
