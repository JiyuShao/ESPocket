"""Resource errors must invalidate startup even when the Shell still starts."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from firmware.test.device.support.resource_checks import resource_failure, startup_verdict

spec = importlib.util.spec_from_file_location('resource_boot_probe', ROOT / 'scripts/firmware/diagnose_syscore_boot.py')
BOOT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BOOT)

FAILED_BOOT = (b'I (7913) wifi:Init static rx buffer size: 1600\n'
               b'W (7914) wifi:malloc buffer fail\n'
               b'E (7914) wifi:Expected to init 10 rx buffer, actual is 8\n'
               b'E (7922) HalAdpt: Checked ESP error: ESP_ERR_NO_MEM(257)\n'
               b'I (24427) ESPocket.System: ESPocket started\n')


class ResourceChecksTest(unittest.TestCase):
    def test_clean_startup_and_absent_marker_are_distinct(self):
        self.assertEqual(startup_verdict(b'I ESPocket.System: ESPocket started\n')[0], 0)
        self.assertEqual(startup_verdict(b'I wifi:Init static rx buffer num: 10\n')[0], 2)
        self.assertEqual(startup_verdict(b'RX @ESPTEST {"text":"ESPocket started"}\n')[0], 2)
        self.assertEqual(startup_verdict(b'@ESPTEST {"text":"panic_abort"}\nESPocket started\n')[0], 0)

    def test_partial_driver_allocation_invalidates_later_success_marker(self):
        self.assertEqual(startup_verdict(FAILED_BOOT)[0], 1)
        self.assertEqual(startup_verdict(
            b'wifi:Expected to init 10 rx buffer, actual is 8\nESPocket started\n')[0], 1)

    def test_other_memory_and_storage_failures_invalidate_startup(self):
        for line in (b'InternalError: out of memory', b'Failed to allocate display buffer',
                     b'CORRUPT HEAP: Bad head at 0x123', b'Stack canary watchpoint triggered',
                     b'write error: ENOSPC', b'littlefs: LFS_ERR_NOSPC',
                     b'ESP_ERR_NVS_NOT_ENOUGH_SPACE', b'ESP_ERR_NVS_NO_FREE_PAGES',
                     b'Guru Meditation Error: panic'):
            with self.subTest(line=line):
                self.assertEqual(startup_verdict(line + b'\nESPocket started\n')[0], 1)

    def test_i2s_dma_allocation_failures_invalidate_successful_ui(self):
        for line in (
            b'E i2s_common: i2s_alloc_dma_desc(542): allocate DMA buffer failed',
            b'E i2s_std: i2s_std_set_slot(158): allocate memory for dma descriptor failed',
        ):
            with self.subTest(line=line):
                self.assertEqual(resource_failure(line), 'memory_allocation')
                self.assertEqual(startup_verdict(line + b'\nESPocket started\n')[0], 1)
        self.assertIsNone(resource_failure(
            b'RX @ESPTEST {"text":"allocate DMA buffer failed"}'))

    def test_telemetry_and_safe_admission_denial_are_not_allocation_failures(self):
        for line in (b'M6_RESOURCE sample=1 internal_free=25807 psram_free=100000',
                     b'Init static rx buffer num: 10', b'Expected to init 10 rx buffer, actual is 10',
                     b'insufficient_install_space', b'install_capacity_unavailable',
                     b'Skip App Store download due to insufficient space',
                     b'@ESPTEST {"text":"out of memory"}',
                     b'RX @ESPTEST {"text":"No space left on device"}'):
            with self.subTest(line=line):
                self.assertIsNone(resource_failure(line))

    def test_offline_cli_fails_real_pattern_and_does_not_echo_secret_log_content(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / 'boot.log'
            for data, expected in ((FAILED_BOOT + b'password=private-test-value\n', 1),
                                   (b'ESPocket started\n', 0), (b'', 2)):
                log.write_bytes(data)
                result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/firmware/check_resource_log.py'),
                                         '--log', str(log), '--require-startup'],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                report = json.loads(result.stdout)
                self.assertFalse(report['resource_budget_validated'])
                self.assertNotIn('private-test-value', result.stdout)
                if expected == 1:
                    self.assertEqual(report['status'], 'FAIL')
                    self.assertEqual(len(report['failures']), 3)

    def test_actual_boot_monitor_does_not_accept_degraded_startup(self):
        class Monitor:
            in_waiting = len(FAILED_BOOT)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def read(self, count):
                return FAILED_BOOT

        with patch.dict(sys.modules, {'serial': SimpleNamespace(Serial=lambda *args, **kwargs: Monitor())}), \
             patch.object(BOOT, 'reset_board'), \
             patch.object(BOOT, 'require_managed'), \
             patch.object(sys, 'argv', ['probe', '--port', 'unused']), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(BOOT.main(), 1)
        self.assertIn('resource', output.getvalue())


if __name__ == '__main__':
    unittest.main()
