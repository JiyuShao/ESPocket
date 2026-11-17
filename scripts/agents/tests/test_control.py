"""Exercise durable control through real Git worktrees and the shared Store."""

import hashlib
import json
import os
import fcntl
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import control
import input_fixtures
import pr_checks
import pr_delivery
import run as coordinator
from state import Store, WorkflowError, git


class ControlTests(unittest.TestCase):
    def device_wait_fixture(self, *, retained_command=False):
        from datetime import datetime, timezone
        self.clock = datetime.now(timezone.utc).isoformat()
        (self.root / self.ticket).write_text('# Work\n**Status:** resolved\n**Blocked by:** None.\n')
        self.sync()
        manager = control.device_flow.DeviceManager(self.store, 'main', 1)
        path = self.root / 'device-input.json'
        path.write_text('{}')
        ref = {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
        self.device_lease = manager.acquire(dict(device_id='fixture-device', identity={'usb_serial': 'fixture'},
            port='/dev/fixture-absence-port', purpose='diagnostic', diagnostic_reason='CLI fixture only',
            holder='fixture', batch='fixture', expected_image='invalid-original-150d', candidate=ref, profile=ref,
            recovery_conditions={'final_image': 'invalid-original-150d'}))
        # Simulate retained failed monitor history through Store fixture setup only.
        with self.store.transaction() as db:
            attempt = self.store.save_record(db, 'device_attempt', 'fixture-failed',
                {'id': 'fixture-failed', 'status': 'FAIL', 'error': 'Original monitor failure', 'cleanup_ok': True, 'command': ['failed-monitor'], 'process_group': 2147483001, 'ended_at': '2026-10-20T00:00:00+00:00'})
            self.device_lease.update(state='recovery', attempts=[attempt['id']],
                command={'attempt': attempt['id'], 'manager_pid': 2147483000, 'pgid': 2147483001,
                         'argv': ['failed-monitor'], 'stage': 'monitor'})
            self.retained_command = self.device_lease['command']
            if not retained_command: self.device_lease['command'] = None
            self.store.put(db, 'device', 'fixture-device', self.device_lease)
        # Explicit hardware substitute at the Python module boundary. Production
        # CLI still runs its real subprocess, imports, JSON parsing and ps audit.
        modules = self.root / 'fixture-modules'
        serial = modules / 'serial/tools'
        serial.mkdir(parents=True)
        (modules / 'serial/__init__.py').write_text('')
        (serial / '__init__.py').write_text('')
        (serial / 'list_ports.py').write_text(
            "import os,json\ndef comports():\n return [type('Port',(),{'vid':None,'pid':None,'serial_number':None,'location':None,**p} if isinstance(p,dict) else dict(device=p,vid=1,pid=2,serial_number='fixture',location='fixture'))() for p in json.loads(os.environ.get('FIXTURE_PORTS','[]'))]\n")
        (serial / 'list_ports_osx.py').write_text(
            "import os,json\ndef GetIOServicesByType(kind):\n return json.loads(os.environ.get('FIXTURE_PORTS','[]'))\n"
            "def get_string_property(service,key):\n return service.get('device') if key=='IOCalloutDevice' else service.get({'CFBundleIdentifier':'driver','IOUserClass':'user_class'}.get(key,key))\n"
            "def GetParentDeviceByType(service,kind):\n p=service.get('provider',{})\n return p if ((kind=='IOUserSerial' and p.get('driver')) or (kind=='AppleSimpleUARTSync' and p.get('uart_name')) or (kind=='IOUSBHostDevice' and p.get('usb'))) else None\n"
            "def IORegistryEntryGetName(service):\n return service.get('uart_name')\n")
        self.wait_env = {**os.environ, 'PYTHONPATH': str(modules)}
        self.before_device = {kind: self.store.list(kind) for kind in ('device', 'operation', 'device_attempt')}

    def device_wait_cli(self, *extra, env=None):
        args = [sys.executable, '-B', control.device_flow.__file__, '--root', str(self.root),
                '--owner', 'main', '--coordinator-generation', '1', 'external-wait',
                '--device-id', 'fixture-device', '--token', self.device_lease['token'],
                '--generation', '1', '--thread-id', 'coordinator', '--probe-python', sys.executable, *extra]
        return subprocess.run(args, capture_output=True, text=True, env=env or self.wait_env)

    def operator_fixture(self, *, known_descendants=(), status='completed', age=0, mutate_report=None):
        from datetime import datetime, timedelta, timezone
        self.operator_thread = '12345678-1234-1234-1234-123456789abc'
        observed = (datetime.now(timezone.utc) - timedelta(seconds=age)).isoformat()
        raw = self.root / 'passive-fixture.raw'
        raw.write_text('Explicit offline passive hardware substitute, not physical evidence.\n')
        with self.store.transaction() as db:
            context = control.device_flow.historical_observation_input(self.store, db, 'fixture-device')
        report = {**context, 'schema_version': 1, 'role': 'device_operator', 'owner': 'main',
            'coordinator_generation': 1, 'thread_id': self.operator_thread, 'observed_at': observed,
            'execution_closure': 'unknown', 'reason': 'Historical runner has no descendant closure',
            'known_descendants': [{'pid': pid, 'start_stamp': None} for pid in known_descendants],
            'passive_outputs': [control.device_flow._file_reference(raw)]}
        if mutate_report: mutate_report(report)
        self.operator_report = self.root / 'operator-report.json'
        self.operator_report.write_text(json.dumps(report))
        sha = hashlib.sha256(self.operator_report.read_bytes()).hexdigest()
        self.operator_native = self.native(identifier=self.operator_thread, cwd=self.root,
            status=status, at=observed)
        envelope = json.loads(self.operator_native.read_text())
        envelope['snapshot']['turns'][0]['items'] = [{'type': 'commandExecution', 'status': 'completed',
            'exitCode': 0, 'cwd': str(self.root), 'output': {
                'text': 'ESPOCKET_DEVICE_UNKNOWN_OBSERVATION_SHA256=' + sha + '\n'}}]
        self.operator_native.write_text(json.dumps(envelope))
        return self.operator_native, self.operator_report

    def unknown_wait_cli(self, *extra, env=None, prepare=True, known_descendants=()):
        if prepare: self.operator_fixture(known_descendants=known_descendants)
        args = [sys.executable, '-B', control.device_flow.__file__, '--root', str(self.root),
                '--owner', 'main', '--coordinator-generation', '1', 'historical-unknown-wait',
                '--device-id', 'fixture-device', '--token', self.device_lease['token'],
                '--generation', '1', '--thread-id', 'coordinator', '--probe-python', sys.executable,
                '--native', str(self.operator_native), '--operator-report', str(self.operator_report),
                '--operator-thread-id', self.operator_thread, '--reason', 'Explicit historical execution accounting', *extra]
        return subprocess.run(args, capture_output=True, text=True, env=env or self.wait_env)

    def device_finish_cli(self, env=None, generation=1, thread_id="coordinator"):
        result = subprocess.run([sys.executable, '-B', control.__file__, '--root', str(self.root), 'plan',
            '--owner', 'main', '--generation', str(generation), '--thread-id', thread_id, '--finish'],
            capture_output=True, text=True, env=env or self.wait_env)
        self.assertIn(result.returncode, (0, 3), result.stdout + result.stderr)
        return result, json.loads(result.stdout)

    def test_device_absence_real_cli_retains_occupancy_and_restores_on_reconnect(self):
        self.device_wait_fixture()
        result, plan = self.device_finish_cli()
        self.assertEqual(result.returncode, 3)
        self.assertTrue({'follow_operation', 'reconcile_device'} <= {x['action'] for x in plan['actions']})
        receipt = self.device_wait_cli()
        self.assertEqual(receipt.returncode, 0, receipt.stderr)
        proof = json.loads(receipt.stdout)
        self.assertTrue(proof['probe']['processes']['stdout'])
        result, plan = self.device_finish_cli()
        self.assertEqual(result.returncode, 0, plan)
        self.assertEqual(plan['outcome'], 'blocked')
        wait = next(x for x in plan['waiting'] if x.get('reason') == 'device_absent')
        self.assertEqual(wait['operation'], self.device_lease['operation_id'])
        self.assertFalse(wait['physical_verified'])
        self.assertEqual(self.before_device, {kind: self.store.list(kind) for kind in self.before_device})
        result, plan = self.device_finish_cli({**self.wait_env, 'FIXTURE_PORTS': '["new-port"]'})
        self.assertEqual(result.returncode, 3)
        self.assertTrue({'follow_operation', 'reconcile_device'} <= {x['action'] for x in plan['actions']})
        # Reconnection permanently invalidates; removing the endpoint cannot revive it.
        self.assertEqual(self.device_finish_cli()[0].returncode, 3)
        self.assertEqual(self.device_wait_cli().returncode, 0)
        self.assertEqual(self.device_finish_cli()[0].returncode, 0)
        self.assertEqual(self.before_device, {kind: self.store.list(kind) for kind in self.before_device})

    def test_device_absence_cli_rejects_probe_errors_bounds_and_unbound_thread(self):
        self.device_wait_fixture()
        for extra, env in [(['--seconds', '601'], self.wait_env),
                           (['--seconds', '0'], self.wait_env),
                           (['--token', 'stale'], self.wait_env),
                           (['--generation', '2'], self.wait_env),
                           (['--thread-id', 'unbound'], self.wait_env),
                           ([], {**self.wait_env, 'FIXTURE_PORTS': 'invalid-json'}),
                           ([], {**self.wait_env, 'FIXTURE_PORTS': '["visible-port"]'}),
                           (['--probe-python', '/missing-python'], self.wait_env)]:
            with self.subTest(extra=extra, env=env.get('FIXTURE_PORTS')):
                result = self.device_wait_cli(*extra, env=env)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertEqual(self.store.list('device-absence-wait'), [])
        self.assertEqual(self.before_device, {kind: self.store.list(kind) for kind in self.before_device})

    @unittest.skipUnless(sys.platform == 'darwin', 'macOS provider classification')
    def test_device_absence_cli_virtual_provider_and_same_name_usb_boundary(self):
        self.device_wait_fixture()
        endpoint = {'device': '/dev/cu.Bluetooth-Incoming-Port', 'provider': {'usb': False,
            'driver': 'com.apple.IOUserBluetoothSerialDriver', 'user_class': 'IOUserPseudoSerial', 'uart_name': None}}
        env = {**self.wait_env, 'FIXTURE_PORTS': json.dumps([endpoint])}
        result = self.device_wait_cli(env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(len(receipt['probe']['excluded_virtual_ports']), 1)
        self.assertEqual(self.device_finish_cli(env)[0].returncode, 0)
        # Even a newly appearing proven virtual port requires a new observation.
        added = {**endpoint, 'device': '/dev/cu.new-Bluetooth-fixture'}
        self.assertEqual(self.device_finish_cli({**self.wait_env,
            'FIXTURE_PORTS': json.dumps([endpoint, added])})[0].returncode, 3)
        self.assertEqual(self.device_finish_cli(env)[0].returncode, 3)
        self.assertEqual(self.device_wait_cli(env=env).returncode, 0)
        for changed in ({**endpoint, 'vid': 12346, 'pid': 4097},
                        {**endpoint, 'provider': None}, {'device': '/dev/unknown-serial'}):
            with self.subTest(changed=changed):
                result = self.device_wait_cli(env={**self.wait_env, 'FIXTURE_PORTS': json.dumps([changed])})
                self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(self.device_finish_cli({**self.wait_env,
            'FIXTURE_PORTS': json.dumps([{**endpoint, 'vid': 12346, 'pid': 4097}])})[0].returncode, 3)

    def test_device_absence_receipt_cannot_cross_thread_or_coordinator_generation(self):
        self.device_wait_fixture()
        result = self.device_wait_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.device_finish_cli(thread_id='different-thread')[0].returncode, 3)
        with self.store.transaction() as db:
            current = self.store.read(db, 'control', 'coordinator')
            current['generation'] = 2
            self.store.put(db, 'control', 'coordinator', current)
        result, plan = self.device_finish_cli(generation=2)
        self.assertEqual(result.returncode, 3, plan)
        self.assertTrue({'follow_operation', 'reconcile_device'} <= {x['action'] for x in plan['actions']})
        self.assertEqual(self.before_device, {kind: self.store.list(kind) for kind in self.before_device})

    def test_device_absence_cli_process_errors_unknown_and_live_group_fail_closed(self):
        self.device_wait_fixture()
        directory = self.root / 'fixture-bin'
        directory.mkdir()
        script = directory / 'ps'
        for code in ("raise SystemExit(1)", "print('unknown row')", "print('')",
                     "import sys;print('inspection unavailable',file=sys.stderr)"):
            script.write_text('#!' + sys.executable + '\n' + code + '\n')
            script.chmod(0o755)
            env = {**self.wait_env, 'PATH': str(directory) + os.pathsep + os.environ['PATH']}
            with self.subTest(code=code):
                result = self.device_wait_cli(env=env)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(self.store.list('device-absence-wait'), [])
        child = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(30)'], start_new_session=True)
        try:
            with self.store.transaction() as db:
                lease = self.store.read(db, 'device', 'fixture-device')
                lease['command'] = dict(self.retained_command)
                lease['command']['pgid'] = child.pid
                attempt = self.store.read(db, 'device_attempt', 'fixture-failed')
                attempt['process_group'] = child.pid
                # Historical raw attempt rows remain read-only inputs to fingerprints.
                attempt.pop('record_path'); attempt.pop('record_sha256')
                self.store.put(db, 'device_attempt', 'fixture-failed', attempt)
                self.store.put(db, 'device', 'fixture-device', lease)
            result = self.unknown_wait_cli()
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('process group still exists', result.stderr)
        finally:
            child.terminate()
            child.wait(timeout=10)
        # Unknown group identity is never accepted merely because PID vanished.
        with self.store.transaction() as db:
            lease['command']['pgid'] = None
            attempt['process_group'] = None
            self.store.put(db, 'device_attempt', 'fixture-failed', attempt)
            self.store.put(db, 'device', 'fixture-device', lease)
        result = self.unknown_wait_cli()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('identity is unknown', result.stderr)

    def test_device_absence_cli_rejects_detached_script_without_port_or_old_group(self):
        self.device_wait_fixture(retained_command=True)
        script = self.root / 'specific-retained-monitor.py'
        script.write_text('import time;time.sleep(30)')
        child = subprocess.Popen([sys.executable, str(script)], start_new_session=True)
        try:
            with self.store.transaction() as db:
                lease = self.store.read(db, 'device', 'fixture-device')
                lease['command'] = dict(self.retained_command)
                lease['command']['argv'] = [sys.executable, str(script)]
                old = self.store.read(db, 'device_attempt', 'fixture-failed')
                attempt = {key: value for key, value in old.items() if key not in ('record_path', 'record_sha256')}
                attempt['command'] = lease['command']['argv']
                self.store.put(db, 'device_attempt', 'fixture-failed', attempt)
                self.store.put(db, 'device', 'fixture-device', lease)
            self.assertNotEqual(child.pid, lease['command']['pgid'])
            result = self.unknown_wait_cli()
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('detached retained-command child', result.stderr)
        finally:
            child.terminate()
            child.wait(timeout=10)
        self.assertEqual(self.unknown_wait_cli().returncode, 0)

    def test_device_absence_receipt_tamper_expiry_lock_and_drift_restore_finish(self):
        from datetime import datetime, timedelta, timezone
        self.device_wait_fixture()
        def issue():
            result = self.device_wait_cli()
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        receipt = issue()
        with self.store.transaction() as db:
            waits = control.device_flow.absence_waits(self.store, db, 'main', 1, 'coordinator',
                (datetime.now(timezone.utc) + timedelta(seconds=601)).isoformat())
        self.assertEqual(waits, {})
        for mutate in ('identity', 'token', 'generation', 'state', 'final_image', 'attempt', 'command', 'resource'):
            receipt = issue()
            with self.store.transaction() as db:
                original = self.store.read(db, 'device', 'fixture-device')
                changed = json.loads(json.dumps(original))
                if mutate == 'identity': changed['identity'] = {'usb_serial': 'other'}
                elif mutate == 'token': changed['token'] = 'changed'
                elif mutate == 'generation': changed['generation'] += 1
                elif mutate == 'state': changed['state'] = 'held'
                elif mutate == 'final_image': changed['recovery_conditions']['final_image'] = 'retarget'
                elif mutate == 'attempt': changed['attempts'].append('unknown')
                elif mutate == 'command': changed['command'] = {**self.retained_command, 'argv': ['changed']}
                if mutate == 'resource':
                    op = self.store.read(db, 'operation', original['operation_id'])
                    self.store.put(db, 'operation', op['id'], {**op, 'resources': {**op['resources'], 'cpu': 2}})
                else: self.store.put(db, 'device', 'fixture-device', changed)
            with self.subTest(mutate=mutate): self.assertEqual(self.device_finish_cli()[0].returncode, 3)
            with self.store.transaction() as db:
                self.store.put(db, 'device', 'fixture-device', original)
                if mutate == 'resource': self.store.put(db, 'operation', op['id'], op)
            self.assertEqual(self.device_finish_cli()[0].returncode, 3)
        for tamper in ('bytes', 'symlink', 'indexed'):
            receipt = issue()
            path = Path(receipt['record_path'])
            raw = path.read_bytes()
            if tamper == 'bytes': path.write_bytes(raw + b' ')
            elif tamper == 'symlink':
                target = path.with_suffix('.copy')
                target.write_bytes(raw)
                path.unlink()
                path.symlink_to(target)
            else:
                with self.store.transaction() as db:
                    self.store.put(db, 'device-absence-wait', receipt['id'], {**receipt, 'never_flash': False})
            with self.subTest(tamper=tamper): self.assertEqual(self.device_finish_cli()[0].returncode, 3)
        issue()
        lock = self.store.runtime_dir / (hashlib.sha256(b'fixture-device').hexdigest() + '.lock')
        with lock.open('a+b') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertEqual(self.device_finish_cli()[0].returncode, 3)
        self.assertEqual(self.before_device, {kind: self.store.list(kind) for kind in self.before_device})

    def test_readonly_plan_device_absence_valid_expired_and_invalidated_receipts(self):
        from datetime import datetime, timedelta
        import stop_hook
        self.device_wait_fixture()
        issued = self.device_wait_cli()
        self.assertEqual(issued.returncode, 0, issued.stderr)
        receipt = json.loads(issued.stdout)
        valid_at = (datetime.fromisoformat(receipt['observed_at']) + timedelta(seconds=1)).isoformat()
        expired_at = receipt['next_probe_by']
        binding = {'owner': 'main', 'generation': 1, 'session_id': 'coordinator'}

        def snapshot():
            with self.store.transaction() as db:
                events = [tuple(row) for row in db.execute('SELECT * FROM events ORDER BY seq')]
                objects = [tuple(row) for row in db.execute('SELECT * FROM objects ORDER BY kind,id')]
            records = {str(path.relative_to(self.store.runtime_dir)): path.read_bytes()
                       for path in (self.store.runtime_dir / 'records').rglob('*') if path.is_file()}
            return ((self.store.runtime_dir / 'state.sqlite3').read_bytes(), events, objects, records)

        def preview(at, absent):
            before = snapshot()
            # Use actual planner/device validation and real probe subprocesses;
            # only USB hardware is replaced by the fixture serial module.
            with patch.dict(os.environ, self.wait_env), patch.object(
                    stop_hook.Store, '__init__', side_effect=AssertionError('writable Store forbidden')):
                plan, _ = stop_hook.readonly_plan(self.root, binding, at)
            self.assertEqual(snapshot(), before)
            waits = [w for w in plan['waiting'] if w.get('reason') == 'device_absent']
            self.assertEqual(bool(waits), absent)
            actions = {a['action'] for a in plan['actions']}
            if absent:
                self.assertEqual(waits[0]['receipt'], receipt['id'])
                self.assertFalse(waits[0]['physical_verified'])
                self.assertNotIn('reconcile_device', actions)
            else:
                self.assertIn('reconcile_device', actions)
            return plan

        preview(valid_at, True)
        preview(expired_at, False)
        # Binding drift exercises the planner's save_record invalidation path.
        # Its overlay must disappear rather than revoke a persistent receipt.
        with self.store.transaction() as db:
            original = self.store.read(db, 'device', 'fixture-device')
            self.store.put(db, 'device', 'fixture-device', {**original, 'token': 'drifted'})
        preview(valid_at, False)
        self.assertEqual(self.store.list('device-absence-invalid'), [])
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'fixture-device', original)
        preview(valid_at, True)
        # A persisted prior invalidation must remain authoritative and unchanged.
        with self.store.transaction() as db:
            self.store.save_record(db, 'device-absence-invalid', receipt['id'],
                                   {'id': receipt['id'], 'reason': 'prior observation invalidated'})
        preview(valid_at, False)

    def test_device_absence_does_not_hide_unrelated_actions_or_live_children(self):
        self.device_wait_fixture()
        self.assertEqual(self.device_wait_cli().returncode, 0)
        with self.store.transaction() as db:
            other = self.store.reserve_operation(db, 'main', 1, {'workers': 1}, 'healthy-build')
        result, plan = self.device_finish_cli()
        self.assertEqual(result.returncode, 3)
        self.assertIn({'action': 'follow_operation', 'operation': other['id']}, plan['actions'])
        self.assertNotIn({'action': 'follow_operation', 'operation': self.device_lease['operation_id']}, plan['actions'])
        with self.store.transaction() as db:
            self.store.finish_operation(db, other['id'], 'fixture finished')
        (self.root / self.ticket).write_text('# Work\n**Status:** ready-for-agent\n**Blocked by:** None.\n')
        result, plan = self.device_finish_cli()
        self.assertEqual(result.returncode, 3)
        self.assertIn('dispatch', [item['action'] for item in plan['actions']])
        # A retained actual live manager cannot be declared stopped.
        with self.store.transaction() as db:
            lease = self.store.read(db, 'device', 'fixture-device')
            lease['command'] = dict(self.retained_command)
            lease['command']['manager_pid'] = os.getpid()
            self.store.put(db, 'device', 'fixture-device', lease)
        result = self.device_wait_cli()
        self.assertEqual(result.returncode, 2, result.stderr)

    def test_strict_wait_rejects_actual_detached_exec_child_after_manager_exit(self):
        self.device_wait_fixture()
        with self.store.transaction() as db:
            lease = self.store.read(db, 'device', 'fixture-device')
            lease.update(command=None, attempts=[], state='held', data_conditions={})
            self.store.put(db, 'device', 'fixture-device', lease)
        pidpath, report = self.root / 'detached.pid', self.root / 'failed-report.json'
        code = ("import subprocess,pathlib; p=subprocess.Popen(['/bin/sleep','40'],start_new_session=True,"
                "stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);pathlib.Path("
                + repr(str(pidpath)) + ").write_text(str(p.pid));raise SystemExit(1)")
        runner = self.root / 'actual-managed-runner.py'
        runner.write_text('import sys,pathlib,json\nsys.path.insert(0,' + repr(str(Path(control.__file__).parent)) +
            ')\nfrom device import DeviceManager\nfrom state import Store\ns=Store(pathlib.Path(' + repr(str(self.root)) +
            '));m=DeviceManager(s,"main",1)\nr=m.run("fixture-device",' + repr(lease['token']) + ',1,' +
            repr([sys.executable, '-c', code]) + ',stage="preflight",report_path=pathlib.Path(' + repr(str(report)) +
            '),port_check=lambda _:None)\nprint(json.dumps(r))\n')
        child = None
        try:
            result = subprocess.run([sys.executable, '-B', str(runner)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            attempt = json.loads(result.stdout)
            self.assertEqual(attempt['status'], 'FAIL')
            self.assertTrue(attempt['cleanup_ok'])
            child = int(pidpath.read_text())
            os.kill(child, 0)
            before = {kind: self.store.list(kind) for kind in ('device', 'operation', 'device_attempt')}
            strict = self.device_wait_cli()
            self.assertEqual(strict.returncode, 2, strict.stdout + strict.stderr)
            self.assertIn('trusted descendant closure', strict.stderr)
            self.assertEqual(self.device_finish_cli()[0].returncode, 3)
            # Known detached exec PID cannot be hidden by the separate unknown route.
            unknown = self.unknown_wait_cli(known_descendants=[child])
            self.assertEqual(unknown.returncode, 2, unknown.stdout + unknown.stderr)
            self.assertIn('process group still exists', unknown.stderr)
            self.assertEqual(before, {kind: self.store.list(kind) for kind in before})
        finally:
            if child:
                import signal
                try: os.kill(child, signal.SIGTERM)
                except ProcessLookupError: pass

    def test_historical_unknown_real_cli_retains_all_occupancy_and_never_claims_cleanup(self):
        self.device_wait_fixture(retained_command=True)
        strict = self.device_wait_cli()
        self.assertEqual(strict.returncode, 2, strict.stderr)
        result = self.unknown_wait_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt['execution_closure'], 'unknown')
        self.assertFalse(receipt['physical_verified'])
        self.assertFalse(receipt['acceptance_eligible'])
        self.assertNotIn('cleanup_verified', receipt)
        self.assertNotIn('stopped', receipt)
        finish, plan = self.device_finish_cli()
        self.assertEqual(finish.returncode, 0, plan)
        self.assertEqual(plan['outcome'], 'blocked')
        wait = next(item for item in plan['waiting'] if item.get('reason') == 'historical_execution_unknown')
        self.assertEqual(wait['execution_closure'], 'unknown')
        self.assertEqual(wait['operation'], self.device_lease['operation_id'])
        self.assertEqual(self.before_device, {kind: self.store.list(kind) for kind in self.before_device})
        # No native proof can silently use the strict receipt namespace.
        self.assertEqual(self.store.list('device-absence-wait'), [])

    def test_historical_unknown_denies_missing_stale_active_ambiguous_or_unbound_native(self):
        self.device_wait_fixture(retained_command=True)
        for status in ('inProgress', 'failed', 'interrupted'):
            self.operator_fixture(status=status)
            with self.subTest(status=status):
                self.assertEqual(self.unknown_wait_cli(prepare=False).returncode, 2)
        self.operator_fixture(age=301)
        self.assertEqual(self.unknown_wait_cli(prepare=False).returncode, 2)
        for mutate in (lambda report: report.update(owner='foreign'),
                       lambda report: report.update(coordinator_generation=2),
                       lambda report: report.update(execution_closure='stopped'),
                       lambda report: report.update(binding={}),
                       lambda report: report.update(known_descendants=None)):
            self.operator_fixture(mutate_report=mutate)
            self.assertEqual(self.unknown_wait_cli(prepare=False).returncode, 2)
        self.operator_fixture()
        envelope = json.loads(self.operator_native.read_text())
        envelope['snapshot']['turns'][0]['items'][0]['output']['text'] = 'unrelated hash'
        self.operator_native.write_text(json.dumps(envelope))
        self.assertEqual(self.unknown_wait_cli(prepare=False).returncode, 2)
        self.operator_native.unlink()
        self.assertEqual(self.unknown_wait_cli(prepare=False).returncode, 2)
        self.assertEqual(self.store.list('device-historical-unknown-wait'), [])
        self.assertEqual(self.before_device, {kind: self.store.list(kind) for kind in self.before_device})

    def test_historical_unknown_native_drift_reconnect_expiry_and_unrelated_work_keep_actions(self):
        from datetime import datetime, timedelta, timezone
        self.device_wait_fixture(retained_command=True)
        result = self.unknown_wait_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        with self.store.transaction() as db:
            waiting = control.device_flow.absence_waits(self.store, db, 'main', 1, 'coordinator',
                (datetime.now(timezone.utc) + timedelta(seconds=601)).isoformat())
        self.assertEqual(waiting, {})
        # New supplied native turn, even with unmodified original proof files, invalidates.
        newer = self.root / 'new-native.json'
        envelope = json.loads(self.operator_native.read_text())
        envelope['snapshot']['thread']['status']['type'] = 'active'
        envelope['snapshot']['turns'][0].update(id='new-turn', status='inProgress')
        envelope['observed_at'] = datetime.now(timezone.utc).isoformat()
        newer.write_text(json.dumps(envelope))
        native = control.observation(newer)
        with patch.dict(os.environ, self.wait_env):
            plan = control.plan(self.store, 'main', 1, 'coordinator', [newer, self.operator_native])
        self.assertTrue({'follow_operation', 'reconcile_device'} <= {item['action'] for item in plan['actions']})
        self.assertEqual(self.device_finish_cli()[0].returncode, 3)
        self.assertEqual(self.unknown_wait_cli().returncode, 0)
        with self.store.transaction() as db:
            other = self.store.reserve_operation(db, 'main', 1, {'workers': 1}, 'healthy independent build')
        finish, plan = self.device_finish_cli()
        self.assertEqual(finish.returncode, 3)
        self.assertIn({'action': 'follow_operation', 'operation': other['id']}, plan['actions'])
        self.assertNotIn({'action': 'follow_operation', 'operation': self.device_lease['operation_id']}, plan['actions'])
        with self.store.transaction() as db: self.store.finish_operation(db, other['id'], 'fixture done')
        self.assertEqual(self.device_finish_cli({**self.wait_env, 'FIXTURE_PORTS': '["new-usb"]'})[0].returncode, 3)
        self.assertEqual(self.device_finish_cli()[0].returncode, 3)
        for kind in ('device', 'device_attempt'):
            self.assertEqual(self.before_device[kind], self.store.list(kind))
        original_id = self.device_lease['operation_id']
        self.assertEqual(self.before_device['operation'][0], self.store.get('operation', original_id))
        self.assertEqual(self.store.get('operation', other['id'])['status'], 'released')

    def test_historical_unknown_state_resource_receipt_and_raw_evidence_drift_fail_closed(self):
        self.device_wait_fixture(retained_command=True)
        for change in ('identity', 'token', 'generation', 'state', 'attempt', 'command', 'restore_target', 'resource'):
            result = self.unknown_wait_cli()
            self.assertEqual(result.returncode, 0, result.stderr)
            with self.store.transaction() as db:
                original = self.store.read(db, 'device', 'fixture-device')
                changed = json.loads(json.dumps(original))
                op = self.store.read(db, 'operation', original['operation_id'])
                if change == 'identity': changed['identity'] = {'usb_serial': 'other'}
                elif change == 'token': changed['token'] = 'stale'
                elif change == 'generation': changed['generation'] += 1
                elif change == 'state': changed['state'] = 'held'
                elif change == 'attempt': changed['attempts'].append('missing')
                elif change == 'command': changed['command']['argv'] = ['other']
                elif change == 'restore_target': changed['recovery_conditions']['final_image'] = 'forbidden-retarget'
                elif change == 'resource':
                    self.store.put(db, 'operation', op['id'], {**op, 'resources': {**op['resources'], 'cpu': 2}})
                self.store.put(db, 'device', 'fixture-device', changed)
            with self.subTest(change=change): self.assertEqual(self.device_finish_cli()[0].returncode, 3)
            with self.store.transaction() as db:
                self.store.put(db, 'device', 'fixture-device', original)
                self.store.put(db, 'operation', op['id'], op)
            self.assertEqual(self.device_finish_cli()[0].returncode, 3)
        for target in ('receipt', 'native', 'report', 'passive'):
            result = self.unknown_wait_cli()
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = json.loads(result.stdout)
            path = {'receipt': Path(receipt['record_path']), 'native': self.operator_native,
                    'report': self.operator_report, 'passive': self.root / 'passive-fixture.raw'}[target]
            path.write_bytes(path.read_bytes() + b' ')
            with self.subTest(target=target): self.assertEqual(self.device_finish_cli()[0].returncode, 3)
        self.assertEqual(self.before_device, {kind: self.store.list(kind) for kind in self.before_device})

    def test_historical_unknown_live_manager_lock_bad_native_output_and_ci_actions_not_hidden(self):
        self.device_wait_fixture(retained_command=True)
        result = self.unknown_wait_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.pr_fixture()
        self.record_pr()
        finish, plan = self.device_finish_cli()
        self.assertEqual(finish.returncode, 3)
        self.assertIn('inspect_failed_ci', [item['action'] for item in plan['actions']])
        self.assertTrue(any(item.get('reason') == 'historical_execution_unknown' for item in plan['waiting']))
        lock = self.store.runtime_dir / (hashlib.sha256(b'fixture-device').hexdigest() + '.lock')
        with lock.open('a+b') as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.unknown_wait_cli()
            self.assertEqual(result.returncode, 2, result.stderr)
            _, plan = self.device_finish_cli()
            self.assertIn('reconcile_device', [item['action'] for item in plan['actions']])
        self.operator_fixture()
        target = self.operator_report.with_suffix('.copy')
        target.write_bytes(self.operator_report.read_bytes())
        self.operator_report.unlink()
        self.operator_report.symlink_to(target)
        self.assertEqual(self.unknown_wait_cli(prepare=False).returncode, 2)
        self.operator_report.unlink()
        self.operator_fixture()
        envelope = json.loads(self.operator_native.read_text())
        envelope['snapshot']['turns'][0]['items'][0]['exitCode'] = 1
        self.operator_native.write_text(json.dumps(envelope))
        self.assertEqual(self.unknown_wait_cli(prepare=False).returncode, 2)
        with self.store.transaction() as db:
            lease = self.store.read(db, 'device', 'fixture-device')
            lease['command']['manager_pid'] = os.getpid()
            self.store.put(db, 'device', 'fixture-device', lease)
        result = self.unknown_wait_cli()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('process group still exists', result.stderr)

    def pr_fixture(self, draft=True, conclusion='failure'):
        from datetime import datetime, timezone
        self.clock = datetime.now(timezone.utc).isoformat()
        (self.root / self.ticket).write_text('# Work\n**Status:** resolved\n**Blocked by:** None.\n')
        control.sync(self.store, 'main', 1, 'coordinator')
        directory = self.root / 'scripts/agents'
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'pr-check-policy.json').write_text(json.dumps({'required_checks': ['validate']}))
        self.pr_evidence = self.root / '.agent-runtime/pr-observation.json'
        observation = {'schema_version': 1, 'repository': 'owner/repo', 'observed_at': self.clock,
            'pull_request': {'number': 6, 'state': 'open', 'draft': draft, 'mergeable': True, 'mergeable_state': 'clean',
                             'head': {'sha': self.baseline, 'ref': 'feature/test'},
                             'base': {'sha': self.baseline, 'ref': 'develop', 'repo': {'full_name': 'owner/repo'}}},
            'checks_head_sha': self.baseline, 'files': [], 'statuses': [],
            'check_runs': [{'id': 1, 'name': 'validate', 'head_sha': self.baseline,
                            'status': 'completed', 'conclusion': conclusion}]}
        self.pr_evidence.write_text(json.dumps(observation))
        return observation

    def record_pr(self):
        return pr_delivery.record(self.store, 'main', 1, 'coordinator', 'owner/repo', 6,
                                          self.baseline, self.pr_evidence)

    def test_user_disabled_pr_uses_real_finish_and_stop_without_bypassing_local_work(self):
        import stop_hook
        observation = self.pr_fixture(draft=False)
        policy = self.root / 'scripts/agents/pr-check-policy.json'
        policy.write_text(json.dumps({'required_checks': ['validate'], 'cloud_ci': 'user_disabled',
            'decision_id': 'disable-paid-pr-checks-20261029-01', 'reason': 'User disabled paid CI',
            'require_integrated_publication': True}))
        self.record_pr()
        args = [sys.executable, '-B', control.__file__, '--root', str(self.root), 'plan',
                '--owner', 'main', '--generation', '1', '--thread-id', 'coordinator', '--finish']
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(json.loads(result.stdout)['waiting'][0]['ci_passed'])
        binding = {'owner': 'main', 'generation': 1, 'session_id': 'coordinator',
                   'max_unchanged_continuations': 2, 'cooldown_seconds': 600}
        event = {'hook_event_name': 'Stop', 'session_id': 'coordinator', 'cwd': str(self.root),
                 'turn_id': 'disabled-pr-turn'}
        before = (self.root / '.agent-runtime/state.sqlite3').read_bytes()
        self.assertEqual(stop_hook.handle(event, self.root, binding, self.clock), {})
        self.assertEqual(before, (self.root / '.agent-runtime/state.sqlite3').read_bytes())
        # Local authorized work remains actionable through the same production consumers.
        sibling = self.root / self.effort / 'issues/02-work.md'
        sibling.write_text('# Sibling\n**Status:** ready-for-agent\n**Blocked by:** None.\n')
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn('dispatch', [a['action'] for a in json.loads(result.stdout)['actions']])
        self.assertEqual(stop_hook.handle({**event, 'turn_id': 'local-work'}, self.root, binding,
                                         self.clock).get('decision'), 'block')
        # Freshness and publication are still obligations, even with cloud disabled.
        sibling.unlink()
        with self.store.transaction() as db:
            self.store.put(db, 'delivery', 'unpublished-input', {'id': 'unpublished-input',
                'ticket': self.old_effort + '/issues/01-work.md', 'commit': self.baseline,
                'created_at': self.clock})
            self.store.put(db, 'integration', 'unpublished', {'id': 'unpublished',
                'status': 'integrated', 'commit': self.baseline, 'worktree': str(self.worktree),
                'delivery_ids': ['unpublished-input']})
        self.assertIn('register_pr_delivery', self.actions())
        observation['observed_at'] = '2000-01-01T00:00:00Z'
        with self.store.transaction() as db:
            item = self.store.read(db, 'pr-delivery', 'owner/repo#6')
            self.store.put(db, 'pr-delivery', item['id'], {**item, 'observation': observation})
        self.assertIn('refresh_pr_evidence', self.actions())
        self.assertEqual(stop_hook.handle({**event, 'turn_id': 'stale-pr'}, self.root, binding,
                                         self.clock).get('decision'), 'block')
        self.pr_evidence.write_text(json.dumps(observation))
        with self.assertRaises(ValueError):
            self.record_pr()

    def test_failed_pr_gates_real_finish_cli_without_business_actions(self):
        self.pr_fixture()
        self.record_pr()
        self.assertFalse(self.plan()['can_finish'])
        self.assertIn('inspect_failed_ci', self.actions())
        args = [sys.executable, '-B', control.__file__, '--root', str(self.root), 'plan',
                '--owner', 'main', '--generation', '1', '--thread-id', 'coordinator', '--finish']
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn('inspect_failed_ci', [x['action'] for x in json.loads(result.stdout)['actions']])

    def test_pr_record_accepts_in_progress_then_failed_ci_and_replans(self):
        self.pr_fixture(conclusion=None)
        policy = {
            'required_checks': ['validate'],
            'required_suites': [
                {'workflow': '.github/workflows/host-check.yml',
                 'events': ['push', 'pull_request'], 'checks': ['validate']},
                {'workflow': '.github/workflows/firmware-build.yml',
                 'events': ['push', 'pull_request'], 'checks': ['build'],
                 'paths': ['firmware/**']},
            ],
        }
        (self.root / 'scripts/agents/pr-check-policy.json').write_text(json.dumps(policy))
        live_pr = json.loads(self.pr_evidence.read_text())['pull_request']
        live_pr['changed_files'] = 1
        push_base = 'c' * 40

        class ObserveAPI:
            owner, repo = 'owner', 'repo'

            def __init__(self, responses):
                self.responses = list(responses)

            def _request(self, method, path):
                return self.responses.pop(0)

        def observed(status, conclusion):
            runs = []
            for identifier, name, suite in (
                    (1, 'validate', 1), (2, 'validate', 2),
                    (3, 'build', 3), (4, 'build', 4)):
                run_status = status if identifier == 1 else 'completed'
                run_conclusion = conclusion if identifier == 1 else 'success'
                runs.append({
                    'id': identifier, 'name': name, 'head_sha': self.baseline,
                    'status': run_status, 'conclusion': run_conclusion,
                    'check_suite': {'id': suite}, 'app': {'id': 123, 'slug': 'github-actions'},
                })
            workflows = [
                {'id': 11, 'head_sha': self.baseline,
                 'path': '.github/workflows/host-check.yml', 'event': 'push',
                 'check_suite_id': 1, 'status': 'completed', 'conclusion': 'success'},
                {'id': 12, 'head_sha': self.baseline,
                 'path': '.github/workflows/host-check.yml', 'event': 'pull_request',
                 'check_suite_id': 2, 'pull_requests': [{'number': 6}],
                 'status': 'completed', 'conclusion': 'success'},
                {'id': 13, 'head_sha': self.baseline,
                 'path': '.github/workflows/firmware-build.yml', 'event': 'push',
                 'check_suite_id': 3, 'status': 'completed', 'conclusion': 'success'},
                {'id': 14, 'head_sha': self.baseline,
                 'path': '.github/workflows/firmware-build.yml', 'event': 'pull_request',
                 'check_suite_id': 4, 'pull_requests': [{'number': 6}],
                 'status': 'completed', 'conclusion': 'success'},
            ]
            compare = {
                'status': 'ahead', 'ahead_by': 1, 'behind_by': 0,
                'total_commits': 1, 'base_commit': {'sha': push_base},
                'merge_base_commit': {'sha': push_base},
                'commits': [{'sha': self.baseline}],
                'files': [{'filename': 'firmware/main/app.cpp'}],
            }
            return pr_checks.observe(ObserveAPI([
                live_pr,
                {'check_runs': runs, 'total_count': len(runs)},
                {'workflow_runs': workflows, 'total_count': len(workflows)},
                [],
                [{'filename': 'firmware/main/app.cpp'}],
                live_pr,
                compare,
            ]), 6, push_base)

        self.pr_evidence.write_text(json.dumps(observed('in_progress', None)))
        recorded = self.record_pr()
        self.assertEqual(recorded['state'], 'open')
        self.assertEqual(recorded['observation']['push_base_sha'], push_base)
        self.assertEqual(recorded['observation']['push_files'], ['firmware/main/app.cpp'])
        self.assertIn('follow_pr_ci', self.actions())

        self.pr_evidence.write_text(json.dumps(observed('completed', 'failure')))
        self.record_pr()
        self.assertIn('inspect_failed_ci', self.actions())

    def test_pr_record_cli_uses_existing_owner_fenced_journal(self):
        self.pr_fixture()
        registration = [sys.executable, '-B', control.__file__, '--root', str(self.root), 'pr-record',
                        '--owner', 'main', '--generation', '1', '--thread-id', 'coordinator',
                        '--repository', 'owner/repo', '--pr', '6', '--head', self.baseline,
                        '--observation', str(self.pr_evidence)]
        admitted = subprocess.run(registration, capture_output=True, text=True)
        self.assertEqual(admitted.returncode, 0, admitted.stdout + admitted.stderr)
        self.assertIn('inspect_failed_ci', self.actions())

    def test_pr_gate_survives_store_restart_and_readonly_stop_preview(self):
        self.pr_fixture()
        self.record_pr()
        self.store = Store(self.root)
        import stop_hook
        before = (self.root / '.agent-runtime/state.sqlite3').read_bytes()
        result, _ = stop_hook.readonly_plan(self.root, {'owner': 'main', 'generation': 1,
                    'session_id': 'coordinator'}, self.clock)
        self.assertFalse(result['can_finish'])
        self.assertIn('inspect_failed_ci', [x['action'] for x in result['actions']])
        self.assertEqual(before, (self.root / '.agent-runtime/state.sqlite3').read_bytes())

    def test_stale_ci_requires_refresh_and_green_draft_still_requires_ready(self):
        self.pr_fixture(conclusion='success')
        self.record_pr()
        self.assertIn('mark_pr_ready', self.actions())
        from datetime import datetime, timedelta
        later = (datetime.fromisoformat(self.clock) + timedelta(minutes=6)).isoformat()
        self.assertIn('refresh_pr_ci', self.actions(at=later))
        observation = json.loads(self.pr_evidence.read_text())
        observation['pull_request']['draft'] = False
        self.pr_evidence.write_text(json.dumps(observation))
        self.record_pr()
        self.assertTrue(self.plan()['can_finish'])
        self.assertTrue(any(x.get('reason') == 'await_user_merge' for x in self.plan()['waiting']))

    def test_pr_record_fences_old_owner_and_rejects_changed_head(self):
        self.pr_fixture()
        with self.assertRaises(WorkflowError):
            pr_delivery.record(self.store, 'wrong-owner', 1, 'coordinator', 'owner/repo', 6,
                                       self.baseline, self.pr_evidence)
        with self.assertRaises(WorkflowError):
            pr_delivery.record(self.store, 'main', 1, 'coordinator', 'owner/repo', 6,
                                       'b' * 40, self.pr_evidence)
        with self.store.transaction() as db:
            self.assertEqual(self.store.rows(db, 'pr-delivery'), [])

    def test_integrated_batch_cannot_skip_pr_registration_and_ancestry(self):
        self.pr_fixture(draft=False, conclusion='success')
        policy = self.root / 'scripts/agents/pr-check-policy.json'
        policy.write_text(json.dumps({'required_checks': ['validate'], 'require_integrated_publication': True}))
        with self.store.transaction() as db:
            self.store.put(db, 'delivery', 'input', {'id': 'input', 'ticket': self.old_effort + '/issues/01-work.md',
                'commit': self.baseline, 'created_at': self.clock})
            self.store.put(db, 'integration', 'fixed', {'id': 'fixed', 'status': 'integrated',
                'commit': self.baseline, 'worktree': str(self.worktree), 'delivery_ids': ['input']})
        self.assertIn('register_pr_delivery', self.actions())
        pr_delivery.record(self.store, 'main', 1, 'coordinator', 'owner/repo', 6,
                           self.baseline, self.pr_evidence, ['fixed'])
        self.assertTrue(self.plan()['can_finish'])
        with self.store.transaction() as db:
            self.store.put(db, 'integration', 'unknown', {'id': 'unknown', 'status': 'integrated',
                                                        'commit': 'f' * 40})
        with self.assertRaises(WorkflowError):
            pr_delivery.record(self.store, 'main', 1, 'coordinator', 'owner/repo', 6,
                               self.baseline, self.pr_evidence, ['unknown'])

    def test_pr_delivery_preserves_owner_cooldown_without_losing_pending_failure(self):
        self.pr_fixture()
        self.record_pr()
        cooldown = {'can_finish': True, 'outcome': 'recovering', 'progress': 'unchanged',
                    'actions': [{'action': 'wait_retry', 'retry_at': 'future'}], 'waiting': []}
        with patch.object(control, '_work_plan', return_value=cooldown):
            result = self.plan()
        self.assertTrue(result['can_finish'])
        self.assertEqual(result['actions'], cooldown['actions'])
        self.assertEqual(result['waiting'][0]['pending_action']['action'], 'inspect_failed_ci')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Control Test")
        self.git("config", "user.email", "control@example.invalid")
        (self.root / ".gitignore").write_text(".agent-runtime/\n")
        (self.root / "GLOSSARY.md").write_text("# Glossary\n")
        self.old_effort, self.effort = ".scratch/001-existing", ".scratch/002-new"
        for effort in (self.old_effort, self.effort):
            directory = self.root / effort
            (directory / "issues").mkdir(parents=True)
            (directory / "records").mkdir()
            (directory / "spec.md").write_text("# Spec\nStatus: active\n")
            for number in (1, 2):
                (directory / "issues" / f"{number:02d}-work.md").write_text(
                    "# Work\n**Status:** ready-for-human\n**Blocked by:** None.\n")
        self.ticket = self.effort + "/issues/01-work.md"
        input_fixtures.rules(self.root)
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        self.baseline = git(self.root, "rev-parse", "HEAD")
        self.worktree = Path(self.temp.name) / "worker"
        self.git("worktree", "add", "-qb", "feature/control", str(self.worktree))
        self.store = Store(self.root)
        coordinator.initialize(self.store, "main", 3, efforts=[self.old_effort])
        input_fixtures.policy(self.store, self.baseline)
        self.clock = "2026-10-22T06:00:00+00:00"
        self.record = self.root / self.effort / "records" / "control.md"
        self.payload = {"schema_version": 1, "id": "request-1", "action": "execute",
                        "target_thread_id": "coordinator", "host_id": "local",
                        "authorization": "User asked to implement this task", "tickets": [self.ticket]}
        self.write_instruction()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def write_instruction(self, path=None, payload=None):
        for ticket in (payload or self.payload)["tickets"]:
            file = self.root / ticket
            if file.is_file():
                file.write_text(file.read_text().replace("ready-for-human", "ready-for-agent"))
        (path or self.record).write_text("# Decision\n\n```agent-control\n" +
                                        json.dumps(payload or self.payload) + "\n```\n")

    def sync(self):
        return control.sync(self.store, "main", 1, "coordinator")

    def plan(self, paths=(), at=None):
        return control.plan(self.store, "main", 1, "coordinator", paths, at or self.clock)

    def actions(self, paths=(), at=None):
        return [item["action"] for item in self.plan(paths, at)["actions"]]

    def package(self):
        value = {"ticket": self.ticket, "owner": "worker", "kind": "developer",
                "baseline": self.baseline, "worktree": str(self.worktree), "branch": "feature/control",
                "scopes": ["docs"], "context": ["GLOSSARY.md"], "check_commands": [["python3", "--version"]],
                "environment": {"offline": "true"}, "limits": ["No device evidence"], "next_step": "Implement"}
        value = input_fixtures.package(self.store, value)
        self.baseline = value["baseline"]
        return value

    def claim(self):
        return coordinator.claim(self.store, "main", 1, self.package())

    def native(self, identifier="worker-native", cwd=None, status="inProgress", turn="turn-1", at=None, started=1):
        path = Path(self.temp.name) / (identifier + ".json")
        path.write_text(json.dumps({"observed_at": at or self.clock, "snapshot": {
            "thread": {"id": identifier, "hostId": "local", "cwd": str(cwd or self.worktree),
                       "status": {"type": "active" if status == "inProgress" else "idle"}},
            "turns": [{"id": turn, "status": status, "startedAt": started,
                       "error": {"message": "servers overloaded"} if status == "failed" else None}]}}))
        return path

    def test_pending_instruction_survives_restart_and_forbids_idle(self):
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(self.actions(), ["receive_instruction"])
        self.store = Store(self.worktree)
        self.assertEqual(self.actions(), ["receive_instruction"])
        # The real CLI rejects an empty-frontier exit before admission.
        result = subprocess.run([sys.executable, str(Path(coordinator.__file__)), "control", "--root",
                                 str(self.worktree), "plan", "--owner", "main", "--generation", "1",
                                 "--thread-id", "coordinator", "--finish"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stderr)

    def test_cli_rejects_automation_slug_once_native_binding_exists(self):
        native = self.root / ".agent-runtime" / "native-bound.json"
        native.parent.mkdir(exist_ok=True)
        native.write_text(json.dumps({"snapshot": {"thread": {"id": "01a153ef-5bce-7053-bb82-44315bc10c87"}}}))
        with self.assertRaisesRegex(WorkflowError, "bound native chat ID"):
            control.sync(self.store, "main", 1, "espocket-loop")
        cli = subprocess.run([sys.executable, str(Path(control.__file__)), "--root",
                              str(self.root), "sync", "--owner", "main", "--generation", "1",
                              "--thread-id", "espocket-loop"], capture_output=True, text=True)
        self.assertEqual(cli.returncode, 2)
        self.assertIn("bound native chat ID", cli.stderr)

    def test_sync_idempotent_atomic_and_exact_ticket_admission(self):
        self.assertEqual(self.sync()[0]["receipt"], "received")
        events = len(self.store.events())
        self.assertEqual(self.sync()[0]["receipt"], "already-received")
        self.assertEqual(len(self.store.events()), events)
        self.assertEqual(self.actions(), ["dispatch"])
        package = self.package()
        package["ticket"] = self.effort + "/issues/02-work.md"
        package = input_fixtures.package(self.store, package, synchronize=False)
        with self.assertRaisesRegex(WorkflowError, "not listed"):
            coordinator.claim(self.store, "main", 1, package)
        self.claim()
        self.assertEqual(self.actions(), ["bind_or_reconcile_native"])

    def test_ready_sibling_with_receipt_dispatches_and_claims_through_cli(self):
        self.sync()
        sibling = self.effort + "/issues/02-work.md"
        path = self.root / sibling
        path.write_text(path.read_text().replace("ready-for-human", "ready-for-agent"))
        result = self.plan()
        self.assertIn({"action": "dispatch", "ticket": sibling}, result["actions"])
        package = input_fixtures.package(self.store, {**self.package(), "ticket": sibling})
        package_path = Path(self.temp.name) / "sibling-package.json"
        package_path.write_text(json.dumps(package))
        command = subprocess.run([sys.executable, coordinator.__file__, "--root", str(self.root),
            "claim", "--owner", "main", "--generation", "1", "--contract", str(package_path)],
            capture_output=True, text=True)
        self.assertEqual(command.returncode, 0, command.stdout + command.stderr)
        claim = json.loads(command.stdout)
        with self.assertRaisesRegex(WorkflowError, "Register the fixed delivery"):
            coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                                "delivered", "Stopped without delivery", True)

    def test_new_ready_effort_discovered_by_real_sync_without_receipt(self):
        self.sync()
        effort = ".scratch/003-new-ready"
        directory = self.root / effort
        (directory / "issues").mkdir(parents=True)
        (directory / "spec.md").write_text("# Spec\n")
        ticket = effort + "/issues/01-ready.md"
        (self.root / ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** None.\n")
        self.assertIn({"action": "sync_ready_efforts", "efforts": [effort]}, self.plan()["actions"])
        args = [sys.executable, coordinator.__file__, "control", "--root", str(self.root),
                "sync", "--owner", "main", "--generation", "1", "--thread-id", "coordinator"]
        command = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(command.returncode, 0, command.stdout + command.stderr)
        self.assertIn(effort, self.store.get("control", "coordinator")["efforts"])
        self.assertIn({"action": "dispatch", "ticket": ticket}, self.plan()["actions"])
        events = len(self.store.events())
        self.sync()
        self.assertEqual(len(self.store.events()), events)

    def test_unbound_integration_writer_requires_native_binding(self):
        self.sync()
        claim = self.claim()
        with self.store.transaction() as db:
            self.store.put(db, "claim", claim["id"], {**claim, "kind": "integration"})
        self.assertIn({"action": "bind_or_reconcile_native", "claim": claim["id"]}, self.plan()["actions"])

    def released_integration_fixture(self, check_status="passed"):
        self.sync()
        claim = self.claim()
        with patch.object(control, "now", return_value=self.clock):
            control.bind(self.store, "main", 1, claim["id"],
                         self.native(identifier="00000000-0000-4000-8000-000000000030"))
        with self.store.transaction() as db:
            bound = self.store.read(db, "claim", claim["id"])
            self.store.put(db, "claim", claim["id"], {**bound, "kind": "integration"})
            self.store.put(db, "delivery", "released-input", {
                "id": "released-input", "ticket": self.ticket, "claim_id": "original-worker",
                "revision": 1, "commit": self.baseline, "created_at": self.clock})
            self.store.put(db, "integration", "released-combination", {
                "id": "released-combination", "claim_id": claim["id"], "status": "integrated",
                "commit": self.baseline, "worktree": str(self.worktree),
                "delivery_ids": ["released-input"], "created_at": self.clock})
        coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                            "delivered", "Integrated writer and descendants stopped", True)
        if check_status is not None:
            self.combined_check("released-check", commit=self.baseline, source=self.worktree,
                                target="released-combination", status=check_status)

    def test_released_integration_resolved_ticket_allows_real_finish(self):
        self.released_integration_fixture()
        (self.root / self.ticket).write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        self.assertEqual(self.plan()["actions"], [])
        self.assertTrue(self.plan()["can_finish"])
        args = [sys.executable, coordinator.__file__, "control", "--root", str(self.root),
                "plan", "--owner", "main", "--generation", "1", "--thread-id", "coordinator", "--finish"]
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_released_integration_paused_acceptance_waits_once(self):
        self.released_integration_fixture()
        coordinator.set_ticket_state(self.store, "main", 1, self.ticket, "paused", "External input")
        result = self.plan()
        self.assertEqual(result["actions"], [])
        self.assertTrue(result["can_finish"])
        self.assertEqual(len(result["waiting"]), 1)
        self.assertIn("Ticket paused: External input", result["waiting"][0]["reasons"])

    def test_released_integration_external_dependency_acceptance_waits_once(self):
        self.released_integration_fixture()
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** Physical device required.\n")
        result = self.plan()
        self.assertEqual(result["actions"], [])
        self.assertEqual(len(result["waiting"]), 1)
        self.assertTrue(result["waiting"][0]["reasons"])

    def test_released_integration_stop_defers_acceptance_once(self):
        self.released_integration_fixture()
        command = subprocess.run([sys.executable, coordinator.__file__, "--root", str(self.root),
            "stop", "--owner", "main", "--generation", "1", "--reason", "Pause coordinator"],
            capture_output=True, text=True)
        self.assertEqual(command.returncode, 0, command.stdout + command.stderr)
        result = self.plan()
        self.assertEqual(result["actions"], [])
        self.assertEqual(len(result["waiting"]), 1)
        self.assertIn("Coordinator stopping", result["waiting"][0]["reasons"])

    def test_released_integration_terminal_ticket_keeps_required_check_successors(self):
        self.released_integration_fixture(check_status=None)
        (self.root / self.ticket).write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        result = self.plan()
        self.assertEqual([item["action"] for item in result["actions"]], ["check_current_combination"])
        self.combined_check("released-check-failed", commit=self.baseline, source=self.worktree,
                            target="released-combination", status="failed")
        result = self.plan()
        self.assertEqual([item["action"] for item in result["actions"]], ["resolve_failed_check"])
        self.assertEqual(result["actions"][0]["attempt"], "released-check-failed")

    def test_released_successor_keeps_current_combination_and_claim_identity(self):
        self.released_integration_fixture(check_status=None)
        successor = self.claim()
        changed = self.worktree / "current-combination.txt"
        changed.write_text("new combination\n")
        git(self.worktree, "add", "current-combination.txt")
        git(self.worktree, "commit", "-qm", "successor combination")
        commit = git(self.worktree, "rev-parse", "HEAD")
        with self.store.transaction() as db:
            current = self.store.read(db, "claim", successor["id"])
            self.store.put(db, "claim", successor["id"], {**current, "kind": "integration"})
            self.store.put(db, "integration", "successor-combination", {
                "id": "successor-combination", "claim_id": successor["id"], "status": "integrated",
                "commit": commit, "worktree": str(self.worktree), "delivery_ids": ["released-input"],
                "created_at": "2026-10-22T06:00:01+00:00"})
        coordinator.release(self.store, "main", 1, successor["id"], successor["token"],
                            "delivered", "Successor writer and descendants stopped", True)
        result = self.plan()
        self.assertEqual(len(result["actions"]), 1)
        action = result["actions"][0]
        self.assertEqual(action["action"], "check_current_combination")
        self.assertEqual(action["integration"], "successor-combination")
        self.assertEqual(action["claim"], successor["id"])
        self.assertEqual(action["commit"], commit)
        self.assertEqual(action["worktree"], str(self.worktree))
        self.combined_check("successor-failed", commit=commit, source=self.worktree,
                            target="successor-combination", status="failed")
        action = self.plan()["actions"][0]
        self.assertEqual(action["action"], "resolve_failed_check")
        self.assertEqual(action["attempt"], "successor-failed")
        self.assertEqual(action["integration"], "successor-combination")
        self.assertEqual(action["claim"], successor["id"])
        # A real sibling commit makes the old combination non-ancestral. The
        # reconciliation must name distinct current and previous identities.
        (self.root / "old-combination.txt").write_text("sibling combination\n")
        self.git("add", "old-combination.txt")
        self.git("commit", "-qm", "old sibling combination")
        old_commit = git(self.root, "rev-parse", "HEAD")
        with self.store.transaction() as db:
            old = self.store.read(db, "integration", "released-combination")
            self.store.put(db, "integration", old["id"], {**old, "commit": old_commit})
            current = self.store.read(db, "integration", "successor-combination")
            self.store.put(db, "integration", current["id"], {**current, "delivery_ids": []})
        action = self.plan()["actions"][0]
        self.assertEqual(action["action"], "reconcile_integration_lineage")
        self.assertEqual(action["integration"], "successor-combination")
        self.assertEqual(action["previous_integration"], "released-combination")
        self.assertNotEqual(action["integration"], action["previous_integration"])
        self.assertEqual(action["claim"], successor["id"])
        self.assertEqual(action["commit"], commit)

    def test_ready_ticket_is_auto_admitted_without_instruction(self):
        """The current ready-for-agent policy is durable user authorization."""
        self.record.unlink()
        self.ticket = self.old_effort + "/issues/01-work.md"
        for path in (self.root / self.old_effort / "issues").glob("*.md"):
            path.write_text(path.read_text().replace("ready-for-human", "ready-for-agent"))
        (self.root / self.effort / "issues/01-work.md").write_text("# Work\n**Status:** ready-for-human\n**Blocked by:** None.\n")
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(
            result["actions"],
            [{"action": "dispatch", "ticket": self.old_effort + "/issues/01-work.md"},
             {"action": "dispatch", "ticket": self.old_effort + "/issues/02-work.md"}],
        )

        rows = coordinator.ready(self.store)
        row = next(item for item in rows if item["ticket"] == self.ticket)
        self.assertTrue(row["ready"])
        self.sync()
        claim = self.claim()
        with self.assertRaisesRegex(WorkflowError, "Register the fixed delivery"):
            coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                                "delivered", "Stopped without delivery", True)

    def test_idle_exit_is_clean_when_no_ready_ticket_or_instruction_exists(self):
        self.record.unlink()
        for path in (self.root / ".scratch").glob("*/issues/*.md"):
            path.write_text(path.read_text().replace("ready-for-agent", "ready-for-human"))
        result = self.plan()
        self.assertTrue(result["can_finish"])
        self.assertEqual(result["actions"], [])
        self.assertEqual(result["outcome"], "no_managed_instructions")

    def test_changed_or_deleted_instruction_never_becomes_idle(self):
        self.sync()
        self.payload["authorization"] = "Different meaning"
        self.write_instruction()
        self.assertIn({"id": self.payload["id"], "receipt": "reconciliation-required"}, self.sync())
        self.assertEqual(self.actions(), ["reconcile_changed_instruction"])
        self.record.unlink()
        self.assertEqual(self.actions(), ["reconcile_changed_instruction"])
        with self.assertRaisesRegex(WorkflowError, "not listed"):
            self.claim()

    def test_conflicting_duplicate_never_acknowledges_the_conflicting_id(self):
        extra = self.record.with_name("duplicate.md")
        self.write_instruction(extra, {**self.payload, "tickets": [self.effort + "/issues/02-work.md"]})
        self.assertEqual(self.sync(), [{"id": self.payload["id"], "receipt": "reconciliation-required"}])
        self.assertEqual(self.store.list("instruction"), [])
        self.assertIn({"action": "reconcile_changed_instruction", "id": self.payload["id"]}, self.plan()["actions"])
        self.assertFalse(any(item["action"] == "dispatch" for item in self.plan()["actions"]))
        with self.assertRaisesRegex(WorkflowError, "not listed"):
            self.claim()

    def test_stale_owner_cannot_receive_or_bind(self):
        with self.assertRaisesRegex(WorkflowError, "stale"):
            control.sync(self.store, "old", 1, "coordinator")
        self.assertEqual(self.store.list("instruction"), [])

    def test_finish_gate_remains_red_with_ready_work_after_sync(self):
        self.sync()
        result = subprocess.run([sys.executable, str(Path(coordinator.__file__)), "control", "--root",
                                 str(self.root), "plan", "--owner", "main", "--generation", "1",
                                 "--thread-id", "coordinator", "--finish"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(json.loads(result.stdout)["actions"][0]["action"], "dispatch")

    def test_pause_is_explicit_wait_and_does_not_drop_instruction(self):
        self.sync()
        coordinator.set_ticket_state(self.store, "main", 1, self.ticket, "paused", "User pause")
        self.assertTrue(self.plan()["can_finish"])
        self.assertEqual(self.plan()["outcome"], "blocked")
        coordinator.set_ticket_state(self.store, "main", 1, self.ticket, "resumed", "User resume")
        self.assertEqual(self.actions(), ["dispatch"])

    def test_running_requires_live_native_and_exact_worktree(self):
        self.sync()
        claim = self.claim()
        wrong = self.native(cwd=self.root, at=control.now())
        with self.assertRaisesRegex(WorkflowError, "claimed worktree"):
            control.bind(self.store, "main", 1, claim["id"], wrong)
        native = self.native(at=control.now())
        control.bind(self.store, "main", 1, claim["id"], native)
        self.assertEqual(self.actions(), ["refresh_native_evidence"])
        self.assertEqual(self.actions([native], control.now()), ["follow_native"])
        self.assertFalse(self.plan([native], control.now())["can_finish"])
        idle = self.native(status="completed", at=control.now())
        self.assertEqual(self.actions([idle], control.now()), ["collect_or_reconcile_native"])
        self.assertEqual(self.store.get("claim", claim["id"])["status"], "active")

    def test_stale_observation_and_detached_branch_cannot_prove_running(self):
        self.sync()
        claim = self.claim()
        native = self.native(at=control.now())
        control.bind(self.store, "main", 1, claim["id"], native)
        with self.assertRaisesRegex(WorkflowError, "stale"):
            self.plan([self.native()], "2026-10-22T06:06:00+00:00")
        subprocess.run(["git", "-C", str(self.worktree), "checkout", "--detach", "-q"], check=True)
        self.assertEqual(self.actions([self.native(at=control.now())], control.now()), ["reconcile_native_worktree"])

    def test_unclaimed_native_cannot_be_reported_as_running(self):
        self.sync()
        self.assertIn("reconcile_unclaimed_native", self.actions([self.native()]))
        self.assertEqual(self.store.list("claim"), [])

    def test_shared_chat_cwd_needs_observed_command_in_claimed_worktree(self):
        self.sync()
        claim = self.claim()
        path = self.native(cwd=self.root, at=control.now())
        evidence = json.loads(path.read_text())
        evidence["snapshot"]["turns"][0]["items"] = [
            {"type": "commandExecution", "status": "completed", "cwd": str(self.worktree)}]
        path.write_text(json.dumps(evidence))
        control.bind(self.store, "main", 1, claim["id"], path)
        self.assertEqual(self.actions([path], control.now()), ["follow_native"])

    def test_released_delivery_is_reviewed_before_replacement_dispatch(self):
        self.sync()
        claim = self.claim()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": claim["id"], "revision": 1, "commit": self.baseline})
        coordinator.release(self.store, "main", 1, claim["id"], claim["token"], "delivered", "stopped", True)
        self.assertEqual(self.actions(), ["review_delivery"])
        with self.store.transaction() as db:
            self.store.put(db, "review", "reviewed", {"delivery_id": "fixed", "status": "accepted"})
        self.assertEqual(self.actions(), ["integrate_delivery"])
        with self.store.transaction() as db:
            self.store.put(db, "integration", "combined", {"status": "integrated", "delivery_ids": ["fixed"]})
        self.assertEqual(self.actions(), ["reconcile_acceptance"])

    def test_completed_integration_does_not_require_developer_delivery(self):
        self.sync()
        claim = self.claim()
        with self.store.transaction() as db:
            self.store.put(db, "claim", claim["id"], {**claim, "kind": "integration",
                           "status": "released", "result": "delivered"})
            self.store.put(db, "integration", "integrated-1", {
                "claim_id": claim["id"], "status": "integrated", "delivery_ids": []})
        self.assertEqual(self.actions(), ["dispatch"])
        self.assertEqual(self.claim()["status"], "active")

    def test_active_integration_claim_drives_current_combination_with_native_bind(self):
        self.sync()
        claim = self.claim()
        with patch.object(control, "now", return_value=self.clock):
            control.bind(self.store, "main", 1, claim["id"],
                         self.native(identifier="00000000-0000-4000-8000-000000000020"))
        claim = self.store.get("claim", claim["id"])
        delivery = {"id": "integration-input", "ticket": self.old_effort + "/issues/01-work.md",
                    "claim_id": "worker-claim", "revision": 1, "commit": self.baseline,
                    "created_at": self.clock}
        integration_record = {"id": "integration-current", "claim_id": claim["id"],
                              "status": "integrated", "commit": self.baseline,
                              "worktree": str(self.worktree), "delivery_ids": [delivery["id"]],
                              "created_at": self.clock}
        with self.store.transaction() as db:
            self.store.put(db, "claim", claim["id"], {**claim, "kind": "integration",
                           "resources": {"workers": 1, "integration": 1}})
            self.store.put(db, "delivery", delivery["id"], delivery)
            self.store.put(db, "integration", integration_record["id"], integration_record)
        result = self.plan()
        self.assertEqual(result["actions"][0]["action"], "release_integration_claim")
        self.assertEqual(result["actions"][0]["claim"], claim["id"])
        self.assertEqual(result["actions"][0]["integration"], integration_record["id"])
        self.assertNotIn("bind_or_reconcile_native", [item["action"] for item in result["actions"]])

    def test_integration_claim_release_then_check_and_successor(self):
        import integration
        path = self.root / self.old_effort / "issues/01-work.md"
        path.write_text(path.read_text().replace("ready-for-human", "ready-for-agent"))
        self.sync()
        claim = self.claim()
        with patch.object(control, "now", return_value=self.clock):
            control.bind(self.store, "main", 1, claim["id"],
                         self.native(identifier="00000000-0000-4000-8000-000000000020"))
        claim = self.store.get("claim", claim["id"])
        script = self.worktree / "scripts" / "check.py"
        script.parent.mkdir()
        script.write_text("raise SystemExit(0)\n")
        git(self.worktree, "add", "scripts/check.py")
        git(self.worktree, "commit", "-qm", "combined check fixture")
        current = git(self.worktree, "rev-parse", "HEAD")
        delivery = {"id": "integration-input", "ticket": self.old_effort + "/issues/01-work.md",
                    "claim_id": "worker-claim", "revision": 1, "commit": self.baseline,
                    "created_at": self.clock}
        integration_record = {"id": "integration-current", "claim_id": claim["id"],
                              "status": "integrated", "commit": current,
                              "worktree": str(self.worktree), "delivery_ids": [delivery["id"]],
                              "created_at": self.clock}
        with self.store.transaction() as db:
            self.store.put(db, "claim", claim["id"], {**claim, "kind": "integration",
                           "resources": {"workers": 1, "integration": 1}})
            self.store.put(db, "delivery", delivery["id"], delivery)
            self.store.put(db, "integration", integration_record["id"], integration_record)
        self.assertEqual(self.plan()["actions"][0]["action"], "release_integration_claim")
        coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                            "delivered", "Integrated writer and descendants stopped; handoff to combined check", True)
        check_action = self.plan()["actions"][0]
        self.assertEqual(check_action["action"], "check_current_combination")
        self.assertEqual(check_action["check_commands"][0][1],
                         "scripts/firmware/prepare_host_dependencies.py")
        self.assertEqual(check_action["check_commands"][1], ["python3", "scripts/check.py"])
        with patch.object(integration, "now", return_value=self.clock):
            attempt = integration.check(self.store, "main", 1, "independent-checker",
                                        [["python3", "scripts/check.py"]], ["Host only"],
                                        commit=current, worktree=self.worktree)
        self.assertEqual(attempt["status"], "passed")
        result = self.plan()
        self.assertEqual(result["actions"][0]["action"], "reconcile_acceptance")

    def test_active_integration_claim_with_running_check_waits_before_release(self):
        self.sync()
        claim = self.claim()
        with patch.object(control, "now", return_value=self.clock):
            control.bind(self.store, "main", 1, claim["id"],
                         self.native(identifier="00000000-0000-4000-8000-000000000020"))
        claim = self.store.get("claim", claim["id"])
        delivery = {"id": "integration-input", "ticket": self.ticket,
                    "claim_id": "worker-claim", "revision": 1, "commit": self.baseline,
                    "created_at": self.clock}
        integration_record = {"id": "integration-current", "claim_id": claim["id"],
                              "status": "integrated", "commit": self.baseline,
                              "worktree": str(self.worktree), "delivery_ids": [delivery["id"]],
                              "created_at": self.clock}
        with self.store.transaction() as db:
            self.store.put(db, "claim", claim["id"], {**claim, "kind": "integration",
                           "resources": {"workers": 1, "integration": 1}})
            self.store.put(db, "delivery", delivery["id"], delivery)
            self.store.put(db, "integration", integration_record["id"], integration_record)
            self.store.reserve_operation(db, "main", 1, {"workers": 1},
                                        "Independent check of " + self.baseline)
        result = self.plan()
        self.assertEqual(result["actions"][0]["action"], "follow_operation")
        self.assertNotEqual(result["actions"][0]["action"], "release_integration_claim")

    def test_active_integration_claim_keeps_failed_check_and_acceptance_successors(self):
        self.sync()
        claim = self.claim()
        with patch.object(control, "now", return_value=self.clock):
            control.bind(self.store, "main", 1, claim["id"],
                         self.native(identifier="00000000-0000-4000-8000-000000000020"))
        claim = self.store.get("claim", claim["id"])
        delivery = {"id": "integration-input", "ticket": self.ticket,
                    "claim_id": "worker-claim", "revision": 1, "commit": self.baseline,
                    "created_at": self.clock}
        integration_record = {"id": "integration-current", "claim_id": claim["id"],
                              "status": "integrated", "commit": self.baseline,
                              "worktree": str(self.worktree), "delivery_ids": [delivery["id"]],
                              "created_at": self.clock}
        with self.store.transaction() as db:
            self.store.put(db, "claim", claim["id"], {**claim, "kind": "integration",
                           "resources": {"workers": 1, "integration": 1}})
            self.store.put(db, "delivery", delivery["id"], delivery)
            self.store.put(db, "integration", integration_record["id"], integration_record)
        self.combined_check("integration-failed", commit=self.baseline, source=self.worktree,
                            target=integration_record["id"])
        result = self.plan()
        self.assertEqual(result["actions"][0]["action"], "release_integration_claim")
        coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                            "delivered", "Integrated writer and descendants stopped; handoff to failed-check resolution", True)
        result = self.plan()
        self.assertEqual(result["actions"][0]["action"], "resolve_failed_check")
        self.assertEqual(result["actions"][0]["integration"], integration_record["id"])
        self.combined_check("integration-passed", commit=self.baseline, source=self.worktree,
                            target=integration_record["id"], status="passed")
        result = self.plan()
        self.assertEqual(result["actions"][0]["action"], "reconcile_acceptance")

    def test_delivered_release_without_registered_delivery_is_not_dispatched_again(self):
        self.sync()
        claim = self.claim()
        # Historical state created before release admission was hardened.
        with self.store.transaction() as db:
            self.store.put(db, "claim", claim["id"], {**claim, "status": "released", "result": "delivered"})
        self.store = Store(self.worktree)
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"], [{"action": "reconcile_missing_delivery",
            "ticket": self.ticket, "claim": claim["id"]}])
        with self.assertRaisesRegex(WorkflowError, "missing delivery"):
            self.claim()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "recovered", {"id": "recovered", "ticket": self.ticket,
                "claim_id": claim["id"], "revision": 1, "commit": self.baseline})
        self.assertEqual(self.actions(), ["review_delivery"])

    def test_failed_mismatched_or_nonintegration_claim_cannot_bypass_missing_delivery(self):
        self.sync()
        claim = self.claim()
        for kind, status, claim_id in (("integration", "failed", claim["id"]),
                                      ("integration", "integrated", "other-claim"),
                                      ("developer", "integrated", claim["id"])):
            with self.subTest(kind=kind, status=status, claim_id=claim_id):
                with self.store.transaction() as db:
                    self.store.put(db, "claim", claim["id"], {**claim, "kind": kind,
                                   "status": "released", "result": "delivered"})
                    self.store.put(db, "integration", "integration-1", {
                        "claim_id": claim_id, "status": status, "delivery_ids": []})
                with self.assertRaisesRegex(WorkflowError, "missing delivery"):
                    self.claim()

    def test_controlled_delivery_must_be_registered_before_release(self):
        self.sync()
        claim = self.claim()
        with self.assertRaisesRegex(WorkflowError, "Register.*delivery"):
            coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                                "delivered", "Worker stopped", True)
        self.assertEqual(self.store.get("claim", claim["id"])["status"], "active")
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "registered", {"id": "registered", "claim_id": claim["id"],
                "ticket": self.ticket, "commit": self.baseline, "revision": 1})
        coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                            "delivered", "Worker stopped", True)
        self.assertEqual(self.actions(), ["review_delivery"])

    def test_real_recovery_moves_missing_delivery_through_recheck_to_integration(self):
        import integration
        self.sync()
        claim = self.claim()
        native_ids = {
            "developer": "00000000-0000-4000-8000-000000000010",
            "independent-checker": "00000000-0000-4000-8000-000000000011",
            "reviewer": "00000000-0000-4000-8000-000000000012",
        }
        def native_evidence(identity):
            path = Path(self.temp.name) / (identity + ".native.json")
            path.write_text(json.dumps({"observed_at": self.clock,
                                        "snapshot": {"thread": {"id": identity, "hostId": "local"}}}))
            return {"thread": {"id": identity, "hostId": "local"},
                    "observed_at": self.clock, "evidence_path": str(path),
                    "evidence_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        with self.store.transaction() as db:
            source = self.store.read(db, "claim", claim["id"])
            source.update(native_thread_id=native_ids["developer"],
                          native_evidence=native_evidence(native_ids["developer"]))
            self.store.put(db, "claim", claim["id"], source)
            for identity in ("independent-checker", "reviewer"):
                native = native_ids[identity]
                self.store.put(db, "claim", "identity-" + identity, {
                    "id": "identity-" + identity, "owner": identity, "kind": "review",
                    "ticket": self.ticket, "status": "released", "native_thread_id": native,
                    "native_evidence": native_evidence(native),
                })
        document = self.worktree / "docs" / "result.md"
        document.parent.mkdir(exist_ok=True)
        document.write_text("# Fixed delivery\n")
        git(self.worktree, "add", "docs/result.md")
        git(self.worktree, "commit", "-qm", "fixed result")
        commit = git(self.worktree, "rev-parse", "HEAD")
        with self.store.transaction() as db:
            released = self.store.read(db, "claim", claim["id"])
            released.update(status="released", result="delivered", ended_at=control.now())
            self.store.put(db, "claim", claim["id"], released)
        self.assertEqual(self.actions(), ["reconcile_missing_delivery"])
        metadata = {"checks": [{"argv": ["python3", "--version"], "exit_code": 0,
                    "environment": {"offline": "true"}, "limitations": ["Host only"]}],
                    "limitations": ["No hardware evidence"], "resource_changes": "none",
                    "migration": "none", "rollback": "restore baseline"}
        delivery = integration.reconcile_delivery(self.store, "main", 1, claim["id"], claim["token"],
            commit, metadata, "Recover historical premature release", integration.digest(self.root / self.ticket))
        self.assertEqual(self.actions(), ["review_delivery"])
        with patch.object(integration, "now", return_value=self.clock):
            failed = integration.check(self.store, "main", 1, "independent-checker",
                [["python3", "--version"], ["python3", "-c", "raise SystemExit(7)"]],
                ["Host only"], delivery_id=delivery["id"])
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(self.actions(), ["resolve_failed_check"])
        self.assertEqual(self.plan()["actions"][0]["attempt"], failed["id"])
        with patch.object(integration, "now", return_value=self.clock):
            attempt = integration.check(self.store, "main", 1, "independent-checker", [["python3", "--version"]],
                                        ["Host only"], delivery_id=delivery["id"])
        self.assertEqual(attempt["status"], "passed", attempt)
        self.assertEqual(self.actions(), ["accept_delivery"])
        integration.accept(self.store, "main", 1, delivery["id"], attempt["id"], "reviewer", "Checked fixed result")
        self.assertEqual(self.actions(), ["integrate_delivery"])
        # A later failed recheck must remain visible even after an older acceptance.
        with patch.object(integration, "now", return_value=self.clock):
            integration.check(self.store, "main", 1, "independent-checker",
                [["python3", "--version"], ["python3", "-c", "raise SystemExit(8)"]],
                ["Host only"], delivery_id=delivery["id"])
        self.assertEqual(self.actions(), ["resolve_failed_check"])

    def test_terminal_ticket_does_not_hide_unaccepted_fixed_delivery(self):
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
        (self.root / self.ticket).write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        self.assertFalse(self.plan()["can_finish"])
        self.assertEqual(self.actions(), ["reconcile_terminal_delivery"])
        with self.store.transaction() as db:
            self.store.put(db, "integration", "combined", {"status": "integrated", "delivery_ids": ["fixed"]})
        self.assertTrue(self.plan()["can_finish"])
        with self.store.transaction() as db:
            self.store.put(db, "check", "new-failure", {"id": "new-failure", "delivery_id": "fixed",
                "commit": self.baseline, "status": "failed", "results": [], "error": "recheck failed"})
        self.assertFalse(self.plan()["can_finish"])
        self.assertEqual(self.plan()["actions"][0]["next_action"], "resolve_failed_check")

    def test_running_check_is_followed_instead_of_starting_another_review(self):
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
            operation = self.store.reserve_operation(db, "main", 1, {"workers": 1},
                "Independent check of " + self.baseline)
        self.assertEqual(self.actions(), ["follow_check", "follow_operation"])
        self.assertEqual(self.plan()["actions"][0]["operations"], [operation["id"]])

    def test_blocked_ticket_does_not_block_independent_authorized_ticket(self):
        self.payload["tickets"].append(self.effort + "/issues/02-work.md")
        self.write_instruction()
        self.sync()
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-human\n**Blocked by:** Device absent.\n")
        result = self.plan()
        self.assertEqual(self.actions(), ["dispatch"])
        self.assertEqual(result["waiting"][0]["ticket"], self.ticket)

    def test_completion_recomputes_remaining_frontier(self):
        self.payload["tickets"].append(self.effort + "/issues/02-work.md")
        self.write_instruction()
        self.sync()
        (self.root / self.ticket).write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        self.assertEqual(self.actions(), ["dispatch"])
        (self.root / self.effort / "issues/02-work.md").write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        self.assertTrue(self.plan()["can_finish"])
        self.assertEqual(self.plan()["outcome"], "complete")

    def test_dispatch_preserves_priority_and_persistent_wait_order(self):
        second = self.effort + "/issues/02-work.md"
        self.payload["tickets"].append(second)
        self.write_instruction()
        self.sync()
        (self.root / second).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** None.\n**Priority:** 1\n")
        self.assertEqual(self.plan()["actions"][0]["ticket"], second)
        (self.root / second).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** None.\n")
        with self.store.transaction() as db:
            self.store.put(db, "queue", second, {"ticket": second, "waiting_since": "2000-01-01T00:00:00Z"})
        self.store = Store(self.worktree)
        self.assertEqual(self.plan()["actions"][0]["ticket"], second)

    def test_recovery_counts_native_turn_once_and_bounds_retries(self):
        self.sync()
        for index in range(1, 4):
            native = self.native("coordinator", self.root, "failed", "failure-" + str(index), started=index)
            state = control.observe(self.store, "main", 1, "coordinator", native, self.clock)
            self.assertEqual(state["failures"], index)
            self.assertEqual(control.observe(self.store, "main", 1, "coordinator", native, self.clock), state)
        self.assertEqual(state["state"], "cooldown")
        self.assertEqual(self.actions(), ["wait_retry"])
        self.assertEqual(self.actions(at="2026-10-22T06:31:00+00:00"), ["resume_coordinator"])
        # A real new wake can advance work instead of waiting for its own timer.
        live = self.native("coordinator", self.root, turn="wake", started=4)
        self.assertEqual(self.actions([live]), ["dispatch"])
        done = self.native("coordinator", self.root, "completed", "success", started=5)
        self.assertEqual(control.observe(self.store, "main", 1, "coordinator", done, self.clock)["failures"], 0)
        self.assertEqual(self.actions(), ["dispatch"])

    def test_new_wake_observes_preceding_failure_without_recording_active_turn_as_failed(self):
        self.sync()
        path = self.native("coordinator", self.root, turn="new-wake", started=2)
        evidence = json.loads(path.read_text())
        evidence["snapshot"]["turns"].append({"id": "preceding-failure", "status": "failed", "startedAt": 1})
        path.write_text(json.dumps(evidence))
        state = control.observe(self.store, "main", 1, "coordinator", path, self.clock)
        self.assertEqual(state["last_turn_id"], "preceding-failure")
        self.assertEqual(state["failures"], 1)
        self.assertEqual(self.actions([path]), ["dispatch"])

    def completed_turn(self, index):
        path = self.native("coordinator", self.root, "completed", "completed-" + str(index), started=index)
        return control.observe(self.store, "main", 1, "coordinator", path, self.clock)

    def test_successful_native_turns_do_not_prove_delivery_progress_and_restart_retains_stall(self):
        self.sync()
        self.assertEqual(self.plan()["progress"], "pending")
        self.completed_turn(1)
        self.assertEqual(self.actions(), ["dispatch"])
        # Repeat observations and plans cannot increase the completed-turn count.
        self.completed_turn(1)
        self.assertEqual(self.actions(), ["dispatch"])
        self.store = Store(self.worktree)
        self.completed_turn(2)
        result = self.plan()
        self.assertEqual(result["progress"], "stalled")
        self.assertFalse(result["can_finish"])
        repair = result["actions"][0]
        self.assertEqual(repair["action"], "repair_stalled_action")
        self.assertEqual(repair["pending_action"]["action"], "dispatch")
        self.assertEqual(repair["unchanged_turns"], 2)
        count = len([item for item in self.store.events() if item["kind"] == "progress-stalled"])
        result = self.plan()
        self.assertTrue(result["can_finish"])
        self.assertEqual(result["outcome"], "recovering")
        self.assertEqual(result["waiting"][0]["repair_id"], repair["id"])
        self.assertEqual(len([item for item in self.store.events() if item["kind"] == "progress-stalled"]), count)
        self.assertEqual(self.actions(at="2026-10-22T06:01:00+00:00"), ["repair_stalled_action"])
        self.completed_turn(3)
        result = self.plan(at="2026-10-22T06:01:00+00:00")
        self.assertEqual(result["actions"][0]["retry_at"], "2026-10-22T06:03:00+00:00")
        self.completed_turn(4)
        result = self.plan(at="2026-10-22T06:03:00+00:00")
        self.assertEqual(result["actions"][0]["retry_at"], "2026-10-22T06:33:00+00:00")

    def test_heartbeat_and_queue_bookkeeping_do_not_hide_stall(self):
        self.sync()
        claim = self.claim()
        self.plan()
        for index in (1, 2):
            coordinator.heartbeat(self.store, claim["id"], claim["token"], "New prose " + str(index))
            coordinator.ready(self.store)
            self.completed_turn(index)
            result = self.plan()
        self.assertEqual(result["actions"][0]["action"], "repair_stalled_action")
        self.assertEqual(result["actions"][0]["pending_action"]["action"], "bind_or_reconcile_native")

    def test_material_check_evidence_resets_only_its_action(self):
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
        self.plan()
        self.completed_turn(1)
        self.plan()
        with self.store.transaction() as db:
            self.store.put(db, "check", "attempt", {"id": "attempt", "delivery_id": "fixed",
                "commit": self.baseline, "status": "passed"})
        self.completed_turn(2)
        self.assertEqual(self.actions(), ["accept_delivery"])
        self.completed_turn(3)
        self.assertEqual(self.actions(), ["accept_delivery"])

    def test_external_wait_and_live_checks_do_not_stall_across_completed_turns(self):
        self.sync()
        coordinator.set_ticket_state(self.store, "main", 1, self.ticket, "paused", "External input")
        for index in range(1, 5):
            self.completed_turn(index)
            self.assertEqual(self.plan()["progress"], "waiting")
        coordinator.set_ticket_state(self.store, "main", 1, self.ticket, "resumed", "Input arrived")
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
            self.store.reserve_operation(db, "main", 1, {"workers": 1}, "Independent check of " + self.baseline)
        for index in range(5, 9):
            self.completed_turn(index)
            self.assertEqual(self.actions(), ["follow_check", "follow_operation"])
            self.assertEqual(self.plan()["progress"], "waiting")
        self.assertEqual(self.store.list("progress-repair"), [])

    def test_unrelated_delivery_cannot_reset_stalled_dispatch(self):
        self.payload["tickets"].append(self.effort + "/issues/02-work.md")
        self.write_instruction()
        self.sync()
        self.plan()
        self.completed_turn(1)
        self.plan()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "other", {"id": "other", "ticket": self.effort + "/issues/02-work.md",
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
        self.completed_turn(2)
        result = self.plan()
        self.assertEqual([item["action"] for item in result["actions"]], ["review_delivery", "repair_stalled_action"])
        self.assertEqual(result["actions"][1]["pending_action"]["ticket"], self.ticket)

    def test_fault_recovery_counts_once_as_material_evidence(self):
        self.sync()
        self.plan()
        self.completed_turn(1)
        self.plan()
        failed = self.native("coordinator", self.root, "failed", "fault", started=2)
        control.observe(self.store, "main", 1, "coordinator", failed, self.clock)
        self.completed_turn(3)
        self.assertEqual(self.plan()["progress"], "progress")
        self.completed_turn(4)
        self.assertEqual(self.actions(), ["dispatch"])
        self.completed_turn(5)
        self.assertEqual(self.actions(), ["repair_stalled_action"])

    def test_active_worker_is_waiting_and_real_delivery_is_progress(self):
        self.sync()
        claim = self.claim()
        native = self.native(at=control.now())
        control.bind(self.store, "main", 1, claim["id"], native)
        for index in range(1, 5):
            self.completed_turn(index)
            self.assertEqual(self.plan([self.native()])["progress"], "waiting")
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": claim["id"], "revision": 1, "commit": self.baseline})
        result = self.plan()
        self.assertEqual(result["progress"], "progress")
        self.assertEqual(result["actions"][0]["action"], "review_delivery")

    def test_completed_review_and_test_claims_do_not_require_developer_delivery(self):
        self.sync()
        for kind in ("review", "test"):
            with self.subTest(kind=kind):
                package = {**self.package(), "kind": kind}
                claim = coordinator.claim(self.store, "main", 1, package)
                coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                                    "delivered", "Independent report saved and worker stopped", True)
                self.assertEqual(self.actions(), ["dispatch"])
        self.assertEqual(self.claim()["status"], "active")

    def test_research_claim_still_requires_delivery(self):
        self.sync()
        claim = coordinator.claim(self.store, "main", 1, {**self.package(), "kind": "research"})
        with self.assertRaisesRegex(WorkflowError, "Register.*delivery"):
            coordinator.release(self.store, "main", 1, claim["id"], claim["token"],
                                "delivered", "Research complete", True)
        with self.store.transaction() as db:
            self.store.put(db, "claim", claim["id"], {**claim, "status": "released", "result": "delivered"})
        self.assertEqual(self.actions(), ["reconcile_missing_delivery"])
        with self.assertRaisesRegex(WorkflowError, "missing delivery"):
            self.claim()

    def test_terminal_delivery_running_check_is_waiting_across_restart_and_turns(self):
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
            operation = self.store.reserve_operation(db, "main", 1, {"workers": 1},
                "Independent check of " + self.baseline)
        (self.root / self.ticket).write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        for index in range(1, 5):
            self.completed_turn(index)
            self.store = Store(self.worktree)
            result = self.plan()
            self.assertEqual(result["progress"], "waiting")
            self.assertEqual(result["actions"][0]["next_action"], "follow_check")
        self.assertEqual(self.store.get("operation", operation["id"])["status"], "active")
        self.assertEqual(self.store.list("progress-repair"), [])

    def test_fresh_completed_turns_cannot_bypass_existing_backoff(self):
        self.sync()
        self.plan()
        for index in (1, 2):
            self.completed_turn(index)
            result = self.plan()
        repair = result["actions"][0]
        for index in (3, 4, 5):
            self.completed_turn(index)
            self.store = Store(self.worktree)
            result = self.plan(at="2026-10-22T06:00:10+00:00")
            self.assertEqual(result["actions"], [])
            self.assertEqual(result["waiting"][0]["retry_at"], repair["retry_at"])
            self.assertEqual(result["outcome"], "recovering")
        self.assertEqual(len([item for item in self.store.events() if item["kind"] == "progress-stalled"]), 1)
        self.completed_turn(6)
        result = self.plan(at=repair["retry_at"])
        self.assertEqual(result["actions"][0]["retry_at"], "2026-10-22T06:03:00+00:00")
        self.completed_turn(7)
        self.assertEqual(self.plan(at="2026-10-22T06:01:01+00:00")["actions"], [])
        # Backoff is local to the stalled action, not a global queue stop.
        second = self.effort + "/issues/02-work.md"
        self.write_instruction(self.record.with_name("second.md"),
                               {**self.payload, "id": "request-2", "tickets": [second]})
        self.sync()
        result = self.plan(at="2026-10-22T06:01:02+00:00")
        self.assertEqual(result["actions"], [{"action": "dispatch", "ticket": second}])
        self.assertEqual(result["waiting"][0]["pending_action"]["ticket"], self.ticket)

    def failed_check(self, index, error="same missing dependency", argv=None, status="failed", diagnostic=None):
        with self.store.transaction() as db:
            item = {"id": "attempt-" + str(index), "delivery_id": "fixed", "commit": self.baseline,
                    "created_at": self.clock, "status": status, "error": error,
                    "results": [{"argv": argv or ["python3", "-m", "owner_check"],
                                 "exit_code": 0 if status == "passed" else 1,
                                 "log_path": "/tmp/attempt-" + str(index) + ".log", "duration": index}]}
            if diagnostic is not None:
                snapshot = str(Path(self.temp.name) / ("snapshot-" + str(index)))
                item["snapshot_worktree"] = snapshot
                path = Path(self.temp.name) / (item["id"] + ".log")
                path.write_text(snapshot + ": " + diagnostic + "\nRan 1 test in " + str(index) + ".00s\n")
                item["results"][0].update(log_path=str(path),
                    log_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            self.store.put(db, "check", item["id"], item)
            self.store.event(db, "check", item)

    def test_equivalent_failed_attempts_cannot_manufacture_progress(self):
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
        for index in range(1, 6):
            self.failed_check(index)
            self.completed_turn(index)
            result = self.plan()
            if index < 3:
                self.assertEqual(result["progress"], "failure")
                self.assertEqual(result["actions"][0]["attempt"], "attempt-" + str(index))
            elif index == 3:
                self.assertEqual(result["actions"][0]["action"], "repair_stalled_action")
                self.assertEqual(result["actions"][0]["pending_action"]["attempt"], "attempt-3")
            else:
                self.assertEqual(result["progress"], "stalled")
                self.assertEqual(result["actions"], [])
                self.assertEqual(result["waiting"][0]["pending_action"]["attempt"], "attempt-" + str(index))
        self.assertEqual(len(self.store.list("check")), 5)
        self.store = Store(self.worktree)
        self.assertEqual(self.plan()["progress"], "stalled")
        # A changed failure and a resolved success remain visible evidence.
        self.failed_check(6, error="different failure")
        self.completed_turn(6)
        self.assertEqual(self.plan()["progress"], "progress")
        self.failed_check(7, argv=["python3", "-m", "different_check"], error="different failure")
        self.completed_turn(7)
        self.assertEqual(self.plan()["progress"], "progress")
        self.failed_check(8, status="passed", error=None)
        self.completed_turn(8)
        result = self.plan()
        self.assertEqual(result["progress"], "progress")
        self.assertEqual(result["actions"][0]["action"], "accept_delivery")
        self.assertEqual(result["actions"][0]["attempt"], "attempt-8")

    def test_returning_to_previous_failure_cause_is_still_changed_evidence(self):
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
        for index, error in enumerate(("fault A", "fault B", "fault A"), 1):
            self.failed_check(index, error=error)
            self.completed_turn(index)
            result = self.plan()
            self.assertEqual(result["progress"], "failure" if index == 1 else "progress")
            self.assertEqual(result["actions"][0]["error"], error)

    def test_failed_output_distinguishes_new_cause_but_not_snapshot_path_or_timing(self):
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
        for index in (1, 2, 3):
            self.failed_check(index, error=None, diagnostic="ModuleNotFoundError: missing dependency")
            self.completed_turn(index)
            result = self.plan()
        self.assertEqual(result["progress"], "stalled")
        self.failed_check(4, error=None, diagnostic="AssertionError: incorrect behavior")
        self.completed_turn(4)
        result = self.plan()
        self.assertEqual(result["progress"], "progress")
        self.assertEqual(result["actions"][0]["action"], "resolve_failed_check")
        self.assertEqual(result["actions"][0]["attempt"], "attempt-4")

    def integrated_delivery(self):
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
            self.store.put(db, "integration", "combined", {"status": "integrated", "delivery_ids": ["fixed"]})

    def test_integrated_acceptance_respects_external_wait_and_clearing_it_restores_action(self):
        self.integrated_delivery()
        (self.root / self.ticket).write_text(
            "# Work\n**Status:** ready-for-agent\n**Blocked by:** Next native scheduled turn.\n")
        for index in (1, 2, 3):
            self.completed_turn(index)
            result = self.plan()
            self.assertTrue(result["can_finish"])
            self.assertEqual(result["outcome"], "blocked")
            self.assertEqual(result["progress"], "waiting")
            self.assertEqual(result["waiting"][0]["delivery"], "fixed")
            self.assertTrue(any("Next native scheduled turn" in reason for reason in result["waiting"][0]["reasons"]))
        cli = subprocess.run([sys.executable, str(Path(coordinator.__file__)), "control", "--root",
            str(self.root), "plan", "--owner", "main", "--generation", "1", "--thread-id", "coordinator", "--finish"],
            capture_output=True, text=True)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** None.\n")
        self.assertEqual(self.actions(), ["reconcile_acceptance"])
        self.assertFalse(self.plan()["can_finish"])

    def test_integrated_acceptance_respects_ticket_pause_and_coordinator_stop(self):
        self.integrated_delivery()
        coordinator.set_ticket_state(self.store, "main", 1, self.ticket, "paused", "Wait for external input")
        result = self.plan()
        self.assertTrue(result["can_finish"])
        self.assertIn("Ticket paused: Wait for external input", result["waiting"][0]["reasons"])
        coordinator.set_ticket_state(self.store, "main", 1, self.ticket, "resumed", "Input received")
        self.assertEqual(self.actions(), ["reconcile_acceptance"])
        with self.store.transaction() as db:
            current = self.store.read(db, "control", "coordinator")
            self.store.put(db, "control", "coordinator", {**current, "stopping": True})
        result = self.plan()
        self.assertTrue(result["can_finish"])
        self.assertIn("Coordinator stopping", result["waiting"][0]["reasons"])

    def test_integrated_external_wait_never_hides_failed_or_active_checks(self):
        self.integrated_delivery()
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-human\n**Blocked by:** External input.\n")
        self.failed_check(1)
        self.assertEqual(self.actions(), ["resolve_failed_check"])
        self.assertFalse(self.plan()["can_finish"])
        with self.store.transaction() as db:
            self.store.reserve_operation(db, "main", 1, {"workers": 1}, "Independent check of " + self.baseline)
        self.assertEqual(self.actions(), ["follow_check", "follow_operation"])
        self.assertFalse(self.plan()["can_finish"])

    def test_current_combination_success_supersedes_late_preintegration_failure(self):
        """A late handoff failure must not reopen an already-passed combination."""
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
            self.store.put(db, "integration", "combined", {"id": "combined", "status": "integrated",
                "commit": self.baseline, "worktree": str(self.worktree), "delivery_ids": ["fixed"]})
        self.failed_check(1, error="pre-integration failure")
        self.combined_check("combined-pass", commit=self.baseline, source=self.worktree,
                            status="passed", target="combined")
        result = self.plan()
        self.assertEqual(result["actions"], [{"action": "reconcile_acceptance", "delivery": "fixed",
                                               "ticket": self.ticket}])

    def test_current_combination_without_check_does_not_replay_delivery_failure(self):
        """The repaired successor is the current-combination check, not the old failure."""
        self.sync()
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
            self.store.put(db, "integration", "combined", {"id": "combined", "status": "integrated",
                "commit": self.baseline, "worktree": str(self.worktree), "delivery_ids": ["fixed"]})
        self.failed_check(1, error="pre-integration failure")
        result = self.plan()
        self.assertEqual(result["actions"][0]["action"], "check_current_combination")
        self.assertNotIn("resolve_failed_check", [item["action"] for item in result["actions"]])

    def test_unintegrated_external_wait_never_hides_review_or_integration(self):
        self.sync()
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-human\n**Blocked by:** External input.\n")
        with self.store.transaction() as db:
            self.store.put(db, "delivery", "fixed", {"id": "fixed", "ticket": self.ticket,
                "claim_id": "historical", "revision": 1, "commit": self.baseline})
        self.assertEqual(self.actions(), ["review_delivery"])
        with self.store.transaction() as db:
            self.store.put(db, "review", "accepted", {"delivery_id": "fixed", "status": "accepted"})
        self.assertEqual(self.actions(), ["integrate_delivery"])
        self.assertFalse(self.plan()["can_finish"])

    def test_integrated_external_wait_preserves_independent_ready_ticket_and_unknown_claim(self):
        self.payload["tickets"].append(self.effort + "/issues/02-work.md")
        self.write_instruction()
        self.integrated_delivery()
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-human\n**Blocked by:** External input.\n")
        result = self.plan()
        self.assertEqual(result["actions"], [{"action": "dispatch", "ticket": self.effort + "/issues/02-work.md"}])
        self.assertEqual(result["waiting"][0]["ticket"], self.ticket)
        # Occupancy must be reconciled independently even if its delivery is integrated.
        with self.store.transaction() as db:
            self.store.put(db, "claim", "historical", {"id": "historical", "ticket": self.ticket,
                "kind": "developer", "status": "unknown", "coordinator_generation": 1,
                "resources": {"workers": 1, "cpu": 1, "memory_mb": 512, "disk_mb": 256}})
        self.assertIn("reconcile_claim", self.actions())

    def combined_check(self, identifier, commit=None, source=None, status="failed", target=None):
        with self.store.transaction() as db:
            item = {"id": identifier, "target_kind": "integration", "target_id": target or commit or self.baseline,
                    "delivery_id": None, "commit": commit or self.baseline,
                    "source_worktree": str(source or self.worktree), "created_at": self.clock,
                    "status": status, "error": "Combined check failed" if status == "failed" else None,
                    "results": []}
            self.store.put(db, "check", identifier, item)
            self.store.event(db, "check", item)

    def combination(self, identifier="combined", commit=None, source=None, deliveries=None):
        with self.store.transaction() as db:
            item = {"id": identifier, "status": "integrated", "commit": commit or self.baseline,
                    "worktree": str(source or self.worktree), "created_at": self.clock,
                    "delivery_ids": ["fixed"] if deliveries is None else deliveries}
            self.store.put(db, "integration", identifier, item)
            self.store.event(db, "integration", item)

    def mixed_successor_fixture(self):
        # Reuse the real delivery/review/check fixture, not fabricated edges.
        from test_integration import IntegrationTest
        fixture = IntegrationTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        ticket = fixture.root / fixture.claim['ticket']
        ticket.parent.mkdir(parents=True)
        ticket.write_text('# Work\n**Status:** ready-for-agent\n**Blocked by:** None.\n')
        (ticket.parent.parent / 'spec.md').write_text('# Spec\nStatus: active\n')
        git(fixture.root, 'add', '.scratch')
        git(fixture.root, 'commit', '-qm', 'planner ticket')
        old, current, attempt, failed, delivery = fixture.successor_fixture()
        coordinator.release(fixture.store, 'main', 1, fixture.claim['id'], 'secret',
            'delivered', 'Fixture developer stopped after delivery', True)
        with fixture.store.transaction() as db:
            for identity in ('checker', 'reviewer'):
                claim = fixture.store.read(db, 'claim', 'identity-' + identity)
                fixture.store.put(db, 'claim', claim['id'], {**claim, 'ticket': fixture.claim['ticket']})
        flow = control.integration_flow
        receipt = flow.reconcile_successor(fixture.store, 'main', 1, [old['id']], current['id'],
            attempt['id'], 'Actual explicit successor fixture', True)
        control.sync(fixture.store, 'main', 1, 'coordinator')
        return fixture, old, current, attempt, failed, delivery, receipt

    def next_mixed_combination(self, fixture, previous, delivery, name, *, separate=False, advance=True):
        flow = control.integration_flow
        source = Path(previous['worktree'])
        if separate:
            source = fixture.directory / name
            git(fixture.root, 'worktree', 'add', '-qb', 'feature/' + name, str(source), previous['commit'])
        if advance:
            git(source, 'commit', '--allow-empty', '-qm', name)
        with fixture.store.transaction() as db:
            claim = fixture.store.read(db, 'claim', previous['claim_id'])
            fixture.store.put(db, 'claim', name, {**claim, 'id': name, 'status': 'active',
                'worktree': str(source), 'branch': git(source, 'branch', '--show-current')})
        current = flow.integrate(fixture.store, 'main', 1, name, 'secret', [delivery['id']])
        coordinator.release(fixture.store, 'main', 1, name, 'secret', 'delivered', 'Fixture writer stopped', True)
        attempt = flow.check(fixture.store, 'main', 1, 'combined-checker', [fixture.argv], ['Host fixture only'],
            worktree=source, commit=current['commit'])
        self.assertEqual(attempt['status'], 'passed', attempt)
        return current, attempt

    def mixed_plan_cli(self, fixture):
        result = subprocess.run([sys.executable, '-B', control.__file__, '--root', str(fixture.root),
            'plan', '--owner', 'main', '--generation', '1', '--thread-id', 'coordinator', '--finish'],
            capture_output=True, text=True)
        self.assertIn(result.returncode, (0, 3), result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_mixed_successor_fixedpoint_real_cli_preserves_history_and_independent_gates(self):
        fixture, old, current, _, failed, delivery, _ = self.mixed_successor_fixture()
        flow = control.integration_flow
        chain = [old, current]
        for index in (1, 2):
            latest, _ = self.next_mixed_combination(fixture, current, delivery, 'latest-' + str(index))
            current, attempt = self.next_mixed_combination(fixture, latest, delivery,
                'explicit-' + str(index), separate=True)
            flow.reconcile_successor(fixture.store, 'main', 1, [latest['id']], current['id'],
                attempt['id'], 'Continue alternating explicit and workspace successors', True)
            chain.extend([latest, current])
        before = {kind: fixture.store.list(kind) for kind in ('integration-successor', 'integration', 'check')}
        result = self.mixed_plan_cli(fixture)
        self.assertEqual(result['actions'][0]['action'], 'reconcile_acceptance')
        self.assertTrue(all(x['action'] == 'dispatch' for x in result['actions'][1:]))
        with fixture.store.transaction() as db:
            mapped = control.current_integrations(fixture.store, db)[delivery['id']]
        self.assertEqual([x['id'] for x in mapped], [current['id']])
        self.assertEqual({x['id'] for x in mapped[0]['previous_integrations']}, {x['id'] for x in chain[:-1]})
        self.assertEqual(fixture.store.get('check', failed['id']), failed)
        self.assertEqual(before, {kind: fixture.store.list(kind) for kind in before})
        # An ancestral but independent workspace needs its own full gate.
        independent = [self.next_mixed_combination(fixture, current, delivery, name, separate=True)[0]
                       for name in ('independent-water', 'independent-mario')]
        with fixture.store.transaction() as db:
            checks = fixture.store.rows(db, 'check')
            for combination in independent:
                own = next(x for x in checks if x.get('commit') == combination['commit'])
                db.execute("DELETE FROM objects WHERE kind='check' AND id=?", (own['id'],))
        remaining = {x['id']: x for x in independent}
        while remaining:
            result = self.mixed_plan_cli(fixture)
            action = result['actions'][0]
            self.assertEqual(action['action'], 'check_current_combination')
            combination = remaining.pop(action['integration'])
            attempt = flow.check(fixture.store, 'main', 1, 'combined-checker', [fixture.argv],
                ['Independent workspace full gate'], worktree=combination['worktree'], commit=combination['commit'])
            self.assertEqual(attempt['status'], 'passed')
        self.assertEqual(self.mixed_plan_cli(fixture)['actions'][0]['action'], 'reconcile_acceptance')

    def test_mixed_successor_cycle_real_cli_fails_closed(self):
        fixture, _, current, attempt, failed, delivery, _ = self.mixed_successor_fixture()
        latest, _ = self.next_mixed_combination(fixture, current, delivery, 'same-commit-latest', advance=False)
        control.integration_flow.reconcile_successor(fixture.store, 'main', 1, [latest['id']], current['id'],
            attempt['id'], 'Explicit graph acyclic but workspace resolution cycles', True)
        result = self.mixed_plan_cli(fixture)
        self.assertFalse(result['can_finish'])
        self.assertEqual(result['actions'][0]['action'], 'reconcile_integration_lineage')
        self.assertEqual(result['actions'][0]['reason'], 'cyclic_successor_resolution')
        self.assertEqual(fixture.store.get('check', failed['id']), failed)

    def test_mixed_successor_invalid_receipt_real_cli_keeps_original_frontiers(self):
        fixture, old, current, _, failed, delivery, receipt = self.mixed_successor_fixture()
        Path(receipt['record_path']).write_text('{}')
        with fixture.store.transaction() as db:
            mapped = control.current_integrations(fixture.store, db)[delivery['id']]
        self.assertEqual({x['id'] for x in mapped}, {old['id'], current['id']})
        self.assertTrue(all(x['successor_diagnostics'] for x in mapped))
        result = self.mixed_plan_cli(fixture)
        self.assertEqual(result['actions'][0]['action'], 'resolve_failed_check')
        self.assertEqual(result['actions'][0]['attempt'], failed['id'])
        self.assertEqual(fixture.store.get('check', failed['id']), failed)

    def test_mixed_successor_nonancestor_hop_cannot_be_washed_by_direct_input_or_pass(self):
        fixture, _, current, _, failed, delivery, _ = self.mixed_successor_fixture()
        tree = git(fixture.root, 'rev-parse', current['commit'] + '^{tree}')
        orphan = git(fixture.root, 'commit-tree', tree, '-m', 'unrelated workspace reuse')
        git(current['worktree'], 'checkout', '--detach', orphan)
        flow = control.integration_flow
        with fixture.store.transaction() as db:
            latest = {**current, 'id': 'unrelated-latest', 'commit': orphan}
            latest = fixture.store.save_record(db, 'integration', latest['id'],
                {k: v for k, v in latest.items() if k not in ('record_path', 'record_sha256')})
            fixture.store.event(db, 'integration', latest)
        attempt = flow.check(fixture.store, 'main', 1, 'combined-checker', [fixture.argv],
            ['Actual unrelated combination check'], worktree=current['worktree'], commit=orphan)
        self.assertEqual(attempt['status'], 'passed')
        result = self.mixed_plan_cli(fixture)
        action = result['actions'][0]
        self.assertEqual(action['action'], 'reconcile_integration_lineage')
        self.assertEqual(action['reason'], 'nonancestor')
        self.assertFalse(result['can_finish'])
        self.assertEqual(fixture.store.get('check', failed['id']), failed)

    def test_combined_failure_blocks_explicit_wait_and_terminal_ticket_until_newer_pass(self):
        self.integrated_delivery()
        # Explicit integration IDs also associate legacy records without a recorded workspace.
        self.combined_check("z-failure", target="combined")
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** Native timer.\n")
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"][0]["action"], "resolve_failed_check")
        self.assertEqual(result["actions"][0]["integration"], "combined")
        (self.root / self.ticket).write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"][0]["action"], "reconcile_terminal_delivery")
        self.assertEqual(result["actions"][0]["next_action"], "resolve_failed_check")
        # Equal timestamps: the ledger event, not lexical ID order, selects the retry.
        self.combined_check("a-passing-retry", target="combined", status="passed")
        self.assertTrue(self.plan()["can_finish"])
        self.assertEqual(self.store.get("check", "z-failure")["status"], "failed")
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** Native timer.\n")
        self.assertTrue(self.plan()["can_finish"])
        self.combined_check("b-new-failure", target="combined")
        self.assertEqual(self.plan()["actions"][0]["attempt"], "b-new-failure")

    def test_superseded_combination_failure_does_not_block_current_combination(self):
        self.integrated_delivery()
        self.combination("z-old")
        self.combined_check("old-failure")
        git(self.worktree, "commit", "--allow-empty", "-qm", "next combination")
        current = git(self.worktree, "rev-parse", "HEAD")
        # The current combination adds another input but carries the earlier delivery by ancestry.
        self.combination("a-current", commit=current, deliveries=["another-delivery"])
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** External input.\n")
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"][0]["action"], "check_current_combination")
        self.assertEqual(result["actions"][0]["commit"], current)
        self.assertEqual(result["actions"][0]["prior_failed_attempt"], "old-failure")
        self.assertEqual(result["actions"][0]["prior_failed_commit"], self.baseline)
        self.combined_check("current-failure", commit=current)
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"][0]["integration"], "a-current")
        self.assertEqual(result["actions"][0]["attempt"], "current-failure")
        self.combined_check("current-pass", commit=current, status="passed")
        self.assertTrue(self.plan()["can_finish"])

    def test_unrelated_combined_source_target_or_commit_never_blocks_acceptance(self):
        self.integrated_delivery()
        self.combination()
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** External input.\n")
        self.combined_check("wrong-source", source=self.root)
        self.combined_check("wrong-target", target="other-integration")
        self.combined_check("wrong-commit", commit="f" * 40, target="combined")
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"][0]["action"], "check_current_combination")
        self.assertNotIn("prior_failed_attempt", result["actions"][0])
        self.combined_check("right-source-and-commit")
        self.assertEqual(self.plan()["actions"][0]["attempt"], "right-source-and-commit")
        self.combined_check("current-pass", status="passed")
        self.combined_check("later-unrelated-failure", source=self.root)
        self.assertTrue(self.plan()["can_finish"])

    def test_active_current_combined_check_remains_waiting_without_false_stall(self):
        self.integrated_delivery()
        git(self.worktree, "commit", "--allow-empty", "-qm", "combined input")
        current = git(self.worktree, "rev-parse", "HEAD")
        self.combination(commit=current)
        (self.root / self.ticket).write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        with self.store.transaction() as db:
            self.store.reserve_operation(db, "main", 1, {"workers": 1}, "Independent check of " + current)
        for index in range(1, 5):
            self.completed_turn(index)
            result = self.plan()
            self.assertFalse(result["can_finish"])
            self.assertEqual(result["progress"], "waiting")
            self.assertEqual(result["actions"][0]["next_action"], "follow_check")
        self.assertEqual(self.store.list("progress-repair"), [])

    def test_combined_pass_supersedes_delivery_failure_and_dispatches_independent_ticket(self):
        second = self.effort + "/issues/02-work.md"
        self.payload["tickets"].append(second)
        self.write_instruction()
        self.integrated_delivery()
        self.combination()
        self.combined_check("combined-pass", status="passed")
        self.failed_check(1)
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** External input.\n")
        result = self.plan()
        self.assertEqual([item["action"] for item in result["actions"]], ["dispatch"])
        self.assertEqual(result["actions"][0]["ticket"], second)

    def test_equivalent_combined_failures_stall_and_new_current_pass_clears_them(self):
        self.integrated_delivery()
        self.combination()
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** Native timer.\n")
        for index in (1, 2, 3):
            self.combined_check("failed-" + str(index))
            self.completed_turn(index)
            result = self.plan()
        self.assertEqual(result["progress"], "stalled")
        self.assertEqual(result["actions"][0]["action"], "repair_stalled_action")
        self.assertEqual(result["actions"][0]["pending_action"]["attempt"], "failed-3")
        self.combined_check("passed-retry", status="passed")
        self.completed_turn(4)
        result = self.plan()
        self.assertTrue(result["can_finish"])
        self.assertEqual(result["waiting"][0]["delivery"], "fixed")
        self.assertEqual(len(self.store.list("check")), 4)

    def unrelated_combination_commit(self):
        tree = git(self.root, "rev-parse", self.baseline + "^{tree}")
        return git(self.root, "commit-tree", tree, "-m", "unrelated integration lineage")

    def test_nonancestor_successor_preserves_old_failure_as_explicit_lineage_reconciliation(self):
        second = self.effort + "/issues/02-work.md"
        self.payload["tickets"].append(second)
        self.write_instruction()
        self.integrated_delivery()
        self.combination("old-lineage")
        self.combined_check("old-failure")
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** External input.\n")
        self.assertEqual(self.plan()["actions"][0]["attempt"], "old-failure")
        orphan = self.unrelated_combination_commit()
        self.combination("new-unrelated-lineage", commit=orphan, deliveries=["unrelated-input"])
        self.store = Store(self.worktree)
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual([item["action"] for item in result["actions"]], ["reconcile_integration_lineage", "dispatch"])
        action = result["actions"][0]
        self.assertEqual(action["reason"], "nonancestor")
        self.assertEqual(action["previous_integration"], "old-lineage")
        self.assertEqual(action["integration"], "new-unrelated-lineage")
        self.assertEqual(action["commit"], orphan)
        self.assertEqual(action["prior_failed_attempt"], "old-failure")
        self.assertEqual(action["prior_failed_commit"], self.baseline)
        self.assertEqual(self.store.get("check", "old-failure")["status"], "failed")
        # Even a pass for the unrelated current commit cannot establish the missing input lineage.
        self.combined_check("unrelated-pass", commit=orphan, status="passed")
        self.assertEqual(self.actions()[0], "reconcile_integration_lineage")

    def test_nonancestor_successor_with_prior_pass_still_requires_lineage_reconciliation(self):
        self.integrated_delivery()
        self.combination("old-lineage")
        self.combined_check("old-pass", status="passed")
        self.combination("unrelated", commit=self.unrelated_combination_commit(), deliveries=["other-input"])
        (self.root / self.ticket).write_text("# Work\n**Status:** resolved\n**Blocked by:** None.\n")
        result = self.plan()
        self.assertFalse(result["can_finish"])
        action = result["actions"][0]
        self.assertEqual(action["action"], "reconcile_terminal_delivery")
        self.assertEqual(action["next_action"], "reconcile_integration_lineage")
        self.assertEqual(action["prior_attempt"], "old-pass")
        self.assertEqual(action["prior_status"], "passed")
        self.assertNotIn("prior_failed_attempt", action)

    def test_missing_git_object_or_commit_metadata_preserves_unknown_lineage(self):
        self.integrated_delivery()
        self.combination("old-lineage")
        self.combined_check("old-failure")
        (self.root / self.ticket).write_text("# Work\n**Status:** ready-for-agent\n**Blocked by:** External input.\n")
        self.combination("current-unknown", commit="f" * 40, deliveries=["other-input"])
        action = self.plan()["actions"][0]
        self.assertEqual(action["action"], "reconcile_integration_lineage")
        self.assertEqual(action["reason"], "unknown_ancestry")
        self.assertNotEqual(action["ancestry_exit_code"], 0)
        self.assertEqual(action["prior_failed_attempt"], "old-failure")
        with self.store.transaction() as db:
            current = self.store.read(db, "integration", "current-unknown")
            current.pop("commit")
            self.store.put(db, "integration", "current-unknown", current)
        action = self.plan()["actions"][0]
        self.assertEqual(action["action"], "reconcile_integration_lineage")
        self.assertEqual(action["reason"], "missing_commit_metadata")
        self.assertEqual(action["previous_integration"], "old-lineage")
        self.assertEqual(action["prior_failed_attempt"], "old-failure")

    def test_unavailable_ancestry_query_preserves_explicit_unknown_state(self):
        self.integrated_delivery()
        self.combination("old-lineage")
        self.combined_check("old-failure")
        git(self.worktree, "commit", "--allow-empty", "-qm", "descendant combination")
        self.combination("current", commit=git(self.worktree, "rev-parse", "HEAD"), deliveries=["other-input"])
        with patch.object(control.subprocess, "run", side_effect=OSError("Ancestry query unavailable")):
            result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"][0]["action"], "reconcile_integration_lineage")
        self.assertEqual(result["actions"][0]["reason"], "unknown_ancestry")
        self.assertEqual(result["actions"][0]["prior_failed_attempt"], "old-failure")


if __name__ == "__main__":
    unittest.main()
