"""Exercise the production catalog renderer, persistence, and Shell lifecycle."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

OWNER = Path(__file__).resolve().parents[1]


class WatchFaceTest(unittest.TestCase):
    def test_shell_watch_face_lifecycle(self):
        self.run_scenario('scenarios.cpp')

    def test_shell_companion_input_storage_and_lifecycle(self):
        self.run_scenario('shell_companion_scenarios.cpp')

    def run_scenario(self, scenario):
        support = OWNER / 'test/support'
        with tempfile.TemporaryDirectory(prefix='espocket-watchface-') as directory:
            binary = Path(directory) / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                '-fno-access-control', '-DESPOCKET_TEST_WATCH_FACE',
                '-I', str(support / 'watchface'), '-I', str(support / 'overlay'),
                '-I', str(OWNER / 'include'), '-I', str(OWNER / 'src'),
                *[str(OWNER / 'src' / name) for name in (
                    'shell_overlay.cpp', 'shell_keyboard.cpp', 'shell_message_dialog.cpp',
                    'shell_gesture.cpp', 'watch_face.cpp', 'watch_face_preference.cpp', 'shell_watch_face.cpp',
                    'companion.cpp', 'shell_companion.cpp')],
                str(support / 'overlay/shell_host_fixture.cpp'),
                str(support / 'watchface' / scenario), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)
