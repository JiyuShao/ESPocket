"""Contract tests for Delivery Stage and Execution Observation."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import execution_status
import overview
import run as coordinator
from state import Store, WorkflowError


class ExecutionStatusTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "repo"
        self.root.mkdir()
        self.command("git", "init", "-q", str(self.root))
        self.command("git", "-C", str(self.root), "config", "user.name", "Execution Status Test")
        self.command("git", "-C", str(self.root), "config", "user.email", "execution-status@example.invalid")
        effort = self.root / ".scratch/001-demo"
        (effort / "issues").mkdir(parents=True)
        (effort / "spec.md").write_text("# Demo\n")
        self.ticket = effort / "issues/01-work.md"
        self.ticket.write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** None.\n")
        human = effort / "issues/02-human.md"
        human.write_text("# Human\n**Status:** ready-for-human\n**Blocked by:** None.\n")
        self.command("git", "-C", str(self.root), "add", ".")
        self.command("git", "-C", str(self.root), "commit", "-qm", "fixture")
        self.store = Store(self.root)
        coordinator.initialize(self.store, "main", 4, efforts=[".scratch/001-demo"])
        self.human_ticket = human.relative_to(self.root).as_posix()
        self.ticket_name = self.ticket.relative_to(self.root).as_posix()

    @staticmethod
    def command(*args):
        subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def create(self, **kwargs):
        execution_id = kwargs.pop("execution_id", None)
        return execution_status.create(self.store, "main", 1, execution_id, self.ticket_name, "host", **kwargs)

    def advance_to_acceptance(self, item):
        for stage in ("in_progress", "awaiting_merge", "awaiting_candidate"):
            item = execution_status.transition(self.store, "main", 1, item["id"], stage)
        return execution_status.transition(self.store, "main", 1, item["id"], "awaiting_acceptance",
                                           candidate_id="candidate-1", device_task_id="device-task-1")

    def test_create_exposes_stage_and_observation_without_changing_matt(self):
        item = self.create()
        self.assertEqual(item["delivery_stage"], "todo")
        self.assertEqual(item["delivery_stage_label"], "待开发")
        self.assertEqual(item["execution_observation"], "planned")
        self.assertEqual(self.store.get("execution-status", item["id"])["matt_status"], "ready-for-agent")
        self.assertIn("**Status:** ready-for-agent", self.ticket.read_text())

    def test_canonical_lifecycle_requires_candidate_and_valid_acceptance_evidence(self):
        item = self.create()
        item = self.advance_to_acceptance(item)
        self.assertEqual(item["delivery_stage_label"], "待验收")
        item = execution_status.transition(self.store, "main", 1, item["id"], "验收中")
        with self.assertRaisesRegex(WorkflowError, "evidence"):
            execution_status.transition(self.store, "main", 1, item["id"], "完成", candidate_id="candidate-1")
        execution_status.observe(self.store, "main", 1, item["id"], "succeeded",
                                 evidence=["acceptance-report-1"], evidence_validity="valid")
        item = execution_status.transition(self.store, "main", 1, item["id"], "完成",
                                           evidence=["acceptance-report-1"], evidence_validity="valid")
        self.assertEqual(item["delivery_stage"], "completed")
        self.assertEqual(item["delivery_stage_label"], "完成")
        self.assertEqual(item["execution_observation"], "succeeded")

    def test_observation_blocked_waiting_user_does_not_change_stage_or_release_lock(self):
        item = self.create(execution_id="blocked-lock", resources=["integration-lock"])
        item = execution_status.transition(self.store, "main", 1, item["id"], "in_progress")
        item = execution_status.observe(self.store, "main", 1, item["id"], "blocked",
                                        waiting_for="user", reason="需要用户选择", next_action="等待决定")
        self.assertEqual(item["delivery_stage"], "in_progress")
        self.assertEqual(item["execution_observation"], "blocked")
        self.assertEqual(item["waiting_for"], "user")
        with self.assertRaisesRegex(WorkflowError, "Resolve the current"):
            execution_status.transition(self.store, "main", 1, item["id"], "待合并")
        execution_status.observe(self.store, "main", 1, item["id"], "ready", waiting_for="none")
        other = self.create(execution_id="blocked-lock-other", resources=["integration-lock"])
        with self.assertRaisesRegex(WorkflowError, "resource is busy"):
            execution_status.transition(self.store, "main", 1, other["id"], "in_progress")

    def test_stale_and_failed_observations_require_recovery_details(self):
        item = self.create()
        with self.assertRaisesRegex(WorkflowError, "reason and next_action"):
            execution_status.observe(self.store, "main", 1, item["id"], "stale")
        item = execution_status.observe(self.store, "main", 1, item["id"], "stale",
                                        reason="原生回合失联", next_action="重新读取真实回合")
        self.assertEqual(item["execution_observation"], "stale")
        item = execution_status.observe(self.store, "main", 1, item["id"], "failed",
                                        reason="Host 检查失败", next_action="修复后重跑")
        self.assertEqual(item["execution_observation"], "failed")

    def test_pause_resume_releases_and_reacquires_resources(self):
        item = self.create(execution_id="pause-lock", resources=["integration-lock"])
        execution_status.transition(self.store, "main", 1, item["id"], "in_progress")
        item = execution_status.transition(self.store, "main", 1, item["id"], "已暂停",
                                           reason="用户暂停", next_action="用户明确恢复")
        self.assertEqual(item["delivery_stage"], "paused")
        other = self.create(execution_id="pause-lock-other", resources=["integration-lock"])
        execution_status.transition(self.store, "main", 1, other["id"], "in_progress")
        with self.assertRaisesRegex(WorkflowError, "must resume"):
            execution_status.transition(self.store, "main", 1, item["id"], "awaiting_merge", reason="wrong")
        with self.assertRaisesRegex(WorkflowError, "resource is busy"):
            execution_status.transition(self.store, "main", 1, item["id"], "in_progress", reason="恢复")
        execution_status.transition(self.store, "main", 1, other["id"], "已取消", reason="释放测试")
        item = execution_status.transition(self.store, "main", 1, item["id"], "in_progress", reason="用户恢复")
        self.assertEqual(item["execution_observation"], "running")

    def test_cancel_is_terminal_and_releases_resource(self):
        item = self.create(execution_id="cancel-lock", resources=["integration-lock"])
        execution_status.transition(self.store, "main", 1, item["id"], "in_progress")
        item = execution_status.transition(self.store, "main", 1, item["id"], "已取消", reason="范围撤销")
        self.assertEqual(item["delivery_stage"], "cancelled")
        with self.assertRaisesRegex(WorkflowError, "immutable"):
            execution_status.transition(self.store, "main", 1, item["id"], "执行中")

    def test_status_and_overview_expose_new_projection_without_writing_matt(self):
        item = self.create(execution_id="status-view", resources=["host:worker-1"])
        result = subprocess.run([sys.executable, str(Path(coordinator.__file__)), "--root", str(self.root), "status"],
                                capture_output=True, text=True, check=True)
        status = json.loads(result.stdout)
        self.assertEqual(status["execution-status"][0]["id"], item["id"])
        data = overview.project(self.store)
        self.assertEqual(data["facts"]["execution-status"][0]["matt_status"], "ready-for-agent")
        rendered = overview.markdown(data)
        self.assertIn("Delivery Stage", rendered)
        self.assertIn("Execution Observation", rendered)
        self.assertIn("host:worker-1", rendered)
        self.assertIn("**Status:** ready-for-agent", self.ticket.read_text())

    def test_run_route_accepts_observation_cli_and_keeps_stage(self):
        item = self.create(execution_id="cli-observe")
        result = subprocess.run([
            sys.executable, str(Path(coordinator.__file__)), "execution-status", "--root", str(self.root),
            "observe", "--owner", "main", "--generation", "1", "--id", item["id"],
            "--observation", "ready"], capture_output=True, text=True, check=True)
        observed = json.loads(result.stdout)
        self.assertEqual(observed["delivery_stage"], "todo")
        self.assertEqual(observed["execution_observation"], "ready")


if __name__ == "__main__":
    unittest.main()
