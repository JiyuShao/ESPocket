from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from github_api import GitHubAPI
from matt_github_migrate import plan


class MigrationPlanTests(unittest.TestCase):
    def test_dry_plan_is_idempotent_and_maps_retrospective_status(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            issue_dir = root / ".scratch/001-demo/issues"
            issue_dir.mkdir(parents=True)
            (root / ".scratch/README.md").write_text("# Scratch\n")
            (root / ".scratch/001-demo/spec.md").write_text("# Demo\n\nSequence: 001\nStatus: resolved\nBlocked by: None\n")
            (issue_dir / "01-task.md").write_text("# Task\n\nStatus: retrospective-resolved\nBlocked by: None\n")
            api = GitHubAPI("o", "r", token="x", opener=lambda request, timeout: None)
            api.issues = lambda state="all": []
            api.labels = lambda: [{"name": "resolved"}]
            result = plan(root, api, write=False)
            self.assertEqual(result["state"], "PLANNED")
            self.assertEqual(result["summary"], {"existing": 0, "create": 1})
            self.assertEqual(result["actions"][0]["status"], "resolved")
            self.assertEqual(result["labels_to_create"], ["needs-triage", "needs-info", "ready-for-agent", "ready-for-human", "wontfix"])

    def test_existing_marker_is_not_recreated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            issue_dir = root / ".scratch/001-demo/issues"
            issue_dir.mkdir(parents=True)
            (root / ".scratch/README.md").write_text("# Scratch\n")
            (root / ".scratch/001-demo/spec.md").write_text("# Demo\n\nSequence: 001\nStatus: active\nBlocked by: None\n")
            (issue_dir / "01-task.md").write_text("# Task\n\nStatus: needs-triage\nBlocked by: None\n")
            marker = "<!-- espocket-ticket: .scratch/001-demo/issues/01-task.md -->"
            api = GitHubAPI("o", "r", token="x", opener=lambda request, timeout: None)
            api.issues = lambda state="all": [{"number": 7, "title": "Task", "body": marker, "labels": []}]
            api.labels = lambda: []
            result = plan(root, api, write=False)
            self.assertEqual(result["summary"], {"existing": 1, "create": 0})
            self.assertEqual(result["actions"][0]["number"], 7)


if __name__ == "__main__":
    unittest.main()
