"""Compile actual fixture recorder, SDK adapters and applied worker/frame hook scopes.

Host call boundaries are synthetic, never target CPU residency or watchdog proof.
"""
from pathlib import Path
import os
import json
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import inventory, prepare

APP = ROOT / 'firmware/native_apps/nes_mario/src'
GUARD = 'CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST'


def block(text, start):
    left = text.index('{', start)
    depth, right = 1, left + 1
    while depth:
        depth += (text[right] == '{') - (text[right] == '}')
        right += 1
    return text[start:right]


class NesDispatchIdleTraceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix='nes-trace-host-')
        cls.addClassCleanup(cls.directory.cleanup)
        cls.root = Path(cls.directory.name)
        sdk = Path(os.environ.get('ESPOCKET_NES_TRACE_SDK_INPUT', ROOT / 'firmware/managed_components'))
        cls.components = {}
        for name in ('espressif__brookesia_lib_utils', 'espressif__brookesia_emulation_nes'):
            cls.components[name] = prepare(sdk / name,
                ROOT / 'firmware/patches' / name / '0.8.2/manifest.json', cls.root / name)
        # These stand in only for hardware APIs; the real App adapter .cpp is compiled.
        (cls.root / 'esp_attr.h').write_text('#define DRAM_ATTR\n#define IRAM_ATTR\n')
        (cls.root / 'esp_timer.h').write_text('#include <cstdint>\nint64_t esp_timer_get_time();\n')
        (cls.root / 'esp_freertos_hooks.h').write_text('''
using UBaseType_t = unsigned;
using esp_freertos_idle_cb_t = bool (*)();
int esp_register_freertos_idle_hook_for_cpu(esp_freertos_idle_cb_t, UBaseType_t);
void esp_deregister_freertos_idle_hook_for_cpu(esp_freertos_idle_cb_t, UBaseType_t);
int xPortGetCoreID();
''')

    def harness(self, missing_dispatch=False):
        scheduler = (self.components['espressif__brookesia_lib_utils'] / 'src/task_scheduler.cpp').read_text()
        nes = self.components['espressif__brookesia_emulation_nes']
        impl = (nes / 'src/private/nes_impl.hpp').read_text()
        frame = (nes / 'src/nes_frame_task.cpp').read_text()
        # Compile the actual applied helper and the complete worker while/catch block.
        helper = scheduler[:scheduler.index('/*')]
        self.assertEqual(helper, impl[:impl.index('#pragma once')])
        start = scheduler.index('            while (!boost::this_thread::interruption_requested()')
        worker = block(scheduler, start)
        if missing_dispatch:
            worker = worker.replace('FixtureNesTraceScope dispatch_trace(1, fixture_trace_worker);',
                                    '(void)fixture_trace_worker;')
        fstart = frame.index('    {\n#if', frame.index('    FrameStepStats stats;'))
        frame_scope = block(frame, fstart)
        estart = impl.rfind('            {', 0, impl.index('FixtureNesTraceScope emulate_trace'))
        emulate_scope = block(impl, estart)
        # Keep the actual producer preamble first: sdkconfig loading must not be
        # masked by the recorder or another SDK header having loaded it already.
        return helper + r'''
#include <cassert>
#include <cstdint>
#include <string>
#include <stdexcept>
#include <chrono>
#include <cstdio>
#include "nes_dispatch_idle_trace.hpp"
#include "esp_freertos_hooks.h"
static int core = 1, registration_result = 0, registrations = 0, deregistrations = 0;
static uint64_t clock_us = 100;
static esp_freertos_idle_cb_t idle_callback = nullptr, retired_callback = nullptr;
int64_t esp_timer_get_time() { return static_cast<int64_t>(clock_us += 100); }
int xPortGetCoreID() { return core; }
int esp_register_freertos_idle_hook_for_cpu(esp_freertos_idle_cb_t cb, unsigned cpu) {
    assert(cpu == 1); ++registrations;
    if (!registration_result) idle_callback = cb;
    return registration_result;
}
void esp_deregister_freertos_idle_hook_for_cpu(esp_freertos_idle_cb_t cb, unsigned cpu) {
    assert(cpu == 1 && cb == idle_callback);
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    assert(!espocket_nes_trace_snapshot_v1.armed.load());
#endif
    retired_callback = cb; idle_callback = nullptr; ++deregistrations;
}
''' + r'''
static int mode = 0, emulations = 0;
void nes_emulate(bool) { ++emulations; }
bool frame_step(bool draw_video, void *) {
    if (mode == 4) return false;
''' + emulate_scope + r'''
    return true;
}
bool frame_call() { bool draw_video = true; void *stats = nullptr;
''' + frame_scope.replace('&stats', 'stats') + r'''
    return true;
}
namespace boost {
struct thread_interrupted {};
namespace chrono { struct milliseconds { explicit milliseconds(int) {} }; }
namespace this_thread {
bool interruption_requested() { return false; }
void sleep_for(chrono::milliseconds) { if (mode == 3) throw thread_interrupted(); }
}}
#define BROOKESIA_LOGD(...) ((void)0)
#define BROOKESIA_LOGE(...) ((void)0)
struct Context {
    int calls = 0;
    bool stopped() { return calls >= 2; }
    size_t run_one() {
        ++calls;
        if (mode == 1) throw boost::thread_interrupted();
        if (mode == 2) throw std::runtime_error("controlled dispatch error");
        assert(frame_call() == (mode != 4));
        return 1;
    }
};
void worker(std::string name) {
    Context context; auto io_context_ = &context;
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    const bool fixture_trace_worker = name == "SvcNES0";
#else
    (void)name;
#endif
''' + worker + r'''
}
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
extern "C" void esp_task_wdt_isr_user_handler();
using namespace espocket::mario::fixture;
static uint32_t count(uint32_t event, uint32_t detail = 0) {
    auto &trace = espocket_nes_trace_snapshot_v1;
    if (trace.writing.load()) return 0;
    uint32_t result = 0;
    for (auto &s : trace.slots) {
        const auto first = s.version.load();
        if (!first || (first & 1)) continue;
        const auto epoch = s.epoch.load(), e = s.event.load(), d = s.detail.load();
        if (first == s.version.load() && epoch == trace.epoch.load() && e == event && d == detail) ++result;
    }
    return result;
}
int main() {
    auto &t = espocket_nes_trace_snapshot_v1;
    static_assert(sizeof(t) <= 12 * 1024);
    assert(t.schema == 2);
    start(); assert(t.armed && t.registered && idle_callback);
    worker("SvcNES0");
    assert(count(DispatchEnter) == 2 && count(DispatchExit) == 2);
    assert(count(SleepCallEnter) == 2 && count(SleepCallExit) == 2);
    assert(count(FrameEnter) == 2 && count(FrameExit) == 2);
    assert(count(EmulateEnter) == 2 && count(EmulateExit) == 2);
    assert(emulations == 2 && t.dispatch_enter.count == 2 && t.dispatch_exit.count == 2);
    // Actual hook nesting and the single monotonic timebase.
    const uint32_t order[] = {1,5,7,8,6,2,3,4,1,5,7,8,6,2,3,4};
    uint64_t previous = 0;
    for (uint32_t i = 0; i < 16; ++i) {
        auto &s = t.slots[i]; assert(s.event == order[i] && s.version == (i+1)*2);
        uint64_t stamp = (uint64_t{s.high_us.load()} << 32) | s.low_us.load();
        assert(stamp > previous); previous = stamp;
    }
    assert(idle_callback()); assert(t.last_idle.count == 1);
    auto seq = t.sequence.load(); t.writer.test_and_set();
    espocket_nes_fixture_event(1, 0); t.writer.clear();
    assert(t.sequence == seq && t.dropped == 1);
    const auto epoch = t.epoch.load();
    for (int i = 0; i < 300; ++i) t.record(epoch, FrameEnter, (uint64_t{1} << 32) + i);
    assert(t.overwritten > 0 && t.sequence > TRACE_CAPACITY);
    auto &last = t.slots[(t.sequence.load()-1) % TRACE_CAPACITY]; assert(last.high_us == 1);
    seq = t.sequence.load(); esp_task_wdt_isr_user_handler();
    assert(t.freeze == 1); worker("SvcNES0"); assert(idle_callback()); assert(t.sequence == seq);
    stop(); assert(!t.armed && !t.registered && !idle_callback);
    assert(retired_callback()); assert(t.sequence == seq);
    // TWDT freeze is terminal for the boot, including stop/start and direct arm.
    const auto frozen_epoch = t.epoch.load();
    start(); assert(t.freeze == 1 && !t.armed && !t.registered);
    assert(!t.arm() && t.epoch == frozen_epoch && t.sequence == seq);
    assert(!t.freeze.try_set(0, 2) && t.freeze == 1);
    t.freeze.store(0); // Host scenario reset only; firmware never clears freeze.
    registration_result = 7; start(); assert(!t.armed && !t.registered && t.registration_error == 7);
    stop(); assert(deregistrations == 1);
    registration_result = 0; start(); assert(t.epoch != epoch && !t.freeze && t.last_idle.count == 0);
    seq = t.sequence.load(); t.record(epoch, DispatchEnter, 999); assert(t.sequence == seq);
    core = 0; espocket_nes_fixture_event(1, 0); assert(t.sequence == seq); core = 1;
    // Other worker identities cannot emit dispatch/sleep events.
    worker("Unrelated0"); assert(count(DispatchEnter) == 0 && count(SleepCallEnter) == 0);
    for (int value : {1,2,3,4}) {
        mode = value; start(); worker("SvcNES0");
        if (value == 1 || value == 2) assert(count(DispatchExit, 1) > 0 && count(SleepCallEnter) == 0);
        if (value == 3) assert(count(SleepCallExit, 1) == 1);
        if (value == 4) assert(count(FrameExit, 2) == 2);
        stop();
    }
    start(); const auto old_epoch = t.epoch.load(); start();
    assert(t.epoch != old_epoch && idle_callback); stop();
    assert(registrations == deregistrations + 1); // One failed registration, no deregistration.
    // Incomplete publication is not a valid event in a halted-memory reader.
    start(); espocket_nes_fixture_event(DispatchEnter, 0);
    auto &partial = t.slots[(t.sequence.load()-1) % TRACE_CAPACITY];
    partial.version.store(partial.version.load() | 1); assert(count(DispatchEnter) == 0); stop();
    start(); espocket_nes_fixture_event(DispatchEnter, 0); assert(count(DispatchEnter) == 1);
    t.writing.store(1); assert(count(DispatchEnter) == 0);
    t.writing.store(0); assert(count(DispatchEnter) == 1); stop();
    // Exact lifetime drops: four independent serialized source lanes. No reset
    // at arm, and a late old-epoch callback cannot erase another lane's count.
    Trace contended; assert(contended.arm()); const auto before_epoch = contended.epoch.load();
    assert(!contended.writer.test_and_set());
    contended.record(before_epoch, DispatchEnter, 1);
    contended.record(before_epoch, SleepCallExit, 2);
    contended.record(before_epoch, FrameEnter, 3);
    contended.record(before_epoch, EmulateExit, 4);
    contended.record(before_epoch, Idle, 5);
    assert(!contended.arm()); // Lifecycle lane, disarms only after all event attempts.
    assert(contended.dropped.lifecycle == 1 && contended.dropped.dispatch == 2);
    assert(contended.dropped.frame == 2 && contended.dropped.idle == 1 && contended.dropped == 6);
    contended.writer.clear(); assert(contended.arm()); assert(contended.dropped == 6);
    assert(!contended.writer.test_and_set());
    contended.record(before_epoch, FrameExit, 6); contended.writer.clear();
    assert(contended.dropped.frame == 3 && contended.dropped == 7);
    // The previous aggregate was uint32_t modulo, and schema2 keeps that rule.
    contended.dropped.lifecycle.store(UINT32_MAX); assert(contended.dropped.load() == 5);
    contended.writing.store(1); assert(contended.writing); // Halted header must be rejected.
    // Desktop-only calibration; never a numerical target-overhead bound.
    Trace benchmark; assert(benchmark.arm());
    constexpr uint32_t samples = 100000;
    std::atomic<uint32_t> baseline_count{0};
    auto before = std::chrono::steady_clock::now();
    for (uint32_t i=0; i<samples; ++i) baseline_count.fetch_add(1, std::memory_order_relaxed);
    auto middle = std::chrono::steady_clock::now();
    for (uint32_t i=0; i<samples; ++i) benchmark.record(1, DispatchEnter, i);
    auto after = std::chrono::steady_clock::now();
    assert(baseline_count == samples && !benchmark.writing);
    benchmark.sequence.store(0x3fffffffU);
    benchmark.record(1, DispatchEnter, samples);
    assert(benchmark.freeze == 2 && !benchmark.arm());
    std::printf("HOST_ONLY trace_bytes=%zu samples=%u baseline_ns=%lld record_ns=%lld actualBlocked=NOT_CAPTURED target_overhead=NOT_RUN\n",
        sizeof(Trace), samples,
        static_cast<long long>(std::chrono::duration_cast<std::chrono::nanoseconds>(middle-before).count()),
        static_cast<long long>(std::chrono::duration_cast<std::chrono::nanoseconds>(after-middle).count()));
}
#else
int main() { worker("SvcNES0"); assert(emulations == 2); }
#endif
'''

    def save_command(self, name, result):
        destination = os.environ.get('ESPOCKET_NES_TRACE_EVIDENCE_OUTPUT')
        if destination:
            output = Path(destination)
            output.mkdir(parents=True, exist_ok=True)
            with (output / (name + '.json')).open('x') as stream:
                json.dump({'argv': result.args, 'cwd': str(ROOT), 'exit_code': result.returncode,
                           'stdout': result.stdout, 'stderr': result.stderr,
                           'environment': {'platform': sys.platform, 'compiler': os.environ.get('CXX', 'clang++'),
                                           'sdk_input': os.environ.get('ESPOCKET_NES_TRACE_SDK_INPUT', str(ROOT / 'firmware/managed_components'))},
                           'limitations': ['Synthetic host boundaries; no target CPU residency or watchdog proof',
                                           'Target overhead/map/device capture NOT_RUN']}, stream, indent=2)
                stream.write('\n')

    def compile_run(self, name, enabled, *, missing_dispatch=False, must_fail=False, sdkconfig=False):
        source = self.root / (name + '.cpp')
        source.write_text(self.harness(missing_dispatch))
        binary = self.root / name
        flags = ['-std=c++23', '-Wall', '-Wextra', '-Werror', '-O1',
                 '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                 '-I' + str(APP), '-I' + str(self.root)]
        if sdkconfig:
            config = '' if enabled is None else '#define ' + GUARD + ' ' + str(int(enabled)) + '\n'
            (self.root / 'sdkconfig.h').write_text(config)
            flags += ['-DESP_PLATFORM']
        elif enabled is not None:
            flags += ['-D' + GUARD + '=' + str(int(enabled))]
        compiler = os.environ.get('CXX', 'clang++')
        built = subprocess.run([compiler, *flags, str(source), str(APP / 'nes_dispatch_idle_trace.cpp'),
                                '-o', str(binary)], capture_output=True, text=True, timeout=45)
        self.save_command(name + '-compile', built)
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        ran = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
        self.save_command(name + '-native', ran)
        destination = os.environ.get('ESPOCKET_NES_TRACE_EVIDENCE_OUTPUT')
        if destination:
            output = Path(destination)
            shutil.copy2(source, output / source.name)
            shutil.copy2(binary, output / binary.name)
            (output / (name + '-inputs.json')).write_text(json.dumps({
                'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'adapter_sha256': hashlib.sha256((APP / 'nes_dispatch_idle_trace.cpp').read_bytes()).hexdigest(),
                'header_sha256': hashlib.sha256((APP / 'nes_dispatch_idle_trace.hpp').read_bytes()).hexdigest(),
                'binary_sha256': hashlib.sha256(binary.read_bytes()).hexdigest()}, indent=2) + '\n')
        if must_fail:
            self.assertNotEqual(ran.returncode, 0, 'Missing real dispatch hook escaped the negative control')
            self.assertIn('DispatchEnter', ran.stderr)
        else:
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
            if ran.stdout:
                print(ran.stdout, end='')
        if not enabled:
            preprocessed_result = subprocess.run([compiler, *flags, '-E', str(source)],
                                                check=True, capture_output=True, text=True, timeout=20)
            symbols_result = subprocess.run(['nm', str(binary)], check=True, capture_output=True,
                                            text=True, timeout=10)
            self.save_command(name + '-preprocess', preprocessed_result)
            self.save_command(name + '-symbols', symbols_result)
            preprocessed, symbols = preprocessed_result.stdout, symbols_result.stdout
            for token in ('espocket_nes_', 'FixtureNesTraceScope', 'fixture_trace_worker',
                          'esp_task_wdt_isr_user_handler', 'PhaseDiagnosticWindow'):
                self.assertNotIn(token, preprocessed)
                self.assertNotIn(token, symbols)

    def test_prepared_lib_utils_output_inventory_matches_manifest(self):
        manifest_path = ROOT / 'firmware/patches/espressif__brookesia_lib_utils/0.8.2/manifest.json'
        declared = json.loads(manifest_path.read_text())['patched_files']
        actual = inventory(self.components['espressif__brookesia_lib_utils'])
        self.assertEqual(len(actual), 217)
        self.assertEqual(actual, declared)
        # The historical declaration described only the first five patches.
        # Compare the same complete prepared output against that stale inventory.
        stale = dict(declared)
        stale['src/task_scheduler.cpp'] = 'ca5a91f0850f444264259d0ac09da5dd585d206e1b4d242d758e130bdf2c0a99'
        with self.assertRaises(self.failureException):
            self.assertEqual(actual, stale)

    def test_enabled_actual_recorder_sdk_lifecycle_and_hook_entries(self):
        self.compile_run('enabled', True)

    def test_absent_and_zero_compile_all_probe_symbols_out(self):
        for enabled in (None, False):
            with self.subTest(guard=enabled):
                self.compile_run('absent' if enabled is None else 'zero', enabled)

    def test_sdkconfig_file_without_acceptance_define_enables_and_compiles_out(self):
        for enabled in (True, False, None):
            name = 'sdkconfig-' + ('y' if enabled else 'zero' if enabled is False else 'absent')
            with self.subTest(guard=enabled):
                self.compile_run(name, enabled, sdkconfig=True)

    def test_removing_actual_dispatch_hook_fails_event_invariant(self):
        self.compile_run('negative-missing-dispatch', True, missing_dispatch=True, must_fail=True)


if __name__ == '__main__':
    unittest.main()
