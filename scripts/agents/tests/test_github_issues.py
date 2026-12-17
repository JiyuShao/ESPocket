import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from github_issues import _load_local_source, consistency_report, issue_ticket, project_issue, ticket_marker


class GitHubIssueProjectionTests(unittest.TestCase):
    def test_marker_is_stable_and_only_accepts_relative_paths(self):
        self.assertEqual(
            ticket_marker(".scratch/001-demo/issues/01-task.md"),
            "<!-- espocket-ticket: .scratch/001-demo/issues/01-task.md -->",
        )
        with self.assertRaises(ValueError):
            ticket_marker("/tmp/escape.md")

    def test_issue_projection_filters_labels_and_reads_marker(self):
        issue = project_issue({
            "number": 7,
            "title": "Task",
            "state": "open",
            "labels": [{"name": "ready-for-agent"}, {"name": "ready-for-agent"}, "extra"],
            "body": "intro\n" + ticket_marker(".scratch/001-demo/issues/01-task.md"),
        })
        self.assertEqual(issue.ticket, ".scratch/001-demo/issues/01-task.md")
        self.assertEqual(issue.labels, ("extra", "ready-for-agent"))
        self.assertIsNone(issue_ticket({"number": 8, "body": "no marker"}))

    def test_cutover_reads_migration_manifest_when_scratch_is_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "docs/migrations/scratch-github-issue-map.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(json.dumps({"mappings": [{
                "ticket": ".scratch/001-demo/issues/01-task.md",
                "title": "Task", "source_status": "resolved",
                "source_sha256": "a" * 64,
            }]}))
            local = _load_local_source(root)
            self.assertEqual(local[".scratch/001-demo/issues/01-task.md"]["title"], "Task")
            self.assertEqual(local[".scratch/001-demo/issues/01-task.md"]["status"], "resolved")

    def test_report_uses_manifest_without_local_tickets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scratch = root / ".scratch/001-demo/issues"
            scratch.mkdir(parents=True)
            (scratch / "01-task.md").write_text("# Stale local ticket\n")
            self.assertEqual(_load_local_source(root), {})

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "docs/migrations/scratch-github-issue-map.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(json.dumps({"mappings": [
                {"ticket": ".scratch/001-demo/issues/01-task.md", "title": "Task",
                 "source_status": "ready-for-agent", "source_sha256": "a" * 64},
                {"ticket": ".scratch/001-demo/issues/02-missing.md", "title": "Missing",
                 "source_status": "needs-info", "source_sha256": "b" * 64},
            ]}))
            marker = ticket_marker(".scratch/001-demo/issues/01-task.md")
            report = consistency_report(root, [
                {"number": 10, "title": "Renamed", "state": "open",
                 "labels": [{"name": "needs-info"}], "body": marker},
                {"number": 11, "title": "Task", "state": "open",
                 "labels": [{"name": "ready-for-agent"}], "body": marker},
                {"number": 12, "title": "Unmarked", "state": "open", "labels": [], "body": ""},
            ])
            self.assertEqual(report["state"], "OBSERVED")
            self.assertEqual(report["summary"], {
                "missing_on_github": 1, "duplicate_on_github": 1,
                "title_mismatch": 1, "status_mismatch": 1,
            })
            self.assertEqual(report["github"]["unmarked_issue_numbers"], [12])
            self.assertEqual(report["github"]["duplicate_ticket_markers"], [".scratch/001-demo/issues/01-task.md"])


if __name__ == "__main__":
    unittest.main()
