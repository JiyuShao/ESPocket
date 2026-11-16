"""Execute USB protocol and Developer Mode contracts without hardware."""

from pathlib import Path
import os
import subprocess
import tempfile
import unittest

COMPONENT = Path(__file__).resolve().parents[1]


class ProtocolHostTest(unittest.TestCase):
    def test_touch_admission_and_single_worker(self):
        with tempfile.TemporaryDirectory(prefix='espocket-touch-owner-') as directory:
            binary = Path(directory) / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                '-fsanitize=address,undefined', '-I', str(COMPONENT / 'include'),
                str(COMPONENT / 'src/test_input_queue.cpp'),
                str(COMPONENT / 'src/touch_input_sequence.cpp'),
                str(COMPONENT / 'test/test_touch_input_owner.cpp'), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)

    def test_developer_mode_and_protocol(self):
        with tempfile.TemporaryDirectory(prefix='espocket-protocol-test-') as directory:
            binary = Path(directory) / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread', '-I', str(COMPONENT / 'include'),
                str(COMPONENT / 'src/developer_mode.cpp'),
                str(COMPONENT / 'src/test_protocol.cpp'),
                str(COMPONENT / 'src/screenshot.cpp'),
                str(COMPONENT / 'src/test_input_queue.cpp'),
                str(COMPONENT / 'src/touch_input_sequence.cpp'),
                str(COMPONENT / 'src/owner_snapshot_queue.cpp'),
                str(COMPONENT / 'test/test_test_protocol.cpp'), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    unittest.main()
