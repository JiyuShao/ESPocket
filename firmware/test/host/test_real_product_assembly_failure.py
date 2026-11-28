"""Actual complete Product assembly over named host hardware boundaries.

No Product/Core/Shell/App lifecycle body is extracted or replaced. This does not
prove physical LCD/RTOS scheduling, game execution, reset, latency or ticket closure.
Inputs are prepared separately by the official host dependency entry point.
"""
from contextlib import nullcontext
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure'
REFERENCE = ROOT / 'firmware/test/host/fixtures/real_owner_lifecycle'
sys.path.insert(0, str(FIXTURE))
from process_control import (cmake_generator, cmake_group_options, process_table,
                             spawn_command, stop_command, verify_ninja_console_jobs)
from interruption_control import run_controls

sys.path.insert(0, str(REFERENCE))
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
import input_preparation
from prepare_patched_component import prepare, inventory
import prepare_host_crypto_dependencies as crypto_dependencies

COMPONENTS = (
    'quickjs-ng', 'esp-boost', 'brookesia_lib_utils', 'brookesia_service_manager',
    'brookesia_service_helper', 'brookesia_runtime_manager', 'brookesia_runtime_js',
    'brookesia_gui_interface', 'brookesia_gui_lvgl', 'brookesia_hal_interface',
    'brookesia_hal_adaptor', 'brookesia_system_core', 'brookesia_service_storage',
    'brookesia_service_display', 'brookesia_service_device', 'brookesia_service_audio',
    'brookesia_emulation_nes', 'brookesia_app_store', 'brookesia_mcp_utils',
    'brookesia_agent_manager', 'brookesia_agent_coze', 'brookesia_agent_xiaozhi',
    'mcp-c-sdk', 'esp_mmap_assets',
)
PRODUCT_COMPONENTS = (
    'espocket_system', 'espocket_navigation', 'espocket_semantics',
    'espocket_test_adapter', 'shell_circular',
    'espocket_app_effects', 'espocket_imu', 'espocket_hid',
)
NATIVE_APPS = ('settings', 'hello', 'bubble_wrap', 'brick_breaker', 'pinball', 'water',
               'solar_system', 'gravity_maze', 'ble_remote', 'nes_mario', 'badge', 'weather')
MODES = ('normal', 'fonts_before', 'fonts_after', 'shell_lock', 'display_unavailable')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class RealProductAssemblyFailureTest(unittest.TestCase):
    def test_weather_copy_and_embedded_resource(self):
        """Probe the actual Product copy/globs and generated link symbol, without a full build."""
        evidence_root = os.environ.get('ESPOCKET_PRODUCT_ASSEMBLY_EVIDENCE_ROOT')
        if evidence_root:
            Path(evidence_root).mkdir(parents=True, exist_ok=True)
        directory_context = (nullcontext(tempfile.mkdtemp(prefix='espocket-product-weather-hook-', dir=evidence_root))
                             if evidence_root else tempfile.TemporaryDirectory(prefix='espocket-product-weather-hook-'))
        with directory_context as directory:
            attempt = Path(directory)
            print('Product Weather hook evidence: ' + str(attempt), flush=True)
            product = attempt / 'product'
            firmware = product / 'firmware'
            for name in NATIVE_APPS:
                shutil.copytree(ROOT/'firmware/native_apps'/name, firmware/'native_apps'/name)
            for name in ('espocket_system', 'shell_circular'):
                shutil.copytree(ROOT/'firmware/components'/name, firmware/'components'/name)
            shutil.copytree(ROOT/'firmware/runtime_apps', firmware/'runtime_apps',
                            ignore=shutil.ignore_patterns('node_modules', '__pycache__', '.pytest_cache'))
            # Execute the fixture's real include/source glob statements over its copied Product.
            cmake = (FIXTURE / 'CMakeLists.txt').read_text()
            globs = [re.search(pattern, cmake).group(0) for pattern in (
                r'file\(GLOB component_headers[^)]*\)',
                r'file\(GLOB_RECURSE product_sources[^)]*\)')]
            probe = attempt / 'globs.cmake'
            probe.write_text(f'set(P "{firmware}")\nset(INPUT_ROOT "{attempt / "unused"}")\n'
                             + '\n'.join(globs)
                             + '\nfile(WRITE "' + str(attempt / 'headers.txt') + '" "${component_headers}")'
                             + '\nfile(WRITE "' + str(attempt / 'sources.txt') + '" "${product_sources}")\n')
            subprocess.run(['cmake', '-P', str(probe)], check=True, timeout=30)
            headers = (attempt/'headers.txt').read_text().split(';')
            sources = (attempt/'sources.txt').read_text().split(';')
            self.assertIn(str(firmware/'native_apps/weather/include'), headers)
            for name in ('weather_app.cpp', 'weather_client.cpp'):
                self.assertIn(str(firmware/'native_apps/weather/src'/name), sources)
            generated = attempt / 'generated'
            subprocess.run([sys.executable, str(FIXTURE/'prepare_resources.py'), str(product), str(generated)],
                           check=True, timeout=30)
            document = firmware/'native_apps/weather/resources/gui.json'
            inventory = json.loads((generated/'resource-inputs.json').read_text())
            self.assertEqual(inventory[str(document)], digest(document))
            # Execute the production Native resource COPY block for this copied package.
            staging = (ROOT/'firmware/main/CMakeLists.txt').read_text()
            begin = staging.index('    set(espocket_native_stage "')
            end = staging.index('    string(MAKE_C_IDENTIFIER', begin)
            stage_root = attempt / 'apps'
            stage_script = attempt / 'stage-weather.cmake'
            stage_script.write_text('set(runtime_app_stage_root "' + str(stage_root) + '")\n'
                                    'set(espocket_native_id "espocket.app.weather")\n'
                                    'set(espocket_native_source "' + str(firmware/'native_apps/weather/resources/launcher') + '")\n'
                                    + staging[begin:end])
            subprocess.run(['cmake', '-P', str(stage_script)], check=True, timeout=30)
            artwork = json.loads((firmware/'native_apps/weather/resources/original-source.json').read_text())
            for asset in artwork['assets']:
                staged = stage_root/'espocket.app.weather/res'/asset['staged_member']
                self.assertEqual(digest(staged), asset['sha256'])
            checker_spec = importlib.util.spec_from_file_location('weather_native_checker', ROOT/'firmware/main/check_resources.py')
            checker = importlib.util.module_from_spec(checker_spec)
            checker_spec.loader.exec_module(checker)
            package = firmware/'native_apps/weather/resources/launcher'
            checker.check_native_resources(package, stage_root)
            # original-source records the recovered 92px package artwork. Current
            # Launcher staging follows the approved, reproducible 64px manifest.
            historical = artwork['launcher_asset']
            self.assertEqual((historical['width'], historical['height'], historical['sha256']),
                             (92, 92, '05d0d6af9ea2c5e381c3a72a9396e4754b670de58bee69df00a789ec250dd6e6'))
            manifest = json.loads((ROOT/'scripts/firmware/icons/manifest.json').read_text())
            current = [entry for entry in manifest['outputs'] if entry['name'] == 'weather']
            self.assertEqual(len(current), 1)
            current = current[0]
            self.assertEqual((current['width'], current['height']), (64, 64))
            self.assertEqual(current['png'],
                             'firmware/native_apps/weather/resources/launcher/res/images/launcher_icon.png')
            self.assertEqual(current['svg'],
                             'firmware/native_apps/weather/resources/launcher/source/weather.svg')
            self.assertEqual(digest(ROOT/current['svg']), current['svg_sha256'])
            self.assertEqual(digest(package/'res/images/launcher_icon.png'), current['png_sha256'])
            staged_icon = stage_root/'espocket.app.weather/res/images/launcher_icon.png'
            self.assertEqual(digest(staged_icon), current['png_sha256'])
            # Real source/stage integrity must reject even a one-byte change.
            original_png = staged_icon.read_bytes()
            try:
                staged_icon.write_bytes(original_png[:-1] + bytes([original_png[-1] ^ 1]))
                self.assertNotEqual(digest(staged_icon), current['png_sha256'])
                with self.assertRaisesRegex(ValueError, 'Staged Native resources differ from source'):
                    checker.check_native_resources(package, stage_root)
            finally:
                staged_icon.write_bytes(original_png)
            checker.check_native_resources(package, stage_root)
            self.assertEqual(digest(staged_icon), current['png_sha256'])
            # Link and inspect the real generated bytes, including the terminating NUL.
            expected = ','.join(map(str, document.read_bytes() + b'\0'))
            main = attempt / 'main.cpp'
            main.write_text('#include <cstring>\n'
                            '#if !__has_include("espocket/weather_app.hpp")\n#error Weather header missing\n#endif\n'
                            'extern const unsigned char weather_start[] asm("_binary_weather_gui_json_start");\n'
                            'extern const unsigned char weather_end[] asm("_binary_weather_gui_json_end");\n'
                            'int main() { const unsigned char expected[] = {' + expected + '};\n'
                            'return weather_end - weather_start != sizeof(expected) '
                            '|| std::memcmp(expected, weather_start, sizeof(expected)); }\n')
            binary = attempt / 'weather_resource_probe'
            command = [os.environ.get('CXX', 'clang++'), '-std=c++23']
            for header in headers:
                command.extend(['-I', header])
            subprocess.run([*command, str(main), str(generated/'resources.cpp'), '-o', str(binary)],
                           check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=15)
            print('PASS Product Weather copy/globs/resource bytes; binary SHA256=' + digest(binary), flush=True)

    def test_00_managed_inheritance_and_internal_stop(self):
        evidence_root = os.environ.get('ESPOCKET_PRODUCT_ASSEMBLY_EVIDENCE_ROOT')
        if evidence_root:
            Path(evidence_root).mkdir(parents=True, exist_ok=True)
        attempt = Path(tempfile.mkdtemp(prefix='espocket-product-interruption-', dir=evidence_root))
        print('Product interruption evidence: ' + str(attempt), flush=True)
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        compiler = environment.get('CXX') or shutil.which('c++')
        self.assertTrue(compiler, 'A real C++ compiler is required')
        result = run_controls(attempt/'control', compiler, environment)
        self.assertEqual(result['result'], 'passed')

    def test_actual_product_assembly_unwinds_before_destruction(self):
        pristine = input_preparation.verify_inputs(ROOT)
        crypto_source = crypto_dependencies.verify_prepared(ROOT) / 'mbedtls'
        evidence_root = os.environ.get('ESPOCKET_PRODUCT_ASSEMBLY_EVIDENCE_ROOT')
        if evidence_root:
            Path(evidence_root).mkdir(parents=True, exist_ok=True)
        attempt = Path(tempfile.mkdtemp(prefix='espocket-real-product-assembly-', dir=evidence_root))
        print('Actual Product assembly evidence: ' + str(attempt), flush=True)
        commands = []
        environment = dict(os.environ)
        environment.update(LC_ALL='C', CMAKE_BUILD_PARALLEL_LEVEL='1', PYTHONDONTWRITEBYTECODE='1',
                           ESPOCKET_PRODUCT_MANAGED_PGID=str(os.getpgrp()))
        report = {
            'result': 'incomplete', 'attempt': str(attempt), 'commands': commands,
            'limits': [
                'Actual whole Product, Core, Runtime, Scheduler, GUI, Display, Storage, Shell and Native App TUs.',
                'Controlled HAL panel/touch/backlight, POSIX storage root, in-memory KV, WiFi/audio hardware policy, fonts, GPIO, USB and thread-backed RTOS calls.',
                'Actual LVGL JPEG/PNG/RLE decoders with explicit host CLIB allocator; no physical heap or scheduling claim.',
                'Real App registration/preload and actual Shell startup; no gameplay, physical input/LCD/reset or 250ms claim.',
                'Fresh process per control; fatal failure admits explicit device restart only.',
                'Disconnected Display slots can retain gesture backing until Display deinit; Shell Owner is already revoked and destroyed.',
                'Timer finality is supported by acquisition plus real Core Scheduler destruction, not a separate pre-destructor timer-field read.',
                'Independent review, full-source combination and physical acceptance remain separate.',
            ],
            'ci_passed': False,
            'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'source_clean': not subprocess.check_output(['git', 'status', '--porcelain=v1'], cwd=ROOT, text=True).strip(),
        }
        def save():
            (attempt / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        def guard_disk():
            result = subprocess.run(['du', '-sk', str(attempt)], capture_output=True, text=True, check=True)
            size = int(result.stdout.split()[0])
            report['attempt_disk_kib'] = max(size, report.get('attempt_disk_kib', 0))
            self.assertLess(size, 3 * 1024 * 1024, 'Attempt exceeds 3GiB disk budget')
            return size
        def run(argv, timeout):
            argv = list(map(str, argv)); index = len(commands)
            log = attempt / f'{index:02d}.log'
            record = {'argv': argv, 'cwd': str(attempt), 'timeout_seconds': timeout,
                      'log': str(log), 'state': 'starting', 'compiler': environment.get('CXX')}
            commands.append(record); save(); guard_disk()
            start = time.monotonic(); peak = 0; seen = {}; failure = None; cleanup = None
            with log.open('wb') as stream:
                child = spawn_command(argv, cwd=attempt, env=environment,
                    stdout=stream, stderr=subprocess.STDOUT)
                record.update(pid=child.pid, pgid=os.getpgrp(), started_unix_ns=time.time_ns(),
                              observed_start_identity=process_table().get(child.pid), state='running')
                save()
                try:
                    while child.poll() is None:
                        ps = subprocess.run(['/bin/ps', '-axo', 'pid=,ppid=,rss='],
                                            capture_output=True, text=True, check=True)
                        rows = {int(v[0]): (int(v[1]), int(v[2])) for line in ps.stdout.splitlines()
                                if len(v := line.split()) == 3}
                        descendants = {child.pid}
                        while True:
                            updated = descendants | {pid for pid, (parent, _) in rows.items() if parent in descendants}
                            if updated == descendants: break
                            descendants = updated
                        rss = sum(rows[pid][1] for pid in descendants if pid in rows)
                        peak = max(peak, rss)
                        for pid in descendants:
                            if pid in rows:
                                seen[str(pid)] = {'ppid': rows[pid][0], 'max_rss_kib': max(rows[pid][1], seen.get(str(pid), {}).get('max_rss_kib', 0))}
                        if rss > 768 * 1024: failure = 'process tree RSS exceeds 768MiB'
                        if time.monotonic() - start > timeout: failure = 'timeout'
                        guard_disk()
                        record.update(peak_tree_rss_kib=peak, seen_processes=seen, guard_failure=failure)
                        save()
                        if failure:
                            cleanup = stop_command(child); break
                        time.sleep(.2)
                finally:
                    if child.poll() is None:
                        cleanup = stop_command(child)
                    code = child.wait()
                    record.update(exit_code=code, waited=True, state='complete',
                                  elapsed_seconds=time.monotonic()-start, peak_tree_rss_kib=peak,
                                  seen_processes=seen, guard_failure=failure, cleanup=cleanup)
            record['log_sha256'] = digest(log); save()
            self.assertIsNone(failure, f'{failure}; evidence {attempt}')
            self.assertEqual(code, 0, f'exit {code}; evidence {attempt}\n{log.read_text()[-12000:]}')
            return log.read_text()
        save()
        fixture = attempt / 'fixture'; shutil.copytree(FIXTURE, fixture)
        reference = attempt / 'reference'; shutil.copytree(REFERENCE, reference)
        shutil.copy2(__file__, attempt / 'driver.py')
        product = attempt / 'product'; firmware = product / 'firmware'
        for name in PRODUCT_COMPONENTS:
            shutil.copytree(ROOT/'firmware/components'/name, firmware/'components'/name)
        for name in NATIVE_APPS:
            shutil.copytree(ROOT/'firmware/native_apps'/name, firmware/'native_apps'/name)
        shutil.copytree(ROOT/'firmware/runtime_apps', firmware/'runtime_apps',
                        ignore=shutil.ignore_patterns('node_modules', '__pycache__', '.pytest_cache'))
        (firmware/'main').mkdir()
        for name in ('check_resources.py', 'CMakeLists.txt'):
            shutil.copy2(ROOT/'firmware/main'/name, firmware/'main'/name)
        inputs = attempt/'inputs'; patches = attempt/'patches'
        raw_identity = {}
        names = [(name, 'espressif__'+name) for name in COMPONENTS] + [('lvgl__lvgl', 'lvgl__lvgl')]
        for short, name in names:
            source = pristine/name
            self.assertTrue(source.is_dir(), name)
            raw_identity[name] = inventory(source)
            manifests = list((ROOT/'firmware/patches'/name).glob('*/manifest.json'))
            if manifests:
                self.assertEqual(len(manifests), 1)
                shutil.copytree(manifests[0].parent, patches/short)
                prepare(source, patches/short/'manifest.json', inputs/short)
            else:
                shutil.copytree(source, inputs/short)
            guard_disk()
        crypto = attempt/'crypto'; shutil.copytree(crypto_source, crypto)
        crypto_lock = crypto_dependencies.load_lock(ROOT)
        crypto_dependencies.verify_files(crypto, crypto_lock['crypto']['files'])
        overlay = attempt/'build/crypto-overlay/mbedtls'; overlay.mkdir(parents=True)
        (overlay.parent/'sdkconfig.h').write_text('#pragma once\n')
        for header in (crypto/'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h'):
            (overlay/header.name).symlink_to(header)
        frozen = {name: inventory(path) for name, path in
                  (('fixture', fixture), ('reference', reference), ('product', product),
                   ('inputs', inputs), ('patches', patches), ('crypto', crypto))}
        report.update(raw_input_inventory=raw_identity, frozen_input_inventory=frozen,
                      compiler_environment={k:environment[k] for k in ('PATH','CC','CXX','LC_ALL','CMAKE_BUILD_PARALLEL_LEVEL','PYTHONDONTWRITEBYTECODE') if k in environment})
        save()
        generator = cmake_generator()
        run(['cmake', '--debug-trycompile', '-S', fixture, '-B', attempt/'build', '-G', generator,
             f'-DREFERENCE_FIXTURE={reference}', f'-DPRODUCT_ROOT={product}',
             f'-DINPUT_ROOT={inputs}', f'-DCRYPTO_ROOT={crypto}', '-DCMAKE_BUILD_TYPE=Debug',
             '-DCMAKE_CXX_FLAGS_DEBUG=-O0 -g0', '-DCMAKE_C_FLAGS_DEBUG=-O0 -g0',
             f'-DCMAKE_C_FLAGS=-I{overlay.parent}', *cmake_group_options()], 120)
        report['cmake_generator'] = generator
        if generator == 'Ninja':
            report['ninja_managed_jobs'] = verify_ninja_console_jobs(attempt/'build', 'native_proof')
            report['try_compile_ninja_jobs'] = {str(path.parent): verify_ninja_console_jobs(path.parent)
                for path in (attempt/'build/CMakeFiles/CMakeScratch').glob('TryCompile-*/build.ninja')}
        else:
            # Unix Makefiles is the portable fallback when Ninja is absent;
            # CMake still retains the compile database and scratch probes.
            self.assertTrue((attempt/'build/compile_commands.json').is_file())
            self.assertTrue((attempt/'build/CMakeFiles/CMakeScratch').is_dir())
        report['generator_processes'] = {name: json.loads((attempt/'build/generated'/(name+'-process.json')).read_text())
            for name in ('resource', 'texture')}
        if generator == 'Ninja':
            self.assertTrue(report['try_compile_ninja_jobs'], 'Real compiler probes must be retained and audited')
        for process in report['generator_processes'].values():
            self.assertEqual(process['pgid'], os.getpgrp())
            self.assertEqual(process['exit_code'], 0)
            self.assertTrue(process['waited'])
        save()
        run(['cmake', '--build', attempt/'build', '--target', 'native_proof', '-j1'], 1200)
        binary = attempt/'build/native_proof'
        report.update(binary_sha256=digest(binary), production_translation_units=json.loads((attempt/'build/compile_commands.json').read_text()),
                      generated_resources=json.loads((attempt/'build/generated/resource-inputs.json').read_text()),
                      texture_input_report=json.loads((attempt/'build/generated/orbit_texture_data.json').read_text()))
        save()
        for mode in MODES:
            case = attempt/('case-'+mode)
            run([sys.executable, fixture/'prepare_case.py', product, inputs, case], 60)
            output = run([binary, case, mode], 60)
            self.assertIn('PASS actual Product assembly mode='+mode, output)
        for name, path in (('fixture', fixture), ('reference', reference), ('product', product),
                           ('inputs', inputs), ('patches', patches), ('crypto', crypto)):
            self.assertEqual(inventory(path), frozen[name], f'Frozen input changed: {name}')
        input_preparation.verify_inputs(ROOT)
        report['result'] = 'passed'; save()
