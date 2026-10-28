"""Reject unpinned or changed component documents before collecting them."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("license_collector", Path(__file__).with_name("collect.py"))
COLLECTOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COLLECTOR)


class ResolvedComponentSourceTest(unittest.TestCase):
    def test_exact_identity_and_documents_are_required(self):
        locked = {"espressif/codec": {"version": "1.5.11", "component_hash": "pinned"}}
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            (directory / ".component_hash").write_text("pinned")
            (directory / "idf_component.yml").write_text("version: 1.5.11\n")
            (directory / "LICENSE").write_text("Original supplied notice\n")
            entries = [{"path": name, "size": len((directory / name).read_bytes()),
                        "hash": COLLECTOR.sha((directory / name).read_bytes())}
                       for name in ("idf_component.yml", "LICENSE")]
            (directory / "CHECKSUMS.json").write_text(json.dumps(
                {"version": "1.0", "algorithm": "sha256", "files": entries}))
            # Synthetic test authority retained before any source mutation.
            # Production references come from the separately verified package.
            reference = directory / COLLECTOR.SOURCE_REFERENCES
            reference.parent.mkdir(parents=True)
            reference.write_text(json.dumps({"schema_version": 1, "components": {
                "espressif/codec": {**locked["espressif/codec"], "checksum_manifest_sha256":
                    COLLECTOR.sha((directory / "CHECKSUMS.json").read_bytes())}}}))
            root_patch = patch.object(COLLECTOR, "ROOT", directory)
            root_patch.start()
            self.addCleanup(root_patch.stop)
            argument = f"espressif/codec={directory}"
            self.assertEqual(COLLECTOR.component_source(argument, locked), ("espressif/codec", directory))
            with self.assertRaisesRegex(ValueError, "pinned"):
                COLLECTOR.component_source(f"unlisted/codec={directory}", locked)
            (directory / ".component_hash").write_text("different")
            with self.assertRaisesRegex(ValueError, "component hash"):
                COLLECTOR.component_source(argument, locked)
            (directory / ".component_hash").write_text("pinned")
            (directory / "idf_component.yml").write_text("version: 1.6.0\n")
            with self.assertRaisesRegex(ValueError, "component version"):
                COLLECTOR.component_source(argument, locked)
            (directory / "idf_component.yml").write_text("version: 1.5.11\n")
            (directory / "LICENSE").write_text("Changed notice\n")
            with self.assertRaisesRegex(ValueError, "document checksum"):
                COLLECTOR.component_source(argument, locked)
            (directory / "LICENSE").unlink()
            with self.assertRaisesRegex(ValueError, "document missing"):
                COLLECTOR.component_source(argument, locked)


class RetainedPackageSourceTest(unittest.TestCase):
    """Real 24,801-byte package subset against retained production authority.

    The expected digest stays in the versioned reference file; mutations never
    update it. Full non-legal package sources are unnecessary for this validator.
    """
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "codec"
        shutil.copytree(Path(__file__).parent / "fixtures/esp_codec_dev", self.directory)
        self.name = "espressif/esp_codec_dev"
        self.locked = COLLECTOR.lock_components()
        self.argument = f"{self.name}={self.directory}"
        self.notice = self.directory / "device/zl38063/LICENSE.txt"

    def run_validator(self):
        return COLLECTOR.component_source(self.argument, self.locked)

    def test_real_original_package_subset_passes_offline(self):
        self.assertEqual(self.run_validator(), (self.name, self.directory.resolve()))

    def test_notice_only_change_fails(self):
        self.notice.write_bytes(self.notice.read_bytes() + b"\nChanged text\n")
        with self.assertRaisesRegex(ValueError, "document checksum"):
            self.run_validator()

    def test_notice_and_self_consistent_manifest_change_fails(self):
        self.notice.write_bytes(self.notice.read_bytes() + b"\nChanged text\n")
        path = self.directory / "CHECKSUMS.json"
        checksums = json.loads(path.read_text())
        for entry in checksums["files"]:
            if entry["path"] == self.notice.relative_to(self.directory).as_posix():
                entry.update(size=self.notice.stat().st_size, hash=COLLECTOR.sha(self.notice.read_bytes()))
        path.write_text(json.dumps(checksums))
        with self.assertRaisesRegex(ValueError, "manifest differs from trusted reference"):
            self.run_validator()

    def test_omitted_legal_document_fails(self):
        self.notice.unlink()
        with self.assertRaisesRegex(ValueError, "document missing"):
            self.run_validator()

    def test_same_version_component_manifest_change_fails(self):
        path = self.directory / "idf_component.yml"
        path.write_bytes(path.read_bytes() + b"\n# Changed metadata\n")
        with self.assertRaisesRegex(ValueError, "document checksum"):
            self.run_validator()

    def test_added_legal_document_fails(self):
        (self.directory / "NOTICE.new").write_text("Untrusted addition\n")
        with self.assertRaisesRegex(ValueError, "document checksum"):
            self.run_validator()

    def test_changed_version_or_marker_fails(self):
        for filename, content, message in (
            (".component_hash", "different", "component hash"),
            ("idf_component.yml", "version: 9.9.9\n", "component version"),
        ):
            with self.subTest(filename=filename):
                path = self.directory / filename
                original = path.read_bytes()
                path.write_text(content)
                with self.assertRaisesRegex(ValueError, message):
                    self.run_validator()
                path.write_bytes(original)

    def test_missing_manifest_or_marker_fails(self):
        for filename in ("CHECKSUMS.json", ".component_hash", "idf_component.yml"):
            with self.subTest(filename=filename):
                path = self.directory / filename
                original = path.read_bytes()
                path.unlink()
                with self.assertRaises(FileNotFoundError):
                    self.run_validator()
                path.write_bytes(original)

    def test_missing_reference_file_fails_closed(self):
        with patch.object(COLLECTOR, "SOURCE_REFERENCES", "LICENSES/absent-reference.json"):
            with self.assertRaisesRegex(ValueError, "Missing trusted"):
                self.run_validator()

    def test_unknown_pinned_identity_fails_closed(self):
        self.locked[self.name] = {"version": "9.9.9", "component_hash": "different"}
        (self.directory / ".component_hash").write_text("different")
        (self.directory / "idf_component.yml").write_text("version: 9.9.9\n")
        with self.assertRaisesRegex(ValueError, "Missing trusted.*pinned identity"):
            self.run_validator()

    def test_missing_component_reference_fails_closed(self):
        missing = "fixture/unknown"
        self.locked[missing] = self.locked[self.name]
        with self.assertRaisesRegex(ValueError, "Missing trusted.*pinned identity"):
            COLLECTOR.component_source(f"{missing}={self.directory}", self.locked)

    def test_all_pinned_identities_have_matching_retained_references(self):
        references = json.loads((COLLECTOR.ROOT / COLLECTOR.SOURCE_REFERENCES).read_text())
        pinned = {name: identity for name, identity in self.locked.items() if identity.get("component_hash")}
        self.assertEqual(set(references["components"]), set(pinned))
        for name, identity in pinned.items():
            with self.subTest(name=name):
                for key in ("version", "component_hash"):
                    self.assertEqual(references["components"][name][key], identity[key])


if __name__ == "__main__":
    unittest.main()
