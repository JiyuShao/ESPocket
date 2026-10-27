"""Run production status methods with real battery JSON decoding and controlled Owners.

Service transport, timers and GUI are adapters; no hardware or pixel claims.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

OWNER = Path(__file__).resolve().parents[1]
MANAGED = OWNER.parents[1] / 'managed_components'


class StatusPresentationTest(unittest.TestCase):
    def test_owner_mapping_failure_recovery_and_late_callbacks(self):
        support = OWNER / 'test/support/status'
        source = (OWNER / 'src/shell_status.cpp').read_text()
        # Substitute only the hardware-heavy include; execute all production methods.
        source = source.replace('#include "shell_internal.hpp"', '#include "fixture.hpp"', 1)
        with tempfile.TemporaryDirectory(prefix='espocket-status-') as directory:
            source_path = Path(directory) / 'status.cpp'
            source_path.write_text(source + '\n' + (support / 'scenarios.cpp').read_text())
            binary = Path(directory) / 'status'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread', '-DBOOST_NO_USER_CONFIG',
                '-I', str(support),
                '-I', str(MANAGED / 'espressif__esp-boost/src'),
                '-I', str(MANAGED / 'espressif__brookesia_lib_utils/include'),
                '-I', str(MANAGED / 'espressif__brookesia_hal_interface/include'),
                str(source_path), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)
