"""Reject repeated acceptance input after the real dialog callback records a result."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

OWNER = Path(__file__).resolve().parents[1]


class OverlayAcceptanceTargetTest(unittest.TestCase):
    def test_pending_choice_does_not_admit_a_second_trace(self):
        adapter = OWNER.parent / 'espocket_test_adapter'
        support = OWNER / 'test/support/overlay'
        with tempfile.TemporaryDirectory(prefix='espocket-overlay-acceptance-') as directory:
            binary = Path(directory) / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                '-DCONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST=1',
                '-I', str(support), '-I', str(OWNER / 'include'), '-I', str(OWNER / 'src'),
                '-I', str(adapter / 'include'),
                *[str(OWNER / 'src' / name) for name in (
                    'shell_overlay.cpp', 'shell_keyboard.cpp', 'shell_message_dialog.cpp', 'shell_gesture.cpp')],
                str(support / 'shell_host_fixture.cpp'),
                str(adapter / 'src/touch_input_sequence.cpp'),
                str(adapter / 'src/test_input_queue.cpp'),
                str(support / 'acceptance_target_scenarios.cpp'), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)
