"""Reject unpinned or changed component documents before collecting them."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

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


if __name__ == "__main__":
    unittest.main()
