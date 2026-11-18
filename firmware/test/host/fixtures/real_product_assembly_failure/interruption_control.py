"""Actual compiler/native interruption controls for this fixture's spawn seam."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from process_control import (cmake_generator, cmake_group_options, live_identities,
                              process_table, spawn_command, stop_command,
                              verify_ninja_console_jobs)


def wait_file(path):
    deadline = time.monotonic() + 10
    while not path.exists():
        if time.monotonic() >= deadline:
            raise RuntimeError(f'Missing child readiness receipt: {path}')
        time.sleep(.02)


def compiler_tree(child):
    deadline = time.monotonic()+10
    while True:
        rows = process_table()
        pids = {child.pid}
        while True:
            expanded = pids | {pid for pid, row in rows.items() if row['ppid'] in pids}
            if expanded == pids:
                break
            pids = expanded
        tree = {pid: rows[pid] for pid in pids if pid in rows}
        if any(Path(row['executable']).name.startswith('clang') for row in tree.values()):
            return tree
        if time.monotonic() >= deadline or child.poll() is not None:
            raise RuntimeError('Real CMake compiler did not reach the blocking header')
        time.sleep(.02)


def worker(directory, compiler, native, legacy, ninja_build):
    directory = Path(directory)
    # CMake itself inherits in both cases. The negative case demonstrates the
    # generator's default job handling when Ninja is available.
    options = {}
    children = []
    for argv, stdin in (([native, str(directory/'native-ready')], None),
                        (['cmake', '--build', ninja_build, '-j1'], None)):
        child = spawn_command(argv, stdin=stdin, **options)
        children.append(child)
        (directory/'worker-started.json').write_text(json.dumps({
            'worker_pid': os.getpid(), 'worker_pgid': os.getpgrp(),
            'children': [{'pid': p.pid, 'pgid': os.getpgid(p.pid)} for p in children]}))
    wait_file(directory/'native-ready')
    compiler_tree(children[1])
    (directory/'ready').write_text('ready\n')
    while True:
        signal.pause()


def run_controls(directory, compiler, environment, *, group_diagnostic=False, legacy_negative=False):
    directory = Path(directory)
    directory.mkdir()
    source = Path(__file__).with_name('interruption_native.cpp')
    native = directory/'interruption-native'
    report = {'result': 'incomplete', 'controls': [], 'environment': {
        k: environment[k] for k in ('PATH', 'CC', 'CXX') if k in environment},
        'sources': {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (Path(__file__), source, source.with_name('process_control.py'))},
        'limits': ['Managed outer process-group cancellation; no promise for single-PID SIGKILL or a command that deliberately calls setsid.',
                   'A deliberately killed parent cannot wait its children; OS liveness and identity are checked after group cancellation, and the test waits its direct worker.',
                   'POSIX/macOS process groups and ps are required; zombie processes are terminal and do not retain workload resources.']}
    def save():
        (directory/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    save()
    argv = [compiler, '-std=c++17', source, '-o', native]
    with (directory/'compile.log').open('xb') as log:
        child = spawn_command(list(map(str, argv)), env=environment, stdout=log, stderr=subprocess.STDOUT)
        try:
            code = child.wait(timeout=30)
        finally:
            if child.poll() is None:
                stop_command(child)
    report['compile'] = {'argv': list(map(str, argv)), 'pid': child.pid,
                         'exit_code': code, 'waited': True,
                         'log_sha256': hashlib.sha256((directory/'compile.log').read_bytes()).hexdigest()}
    save()
    if code:
        raise RuntimeError('Interruption native compilation failed')
    # A real CMake job blocks in a FIFO header, keeping the compiler live
    # at the cancellation boundary without replacing the compiler or its argv.
    generator = cmake_generator()
    project = directory/'cmake-project'; project.mkdir()
    gate = directory/'compile-gate.hpp'; os.mkfifo(gate)
    (project/'main.cpp').write_text('int main() { return 0; }\n')
    (project/'CMakeLists.txt').write_text(
        'cmake_minimum_required(VERSION 3.20)\nproject(interruption CXX)\n'
        'add_executable(blocked_compile main.cpp)\n'
        'target_compile_options(blocked_compile PRIVATE -include "'+str(gate)+'")\n')
    builds = {}
    for legacy in ((True, False) if group_diagnostic and legacy_negative else (False,)):
        build = directory/('default-build' if legacy else 'console-build')
        argv = ['cmake', '-S', str(project), '-B', str(build), '-G', generator,
                '-DCMAKE_CXX_COMPILER='+compiler, *([] if legacy else cmake_group_options())]
        with (directory/('configure-default.log' if legacy else 'configure-console.log')).open('xb') as log:
            child = spawn_command(argv, env=environment, stdout=log, stderr=subprocess.STDOUT)
            try:
                code = child.wait(timeout=30)
            finally:
                if child.poll() is None:
                    stop_command(child)
        generator_file = build / ('build.ninja' if generator == 'Ninja' else 'Makefile')
        report.setdefault('cmake_configures', []).append({'generator': generator, 'argv': argv, 'pid': child.pid,
            'exit_code': code, 'waited': True, 'generator_file_sha256': hashlib.sha256(generator_file.read_bytes()).hexdigest()})
        save()
        if code:
            raise RuntimeError('Real CMake control configure failed')
        if not legacy and generator == 'Ninja':
            report['verified_ninja_jobs'] = verify_ninja_console_jobs(build); save()
        builds[legacy] = build
    # Both outer-group SIGKILL experiments require an isolated experimental
    # parent. Keep them explicit: normal unittest descendants must ALL remain
    # inside the actual managed caller group, including this control itself.
    modes = (True, False) if legacy_negative else (False,)
    for legacy in (modes if group_diagnostic else ()):
        case = directory/('ninja-default-pool-negative' if legacy else 'ninja-console-pool')
        case.mkdir()
        argv = [sys.executable, '-B', __file__, '--worker', str(case), compiler, str(native), str(int(legacy)), str(builds[legacy])]
        identities = {}
        with (case/'worker.log').open('xb') as log:
            parent = subprocess.Popen(argv, env=environment, stdout=log,
                                      stderr=subprocess.STDOUT, start_new_session=True)
            record = {'legacy_ninja_default_job_pool': legacy, 'argv': argv, 'parent_pid': parent.pid,
                      'parent_pgid': parent.pid, 'started_unix_ns': time.time_ns()}
            report['controls'].append(record); save()
            try:
                wait_file(case/'ready')
                rows = process_table()
                roots = json.loads((case/'worker-started.json').read_text())['children']
                pids = {parent.pid, *(r['pid'] for r in roots)}
                while True:
                    expanded = pids | {pid for pid, row in rows.items() if row['ppid'] in pids}
                    if expanded == pids:
                        break
                    pids = expanded
                identities = {pid: rows[pid] for pid in pids}
                record['identities_before_interrupt'] = identities
                if not legacy and any(row['pgid'] != parent.pid for row in identities.values()):
                    raise RuntimeError('Managed descendants escaped the inherited group')
                os.killpg(parent.pid, signal.SIGKILL)
                record.update(parent_exit_code=parent.wait(timeout=5), parent_waited=True)
                deadline = time.monotonic()+3
                while live := live_identities(identities):
                    if legacy or time.monotonic() >= deadline:
                        break
                    time.sleep(.02)
                record['live_after_parent_group_sigkill'] = live
                record['raw_orphan_check'] = 'FAIL' if live else 'PASS'
                save()
                if legacy and not live:
                    raise RuntimeError('Legacy negative control did not reproduce the orphan')
                if not legacy and live:
                    raise RuntimeError('Inherited group left live owned descendants')
                if record['parent_exit_code'] != -signal.SIGKILL:
                    raise RuntimeError('Parent interruption did not retain raw SIGKILL result')
            finally:
                # The explicit default-pool negative control needs this.
                # Kill exact verified fixture groups, never the caller's group.
                for pid, row in live_identities(identities).items():
                    if row['pgid'] == os.getpgrp():
                        raise RuntimeError('Refusing cleanup of caller process group')
                    try:
                        os.killpg(row['pgid'], signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if parent.poll() is None:
                    os.killpg(parent.pid, signal.SIGKILL)
                parent.wait(timeout=5)
                deadline = time.monotonic()+5
                while remaining := live_identities(identities):
                    if time.monotonic() >= deadline:
                        raise RuntimeError('Control cleanup left live processes')
                    time.sleep(.02)
                record['remaining_live_after_cleanup'] = {}
                save()
    # Internal timeout/resource cancellation must not kill the unittest group.
    ready = directory/'internal-native-ready'
    for argv, stdin in (([str(native), str(ready)], None),
                        ([compiler, '-x', 'c++', '-fsyntax-only', '-'], subprocess.PIPE),
                        (['cmake', '--build', str(builds[False]), '-j1'], None)):
        child = spawn_command(argv, env=environment, stdin=stdin)
        try:
            if argv[0] == 'cmake':
                compiler_tree(child)
            elif stdin is None:
                wait_file(ready)
            rows = process_table()
            pids = {child.pid}
            while True:
                expanded = pids | {pid for pid, row in rows.items() if row['ppid'] in pids}
                if expanded == pids:
                    break
                pids = expanded
            inherited = {pid: rows[pid] for pid in pids}
            if any(row['pgid'] != os.getpgrp() for row in inherited.values()):
                raise RuntimeError('Standard control escaped the managed caller group')
        finally:
            cleanup = stop_command(child)
        if child.stdin:
            child.stdin.close()
        report.setdefault('internal_stop_controls', []).append({'argv': argv, 'inherited_identities': inherited, **cleanup})
        save()
        if cleanup['exit_code'] != -signal.SIGKILL:
            raise RuntimeError('Internal stop did not stop the real command')
    report['result'] = 'passed'; save()
    return report


if __name__ == '__main__':
    if sys.argv[1] == '--worker':
        worker(sys.argv[2], sys.argv[3], sys.argv[4], bool(int(sys.argv[5])), sys.argv[6])
    else:
        assert sys.argv[1] in ('--diagnostic-legacy-negative', '--diagnostic-group-interruption')
        run_controls(sys.argv[2], sys.argv[3], dict(os.environ), group_diagnostic=True,
                     legacy_negative=sys.argv[1] == '--diagnostic-legacy-negative')
