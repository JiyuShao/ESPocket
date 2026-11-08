import importlib.util
import struct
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
        self.calls = []

    def sync(self):
        if self.fail_at == "sync":
            raise RuntimeError("application log before ROM")

    def command(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.fail_at == "query":
            raise RuntimeError("query was not answered")
        return (1, b"X" * 20, b"")


class SecurityMonitorRunnerTests(unittest.TestCase):
    class _SyncHost:
        @staticmethod
        def slip_decode(frame, _size):
            return frame[1:-1]

    class _SyncIO:
        def __init__(self, frames):
            self.frames = list(frames)

        def read_frame(self, *_args):
            return self.frames.pop(0)

    class _SyncRpc:
        def __init__(self, frames):
            self.io = SecurityMonitorRunnerTests._SyncIO(frames)
            self.host = SecurityMonitorRunnerTests._SyncHost()
            self.clock = type("Clock", (), {"left": lambda _self: 1.0})()
            self.calls = []

        def command(self, *args, **kwargs):
            self.calls.append((args, kwargs))
            return (0x20120707, b"\0" * 4, b"")

    class _Clock:
        def left(self, _timeout):
            return 1.0

    class _FrameIO:
        def __init__(self, data):
            self.data = bytearray(data)
            self.clock = SecurityMonitorRunnerTests._Clock()

        def check_fd(self):
            return None

        def byte(self, _timeout):
            if not self.data:
                raise RuntimeError("frame deadline")
            return self.data.pop(0)

    def test_rom_banner_is_skipped_before_slip_frame(self):
        io = self._FrameIO(b"ESP-ROM:esp32s3-20231107\r\n\xc0abc\xc0")
        self.assertEqual(runner.read_frame_allow_rom_banner(io, 32, 1), b"\xc0abc\xc0")

    def test_known_multi_line_rom_banner_is_skipped_before_slip_frame(self):
        io = self._FrameIO(
            b"ESP-ROM:esp32s3-20231107\r\n"
            b"Build:Mar 27 2021\r\n"
            b"rst:0x1 (POWERON),boot:0x8 (SPI_FAST_FLASH_BOOT)\r\n"
            b"mode:DIO, clock div:1\r\n"
            b"load:0x3fce3800,len:0x1234\r\n"
            b"entry 0x403c98ac\r\n"
            b"\xc0abc\xc0"
        )
        self.assertEqual(runner.read_frame_allow_rom_banner(io, 32, 1), b"\xc0abc\xc0")

    def test_two_complete_rom_blocks_are_skipped_before_slip_frame(self):
        io = self._FrameIO(
            b"ESP-ROM:esp32s3-20231107\r\nBuild:Mar 27 2021\r\nrst:0x1\r\n"
            b"Saved PC:0x403c98ac\r\nwaiting for download\r\n"
            b"ESP-ROM:esp32s3-20231107\r\nBuild:Mar 27 2021\r\nrst:0x1\r\n"
            b"Saved PC:0x403c98ac\r\nwaiting for download\r\n"
            b"\xc0abc\xc0"
        )
        self.assertEqual(runner.read_frame_allow_rom_banner(io, 32, 1), b"\xc0abc\xc0")

    def test_third_rom_block_is_rejected(self):
        io = self._FrameIO(
            b"ESP-ROM:one\r\nwaiting for download\r\n"
            b"ESP-ROM:two\r\nwaiting for download\r\n"
            b"ESP-ROM:three\r\n"
        )
        with self.assertRaisesRegex(RuntimeError, "unexpected non-SLIP"):
            runner.read_frame_allow_rom_banner(io, 32, 1)

    def test_unknown_rom_preamble_line_remains_fail_closed(self):
        io = self._FrameIO(b"ESP-ROM:esp32s3-20231107\r\nI (12) app booted\r\n")
        with self.assertRaisesRegex(RuntimeError, "unexpected non-SLIP"):
            runner.read_frame_allow_rom_banner(io, 32, 1)

    def test_second_rom_banner_is_not_resynchronized(self):
        io = self._FrameIO(b"ESP-ROM:esp32s3-20231107\r\n\xc0abc\xc0ESP-ROM:unexpected\r\n")
        self.assertEqual(runner.read_frame_allow_rom_banner(io, 32, 1), b"\xc0abc\xc0")
        with self.assertRaisesRegex(RuntimeError, "unexpected non-SLIP"):
            runner.read_frame_allow_rom_banner(io, 32, 1)

    def test_arbitrary_ascii_log_remains_fail_closed(self):
        io = self._FrameIO(b"I (123) app booted\r\n")
        with self.assertRaisesRegex(RuntimeError, "unexpected non-SLIP"):
            runner.read_frame_allow_rom_banner(io, 32, 1)

    def test_explicit_port_wins_over_legacy_default(self):
        with mock.patch.dict("os.environ", {"ESPOCKET_DEVICE_PORT": "/dev/cu.usbmodem2101"}, clear=False):
            self.assertEqual(runner.selected_port("/dev/cu.usbmodem2101"), "/dev/cu.usbmodem2101")

    def test_sync_accepts_real_twelve_byte_first_frame(self):
        def frame(value=0x20120707):
            body = struct.pack("<BBHI", 1, 8, 4, value) + b"\0" * 4
            return b"\xc0" + body + b"\xc0"

        rpc = self._SyncRpc([frame()] * 8)
        runner.sync_once(rpc)
        self.assertEqual(len(rpc.calls), 1)
        args, kwargs = rpc.calls[0]
        self.assertEqual(args[0], 8)
        self.assertEqual(kwargs, {"response_bytes": 4, "status_bytes": 0})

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

    def test_query_uses_four_byte_status_tail(self):
        with tempfile.NamedTemporaryFile() as output:
            rpc = _Rpc(None)
            report = runner.run(object(), rpc, lambda: True, Path(output.name))
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(rpc.calls[-1][0][0], 20)
            self.assertEqual(rpc.calls[-1][1], {"response_bytes": 20, "status_bytes": 4})


if __name__ == "__main__":
    unittest.main()
