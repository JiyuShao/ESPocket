"""Run actual Store parse/metadata/mailbox code across the real snapshot deadline."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(os.environ.get("ESPOCKET_REPO", Path(__file__).resolve().parents[3]))
TEMPLATE = Path(__file__).with_name("support") / "store_index_metadata.cpp.in"


def function(text, signature):
    start = text.index(signature)
    return text[start:text.index("\n}", start) + 2]


def harness(component):
    remote = (component / "src/network/remote_index.ipp").read_text()
    storage = (component / "src/install/download.ipp").read_text()
    header = (component / "src/private/app_store_impl.hpp").read_text()
    public = (component / "include/brookesia/app_store/app_store_app.hpp").read_text()
    app = (component / "src/app_store_app.cpp").read_text()
    system = (ROOT / "firmware/components/espocket_system/src/system.cpp").read_text()
    fields = public[public.index("    struct StoreEntry {"):]
    fields = fields[:fields.index("\n    };") + 7]
    body = system[system.index("            auto sample = test_snapshots_->request();"):]
    body = body[:body.index('            return std::unexpected("snapshot_owner_timeout");') + len('            return std::unexpected("snapshot_owner_timeout");')]
    replacements = {
        "OWNER_MAILBOX": header[header.index("class OwnerCompletion"):header.index("struct AppStoreApp::Impl")],
        "STORE_ENTRY": fields,
        "READ_TEXT": function(app, "std::string read_text_file("),
        "PARSE_INDEX": function(remote, "std::expected<void, std::string> AppStoreApp::parse_index_json("),
        "APPLY_METADATA": function(storage, "std::expected<void, std::string> AppStoreApp::apply_metadata_json_to_entry("),
        "APPLY_CACHED": function(storage, "void AppStoreApp::apply_cached_metadata("),
        "HANDLE_CACHED": function(remote, "void AppStoreApp::handle_cached_index_load_result("),
        "SNAPSHOT_WAIT": body,
        "METADATA_ASYNC": "",
        "CANCEL_STARTUP": "",
        "CANCEL_REMOTE": "",
    }
    if "void AppStoreApp::cancel_cached_index_metadata()" in remote:
        replacements["METADATA_ASYNC"] = "\n".join(function(remote, f"void AppStoreApp::{name}(") for name in ("cancel_cached_index_metadata", "submit_next_cached_index_metadata", "finish_cached_index_metadata"))
        replacements["CANCEL_REMOTE"] = function((component / "src/network/http.ipp").read_text(), "void AppStoreApp::cancel_remote_refresh(")
        replacements["CANCEL_STARTUP"] = function((component / "src/app/lifecycle.ipp").read_text(), "void AppStoreApp::cancel_startup_load(")
    else:
        # Baseline still compiles every scenario; its deadline assertion must go RED first.
        replacements["CANCEL_REMOTE"] = "void AppStoreApp::cancel_remote_refresh(){}"
        replacements["CANCEL_STARTUP"] = "void AppStoreApp::cancel_startup_load(system::core::AppContext&){}"
    code = TEMPLATE.read_text()
    for key, value in replacements.items():
        code = code.replace("@@" + key + "@@", value)
    assert "@@" not in code
    return code


def run_component(component, sanitize=False):
    with tempfile.TemporaryDirectory(prefix="store-index-metadata-") as directory:
        source = Path(directory) / "test.cpp"
        source.write_text(harness(component))
        command = [os.environ.get("CXX", "clang++"), "-std=c++23", "-pthread", "-DBOOST_NO_USER_CONFIG"]
        if sanitize:
            command += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
        command += ["-I", str(ROOT / "firmware/managed_components/espressif__esp-boost/src"), "-I", str(ROOT / "firmware/components/espocket_test_adapter/include"), str(source)]
        command += [str(ROOT / "firmware/components/espocket_test_adapter/src" / name) for name in ("owner_snapshot_queue.cpp", "test_protocol.cpp", "developer_mode.cpp", "screenshot.cpp")]
        command += ["-o", str(Path(directory) / "test")]
        compile_result = subprocess.run(command, capture_output=True, text=True)
        if compile_result.returncode:
            raise AssertionError(compile_result.stderr)
        return subprocess.run([str(Path(directory) / "test")], capture_output=True, text=True)


class StoreIndexMetadataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, str(ROOT / "scripts/firmware"))
        from prepare_patched_component import prepare
        cls.workspace = tempfile.TemporaryDirectory(prefix="store-index-component-")
        cls.addClassCleanup(cls.workspace.cleanup)
        directory = Path(cls.workspace.name)
        manifest = Path(os.environ.get("ESPOCKET_STORE_PATCH_MANIFEST", ROOT / "firmware/patches/espressif__brookesia_app_store/0.8.2/manifest.json"))
        cls.patched = prepare(ROOT / "firmware/managed_components/espressif__brookesia_app_store", manifest, directory / "patched")
        import shutil
        cls.baseline = directory / "baseline"
        shutil.copytree(cls.patched, cls.baseline)
        # Reconstruct the exact previous production source, including patches 001–007.
        subprocess.run(["patch", "--batch", "-R", "-p1", "-i", str(manifest.parent / "008-load-index-metadata-off-owner.patch")], cwd=cls.baseline, check=True, capture_output=True)

    def test_previous_production_owner_times_out(self):
        result = run_component(self.baseline)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("reader_error=snapshot_owner_timeout protocol_error=invalid_state", result.stderr)
        self.assertIn("sync_reads=9", result.stderr)

    def test_async_cache_order_failures_and_late_callbacks(self):
        result = run_component(self.patched, sanitize=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("sync_reads=0", result.stderr)
        self.assertIn("late-callback cases PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
