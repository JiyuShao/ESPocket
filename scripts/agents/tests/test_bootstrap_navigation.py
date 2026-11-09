"""Validate discovery of the configured project workflow from the root entry."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("project_docs_check", Path(__file__).resolve().parents[2] / "docs/check.py")
docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docs)


class BootstrapNavigationTests(unittest.TestCase):
    def test_configured_team_requires_real_root_navigation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            team = root / "docs/agents/team.md"
            team.parent.mkdir(parents=True)
            team.write_text("# Team\n")
            entry = root / "AGENTS.md"
            with patch.object(docs, "ROOT", root):
                self.assertTrue(docs.check_team_entry())
                entry.write_text("# Agent guide\nSee docs/agents/team.md\n")
                self.assertTrue(docs.check_team_entry())
                entry.write_text("```md\n[Team](docs/agents/team.md)\n```\n")
                self.assertTrue(docs.check_team_entry())
                entry.write_text("For team startup read [Team](<docs/agents/team.md>).\n")
                self.assertEqual(docs.check_team_entry(), [])

    def test_project_without_team_contract_keeps_existing_entry_rules(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(docs, "ROOT", Path(directory)):
            self.assertEqual(docs.check_team_entry(), [])
