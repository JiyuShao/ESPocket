import importlib.util
import tempfile
import unittest
from unittest import mock
from pathlib import Path


RUNNER = Path(__file__).parents[1] / "security_monitor_runner.py"
spec = importlib.util.spec_from_file_location("security_monitor_runner", RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class _Rpc:
    def __init__(self, fail_at):
        self.fail_at = fail_at

    def sync(self):
        if self.fail_at == "sync":
            raise RuntimeError("application log before ROM")

    def command(self, *args, **kwargs):
        if self.fail_at == "query":
            raise RuntimeError("query was not answered")
        return (1, b"X" * 20, b"")


class SecurityMonitorRunnerTests(unittest.TestCase):
    def test_explicit_port_wins_over_legacy_default(self):
        with mock.patch.dict("os.environ", {"ESPOCKET_DEVICE_PORT": "/dev/cu.usbmodem2101"}, clear=False):
            self.assertEqual(runner.selected_port("/dev/cu.usbmodem2101"), "/dev/cu.usbmodem2101")

    def test_explicit_port_propagates_into_transport_adapter(self):
        adapter = type("Adapter", (), {"PORT": "/dev/cu.usbmodem101"})
        self.assertEqual(runner.configure_transport_port(adapter, "/dev/cu.usbmodem2101"), "/dev/cu.usbmodem2101")
        self.assertEqual(adapter.PORT, "/dev/cu.usbmodem2101")

    def run_case(self, fail_at, rx):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "rx.raw").write_bytes(rx)
            report_path = root / "report.json"
            report = runner.run(object(), _Rpc(fail_at), lambda: True, report_path)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(report["rx_prefix"])
            return report

    def test_ascii_boot_log_is_classified_before_rom_sync(self):
        report = self.run_case("sync", b"HalIface: Network:SntpClient\r\n")
        self.assertFalse(report["rom_sync_observed"])
        self.assertFalse(report["query_sent"])
        self.assertEqual(report["boot_log_classification"], "ascii_boot_log")

    def test_query_failure_records_sync_but_not_success(self):
        report = self.run_case("query", b"\xc0\x01")
        self.assertTrue(report["rom_sync_observed"])
        self.assertTrue(report["query_sent"])
        self.assertEqual(report["boot_log_classification"], "binary_or_empty")


if __name__ == "__main__":
    unittest.main()
