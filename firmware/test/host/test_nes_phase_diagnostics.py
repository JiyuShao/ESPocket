"""Exercise the fixture-only production NES aggregation and its compiled-out form."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare

COMPONENT = 'espressif__brookesia_emulation_nes'


def definitions(component):
    text = (component / 'include/brookesia/emulation_nes/emulation_nes.hpp').read_text()
    return text[text.index('    struct FrameStepStats {'):text.index('    class Runtime;')]


def exercise(component, enabled):
    # Compile the actual nested production types, without the service dependencies.
    code = '#include <cstdint>\n#include <cassert>\nstruct Probe {\n' + definitions(component) + '\n};\n'
    if enabled:
        code += r'''
int main() {
    Probe::PhaseDiagnosticWindow p;
    assert(p.mean(0, 0) == 0);
    p.frame({10, 8, 2, true}, 1000, 22000);
    p.frame({5, 0, 0, false}, 27000, 34000);
    assert(p.frames == 2 && p.draws == 1 && p.emulate_ms == 15 && p.convert_ms == 8 && p.present_ms == 2);
    assert(p.step_us == 28000 && p.gaps == 1 && p.gap_us == 5000);
    assert(p.mean(p.emulate_ms, p.frames) == 7.5 && p.mean(p.convert_ms, p.draws) == 8);
    p.audio({0, 0, 0, 1});
    p.audio({4, 2128, 1, 73});
    assert(p.flushes == 2 && p.flush_ms == 74 && p.active_flushes == 1 && p.active_flush_ms == 73);
    const auto previous = p;
    p.reset_window();
    assert(p.frames == 0 && p.draws == 0 && p.flushes == 0 && p.has_previous && p.previous_end_us == 34000);
    p.frame({4, 7, 1, true}, 41000, 55000);
    assert(p.frames == 1 && p.gaps == 1 && p.gap_us == 7000 && p.step_us == 14000);
    assert(previous.frames == 2 && previous.active_flushes == 1);
    p = {};
    p.frame({1, 0, 0, false}, 100000, 102000);
    assert(p.gaps == 0 && p.frames == 1 && p.step_us == 2000);
}
'''
    else:
        code += 'int main() { Probe::FrameStepStats p; assert(!p.drew_video); }\n'
    with tempfile.TemporaryDirectory(prefix='nes-phase-host-') as temporary:
        directory = Path(temporary)
        source, binary = directory / 'test.cpp', directory / 'test'
        source.write_text(code)
        flags = ['-std=c++23', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                 '-fno-omit-frame-pointer', f'-DCONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST={int(enabled)}']
        subprocess.run([os.environ.get('CXX', 'clang++'), *flags, str(source), '-o', str(binary)],
                       check=True, capture_output=True, text=True)
        subprocess.run([str(binary)], check=True, capture_output=True, text=True)
        if not enabled:
            result = subprocess.run([os.environ.get('CXX', 'clang++'), *flags, '-E', str(source)],
                                    check=True, capture_output=True, text=True)
            assert 'PhaseDiagnosticWindow' not in result.stdout, 'ordinary build retains fixture aggregation'


class NesPhaseDiagnosticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix='nes-phase-patched-')
        cls.component = prepare(ROOT / 'firmware/managed_components' / COMPONENT,
                                ROOT / 'firmware/patches' / COMPONENT / '0.8.2/manifest.json',
                                Path(cls.directory.name) / 'nes')

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_actual_fixture_aggregates_frame_audio_and_window_boundaries(self):
        exercise(self.component, True)

    def test_ordinary_build_compiles_aggregation_out(self):
        exercise(self.component, False)


if __name__ == '__main__':
    unittest.main()
