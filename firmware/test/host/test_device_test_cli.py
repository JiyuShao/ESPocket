"""Exercise the actual CLI from outside the checkout, with no physical transport."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENTRIES = ('run_device_tests.py', 'interaction_driver.py')


class DeviceTestCliTest(unittest.TestCase):
    def test_help_does_not_need_a_device_or_pyserial(self):
        with tempfile.TemporaryDirectory() as directory:
            for entry in ENTRIES:
                with self.subTest(entry=entry):
                    result = subprocess.run(
                        [sys.executable, '-B', str(ROOT / 'scripts/firmware' / entry), '--help'],
                        cwd=directory, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('--expected-image', result.stdout)
                    self.assertIn('--suite {navigation,native-hello,runtime-hello,cards,surfaces,apps,runtime-confirm,reclaim-native,reclaim-runtime,resources,settings-brightness,audio-playback,store-online}', result.stdout)

    def test_suite_choice_accepts_native_hello_and_rejects_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            for entry in ENTRIES:
                with self.subTest(entry=entry):
                    command = [sys.executable, '-B', str(ROOT / 'scripts/firmware' / entry)]
                    valid = subprocess.run(command + ['--suite', 'native-hello', '--help'],
                                           cwd=directory, capture_output=True, text=True)
                    self.assertEqual(valid.returncode, 0, valid.stderr)
                    invalid = subprocess.run(command + ['--suite', 'not-a-suite', '--help'],
                                             cwd=directory, capture_output=True, text=True)
                    self.assertEqual(invalid.returncode, 2)
                    self.assertIn('invalid choice', invalid.stderr)

        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            (temporary / 'serial.py').write_text(
                "def Serial(*args, **kwargs):\n    raise OSError('controlled transport failure')\n")
            environment = {**os.environ, 'PYTHONPATH': directory + os.pathsep + os.environ.get('PYTHONPATH', ''),
                           'PYTHONDONTWRITEBYTECODE': '1'}
            for entry in ENTRIES:
                with self.subTest(entry=entry):
                    output = temporary / entry
                    # This case owns transport-failure evidence only. The lease
                    # boundary is covered separately below and by device tests.
                    launcher = (
                        'import runpy,sys;sys.path.insert(0,' + repr(str(ROOT)) + ');'
                        'sys.path.insert(0,' + repr(str(ROOT / 'scripts/firmware')) + ');'
                        'from scripts.agents import device;'
                        'device.require_managed=lambda *a,**k:None;'
                        'device.publish_managed_report=lambda *a,**k:None;'
                        'sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name="__main__")')
                    result = subprocess.run(
                        [sys.executable, '-B', '-c', launcher, str(ROOT / 'scripts/firmware' / entry),
                         '--suite', 'cards', '--port', 'fake-port', '--device-id', 'fake-board',
                         '--expected-image', 'fake-image', '--output', str(output),
                         *(['--profile', str(ROOT / 'scripts/firmware/interaction-profile-466.json')]
                           if entry == 'interaction_driver.py' else [])],
                        cwd=directory, env=environment, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    reports = list(output.glob('*/report.json'))
                    self.assertEqual(len(reports), 1)
                    report = json.loads(reports[0].read_text())
                    self.assertEqual(report['status'], 'FAIL')
                    self.assertEqual(report['testSuite'], 'cards')
                    self.assertEqual(report['expectedImage'], 'fake-image')
                    self.assertIn('controlled transport failure', report['error'])
                    self.assertFalse(report['physicalInputVerified'])
                    self.assertFalse(report['visualVerified'])
                    self.assertTrue((reports[0].parent / 'serial.log').is_file())


    def test_unmanaged_cli_rejects_before_transport_or_output(self):
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            (temporary / 'serial.py').write_text("raise AssertionError('serial imported before guard')\n")
            environment = {**os.environ, 'PYTHONPATH': directory + os.pathsep + os.environ.get('PYTHONPATH', ''),
                           'PYTHONDONTWRITEBYTECODE': '1'}
            for name in tuple(environment):
                if name.startswith('ESPOCKET_DEVICE_'):
                    environment.pop(name)
            for entry in ENTRIES:
                with self.subTest(entry=entry):
                    output = temporary / entry
                    result = subprocess.run(
                        [sys.executable, '-B', str(ROOT / 'scripts/firmware' / entry),
                         '--port', 'fake-port', '--device-id', 'fake-board', '--expected-image', 'fake-image',
                         '--output', str(output)], cwd=directory, env=environment, capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('active managed device lease', result.stderr)
                    self.assertNotIn('serial imported before guard', result.stderr)
                    self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
