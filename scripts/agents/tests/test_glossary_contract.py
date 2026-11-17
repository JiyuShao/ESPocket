"""Validate the accepted glossary source without a legacy context fallback."""
import importlib.util
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[2] / "docs/check.py"
spec = importlib.util.spec_from_file_location("glossary_docs_check", path)
docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docs)


class GlossaryContractTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        patcher = patch.object(docs, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def check(self, content):
        (self.root / "GLOSSARY.md").write_text(content)
        return docs.check_glossary()

    def test_inline_and_multiline_definitions_allow_separate_evidence_reference(self):
        self.assertEqual(self.check("# Glossary\n\n**Inline**：A definition.\n_Avoid_: Alias\n\n"
            "**Multiline**：\nAnother definition.\n\nHistorical [evidence](docs/record.md).\n"), [])
        self.assertFalse((self.root / "CONTEXT.md").exists())

    def test_missing_glossary_does_not_fall_back_to_context(self):
        (self.root / "CONTEXT.md").write_text("**Legacy**：A definition.\n")
        self.assertEqual(docs.check_glossary(), ["GLOSSARY.md: required glossary is missing"])

    def test_inline_and_multiline_terms_require_definition(self):
        self.assertIn("term has no definition", " ".join(self.check("**Empty**：\n_Avoid_: Alias\n")))
        self.assertIn("glossary must define terms", " ".join(self.check("# No terms\n")))

    def test_definitions_keep_sentence_and_routing_constraints(self):
        self.assertIn("exceeds two sentences", " ".join(self.check("**Long**：One. Two. Three.\n")))
        self.assertIn("routing text", " ".join(self.check("**Route**：Read [docs](docs/record.md).\n")))

    def test_accepted_glossary_definitions_pass(self):
        accepted = Path(__file__).resolve().parents[3] / "GLOSSARY.md"
        self.assertEqual(self.check(accepted.read_text()), [])


class ArchivedGlossaryLinkTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        patcher = patch.object(docs, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git("init", "-q")
        self.git("config", "user.name", "Glossary fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.source = self.root / ".scratch/001-fixture/records/2026-11-10-evidence.md"
        self.source.parent.mkdir(parents=True)
        self.source.write_text("# Historical evidence\n[terms](../../../CONTEXT.md)\n")
        self.context = self.root / "CONTEXT.md"
        self.context.write_text("**Old**：A historic term.\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Immutable source fixture")
        self.git("update-ref", "refs/remotes/origin/develop", "HEAD")
        self.fixed_commit = self.git("rev-parse", "HEAD")
        fixed = patch.object(docs, "ARCHIVED_CONTEXT_REVISION", self.fixed_commit)
        fixed.start()
        self.addCleanup(fixed.stop)
        self.context.unlink()

    def git(self, *argv):
        return subprocess.run(["git", "-C", str(self.root), *argv], check=True,
                              capture_output=True, text=True).stdout.strip()

    def test_unchanged_archived_source_can_link_deleted_regular_context(self):
        self.assertEqual(docs.check_links([self.source]), [])
        self.assertFalse(self.context.exists())

    def test_advanced_canonical_after_migration_keeps_fixed_historical_provenance(self):
        self.git("add", "-u")
        (self.root / "GLOSSARY.md").write_text("**New**：Current terminology.\n")
        self.git("add", "GLOSSARY.md")
        self.git("commit", "-qm", "Migrate glossary and remove old context")
        self.git("update-ref", "refs/remotes/origin/develop", "HEAD")
        self.assertNotEqual(self.git("rev-parse", "HEAD"), self.fixed_commit)
        self.assertEqual(docs.check_links([self.source]), [])
        self.assertFalse(self.context.exists())

    def test_unrelated_canonical_lineage_cannot_authorize_archived_evidence(self):
        tree = self.git("rev-parse", "HEAD^{tree}")
        unrelated = self.git("commit-tree", tree, "-m", "Unrelated root with identical tree")
        self.git("update-ref", "refs/remotes/origin/develop", unrelated)
        self.assertTrue(docs.check_links([self.source]))

    def test_modified_or_untracked_record_and_active_doc_still_fail(self):
        original = self.source.read_text()
        self.source.write_text(original + "Changed evidence\n")
        self.assertTrue(docs.check_links([self.source]))
        self.source.write_text(original)
        added = self.source.with_name("new-evidence.md")
        added.write_text(original)
        self.assertTrue(docs.check_links([added]))
        active = self.source.parent.parent / "spec.md"
        active.write_text("[terms](../../CONTEXT.md)\n")
        self.git("add", str(active.relative_to(self.root)))
        self.git("commit", "-qm", "Active source fixture")
        self.git("update-ref", "refs/remotes/origin/develop", "HEAD")
        self.assertTrue(docs.check_links([active]))

    def test_symlink_source_cannot_substitute_unchanged_archived_record(self):
        copy = self.root / "copied-evidence.md"
        copy.write_bytes(self.source.read_bytes())
        self.source.unlink()
        self.source.symlink_to(copy)
        self.assertTrue(docs.check_links([self.source]))

    def test_other_missing_target_and_fragment_still_fail(self):
        for destination in ("../../../OTHER.md", "../../../CONTEXT.md#old"):
            with self.subTest(destination=destination):
                self.source.write_text("[terms](" + destination + ")\n")
                self.git("add", str(self.source.relative_to(self.root)))
                self.git("commit", "-qm", "Different link fixture")
                self.git("update-ref", "refs/remotes/origin/develop", "HEAD")
                with patch.object(docs, "ARCHIVED_CONTEXT_REVISION", self.git("rev-parse", "HEAD")):
                    self.assertTrue(docs.check_links([self.source]))

    def test_missing_canonical_ref_or_symlink_historical_target_still_fail(self):
        self.git("update-ref", "-d", "refs/remotes/origin/develop")
        self.assertTrue(docs.check_links([self.source]))
        self.context.symlink_to("GLOSSARY.md")
        self.git("add", "CONTEXT.md")
        self.git("commit", "-qm", "Symlink fixture")
        self.git("update-ref", "refs/remotes/origin/develop", "HEAD")
        self.context.unlink()
        with patch.object(docs, "ARCHIVED_CONTEXT_REVISION", self.git("rev-parse", "HEAD")):
            self.assertTrue(docs.check_links([self.source]))


if __name__ == "__main__":
    unittest.main()
