"""Resume a frozen full Product attempt without discarding completed compiler work."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def replay(case, original, attempt, fixture):
    attempt = Path(attempt).resolve()
    prior_path = attempt / 'report.json'
    prior = json.loads(prior_path.read_text())
    # The interrupted original report remains untouched, including its raw boundary.
    frozen = prior['frozen_input_inventory']
    for name, expected in frozen.items():
        case.assertEqual(original.inventory(attempt / name), expected, name)
    case.assertEqual(original.inventory(original.FIXTURE), frozen['fixture'])
    case.assertEqual(original.inventory(original.REFERENCE), frozen['reference'])
    for name in original.PRODUCT_COMPONENTS:
        case.assertEqual(original.inventory(original.ROOT/'firmware/components'/name),
                         original.inventory(attempt/'product/firmware/components'/name))
    for name in original.NATIVE_APPS:
        case.assertEqual(original.inventory(original.ROOT/'firmware/native_apps'/name),
                         original.inventory(attempt/'product/firmware/native_apps'/name))
    original.input_preparation.verify_inputs(original.ROOT)
    report = {'result': 'incomplete', 'prior_report_sha256': original.digest(prior_path),
              'prior_result': prior['result'], 'commands': [],
              'extra_fixture': str(fixture), 'extra_inventory': original.inventory(fixture),
              'ci_passed': False, 'process_group': os.getpgrp()}
    output = attempt / ('ble-replay-' + str(time.time_ns()))
    output.mkdir()
    report_path = output / 'report.json'
    def save():
        report_path.write_text(json.dumps(report, indent=2) + '\n')
    def run(argv, timeout):
        argv = list(map(str, argv))
        log = output / ('%02d.log' % len(report['commands']))
        record = {'argv': argv, 'cwd': str(attempt), 'timeout_seconds': timeout,
                  'state': 'starting', 'log': str(log)}
        report['commands'].append(record)
        save()
        seen = {}; peak = 0; failure = None; cleanup = None
        start = time.monotonic()
        environment = dict(os.environ, LC_ALL='C', CMAKE_BUILD_PARALLEL_LEVEL='1',
                           PYTHONDONTWRITEBYTECODE='1',
                           ESPOCKET_PRODUCT_MANAGED_PGID=str(os.getpgrp()))
        with log.open('wb') as stream:
            child = original.spawn_command(argv, cwd=attempt, env=environment,
                                           stdout=stream, stderr=subprocess.STDOUT)
            record['pid'] = child.pid
            try:
                while child.poll() is None:
                    rows = original.process_table(); descendants = {child.pid}
                    while True:
                        expanded = descendants | {pid for pid, row in rows.items()
                                                  if row['ppid'] in descendants}
                        if expanded == descendants: break
                        descendants = expanded
                    for pid in descendants:
                        if pid in rows: seen[pid] = rows[pid]
                    ps = subprocess.check_output(['/bin/ps', '-axo', 'pid=,rss='], text=True)
                    rss = {int(a): int(b) for a, b in (line.split() for line in ps.splitlines())}
                    peak = max(peak, sum(rss.get(pid, 0) for pid in descendants))
                    sizes = subprocess.check_output(['du', '-sk', str(attempt.parent),
                                                     str(original.ROOT)], text=True)
                    disk = sum(int(line.split()[0]) for line in sizes.splitlines())
                    report['aggregate_disk_peak_kib'] = max(disk, report.get('aggregate_disk_peak_kib', 0))
                    if peak > 1024*1024: failure = 'RSS exceeds admitted 1024MiB'
                    if disk > 2048*1024: failure = 'disk exceeds admitted 2048MiB'
                    if time.monotonic()-start > timeout: failure = 'timeout'
                    record.update(peak_tree_rss_kib=peak, state='running')
                    save()
                    if failure: break
                    time.sleep(.2)
            finally:
                if child.poll() is None: cleanup = original.stop_command(child)
                record.update(exit_code=child.wait(), waited=True, cleanup=cleanup,
                              state='complete', elapsed_seconds=time.monotonic()-start,
                              peak_tree_rss_kib=peak, guard_failure=failure,
                              seen_processes=seen)
        rows = original.process_table()
        record['remaining_live'] = {pid: rows[pid] for pid, identity in seen.items()
                                   if pid in rows and rows[pid]['started']==identity['started']
                                   and not rows[pid]['state'].startswith('Z')}
        record['log_sha256'] = original.digest(log)
        save()
        case.assertFalse(record['remaining_live'])
        case.assertIsNone(failure, str(report_path))
        case.assertEqual(record['exit_code'], 0, log.read_text()[-12000:])
        return log.read_text()
    print('BLE replay evidence: '+str(output), flush=True)
    save()
    configure = prior['commands'][0]['argv'] + ['-DESPOCKET_BLE_CHAIN_FIXTURE='+str(fixture)]
    run(configure, 120)
    report['ninja_managed_jobs'] = original.verify_ninja_console_jobs(attempt/'build', 'native_proof')
    run(['cmake', '--build', attempt/'build', '--target', 'native_proof', '-j1'], 1200)
    report['binary_sha256'] = original.digest(attempt/'build/native_proof')
    report['production_translation_units'] = json.loads((attempt/'build/compile_commands.json').read_text())
    for mode in original.MODES:
        case_root = output / ('case-'+mode)
        run([sys.executable, attempt/'fixture/prepare_case.py', attempt/'product',
             attempt/'inputs', case_root], 60)
        text = run([attempt/'build/native_proof', case_root, mode], 60)
        case.assertIn('PASS actual Product assembly mode='+mode, text)
        if mode == 'normal':
            case.assertIn('PASS BLE complete Product chain', text)
            case.assertIn('BLE_CHAIN distinct_Launcher', text)
            case.assertIn('stale_timer=1', text)
    for name, expected in frozen.items():
        case.assertEqual(original.inventory(attempt/name), expected, name)
    case.assertEqual(original.inventory(fixture), report['extra_inventory'])
    report['result'] = 'passed'
    save()
    return report_path
