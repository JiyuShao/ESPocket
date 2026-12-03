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

    def test_composed_watch_face_failures(self):
        self.run_scenario('composed_failures.cpp', composed=True)

    def run_scenario(self, scenario, composed=False):
        support = OWNER / 'test/support'
        with tempfile.TemporaryDirectory(prefix='espocket-watchface-') as directory:
            binary = Path(directory) / 'test'
            include_dirs = [support / 'watchface', support / 'overlay', OWNER / 'include', OWNER / 'src']
            if composed:
                include_dirs.insert(0, support / 'watchface')
            defines = ['-DESPOCKET_TEST_WATCH_FACE']
            if composed:
                defines.append('-DESPOCKET_COMPOSED_WATCH_FACE')
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                '-fno-access-control', *defines,
                *sum((['-I', str(path)] for path in include_dirs), []),
                *[str(OWNER / 'src' / name) for name in (
                    'shell_overlay.cpp', 'shell_keyboard.cpp', 'shell_message_dialog.cpp',
                    'shell_gesture.cpp', 'watch_face.cpp', 'watch_face_preference.cpp', 'shell_watch_face.cpp')],
                str(support / 'overlay/shell_host_fixture.cpp'),
                str(support / 'watchface' / scenario), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)
