"""040/09: actual cold subprocess, wire, file/resource and original backend checks.

All Store instances are isolated temporary Git roots. No real serial dependency.
"""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'scripts/agents'))
from scripts.agents import device
from scripts.agents.device_backup import controls, fake, plans, verify
from scripts.agents.device_backup.package import fixed_host, freeze
from scripts.agents.device_backup.resources import Clock, DiskGuard, RSS, Sink, private_directory, private_file
from scripts.agents.device_backup.transport import PortIO, RPC

PACKAGE = ROOT/'scripts/agents/device_backup'


class ProtocolTests(unittest.TestCase):
    def test_sdk_framing_and_header_register_results(self):
        class IO:
            def write_wire(self, *args): pass
            def read_frame(self, *args): return self.wire
        io = IO()
        rpc = RPC(io, controls, Clock(), None)
        def response(op, value=0, data=b'', status=4, direction=1, code=0, length=None):
            tail = data+bytes([code])+b'\0'*(status-1)
            return controls.slip_encode(struct.pack('<BBHI', direction, op,
                len(tail) if length is None else length, value)+tail)
        io.wire = response(10, 0xc0db1234)
        self.assertEqual(rpc.read_reg(0x60007044, 1), 0xc0db1234)
        io.wire = response(9)
        self.assertIs(rpc.write_reg(0, 0, 0, 0, 1), True)
        security = struct.pack('<IBBBBBBBBII', 0, 0, 0, 0, 0, 0, 0, 0, 0, 9, 0)
        io.wire = response(20, data=security)
        self.assertEqual(plans.security(rpc.command(20, response_bytes=20)[1], allowed_api_versions={0})['api_version'], 0)
        for wire in (response(11), response(10, direction=0), response(10, code=1),
                     response(10, status=2), response(10, length=3), b'\xc0\xdb\xc0'):
            io.wire = wire
            with self.assertRaises(controls.Refused): rpc.read_reg(0, 1)
        rpc.stub = True
        io.wire = response(9, status=2)
        self.assertTrue(rpc.write_reg(0, 0, 0, 0, 1))
        io.wire = response(9, status=4)
        with self.assertRaises(controls.Refused): rpc.write_reg(0, 0, 0, 0, 1)

    def test_pyserial_line_state_and_sdk_workaround_trace(self):
        class Capture:
            def event(self, value): pass
        clock = Clock(now=lambda: 0, sleep=lambda _: None)
        port = fake.Serial(port=None)
        io = PortIO(port, Capture(), clock, '/dev/offline-backup')
        io.open(); io.enter_rom(); io.close()
        self.assertEqual(port.opens, 1); self.assertEqual(port.closes, 1)
        setters = [row for row in port.history if 'name' in row]
        self.assertTrue(all(row['open'] is False for row in setters))
        self.assertEqual([r['value'] for r in port.history if r.get('api')=='setRTS'],
                         [False, False, True, True, False])
        self.assertEqual([r['value'] for r in port.history if r.get('api')=='setDTR'],
                         [False, False, True, True, True, False, False, False, False])
        self.assertFalse(port.dtr); self.assertFalse(port.rts)

    def test_shared_phase_clock_reserves_cleanup(self):
        t = [0.0]
        c = Clock(now=lambda: t[0])
        t[0] = 59
        c.begin_reads(); c.begin_pass(); c.begin_rpc()
        t[0] = 61
        self.assertGreater(c.left(), 0)  # no obsolete 60s phase limit during reads
        t[0] = 90
        with self.assertRaises(controls.Refused): c.left()  # RPC30
        t[0] = 960; c.begin_rpc()
        with self.assertRaises(controls.Refused): c.left()  # pass900
        t[0] = 1981; c.begin_pass(); c.begin_rpc()
        with self.assertRaises(controls.Refused): c.left()  # reserved overall cleanup
        c.cleanup(); self.assertGreater(c.left(), 0)
        t[0] = 2100
        with self.assertRaises(controls.Refused): c.left()

    def test_real_allocated_categories_short_write_private_modes_and_rss(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = private_directory(Path(tmp)/'attempt')
            guard = DiskGuard(root)
            old = os.umask(0)
            try:
                guard.register(root/'image', 'images')
                with private_file(root/'image') as f:
                    Sink(f, guard, 'images').write(b'x'*4096)
                self.assertEqual((root/'image').stat().st_mode & 0o777, 0o600)
                self.assertEqual(root.stat().st_mode & 0o777, 0o700)
            finally: os.umask(old)
            self.assertGreater(guard.refresh()['images'], 0)
            with self.assertRaises(FileExistsError): private_file(root/'image')
            (root/'link').symlink_to(root/'image')
            with self.assertRaises(FileExistsError): private_file(root/'link')
            with self.assertRaises(controls.Refused): guard.refresh()
            (root/'link').unlink()
            guard.caps['images'] = 1
            with self.assertRaises(controls.Refused): guard.before('images', 1)
            guard.caps['images'] = controls.CAPS['images']; guard.total = 1
            with self.assertRaises(controls.Refused): guard.before('images', 1)
            with self.assertRaises(controls.Refused): RSS(limit=1, measure=lambda: 2).check()
            class Short:
                def write(self, data): return 0
            guard.total = 251*1024*1024
            with self.assertRaises(controls.Refused): Sink(Short(), guard, 'images').write(b'x')

    def test_explicit_retained_failure_roots_are_accounted_without_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            prior = private_directory(parent/'failed-attempt')
            current = private_directory(parent/'new-attempt')
            with private_file(prior/'partial-image.bin') as f: f.write(b'p'*8192)
            with private_file(prior/'unknown-log') as f: f.write(b'e'*4096)
            retained = {str(prior/'partial-image.bin'): 'images'}
            guard = DiskGuard(current, retained_roots=(prior,), retained_categories=retained)
            totals = guard.refresh()
            self.assertGreaterEqual(totals['images'], 8192)
            self.assertGreaterEqual(totals['other'], 4096)
            guard.caps['images'] = totals['images']
            with self.assertRaises(controls.Refused): guard.before('images', 1)
            guard.caps['images'] = controls.CAPS['images']
            guard.total = sum(totals.values())
            with self.assertRaises(controls.Refused): guard.before('other', 1)
            with self.assertRaises(controls.Refused):
                DiskGuard(current, retained_roots=(prior,), retained_categories={str(parent/'escape'): 'rx'})
            (prior/'partial-image.bin').unlink()
            with self.assertRaises(controls.Refused): DiskGuard(current, retained_roots=(prior,), retained_categories=retained).refresh()

    def test_partition_table_integrity_bounds_and_unknown_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'fixture.bin'
            with p.open('wb') as f:
                f.truncate(controls.SIZE); f.seek(fake.TABLE_OFFSET); f.write(fake.partition_table())
            regions = verify.partitions(p)
            self.assertEqual(regions['status'], 'RAW_REGIONS_HASHED')
            self.assertEqual({x['role'] for x in regions['regions']}, {'NVS', 'LittleFS'})
            self.assertTrue(all(x['semantics']=='UNKNOWN' for x in regions['regions']))
            table = bytearray(fake.partition_table()); table[80] ^= 1
            with p.open('r+b') as f: f.seek(fake.TABLE_OFFSET); f.write(table)
            with self.assertRaisesRegex(verify.VerificationError, 'MD5'): verify.partitions(p)
            table = bytearray(fake.partition_table()); table[36:40] = struct.pack('<I', 0x9000)
            with p.open('r+b') as f: f.seek(fake.TABLE_OFFSET); f.write(table)
            with self.assertRaisesRegex(verify.VerificationError, 'overlap'): verify.partitions(p)
            with p.open('r+b') as f: f.seek(fake.TABLE_OFFSET); f.write(b'x'*4096)
            self.assertEqual(verify.partitions(p)['status'], 'UNKNOWN')

    def test_candidate_port_fences_default_closed(self):
        lease = dict(device_id='fake', identity={'usb_serial': 'fake'}, operation_id='op')
        command = dict(stage='backup', recovery=True, pgid=17)
        token = 'not-a-real-token'
        observation = dict(device_id='fake', identity=lease['identity'], operation_id='op',
            generation=12, token_sha256=hashlib.sha256(token.encode()).hexdigest(), pgid=17,
            port='/dev/new-offline', observed_at_epoch=100, provider='reviewed-passive-inventory',
            unique_identity_match=True)
        args = (lease, command, '/dev/new-offline', observation, token, 12)
        with self.assertRaises(device.WorkflowError): device._candidate_backup_port(*args, clock=lambda: 100)
        with patch.object(device, '_BACKUP_PORT_CANDIDATE_ENABLED', True):
            self.assertTrue(device._candidate_backup_port(*args, clock=lambda: 101))
            for key in ('identity', 'generation', 'token_sha256', 'operation_id', 'port', 'pgid', 'device_id'):
                bad = dict(observation, **{key: 'wrong'})
                with self.subTest(key=key), self.assertRaises(device.WorkflowError):
                    device._candidate_backup_port(lease, command, '/dev/new-offline', bad, token, 12, clock=lambda: 101)
            for stamp in (-1, 101, float('nan')):
                with self.assertRaises(device.WorkflowError):
                    device._candidate_backup_port(lease, command, '/dev/new-offline', dict(observation, observed_at_epoch=stamp), token, 12, clock=lambda: 100)
            for stage in ('restore', 'monitor', 'deploy', 'erase'):
                with self.assertRaises(device.WorkflowError):
                    device._candidate_backup_port(lease, dict(command, stage=stage), '/dev/new-offline', observation, token, 12, clock=lambda: 100)
        self.assertNotIn('port', lease)


class CLIBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name).resolve()
        cls.package = cls.root/'package'
        cls.sha = freeze(PACKAGE, cls.package)
        cls.go = cls.root/'offline-go.json'
        cls.go.write_text(json.dumps(dict(mode='OFFLINE_FAKE_ONLY', device_go=False, package_manifest_sha256=cls.sha)))

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(getattr(self, 'evidence_root', self.tmp.name)).resolve()
        self.root.mkdir(mode=0o700, exist_ok=True)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        (self.root/'offline-fixture.json').write_text(json.dumps({'kind':'OFFLINE_FAKE_STORE','root':str(self.root)}))
        self.store = device.Store(self.root)
        with self.store.transaction() as db:
            self.store.put(db, 'control', 'coordinator', {'owner': 'offline', 'generation': 1})
            self.store.put(db, 'control', 'budget', dict(workers=2, runtime_limit=3, cpu=2, memory_mb=768,
                                                       disk_mb=1024, builds=1, integration=1))
        self.manager = device.DeviceManager(self.store, 'offline', 1)
        artifact = self.root/'input.json'; artifact.write_text('{}')
        ref = {'path': str(artifact), 'sha256': hashlib.sha256(artifact.read_bytes()).hexdigest()}
        self.lease = self.manager.acquire(dict(purpose='diagnostic', diagnostic_reason='OFFLINE FAKE ONLY',
            device_id='offline-fixture', identity={'usb_serial': 'offline-fixture'}, port='/dev/offline-backup',
            holder='offline-worker', batch='offline-batch', expected_image='fixture', candidate=ref, profile=ref,
            data_conditions={'mode': 'preserve', 'backup': 'unknown', 'rollback': 'unknown'},
            recovery_conditions={'final_image': 'fixture'}))
        self.counter = 0

    def command(self, *, fault=None, stage='backup', go=True, rss_limit=None):
        self.counter += 1
        report = self.root/f'attempt-{self.counter}'/'report.json'
        argv = [sys.executable, '-B', '-m', 'scripts.agents.device_backup', '--package', str(self.package),
                '--manifest-sha256', self.sha]
        if go: argv += ['--go', str(self.go)]
        if fault: argv += ['--fault', fault]
        if rss_limit: argv += ['--rss-limit', str(rss_limit)]
        if stage == 'verify':
            argv += ['--verify-source', str(self.last_backup), '--verify-source-sha256',
                     hashlib.sha256(self.last_backup.read_bytes()).hexdigest()]
        # Existing backend owns actual subprocess, process fencing and report consumption.
        result = self.manager.run(self.lease['device_id'], self.lease['token'], self.lease['generation'],
            argv, stage=stage, report_path=report, recovery=True, confirmed_stopped=True,
            port_check=lambda _: None, timeout=240)
        if stage == 'backup' and result['status'] == 'RECORDED': self.last_backup = report
        return result, report

    def test_actual_candidate_entry_retains_original_managed_fences(self):
        # This is a subprocess admission probe against a temporary Store. It never
        # supplies a backup summary; the separate full stream test owns that claim.
        for change in ('none', 'default-disabled', 'wrong-identity', 'wrong-token',
                       'wrong-generation', 'wrong-operation', 'wrong-pgid', 'stale', 'forbidden-stage'):
            self.counter += 1
            marker = self.root/f'admitted-{self.counter}.json'
            report = self.root/f'candidate-report-{self.counter}.json'
            code = """
import hashlib,json,os,time
from pathlib import Path
from scripts.agents import device
store=device.Store(os.environ['ESPOCKET_DEVICE_ROOT'])
with store.transaction() as db:
    lease=store.read(db,'device',os.environ['ESPOCKET_DEVICE_ID'])
change=CHANGE
if change!='default-disabled':device._BACKUP_PORT_CANDIDATE_ENABLED=True
token=os.environ['ESPOCKET_DEVICE_TOKEN']
generation=int(os.environ['ESPOCKET_DEVICE_GENERATION'])
observation=dict(device_id=lease['device_id'],identity=lease['identity'],
    operation_id=lease['operation_id'],generation=generation,
    token_sha256=hashlib.sha256(token.encode()).hexdigest(),pgid=os.getpgrp(),
    port='/dev/new-offline',observed_at_epoch=time.time(),provider='reviewed-passive-inventory',
    unique_identity_match=True)
if change=='wrong-identity':observation['identity']={}
if change=='wrong-operation':observation['operation_id']='wrong'
if change=='wrong-pgid':observation['pgid']=-1
if change=='stale':observation['observed_at_epoch']-=61
if change=='wrong-token':os.environ['ESPOCKET_DEVICE_TOKEN']='wrong'
if change=='wrong-generation':os.environ['ESPOCKET_DEVICE_GENERATION']=str(generation+1)
try:
    result=device.require_managed('/dev/new-offline',device_id=lease['device_id'],
        expected_image='fixture',stages=('backup','verify','monitor'),recovery_allowed=True,
        candidate_observation=observation)
    value={'admitted':True,'frozen_port':result['port']}
except device.WorkflowError as exc:
    value={'admitted':False,'error':str(exc)}
Path(MARKER).write_text(json.dumps(value))
# Explicit failure is intentional: admission alone is not a backup report.
raise SystemExit(23)
""".replace('CHANGE', repr(change)).replace('MARKER', repr(str(marker)))
            result = self.manager.run(self.lease['device_id'], self.lease['token'], self.lease['generation'],
                [sys.executable, '-B', '-c', code], stage='monitor' if change=='forbidden-stage' else 'backup',
                report_path=report,recovery=True,confirmed_stopped=True,port_check=lambda _:None,timeout=10)
            self.assertEqual(result['status'], 'FAIL')
            value = json.loads(marker.read_text())
            self.assertEqual(value['admitted'], change=='none', value)
            if value['admitted']:self.assertEqual(value['frozen_port'], '/dev/offline-backup')

    def test_missing_go_refused_by_real_cli(self):
        result, report = self.command(go=False)
        self.assertEqual(result['status'], 'FAIL')
        self.assertFalse(report.exists())

    def test_full_stream_through_original_backend(self):
        for stage in ('backup',):
            with self.subTest(stage=stage):
                result, path = self.command(stage=stage)
                self.assertEqual(result['status'], 'RECORDED', result.get('error'))
                r = json.loads(path.read_text())
                self.assertEqual(r['backup_bytes'], 33554432)
                self.assertEqual(r['coverage_windows_each'], 32)
                self.assertEqual(r['cleanup_status'], 'CLOSED')
                self.assertFalse(r['restore_ok']); self.assertFalse(r['device_go'])
                self.assertEqual(r['disposition'], 'HOLD')
                rows = [json.loads(x) for x in (path.parent/'coverage.jsonl').read_text().splitlines()]
                self.assertEqual(len(rows), 64)
                resources = json.loads((path.parent/'resources.json').read_text())
                self.assertGreater(resources['rss_peak_bytes'], 0)
                self.assertLess(resources['rss_peak_bytes'], resources['rss_limit_bytes'])
                self.assertEqual({x['role'] for x in r['partition_regions']['regions']}, {'NVS', 'LittleFS'})
                self.assertTrue(all(x['semantics'] == 'UNKNOWN' for x in r['partition_regions']['regions']))
                for reference in ('coverage_evidence', 'cleanup_evidence', 'resource_evidence'):
                    ref = r[reference]
                    self.assertEqual(hashlib.sha256(Path(ref['path']).read_bytes()).hexdigest(), ref['sha256'])

                if stage == 'backup':
                    verified, verified_path = self.command(stage='verify')
                    self.assertEqual(verified['status'], 'RECORDED', verified.get('error'))
                    self.assertEqual(json.loads(verified_path.read_text())['serial_open_calls'], 0)
                    a, b = path.parent/'pass-a.bin', path.parent/'pass-b.bin'
                    with self.assertRaises(verify.VerificationError): verify.verify(a, b, rows[:-1])
                    # Real file mutations distinguish byte inequality, address alias and truncation.
                    with b.open('r+b') as stream:
                        original = stream.read(1); stream.seek(0); stream.write(bytes([original[0]^1]))
                    with self.assertRaisesRegex(verify.VerificationError, 'unequal'): verify.verify(a, b, rows)
                    with b.open('r+b') as stream: stream.write(original)
                    affected = set()
                    for image in (a, b):
                        with image.open('r+b') as stream:
                            for offset in (0x60100, 0x60200, 0x100000, 0x400000, 0x800000, 0xc00000):
                                stream.seek(offset); low = stream.read(64)
                                stream.seek(offset+0x1000000); stream.write(low)
                                affected.add((offset+0x1000000)//controls.WINDOW)
                    for pass_no, image in enumerate((a, b)):
                        with image.open('rb') as stream:
                            for window in affected:
                                stream.seek(window*controls.WINDOW)
                                rows[pass_no*32+window]['md5'] = hashlib.md5(stream.read(controls.WINDOW)).hexdigest()
                    with self.assertRaisesRegex(verify.VerificationError, 'nonalias'): verify.verify(a, b, rows)
                    with b.open('r+b') as stream: stream.truncate(controls.SIZE-1)
                    with self.assertRaises(verify.VerificationError): verify.verify(a, b, rows)

    def test_complete_unequal_images_rejected_by_real_runner(self):
        result, path = self.command(fault='corrupt')
        self.assertEqual(result['status'], 'FAIL')
        report = json.loads(path.read_text())
        self.assertIn('unequal', report['error'])
        self.assertEqual((path.parent/'pass-a.bin').stat().st_size, controls.SIZE)
        self.assertEqual((path.parent/'pass-b.bin').stat().st_size, controls.SIZE)

    def test_partial_setup_and_transport_failures_preserve_terminal_evidence(self):
        for fault in ('create-rx.raw', 'create-tx.raw', 'create-events.jsonl', 'create-coverage.jsonl',
                      'create-pass-a.bin', 'create-pass-b.bin', 'configure',
                      'open', 'fileno', 'read', 'write', 'timeout', 'short-image'):
            with self.subTest(fault=fault):
                result, path = self.command(fault=fault)
                self.assertEqual(result['status'], 'FAIL')
                r = json.loads(path.read_text())
                self.assertEqual(r['status'], 'FAIL'); self.assertEqual(r['cleanup_status'], 'CLOSED')
                c = json.loads((path.parent/'cleanup.json').read_text())
                self.assertEqual(c['opened_handles'], c['closed_handles'])
                self.assertLessEqual(c['serial_open_calls'], 1)
                if fault in ('open', 'fileno', 'read', 'write', 'timeout', 'short-image'):
                    self.assertEqual(c['serial_close_calls'], 1)

    def test_close_rss_and_report_failures_remain_failures(self):
        for fault, rss_limit in [('close', None), (None, 1), ('report', None)]:
            result, path = self.command(fault=fault, rss_limit=rss_limit)
            self.assertEqual(result['status'], 'FAIL')
            self.assertTrue((path.parent/'cleanup.json').exists())
            if fault != 'report':
                r = json.loads(path.read_text()); self.assertEqual(r['status'], 'FAIL')
                if fault == 'close': self.assertEqual(r['cleanup_status'], 'HOLD')

    def test_malformed_go_refuses_before_backend_or_serial_import(self):
        for value in (None, [], {}, {'device_go': True},
                      dict(mode='OFFLINE_FAKE_ONLY', device_go=True, package_manifest_sha256=self.sha)):
            p = self.root/'invalid-go.json'; p.write_text(json.dumps(value))
            result = subprocess.run([sys.executable, '-B', '-m', 'scripts.agents.device_backup',
                '--package', str(self.package), '--manifest-sha256', self.sha, '--go', str(p)],
                capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn('NO_DEVICE_GO', result.stderr)

    def test_offline_cli_refuses_production_root_before_store_access(self):
        env = {**os.environ, 'ESPOCKET_DEVICE_ROOT': str(ROOT)}
        result = subprocess.run([sys.executable, '-B', '-m', 'scripts.agents.device_backup',
            '--package', str(self.package), '--manifest-sha256', self.sha, '--go', str(self.go)],
            env=env, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn('refuses non-temporary managed Store', result.stderr)

    def test_cached_or_drifted_package_rejected(self):
        host = fixed_host(self.package, self.sha)
        self.assertEqual(Path(host.plans.__file__).parent, self.package)
        with self.assertRaisesRegex(ValueError, 'cached'): fixed_host(self.package, self.sha)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve()/'new'; sha = freeze(PACKAGE, path)
            (path/'plans.py').write_text('# drift')
            with self.assertRaisesRegex(ValueError, 'drift'): fixed_host(path, sha)




class CandidateBackendTests(unittest.TestCase):
    """Late serial constructor branch, through actual managed child and backend."""
    setUpClass = classmethod(CLIBackendTests.setUpClass.__func__)
    tearDownClass = classmethod(CLIBackendTests.tearDownClass.__func__)
    setUp = CLIBackendTests.setUp

    def command(self, *, change='none', fault=None, stage='backup'):
        self.counter += 1
        path = self.root/f'candidate-attempt-{self.counter}'/'report.json'
        args = [sys.executable, '-B', '-m', 'scripts.agents.device_backup.candidate_fixture',
                '--package', str(self.package), '--manifest-sha256', self.sha, '--change', change]
        if fault: args += ['--fault', fault]
        if stage == 'verify':
            args += ['--verify-source', str(self.last_backup), '--verify-source-sha256',
                     hashlib.sha256(self.last_backup.read_bytes()).hexdigest()]
        checked_ports = []
        result = self.manager.run(self.lease['device_id'], self.lease['token'], self.lease['generation'],
            args, stage=stage, report_path=path, recovery=True, confirmed_stopped=True,
            port_check=lambda port: checked_ports.append(port) or None, timeout=240)
        if result['status'] == 'RECORDED' and stage == 'backup': self.last_backup = path
        counts = sorted(self.root.glob('candidate-fixture-*-constructor.json'), key=lambda p: p.stat().st_mtime_ns)
        counts = json.loads(counts[-1].read_text()) if counts else None
        if counts is not None: counts['manager_port_checks'] = checked_ports
        return result, path, counts

    def test_real_candidate_branch_full_stream_and_readonly_verify(self):
        result, path, counts = self.command()
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))
        report = json.loads(path.read_text())
        self.assertEqual(report['mode'], 'CANDIDATE_REHEARSAL')
        self.assertEqual(report['fixed_inputs']['transport_branch'], 'late serial.Serial(port=None)')
        self.assertEqual(report['rom_identity']['mac'], 'a0:f2:62:e3:0b:68')
        self.assertEqual(report['backup_bytes'], 33554432)
        self.assertEqual(report['coverage_windows_each'], 32)
        self.assertEqual(counts['serial_imports'], 1)
        self.assertEqual(counts['serial_constructors'], 1)
        self.assertEqual(counts['open_calls'], 1)
        self.assertEqual(counts['real_serial_imports'], 0)
        self.assertEqual(counts['port_checks'], ['/dev/offline-candidate-fresh'])
        self.assertEqual(counts['manager_port_checks'], ['/dev/offline-backup'])
        self.assertEqual(counts['still_open'], [False])
        with self.store.transaction() as db:
            frozen = self.store.read(db, 'device', self.lease['device_id'])
        self.assertEqual(frozen['port'], '/dev/offline-backup')
        result, _, counts = self.command(stage='verify')
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))
        self.assertEqual(counts['serial_imports'], 0)
        self.assertEqual(counts['serial_constructors'], 0)

    def test_candidate_fences_reject_before_late_serial_import(self):
        for change in ('identity','token','generation','operation','pgid','owner','coordinator','stage',
                       'port','stale','future','review','policy','cleanup'):
            with self.subTest(change=change):
                result, path, counts = self.command(change=change)
                self.assertEqual(result['status'], 'FAIL')
                self.assertFalse(path.exists())
                self.assertEqual(counts['serial_imports'], 0)
                self.assertEqual(counts['serial_constructors'], 0)

    def test_real_candidate_branch_partial_io_identity_and_cleanup_failures(self):
        for fault in ('configure', 'open', 'fileno', 'read', 'write', 'timeout', 'close'):
            with self.subTest(fault=fault):
                result, path, counts = self.command(fault=fault)
                self.assertEqual(result['status'], 'FAIL')
                self.assertEqual(counts['serial_constructors'], 1)
                report = json.loads(path.read_text())
                self.assertEqual(report['cleanup_status'], 'HOLD' if fault=='close' else 'CLOSED')
                self.assertFalse(report['restore_ok'])
        result, path, counts = self.command(change='rom-identity')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('MAC drift', json.loads(path.read_text())['error'])
        self.assertEqual(counts['still_open'], [False])

    def test_active_port_ownership_refuses_before_import_and_preserves_lease(self):
        for change in ('occupied', 'port-unknown', 'port-error'):
            with self.subTest(change=change):
                result, path, counts = self.command(change=change, fault='read')
                self.assertEqual(result['status'], 'FAIL')
                self.assertFalse(path.exists())
                self.assertEqual(counts['port_checks'], ['/dev/offline-candidate-fresh'])
                self.assertEqual(counts['manager_port_checks'], ['/dev/offline-backup'])
                self.assertEqual(counts['serial_imports'], 0)
                self.assertEqual(counts['serial_constructors'], 0)
                self.assertEqual(counts['open_calls'], 0)
                with self.store.transaction() as db:
                    lease = self.store.read(db, 'device', self.lease['device_id'])
                for key in ('identity','token','generation','operation_id','port','recovery_conditions'):
                    self.assertEqual(lease[key], self.lease[key])
                self.assertNotEqual(lease['state'], 'released')

    def test_fixture_authority_rejected_before_database_side_effects(self):
        # Both native CLIs must reject before Store construction, even if a
        # syntactically valid marker sits inside a linked checkout or alias.
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            primary = base/'sentinel'; primary.mkdir()
            subprocess.run(['git','init','-q',str(primary)],check=True)
            subprocess.run(['git','-C',str(primary),'-c','user.name=fixture',
                '-c','user.email=fixture@invalid','commit','--allow-empty','-qm','sentinel'],check=True)
            linked = base/'linked'
            subprocess.run(['git','-C',str(primary),'worktree','add','--detach',str(linked),'HEAD'],
                check=True,capture_output=True)
            alias = base/'alias'; alias.symlink_to(primary,target_is_directory=True)
            runtime_root = base/'runtime-root'; db_root = base/'db-root'
            wal_root = base/'wal-root'
            for root in (runtime_root,db_root,wal_root):
                root.mkdir();subprocess.run(['git','init','-q',str(root)],check=True)
            outside = base/'outside';outside.mkdir()
            sentinel = outside/'sentinel.db';sentinel.write_bytes(b'UNCHANGED_SENTINEL')
            (runtime_root/'.agent-runtime').symlink_to(outside,target_is_directory=True)
            (db_root/'.agent-runtime').mkdir();(db_root/'.agent-runtime/state.sqlite3').symlink_to(sentinel)
            (wal_root/'.agent-runtime').mkdir();(wal_root/'.agent-runtime/state.sqlite3-wal').symlink_to(sentinel)
            nested = primary/'nested';nested.mkdir()
            def snapshot():
                return {str(p.relative_to(base)):
                    ('symlink',os.readlink(p)) if p.is_symlink() else
                    ('file',p.stat().st_mtime_ns,p.read_bytes()) if p.is_file() else
                    ('directory',p.stat().st_mtime_ns) for p in base.rglob('*')}
            for root in (linked,alias,runtime_root,db_root,wal_root,nested,primary/'..'/'sentinel'):
                (root/'offline-fixture.json').write_text(json.dumps(
                    {'kind':'OFFLINE_FAKE_STORE','root':str(root.resolve())}))
                for module in ('scripts.agents.device_backup.candidate_fixture','scripts.agents.device_backup'):
                    before=snapshot()
                    argv=['fixture','--package',str(self.package),'--manifest-sha256',self.sha]
                    if module=='scripts.agents.device_backup':argv+=['--go',str(self.go)]
                    code="""import runpy,sys
class Guard:
 def find_spec(self,name,path=None,target=None):
  if name=='serial' or name.startswith('serial.'):raise AssertionError('REAL_SERIAL_IMPORT_ATTEMPT')
sys.meta_path.insert(0,Guard());sys.argv=ARGV
runpy.run_module(MODULE,run_name='__main__')
""".replace('ARGV',repr(argv)).replace('MODULE',repr(module))
                    env={**os.environ,'ESPOCKET_DEVICE_ROOT':str(root),
                        'ESPOCKET_DEVICE_ID':'absent','ESPOCKET_DEVICE_TOKEN':'isolated',
                        'ESPOCKET_DEVICE_GENERATION':'1'}
                    result=subprocess.run([sys.executable,'-B','-c',code],env=env,
                        capture_output=True,text=True,timeout=15)
                    self.assertEqual(result.returncode,2)
                    self.assertNotIn('REAL_SERIAL_IMPORT_ATTEMPT',result.stderr)
                    self.assertEqual(snapshot(),before,(root,module,result.stderr))
                    self.assertIn('fixture',result.stderr.lower())

    def test_normal_candidate_cli_stays_disabled_before_serial_import(self):
        from scripts.agents.device_backup import candidate
        self.assertIs(candidate.PRODUCTION_ENABLED, False)
        binding = self.root/'forged-device-go.json'
        for value in (None, {}, {'device_go':True}):
            binding.write_text(json.dumps(value))
            code = """
import runpy,sys
class Guard:
    def find_spec(self,name,path=None,target=None):
        if name=='serial' or name.startswith('serial.'):
            raise AssertionError('REAL_SERIAL_IMPORT_ATTEMPT')
sys.meta_path.insert(0,Guard())
sys.argv=ARGV
runpy.run_module('scripts.agents.device_backup.candidate',run_name='__main__')
""".replace('ARGV', repr(['candidate', '--package', str(self.package), '--manifest-sha256', self.sha, '--binding', str(binding)]))
            p = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, timeout=10)
            self.assertEqual(p.returncode, 2)
            self.assertIn('NO_GO', p.stderr)
            self.assertNotIn('REAL_SERIAL_IMPORT_ATTEMPT', p.stderr)


if __name__ == '__main__': unittest.main()
