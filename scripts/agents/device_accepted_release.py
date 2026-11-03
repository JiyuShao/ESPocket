"""One explicitly approved release; historical execution remains UNKNOWN.

This receipt is neither a device-closure nor physical/release-promotion evidence.
The only probe is passive enumeration/ps/lsof; no serial connection or signal.
"""
from datetime import datetime, timezone
import contextlib
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys

try:
    from . import device, integration
    from .control import completed_device_observer, instant
    from .state import WorkflowError, new_id, now
except ImportError:
    import device, integration
    from control import completed_device_observer, instant
    from state import WorkflowError, new_id, now

DECISION_ID = 'accept-restored-device-unknown-release-20261102-01'
DECISION_PATH = '.scratch/039-parallel-delivery/records/2026-11-02-device-release-user-decision.md'
DECISION_SHA256 = '6a0fe552453d4af06759f6cf68a568948ac5300c25dea3651c3cb84e7e7bd04a'
DEVICE_ID = 'espocket-s3-a0f262e30b68'
RESTORE_ID = 'device-attempt-9bf2910f32d843e78963eeeff4a42b85'
RESTORE_RECORD_SHA256 = '9d570735a154939849c6cf3f88df2bbe32b49184f247f38ad4de335593a68878'
RESTORE_REPORT_SHA256 = 'f01cb35ef24846559c53e8f5fe93fd4294e780a4137a25b8d82d2adcf1ad1ab6'
OPERATION_ID = 'operation-132028f47b84476b850bc4820c779c76'
ATTEMPT_COUNT = 82
KIND = 'device-user-accepted-release'
# Already reviewed before this release decision: parent collection fecdbaa5...
# binds final restore 9d570735... and final-B evidence 1e8f9fb0..., whose
# history reference is this exact ordered 81-record manifest. Never refreeze it
# from current indexes. The one final successor is independently pinned above.
FROZEN_HISTORY_REFERENCE = {
    'path': '/private/tmp/espocket-pet-retention-recovery-20261102/final-B-after-reader-20261102/history81.json',
    'sha256': 'bfea80727a89db00e699de515e9db360d6ed9e1186a19af116725939db028f61'}


def _digest(value):
    return device._digest(value)


def _file(path):
    """Include absence/drift in history fingerprints, never silently heal it."""
    path = Path(path)
    if path.is_symlink():
        try:
            target = _file(path.resolve())
        except (OSError, RuntimeError):
            target = {'state': 'unresolvable'}
        return {'path': str(path), 'state': 'symlink', 'target': os.readlink(path), 'resolved_identity': target}
    if not path.is_file():
        return {'path': str(path), 'state': 'missing'}
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return {'path': str(path), 'resolved': str(path.resolve()), 'state': 'file',
            'mode': path.stat().st_mode & 0o7777, 'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def _reference(reference):
    if not isinstance(reference, dict) or not {'path', 'sha256'} <= set(reference):
        raise WorkflowError('Exact file reference required')
    actual = _file(reference['path'])
    if actual.get('state') != 'file' or actual['sha256'] != reference['sha256']:
        raise WorkflowError('Required release input missing or changed')
    if 'bytes' in reference and actual['bytes'] != reference['bytes']:
        raise WorkflowError('Required release input size changed')
    if any(key in reference and reference[key] != actual.get(key) for key in ('state', 'resolved', 'mode')):
        raise WorkflowError('Required release file identity changed')
    return actual


def _approval(store):
    return _reference({'path': str(store.root / DECISION_PATH), 'sha256': DECISION_SHA256})


def _history(store, db, lease):
    anchor = _reference(FROZEN_HISTORY_REFERENCE)
    approved = json.loads(Path(anchor['path']).read_text())
    ids, items = approved.get('attempt_ids'), approved.get('attempts')
    if (not isinstance(ids, list) or len(ids) != ATTEMPT_COUNT - 1
            or len(set(ids)) != len(ids) or not isinstance(items, list)
            or [item.get('id') for item in items] != ids
            or lease.get('attempts') != ids + [RESTORE_ID]):
        raise WorkflowError('Complete approved ordered attempt history required')
    rows, fingerprints = [], []
    for expected in items + [{'id': RESTORE_ID, 'record_sha256': RESTORE_RECORD_SHA256}]:
        identifier = expected['id']
        # The lookup uses the anchored key, never a mutable payload's id/path.
        item = integration.immutable(store, db, 'device_attempt', identifier)
        path = store.runtime_dir / 'records' / 'device_attempt' / (identifier + '.json')
        if (item.get('id') != identifier or item.get('record_path') != str(path)
                or item.get('record_sha256') != expected.get('record_sha256')):
            raise WorkflowError('Approved immutable attempt identity drifted')
        if identifier != RESTORE_ID:
            report = _file(item['report_path']) if item.get('report_path') else None
            if (item.get('report_path') != expected.get('report_path')
                    or (expected.get('report_available') is True and
                        (not report or report.get('state') != 'file'
                         or report.get('sha256') != expected.get('report_sha256')))
                    or (expected.get('report_available') is False and report is not None
                        and report.get('state') != 'missing')
                    or type(expected.get('report_available')) is not bool):
                raise WorkflowError('Approved historical report availability/bytes drifted')
        rows.append(item)
        fingerprints.append({'id': identifier, 'row_sha256': _digest(item),
            'files': {key: _file(item[key]) for key in ('record_path', 'report_path') if item.get(key)}})
    return rows, fingerprints, anchor


def _observers(store, db):
    """Committed journal membership, authenticated against actual index keys.

    save_record commits its event and index in the same transaction; rolled-back
    orphan files have neither membership event nor index and are never scanned.
    The coordinator journal is trusted as committed membership, not as proof of
    payload contents: every event/key/path must agree with immutable bytes.
    """
    kind = 'device-historical-unknown-wait'
    indexed = {row['id']: json.loads(row['payload']) for row in db.execute(
        'SELECT id,payload FROM objects WHERE kind=? ORDER BY id', (kind,))}
    members = {}
    for event in db.execute('SELECT seq,payload FROM events WHERE kind=? ORDER BY seq', (kind,)):
        value = json.loads(event['payload'])
        if not isinstance(value, dict):
            raise WorkflowError('Committed observer membership event is malformed')
        identifier = value.get('id')
        if (not isinstance(identifier, str) or identifier in members
                or value != {'id': identifier, 'record_path': str(
                    store.runtime_dir / 'records' / kind / (identifier + '.json'))}):
            raise WorkflowError('Committed observer membership event is malformed or duplicated')
        members[identifier] = {'seq': event['seq'], 'payload': value}
    if set(indexed) != set(members):
        raise WorkflowError('Complete committed observer index/event membership required')
    result = []
    for identifier, payload in indexed.items():
        if (not isinstance(payload, dict) or payload.get('id') != identifier
                or ('kind' in payload and payload['kind'] != kind)
                or payload.get('record_path') != members[identifier]['payload']['record_path']):
            raise WorkflowError('Observer database key/index identity drifted')
        receipt = integration.immutable(store, db, kind, identifier)
        result.append((receipt, members[identifier]))
    return result


def _inputs(manager, db, lease):
    """No old missing proof is upgraded; only final restore must be intact."""
    if (lease.get('device_id') != DEVICE_ID or type(lease.get('generation')) is not int
            or lease['generation'] != 1 or manager.coordinator_generation != 2
            or lease.get('coordinator_owner') != manager.owner
            or lease.get('coordinator_generation') != manager.coordinator_generation
            or lease.get('historical_execution_unknown') is not True
            or lease.get('command') is not None or lease.get('restore_ok') is not True):
        raise WorkflowError('Approved restored UNKNOWN lease identity/state required')
    operation = manager.store.read(db, 'operation', lease['operation_id'])
    if (lease['operation_id'] != OPERATION_ID or not operation or operation.get('owner') != manager.owner
            or operation.get('coordinator_generation') != manager.coordinator_generation
            or operation.get('description') != 'device:' + DEVICE_ID):
        raise WorkflowError('Matching device operation required')
    rows, history, anchor = _history(manager.store, db, lease)
    if len(rows) != ATTEMPT_COUNT or lease['attempts'][-1] != RESTORE_ID:
        raise WorkflowError('The approved successful restore must remain final')
    final = integration.immutable(manager.store, db, 'device_attempt', RESTORE_ID)
    if (final.get('record_sha256') != RESTORE_RECORD_SHA256 or final.get('report_sha256') != RESTORE_REPORT_SHA256
            or final.get('stage') != 'restore' or final.get('status') != 'RECORDED'
            or type(final.get('returncode')) is not int or final['returncode'] != 0
            or final.get('cleanup_ok') is not True or final.get('device_id') != DEVICE_ID
            or final.get('lease_generation') != lease['generation']
            or final.get('coordinator_generation') != manager.coordinator_generation
            or final.get('report') != lease.get('final_state')
            or final.get('candidate') != lease.get('candidate')
            or final.get('profile') != lease.get('profile')
            or final.get('expected_image') != lease['recovery_conditions']['final_image']):
        raise WorkflowError('Exact successful final managed restore required')
    restore_report = _reference({'path': final['report_path'], 'sha256': final['report_sha256']})
    if json.loads(Path(final['report_path']).read_text()) != final['report']:
        raise WorkflowError('Final managed restore report differs from indexed evidence')
    manager._report(dict(lease), 'restore', final['report'])
    files = {'candidate': _reference(lease['candidate']), 'profile': _reference(lease['profile']),
             'final_report': restore_report, 'decision': _approval(manager.store), 'approved_history': anchor}
    for kind in ('backup', 'verify'):
        value = lease.get(kind + '_evidence')
        checked = device._managed_read_only_evidence(value, kind=kind, lease=lease, store=manager.store, db=db)
        files[kind] = _reference(checked)
        files[kind + '_report'] = _reference({'path': checked['report_path'], 'sha256': checked['report_sha256']})
    if (lease['backup_evidence']['sha256'] != lease['verify_evidence']['sha256']
            or lease['backup_evidence']['bytes'] != lease['verify_evidence']['bytes']):
        raise WorkflowError('Backup and independent readback differ')
    observations, observed_reports = [], []
    for receipt, membership in _observers(manager.store, db):
        if (receipt.get('device_id') != DEVICE_ID or
                receipt.get('binding', {}).get('operation_id') != operation['id']):
            continue
        # Collection must not adopt drift as a new baseline and thereby lose
        # known executors. Validate the bound bytes before deriving audit rows.
        reference = receipt.get('operator_report')
        report_file = _reference(reference)
        evidence = {'id': receipt['id'], 'row_sha256': _digest(receipt), 'membership': membership,
            'files': {'operator_report': report_file, 'record': _file(receipt['record_path'])}}
        if receipt.get('native'):
            evidence['files']['native'] = _reference(receipt['native'])
        observations.append(evidence)
        observed_reports.append(json.loads(Path(reference['path']).read_text()))
    binding = {'device_id': DEVICE_ID, 'lease_generation': lease['generation'],
        'coordinator_owner': manager.owner, 'coordinator_generation': manager.coordinator_generation,
        'lease_sha256': _digest(lease), 'token_sha256': hashlib.sha256(lease['token'].encode()).hexdigest(),
        'operation_id': operation['id'], 'operation_sha256': _digest(operation),
        'history': history, 'history_sha256': _digest(history), 'files': files,
        'observations': observations, 'observations_sha256': _digest(observations),
        'final_restore': RESTORE_ID, 'final_restore_record_sha256': final['record_sha256'],
        'final_restore_ended_at': final['ended_at']}
    return binding, rows + observed_reports, operation


def _known_processes(rows):
    known = {}
    def add(pid, ended, stamp=None):
        if type(pid) is not int or pid <= 0:
            raise WorkflowError('Known executor PID is malformed')
        if stamp is not None and not isinstance(stamp, str):
            raise WorkflowError('Known executor start identity is malformed')
        previous = known.get(pid)
        known[pid] = {'ended_at': None if not ended or (previous and previous['ended_at'] is None)
                     else max(ended, previous['ended_at'] if previous else ended),
            'start_stamps': sorted(set((previous or {}).get('start_stamps', [])) | ({stamp} if stamp else set())),
            'unknown_start': stamp is None or (previous or {}).get('unknown_start', False)}
    def visit(value, ended=None):
        if isinstance(value, list):
            for item in value:visit(item, ended)
        elif isinstance(value, dict):
            ended = value.get('ended_at') or value.get('observed_at') or ended
            for key in ('manager_pid', 'process_group'):
                if value.get(key) is not None:add(value[key], ended)
            for key, child in value.items():
                if key in ('known_descendants', 'descendants', 'known_executors', 'known_processes'):
                    if not isinstance(child, list):
                        raise WorkflowError('Known executor collection is malformed')
                    for entry in child:
                        if isinstance(entry, dict):
                            add(entry.get('pid'), ended, entry.get('start_stamp'))
                            visit(entry, ended)
                        else:add(entry, ended)
                elif isinstance(child, (dict, list)):visit(child, ended)
    visit(rows)
    return known


def _run(argv):
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise WorkflowError('Current passive inspection unavailable') from error
    return {'argv': argv, 'exit_code': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}


def current_probe(lease, rows, interpreter):
    """Audit relevant identities, not equality of unrelated process-table rows.

    Our ancestor argv can contain the audit source itself. Only string matches
    on that ancestry are excluded; known executor PID/group checks never are.
    Reused numeric PIDs require an actual start after the old attempt ended.
    """
    executable = {**_file(Path(interpreter).resolve()), 'configured_path': interpreter}
    if not Path(interpreter).is_absolute() or executable.get('state') != 'file':
        raise WorkflowError('Absolute available probe Python required')
    ports = _run([interpreter, '-B', '-c', device._PORT_ENUMERATION])
    ps = _run(['ps', '-axo', 'pid=,ppid=,pgid=,stat=,command='])
    alias = lease['port'].replace('/dev/cu.', '/dev/tty.', 1)
    holders = _run(['lsof', '-nP', '-F', 'pn', '--', lease['port'], alias])
    if (ports['exit_code'] or ports['stderr'].strip() or ps['exit_code'] or ps['stderr'].strip()
            or holders['exit_code'] not in (0, 1) or holders['stderr'].strip() or holders['stdout'].strip()):
        raise WorkflowError('Current port/process inspection failed or serial holder remains')
    endpoints = json.loads(ports['stdout'])
    if not isinstance(endpoints, list):
        raise WorkflowError('Invalid current endpoint enumeration')
    if any(not isinstance(endpoint, dict) for endpoint in endpoints):
        raise WorkflowError('Invalid current endpoint identity')
    endpoints.sort(key=lambda endpoint: json.dumps(endpoint, sort_keys=True))
    matching = []
    for endpoint in endpoints:
        if device._virtual_endpoint(endpoint):
            continue
        identity = lease['identity']
        if (endpoint.get('device') != lease['port'] or str(endpoint.get('vid')) != str(identity.get('vid'))
                or str(endpoint.get('pid')) != str(identity.get('pid'))
                or endpoint.get('serial_number') != identity.get('usb_serial')):
            raise WorkflowError('Current endpoint identity differs or an unknown endpoint exists')
        matching.append(endpoint)
    if len(matching) != 1:
        raise WorkflowError('Exact current USB device must be visible once')
    processes = []
    for line in ps['stdout'].splitlines():
        parts = line.split(None, 4)
        if len(parts) != 5 or not all(v.isdecimal() for v in parts[:3]):
            raise WorkflowError('Incomplete actual process table')
        processes.append((int(parts[0]), int(parts[1]), int(parts[2]), parts[3], parts[4]))
    if not processes:
        raise WorkflowError('Empty process table is not cleanup evidence')
    ancestors = {os.getpid()}
    for _ in range(len(processes)):
        updated = ancestors | {ppid for pid, ppid, *_ in processes if pid in ancestors}
        if updated == ancestors:
            break
        ancestors = updated
    known = {}
    executors = _known_processes(rows)
    for pid, original in sorted(executors.items()):
        stamp = device._process_stamp(pid)
        if stamp:
            if stamp in original['start_stamps']:
                raise WorkflowError('Known descendant/executor is still active')
            if original['start_stamps'] and not original['unknown_start']:
                known[str(pid)] = stamp
                continue  # Actual start identity changed: numeric PID reuse.
            ended = original['ended_at']
            if not ended:
                raise WorkflowError('Known executor identity remains unknown/live')
            try:
                started = datetime.strptime(stamp, '%a %b %d %H:%M:%S %Y').astimezone(timezone.utc)
            except ValueError as error:
                raise WorkflowError('Cannot establish known executor start identity') from error
            if started <= instant(ended):
                raise WorkflowError('Known executor still exists')
        known[str(pid)] = stamp
    signatures = set()
    for row in rows:
        argv = row.get('command') or []
        if not isinstance(argv, list) or any(not isinstance(arg, str) for arg in argv):
            raise WorkflowError('Historical command identity malformed')
        # A failed historical invocation may begin with an option, not an executable.
        if argv and not argv[0].startswith('-') and not re.fullmatch(
                r'python(?:[0-9.]+)?|sh|bash|zsh|env', Path(argv[0]).name):
            signatures.add(Path(argv[0]).name)
        signatures.update(arg for arg in argv[1:] if not arg.startswith('-') and
                          (arg.endswith(('.py', '.sh')) or '/' in arg) and len(arg) < 4096)
    for pid, ppid, pgid, status, argv in processes:
        # A leader can disappear while its group still retains a device child.
        if pgid in executors and str(pgid) in known and known[str(pgid)] is None:
            raise WorkflowError('Known executor group remains without a verified reused leader')
        if pid not in ancestors and (lease['port'] in argv or alias in argv or any(s in argv for s in signatures)):
            raise WorkflowError('Possible current device executor remains')
    return {'observed_at': now(), 'python': executable, 'ports': ports, 'processes': ps, 'holders': holders,
        'identity': {'endpoints': endpoints, 'known_process_stamps': known},
        'argv_audit_excluded_ancestors': sorted(ancestors)}


@contextlib.contextmanager
def _connection_lock(store, device_id):
    path = store.runtime_dir / ('connection-' + hashlib.sha256(device_id.encode()).hexdigest() + '.lock')
    with path.open('a+b') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise WorkflowError('A managed serial connection is still held') from error
        yield


def _lease(manager, db, device_id, token, generation, thread_id, operator_thread_id):
    manager._coordinator(db)
    device._bound_thread(manager.store, db, manager.owner, manager.coordinator_generation, thread_id)
    device._bound_thread(manager.store, db, manager.owner, manager.coordinator_generation, operator_thread_id)
    if thread_id == operator_thread_id:
        raise WorkflowError('A distinct bound Device Operator is required')
    lease = manager.store.read(db, 'device', device_id)
    if (not lease or lease.get('token') != token or type(generation) is not int or lease.get('generation') != generation):
        raise WorkflowError('Device token/generation is stale')
    return lease


def collect(manager, device_id, token, generation, thread_id, operator_thread_id, *, probe_python=sys.executable):
    with manager._lock(device_id), _connection_lock(manager.store, device_id), manager.store.transaction() as db:
        lease = _lease(manager, db, device_id, token, generation, thread_id, operator_thread_id)
        if lease.get('state') not in ('held', 'recovery'):
            raise WorkflowError('Unreleased lease required for fresh observation')
        binding, rows, operation = _inputs(manager, db, lease)
        if operation.get('status') != 'active':
            raise WorkflowError('Active matching device operation required')
        return {'schema_version': 1, 'role': 'device_operator', 'thread_id': operator_thread_id,
            'owner': manager.owner, 'coordinator_generation': manager.coordinator_generation,
            'execution_closure': 'unknown', 'observed_at': now(),
            'authorization': {'decision_id': DECISION_ID, 'decision': _approval(manager.store), 'binding': binding},
            'probe': current_probe(lease, rows, probe_python)}


def verify_receipt(manager, db, lease):
    """Permit a next reservation, never substitute for strict device-closure."""
    record = integration.immutable(manager.store, db, KIND, lease['accepted_release_id'])
    binding, _, operation = _inputs(manager, db, lease)
    if (lease.get('state') != 'released' or operation.get('status') != 'released'
            or record.get('decision_id') != DECISION_ID or record.get('execution_closure') != 'unknown'
            or record.get('post_binding') != binding):
        raise WorkflowError('User-accepted release receipt/state drifted')
    for ref in record['references'].values():
        _reference(ref)
    return record


def release(manager, device_id, token, generation, thread_id, operator_thread_id, *, request_path,
            native_path, operator_report, probe_python=sys.executable):
    with manager._lock(device_id), _connection_lock(manager.store, device_id), manager.store.transaction() as db:
        lease = _lease(manager, db, device_id, token, generation, thread_id, operator_thread_id)
        refs = {key: _file(path) for key, path in {'request': request_path, 'native': native_path, 'operator_report': operator_report}.items()}
        if any(ref.get('state') != 'file' for ref in refs.values()):
            raise WorkflowError('All exact release references required')
        if lease.get('accepted_release_id'):
            record = verify_receipt(manager, db, lease)
            if (record['references'] != refs or record['thread_id'] != thread_id
                    or record['operator_thread_id'] != operator_thread_id):
                raise WorkflowError('Exact replay inputs drifted')
            return record
        if lease.get('state') not in ('held', 'recovery'):
            raise WorkflowError('Unreleased restored lease required')
        binding, rows, operation = _inputs(manager, db, lease)
        if operation.get('status') != 'active':
            raise WorkflowError('Active matching device operation required')
        request = json.loads(Path(request_path).read_text())
        authorization = {'decision_id': DECISION_ID, 'decision': _approval(manager.store), 'binding': binding}
        expected = {**authorization, 'native': refs['native'], 'operator_report': refs['operator_report']}
        if request != expected:
            raise WorkflowError('Approval or complete release input fingerprint drifted')
        report = json.loads(Path(operator_report).read_text())
        native = completed_device_observer(native_path, refs['operator_report']['sha256'], operator_thread_id)
        for item in [v.get('native_evidence', {}) for kind in ('claim', 'recovery') for v in manager.store.rows(db, kind)]:
            if (item.get('thread', {}).get('id') == operator_thread_id
                    and instant(item['observed_at']) >= instant(native['observed_at'])
                    and item.get('evidence_sha256') != native['evidence_sha256']):
                raise WorkflowError('Newer native executor evidence requires reconciliation')
        if (type(report.get('schema_version')) is not int or report['schema_version'] != 1
                or report.get('role') != 'device_operator' or report.get('thread_id') != operator_thread_id
                or report.get('owner') != manager.owner or report.get('coordinator_generation') != manager.coordinator_generation
                or report.get('execution_closure') != 'unknown' or report.get('authorization') != authorization):
            raise WorkflowError('Fresh bound Device Operator report required')
        clock = instant(now())
        for observed in (report['observed_at'], report['probe']['observed_at']):
            if not -5 <= (clock - instant(observed)).total_seconds() <= 300:
                raise WorkflowError('Refresh stale/future current passive evidence')
            if instant(observed) < instant(binding['final_restore_ended_at']):
                raise WorkflowError('Current evidence predates final restore')
        # Also audit any additional known executors supplied by the freshly
        # native-bound observer; these can only tighten current admission.
        actual = current_probe(lease, rows + [report], probe_python)
        if (actual['identity'] != report['probe']['identity'] or actual['python'] != report['probe']['python']):
            raise WorkflowError('Current endpoint/executor/probe identity drifted')
        # Recheck the full input set after potentially slow OS probing.
        if _inputs(manager, db, lease)[0] != binding:
            raise WorkflowError('Release inputs changed during passive inspection')
        for ref in refs.values():
            _reference(ref)
        identifier = new_id('device-user-accepted-release')
        retained_lease = {key: value for key, value in lease.items() if key != 'token'}
        retained_lease['token_sha256'] = binding['token_sha256']
        lease.update(state='released', released_at=now(), updated_at=now(), accepted_release_id=identifier)
        manager.store.finish_operation(db, lease['operation_id'], {'status': 'user_accepted_release',
            'decision_id': DECISION_ID, 'historical_execution_unknown': True, 'restore_attempt': RESTORE_ID})
        record = manager.store.save_record(db, KIND, identifier, {'id': identifier, 'decision_id': DECISION_ID,
            'thread_id': thread_id, 'operator_thread_id': operator_thread_id, 'references': refs,
            'retained_lease': retained_lease, 'retained_operation': operation,
            'pre_binding': binding, 'post_binding': _inputs(manager, db, lease)[0], 'probe': actual,
            'execution_closure': 'unknown', 'historical_execution_unknown': True,
            'physical_verified': False, 'acceptance_eligible': False, 'at': now(),
            'meaning': 'Historical UNKNOWN retained; user accepts later verified restoration to release only this lease and operation.'})
        manager.store.put(db, 'device', device_id, lease)
        manager.store.event(db, KIND, {'device_id': device_id, 'receipt': identifier, 'decision_id': DECISION_ID})
        return record
