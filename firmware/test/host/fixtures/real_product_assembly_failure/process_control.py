"""Keep commands inside the managed caller's process group.

The repository's managed runners cancel their whole group. Commands must not
detach from it. Internal timeout cleanup targets only the command's descendants;
it never signals the inherited group containing the unittest runner itself.
"""
import os
import signal
import subprocess
import time


def process_table():
    output = subprocess.check_output(
        ['/bin/ps', '-axo', 'pid=,ppid=,pgid=,stat=,lstart='], text=True)
    return {int(v[0]): {'ppid': int(v[1]), 'pgid': int(v[2]), 'state': v[3],
                       'started': ' '.join(v[4:9])}
            for line in output.splitlines() if len(v := line.split()) == 9}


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
