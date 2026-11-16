"""The full-build deadline fixture returns a runnable native executable."""
from pathlib import Path
import os
import stat
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'firmware/test/host/fixtures/runtime_startup_deadline'))
from runtime_deadline_build import Build


class RuntimeDeadlineBuildTest(unittest.TestCase):
    def test_full_build_returns_executable_with_source_bytes_and_mode(self):
        with tempfile.TemporaryDirectory(prefix='espocket-deadline-build-') as temporary:
            root = Path(temporary)
            fixture = root / 'fixture'
            fixture.mkdir()
            (fixture / 'CMakeLists.txt').write_text(
                'cmake_minimum_required(VERSION 3.16)\n'
                'project(deadline_copy_regression C)\n'
                'add_executable(native_proof main.c)\n'
                'target_compile_definitions(native_proof PRIVATE '
                'STARTUP_TIMEOUT_MS=${STARTUP_TIMEOUT_MS})\n'
            )
            (fixture / 'main.c').write_text(
                '#include <stdio.h>\n'
                'int main(void) { printf("budget=%d\\n", STARTUP_TIMEOUT_MS); return 0; }\n'
            )
            # Supply a tiny fixture instead of preparing the unrelated full SDK.
            # Keep the actual binary() and run() methods, including CMake execution.
            build = Build.__new__(Build)
            build.root = root
            build.fixture = fixture
            build.crypto = root / 'crypto'
            build.reuse = None
            build.output = root / 'output'
            build.output.mkdir()
            build.records = []

            for budget in (100, 200, 0):
                with self.subTest(budget=budget):
                    # Pin old target outputs newer than configure metadata so
                    # the stale-budget regression cannot depend on scheduling
                    # within Make's one-second timestamp resolution.
                    future = time.time() + 60
                    target = build.output / 'build/CMakeFiles/native_proof.dir'
                    for path in target.rglob('*.o'):
                        os.utime(path, (future, future))
                    previous = build.output / 'build/native_proof'
                    if previous.exists():
                        os.utime(previous, (future, future))
                    binary = build.binary(budget)
                    source = build.output / 'build/native_proof'
                    self.assertEqual(binary, build.output / f'proof-{budget}')
                    self.assertEqual(binary.read_bytes(), source.read_bytes())
                    self.assertEqual(
                        build.run([binary], build.output, 8), f'budget={budget}\n'
                    )
                    self.assertEqual(
                        stat.S_IMODE(binary.stat().st_mode),
                        stat.S_IMODE(source.stat().st_mode),
                    )


if __name__ == '__main__':
    unittest.main()
