#!/usr/bin/env python3
"""Run read-only host checks; firmware builds and hardware checks are separate."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def _is_espressif_tool(path: str | None) -> bool:
    """Return whether *path* resolves to an ESP-IDF target tool.

    ``export.sh`` prepends ESP-IDF's clang and target GCC directories to PATH.
    Host tests must never inherit those cross compilers: they link against the
    host libc and C++ runtime, while the target tools link against ESP images.
    """
    if not path:
        return False
    resolved = os.path.realpath(path)
    basename = os.path.basename(resolved).lower()
    return (
        "/.espressif/tools/" in resolved
        or "-esp-elf" in basename
        or basename.startswith(("xtensa-esp", "riscv32-esp", "esp32ulp-elf", "esp-clang"))
    )


def _resolve_command(value: str) -> str | None:
    """Resolve a configured compiler name without trusting the active PATH."""
    if os.path.isabs(value):
        return value if os.access(value, os.X_OK) else None
    return shutil.which(value)


def _host_tool(name: str, candidates: tuple[str, ...]) -> str:
    configured = os.environ.get(name)
    if configured:
        resolved = _resolve_command(configured)
        if resolved and not _is_espressif_tool(resolved):
            return resolved
    for candidate in candidates:
        resolved = _resolve_command(candidate)
        if resolved and not _is_espressif_tool(resolved):
            return resolved
    raise RuntimeError(f"No host {name} compiler found; CXX/CC must not point at ESP-IDF target tools")


def host_environment() -> dict[str, str]:
    """Build an environment isolated from an active ESP-IDF export.

    Firmware configuration still runs in its own workflow.  This environment
    is for the read-only host checks and is safe to reuse after ``source
    export.sh`` in the same shell.
    """
    environment = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    host_cxx = _host_tool('CXX', ('/usr/bin/clang++', '/usr/bin/c++', '/usr/bin/g++', 'clang++', 'c++', 'g++'))
    host_cc = _host_tool('CC', ('/usr/bin/clang', '/usr/bin/cc', '/usr/bin/gcc', 'clang', 'cc', 'gcc'))
    environment['CXX'] = host_cxx
    environment['CC'] = host_cc
    path_entries = environment.get('PATH', '').split(os.pathsep)
    environment['PATH'] = os.pathsep.join(
        entry for entry in path_entries
        if '/.espressif/tools/' not in entry
        and '/.espressif/tools/' not in os.path.realpath(entry)
        and '/esp-idf/components/' not in entry
        and '/esp-idf/components/' not in os.path.realpath(entry)
    )
    print(f"Host compiler preflight: CC={host_cc} CXX={host_cxx}", flush=True)
    return environment


def main():
    host_environment_overrides = {}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagrams', action='store_true',
                        help='also check architecture diagrams (requires Node and Chrome)')
    parser.add_argument('--host', action='store_true',
                        help='build and run the real Linux headless Host suites')
    args = parser.parse_args()
    if args.host:
        (ROOT / 'build').mkdir(exist_ok=True)
        host_build = Path(tempfile.mkdtemp(prefix='host-profile-', dir=ROOT / 'build'))
    else:
        host_build = ROOT / 'build/host-profile'
    commands = [
        ('Markdown', [sys.executable, '-B', 'scripts/docs/check.py', '--markdown']),
        ('Lifecycle parser', [sys.executable, '-B',
                              'scripts/firmware/verify_m2_lifecycle.py', '--self-test']),
        ('Agent scripts', [sys.executable, '-B', '-m', 'unittest', 'discover',
                           '-s', 'scripts/agents/tests', '-p', 'test_*.py']),
    ]
    test_directories = sorted((ROOT / 'firmware/components').glob('*/test'))
    test_directories += sorted((ROOT / 'firmware/native_apps').glob('*/test'))
    test_directories += sorted((ROOT / 'firmware/runtime_apps').glob('*/test'))
    host_tests = ROOT / 'firmware/test/host'
    if not args.host:
        test_directories.append(host_tests)
    for directory in test_directories:
        commands.append((str(directory.relative_to(ROOT)), [
            sys.executable, '-B', '-m', 'unittest', 'discover',
            '-s', str(directory), '-p', 'test_*.py',
        ]))
    if args.diagrams:
        commands.append(('Architecture diagrams', [sys.executable, '-B',
                                                   'scripts/docs/check.py', '--diagrams']))
    host_tests = ROOT / 'firmware/test/host'
    if args.host:
        commands.extend([
            ('Host build', [sys.executable, '-B', 'scripts/firmware/build_host_sim.py', '--product-fixture',
                            '--build-dir', str(host_build)]),
            ('Host unit', [sys.executable, '-B', '-m', 'unittest', 'discover',
                           '-s', str(host_tests), '-p', 'test_*.py']),
            ('Host Native Hello', [sys.executable, '-B', '-m', 'firmware.test.host.native_hello',
                                   '--binary', str(host_build / 'espocket_sim'), '--evidence', 'build/host-evidence',
                                   '--suite', 'native-hello']),
            ('Host Runtime Hello', [sys.executable, '-B', '-m', 'firmware.test.host.native_hello',
                                    '--binary', str(host_build / 'espocket_sim'), '--evidence', 'build/host-evidence',
                                    '--suite', 'runtime-hello']),
        ])
    environment = host_environment()
    if args.host:
        host_environment_overrides['ESPOCKET_NATIVE_BUILD'] = str(host_build)
        environment.update(host_environment_overrides)
    failed = []
    for index, (name, command) in enumerate(commands):
        print(f"Checking {name}", flush=True)
        if subprocess.run(command, cwd=ROOT, env=environment).returncode:
            failed.append(name)
            if args.host and name == 'Host build':
                print('Host build failed; stopping Host unit and E2E checks.', file=sys.stderr)
                break
    if failed:
        print('Failed: ' + ', '.join(failed), file=sys.stderr)
        return 1
    print('All host checks passed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
