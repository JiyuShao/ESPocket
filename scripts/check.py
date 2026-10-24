#!/usr/bin/env python3
"""Run read-only host checks; firmware builds and hardware checks are separate."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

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
    return "/.espressif/tools/" in resolved or "-esp-elf" in os.path.basename(resolved)


def _host_tool(name: str, candidates: tuple[str, ...]) -> str:
    configured = os.environ.get(name)
    if configured and not _is_espressif_tool(configured):
        return configured
    for candidate in candidates:
        if os.path.isabs(candidate) and os.access(candidate, os.X_OK):
            return candidate
        found = shutil.which(candidate)
        if found and not _is_espressif_tool(found):
            return found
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagrams', action='store_true',
                        help='also check architecture diagrams (requires Node and Chrome)')
    args = parser.parse_args()
    commands = [
        ('Markdown', [sys.executable, '-B', 'scripts/docs/check.py', '--markdown']),
        ('Lifecycle parser', [sys.executable, '-B',
                              'scripts/firmware/verify_m2_lifecycle.py', '--self-test']),
    ]
    commands.append(('Agent workflow', [sys.executable, '-B', '-m', 'unittest', 'discover',
                                      '-s', 'scripts/agents/tests', '-p', 'test_*.py']))
    test_directories = sorted((ROOT / 'firmware/components').glob('*/test'))
    test_directories += sorted((ROOT / 'firmware/native_apps').glob('*/test'))
    test_directories += sorted((ROOT / 'firmware/runtime_apps').glob('*/test'))
    test_directories.append(ROOT / 'firmware/test/host')
    for directory in test_directories:
        commands.append((str(directory.relative_to(ROOT)), [
            sys.executable, '-B', '-m', 'unittest', 'discover',
            '-s', str(directory), '-p', 'test_*.py',
        ]))
    if args.diagrams:
        commands.append(('Architecture diagrams', [sys.executable, '-B',
                                                   'scripts/docs/check.py', '--diagrams']))
    environment = host_environment()
    failed = []
    for name, command in commands:
        print(f'Checking {name}', flush=True)
        if subprocess.run(command, cwd=ROOT, env=environment).returncode:
            failed.append(name)
    if failed:
        print('Failed: ' + ', '.join(failed), file=sys.stderr)
        return 1
    print('All host checks passed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
