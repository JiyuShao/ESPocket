"""Keep commands inside the managed caller's process group.

The repository's managed runners cancel their whole group. Commands must not
detach from it. Internal timeout cleanup targets only the command's descendants;
it never signals the inherited group containing the unittest runner itself.
"""
import os
import hashlib
import json
import sys
from pathlib import Path
import re
import signal
import subprocess
import shutil
import time


def process_table():
    output = subprocess.check_output(
        ['/bin/ps', '-axo', 'pid=,ppid=,pgid=,stat=,lstart=,comm='], text=True)
    return {int(v[0]): {'ppid': int(v[1]), 'pgid': int(v[2]), 'state': v[3],
                       'started': ' '.join(v[4:9]), 'executable': v[9]}
            for line in output.splitlines() if len(v := line.split(None, 9)) == 10}


def cmake_group_options():
    # Ninja's default jobs create their own groups even when Ninja inherits.
    # Console jobs inherit the managed group; -j1 still bounds concurrency.
    if cmake_generator() != 'Ninja':
        return []
    return ['-DCMAKE_JOB_POOL_COMPILE=console', '-DCMAKE_JOB_POOL_LINK=console',
            '-DCMAKE_TRY_COMPILE_PLATFORM_VARIABLES=CMAKE_JOB_POOL_COMPILE;CMAKE_JOB_POOL_LINK']


def cmake_generator():
    """Return a locally available generator for host-only evidence."""
    configured = os.environ.get('ESPOCKET_CMAKE_GENERATOR')
    if configured:
        return configured
    return 'Ninja' if shutil.which('ninja') else 'Unix Makefiles'


def verify_ninja_console_jobs(build, target='all'):
    build = Path(build)
    graph = subprocess.check_output(['ninja', '-C', str(build), '-t', 'graph', target], text=True)
    labels = set(re.findall(r'\[label="([^"]+)"', graph))
    jobs, other = [], []
    for block in re.split(r'(?=^build )', (build/'build.ninja').read_text(), flags=re.M):
        if not block.startswith('build ') or ': ' not in block.splitlines()[0]:
            continue
        header = block.splitlines()[0]
        outputs, rest = header[6:].split(': ', 1)
        rule = rest.split()[0]
        if rule == 'phony':
            continue
        pool = re.search(r'^  pool = (\S+)$', block, flags=re.M)
        reachable = any(output in labels for output in outputs.split() if output != '|')
        record = {'edge': header, 'rule': rule, 'pool': pool[1] if pool else None,
                  'reachable_target': reachable}
        compile_link = '_COMPILER__' in rule or '_LINKER__' in rule
        # CMake executes glob verification/regeneration before the target DAG.
        must_inherit = compile_link or reachable or rule in ('VERIFY_GLOBS', 'RERUN_CMAKE')
        if must_inherit and record['pool'] != 'console':
            raise RuntimeError(f'Ninja executable job can escape managed group: {rule}')
        (jobs if compile_link else other).append(record)
    if not jobs:
        raise RuntimeError('No real Ninja compiler/linker jobs were verified')
    return {'target': target, 'compile_link_jobs': jobs, 'other_jobs': other,
            'reachable_custom_jobs': [job for job in other if job['reachable_target']],
            'target_graph_sha256': hashlib.sha256(graph.encode()).hexdigest()}


def spawn_command(argv, **kwargs):
    # Deliberately inherit the outer managed group, including for cmake/ninja
    # and compiler/native descendants. No setsid or separate group here.
    return subprocess.Popen(argv, **kwargs)


def live_identities(identities):
    rows = process_table()
    return {pid: rows[pid] for pid, identity in identities.items()
            if pid in rows and rows[pid]['started'] == identity['started']
            and not rows[pid]['state'].startswith('Z')}


def stop_command(child):
    """Freeze then kill the exact child tree and wait for our direct child."""
    identities = {}
    previous = None
    for _ in range(20):
        rows = process_table()
        descendants = {child.pid} if child.pid in rows else set()
        while True:
            expanded = descendants | {pid for pid, row in rows.items()
                                      if row['ppid'] in descendants}
            if expanded == descendants:
                break
            descendants = expanded
        for pid in descendants:
            if pid == os.getpid():
                raise RuntimeError('Refusing to stop the supervisor itself')
            identities.setdefault(pid, rows[pid])
            if rows[pid]['started'] != identities[pid]['started']:
                raise RuntimeError('Child PID identity changed during cleanup')
            try:
                os.kill(pid, signal.SIGSTOP)
            except ProcessLookupError:
                pass
        if descendants == previous:
            break
        previous = descendants
    else:
        raise RuntimeError('Child tree did not stabilize for cleanup')
    for pid in live_identities(identities):
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    code = child.wait(timeout=5)
    deadline = time.monotonic() + 5
    while remaining := live_identities(identities):
        if time.monotonic() >= deadline:
            raise RuntimeError(f'Owned processes remain after cleanup: {remaining}')
        time.sleep(.02)
    return {'identities': identities, 'exit_code': code, 'waited': True,
            'remaining_live': {}, 'caller_pgid': os.getpgrp()}


def run_generator(receipt, argv):
    """Observe and wait the actual unchanged generator command in the same group."""
    expected = int(os.environ['ESPOCKET_PRODUCT_MANAGED_PGID'])
    child = spawn_command(argv)
    record = {'argv': argv, 'pid': child.pid, 'ppid': os.getpid(),
              'pgid': os.getpgid(child.pid), 'managed_pgid': expected,
              'started_unix_ns': time.time_ns(), 'identity': process_table().get(child.pid)}
    Path(receipt).write_text(json.dumps(record, indent=2)+'\n')
    try:
        if record['pgid'] != expected or os.getpgrp() != expected:
            raise RuntimeError('Generator escaped managed group')
        code = child.wait(timeout=60)
    finally:
        if child.poll() is None:
            record['cleanup'] = stop_command(child)
        record.update(exit_code=child.wait(), waited=True, ended_unix_ns=time.time_ns())
        Path(receipt).write_text(json.dumps(record, indent=2)+'\n')
    return code


if __name__ == '__main__':
    assert sys.argv[1] == '--generator-group-receipt'
    sys.exit(run_generator(sys.argv[2], sys.argv[3:]))
