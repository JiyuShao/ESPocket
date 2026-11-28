"""Real Shell stop/filter/captured callbacks; controlled LVGL and resource seams.

This is a manually assembled Shell stop boundary, not full ProductSystem startup
or physical input/GUI-thread evidence. Existing lifecycle tests remain separate.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

COMPONENT = Path(__file__).resolve().parents[1]
SUPPORT = COMPONENT / 'test/support/stop_filter_cleanup'


def method(source, signature):
    begin = source.index(signature)
    brace = source.index('{', begin)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[begin:end]


def real_methods():
    overlay = (COMPONENT / 'src/shell_overlay.cpp').read_text()
    status = (COMPONENT / 'src/shell_status.cpp').read_text()
    controls = (COMPONENT / 'src/shell_quick_settings.cpp').read_text()
    start = (COMPONENT / 'src/circular_shell.cpp').read_text()
    navigation = (COMPONENT / 'src/shell_navigation.cpp').read_text()
    stop = overlay[overlay.index('std::expected<void, std::string> CircularShell::on_stop('):overlay.rindex('} // namespace espocket')]
    stop_status = status[status.index('void CircularShell::stop_status()'):status.index('void CircularShell::refresh_status()')]
    close_controls = controls[controls.index('void CircularShell::close_quick_controls()'):controls.rindex('} // namespace espocket')]
    callbacks = start[start.index('    launcher_connection_ = context.gui().subscribe_action('):start.index('    launcher_generation_ = UINT64_MAX;')]
    gesture = navigation[navigation.index('    gesture_connection_ = display.connect_touch_gesture('):navigation.index('    if (!gesture_connection_.connected())')]
    input_methods = [method(navigation, signature) for signature in [
        'std::expected<void, std::string> CircularShell::handle_gesture(',
        'std::expected<void, std::string> CircularShell::inject_synthetic_touch(',
        'std::expected<void, std::string> CircularShell::finish_synthetic_touch(',
        'void CircularShell::cancel_gesture_input()']]
    return '\n'.join((*input_methods, stop, stop_status, close_controls,
        'std::expected<void, std::string> CircularShell::capture_callbacks(core::AppContext &context) {\n' + callbacks + 'return {};\n}',
        'void CircularShell::capture_gesture(DisplayService &display) {\nOutput output_value; auto *output = &output_value;\n' + gesture + '}'))


class StopFilterCleanupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='shell-stop-filter-')
        cls.addClassCleanup(cls.temporary.cleanup)
        directory = Path(cls.temporary.name)
        source = (SUPPORT / 'fixture.cpp').read_text().replace('// REAL_METHODS', real_methods())
        cpp = directory / 'test.cpp'
        cpp.write_text(source)
        cls.binary = directory / 'test'
        subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-fsanitize=address,undefined',
            '-fno-omit-frame-pointer', '-g', '-I', str(SUPPORT), '-I', str(COMPONENT / 'include'),
            '-I', str(COMPONENT / 'src'), str(cpp), str(COMPONENT / 'src/shell_gesture.cpp'),
            '-o', str(cls.binary)], check=True)

    def run_case(self, name):
        subprocess.run([str(self.binary), name], check=True, timeout=10)

    def test_installed_filter_refusal_revokes_resources_and_allows_safe_retry(self):
        self.run_case('refusal')

    def test_filter_absent_is_single_variable_causal_control(self):
        self.run_case('absent')

    def test_lock_success_is_single_variable_causal_control(self):
        self.run_case('available')

    def test_independent_overlay_failure_keeps_its_diagnostic(self):
        self.run_case('overlay')

    def test_inflight_provider_drains_before_owner_revocation(self):
        self.run_case('barrier')

    def test_late_synthetic_cleanup_cannot_readmit_input(self):
        self.run_case('synthetic')
