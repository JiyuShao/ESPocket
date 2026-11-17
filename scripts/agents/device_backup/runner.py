"""Shared bounded streaming core for fixtures and the disabled managed candidate.

The candidate supplies its late pyserial constructor after all managed fences.
Verified bytes and closed APIs never establish terminal device cleanup or GO.
"""
import hashlib
import json
import os
from pathlib import Path
from . import controls, plans, verify
from .resources import Capture, Clock, DiskGuard, RSS, Sink, private_directory, private_file
from .transport import PortIO, RPC


def run(*, report_path, identity, fault=None, rss_limit=192*1024*1024, input_binding=None, serial_factory=None,
        endpoint="/dev/offline-backup", require_identity=False, mode="OFFLINE_FAKE_ONLY", device_go=False):
    report_path = Path(report_path)
    base = private_directory(report_path.parent)
    handles, io, port, guard = [], None, None, None
    clock = None
    result = {'status': 'FAIL', 'device_identity': identity, 'mode': mode,
              'device_go': device_go, 'physical_verified': False, 'restore_ok': False,
              'fixed_inputs': input_binding,
              'final_settings': 'UNKNOWN', 'final_runtime_mode_after_close': 'UNKNOWN',
              'postboot_data_equality': 'UNKNOWN', 'execution_closure': 'UNKNOWN',
              'native_worker_terminal': 'UNKNOWN', 'no_unknown_occupancy': 'UNKNOWN',
              'disposition': 'HOLD', 'serial_closed': 'UNKNOWN', 'cleanup_status': 'HOLD'}
    error = None

    def create(name, category):
        path = base/name
        guard.register(path, category)
        if fault == 'create-'+name:
            raise controls.Refused('injected partial file setup failure: '+name)
        f = private_file(path)
        handles.append(f)  # own it before any later setup can fail
        return Sink(f, guard, category)

    def artifact(name, value):
        stream = create(name, 'other')
        stream.write((json.dumps(value, indent=2)+'\n').encode())
        path = base/name
        return {'path': str(path), 'bytes': path.stat().st_size,
                'sha256': controls.hash_file(path)}

    try:
        rss = RSS(rss_limit)
        guard = DiskGuard(base, rss=rss)
        rx, tx, events = create('rx.raw', 'rx'), create('tx.raw', 'tx'), create('events.jsonl', 'other')
        capture = Capture(rx, tx, events)
        coverage_file = create('coverage.jsonl', 'coverage')
        images = [create('pass-a.bin', 'images'), create('pass-b.bin', 'images')]
        if fault == 'short-image':
            class Short:
                def write(self, data):
                    images[0].write(data[:-1])
                    return len(data)-1
            sinks = [Short(), images[1]]
        else:
            sinks = images
        clock = Clock()
        if serial_factory is None:
            from .fake import Serial
            port = Serial(port=None, fault=fault)
        else:
            port = serial_factory(port=None)
        io = PortIO(port, capture, clock, endpoint)
        io.open()
        io.enter_rom()  # fake line API sequence, never physical line evidence
        rpc = RPC(io, controls, clock, guard)
        rpc.sync()
        _, security, _ = rpc.command(20, response_bytes=20)
        security_info = plans.security(security, allowed_api_versions={0})
        if security_info['api_version'] != 0:
            raise controls.Refused('fixed offline API {0} policy')
        if require_identity:
            result['rom_identity'] = plans.register_identity(rpc.read_reg, clock.left)
        # Candidate SPI/RAM effects are explicit; no RTC/application exit is attempted.
        for op, payload, checksum in (plans.ATTACH_ROM, plans.GEOMETRY):
            rpc.command(op, payload, checksum)
        plans.execute_rdid(rpc.read_reg, rpc.write_reg, capture.event, clock.left)
        rpc.start_stub(plans)
        if fault == 'report':
            raise controls.Refused('injected failure before report publication')
        collector = controls.Collector(rpc, clock,
            controls.Budget(guard.totals, True, guard.refresh), sinks, coverage_file.event)
        coverage = collector.run()
        digest = verify.verify(base/'pass-a.bin', base/'pass-b.bin', coverage)
        region_a = verify.partitions(base/'pass-a.bin')
        region_b = verify.partitions(base/'pass-b.bin')
        if region_a != region_b:
            raise controls.Refused('partition region comparison differs')
        result.update(backup_sha256=digest['sha256'][0], readback_sha256=digest['sha256'][1],
                      backup_bytes=controls.SIZE, readback_bytes=controls.SIZE,
                      digest_matched=True, partition_table_sha256=region_a['partition_table_sha256'],
                      verification=digest, partition_regions=region_a,
                      security=security_info, partition_source='SYNTHETIC_FIXTURE_ONLY' if mode in ('OFFLINE_FAKE_ONLY','CANDIDATE_REHEARSAL') else 'IMAGE_BYTES_ONLY',
                      coverage_windows_each=32)
    except BaseException as exc:
        error = f'{type(exc).__name__}: {exc}'
    finally:
        close_error = None
        cleanup_deadline_error = None
        if clock is not None:
            try:
                clock.cleanup()
                clock.left()
            except BaseException as exc:
                cleanup_deadline_error = f'{type(exc).__name__}: {exc}'
        if io is not None:
            try:
                io.close()
                result['serial_closed'] = True
            except BaseException as exc:
                close_error = f'{type(exc).__name__}: {exc}'
        else:
            result['serial_closed'] = True  # no serial object was constructed
        file_errors = []
        for f in reversed(handles):
            try:
                f.close()
            except BaseException as exc:
                file_errors.append(f'{type(exc).__name__}: {exc}')
        if clock is not None:
            try: clock.left()
            except BaseException as exc: cleanup_deadline_error = f'{type(exc).__name__}: {exc}'
        result['cleanup_deadline_error'] = cleanup_deadline_error
        result['cleanup_status'] = 'CLOSED' if result['serial_closed'] is True and not file_errors and not cleanup_deadline_error else 'HOLD'
        result['close_error'] = close_error
        result['file_close_errors'] = file_errors
        if close_error or file_errors or cleanup_deadline_error:
            error = error or close_error or cleanup_deadline_error or repr(file_errors)
        if error:
            result['error'] = error
        else:
            result['status'] = 'PASS'  # verified bytes only; never terminal device cleanup
        try:
            guard.terminal = True  # preserve failures using reserved terminal evidence space
            result['cleanup_evidence'] = artifact('cleanup.json', {
                'serial_closed': result['serial_closed'], 'close_error': close_error,
                'cleanup_deadline_error': cleanup_deadline_error,
                'file_close_errors': file_errors, 'opened_handles': len(handles),
                'closed_handles': sum(f.closed for f in handles),
                'serial_open_calls': 1 if io is not None and io.open_attempted else 0,
                'serial_close_calls': 1 if io is not None and io.close_attempted else 0,
                'api_history': getattr(port, 'history', 'REAL_TRANSPORT_API_EVENTS_IN_EVENTS_JSONL') if port else [],
                'device_state': 'UNKNOWN', 'disposition': 'HOLD'})
            result['resource_evidence'] = artifact('resources.json', {
                'allocated_bytes': guard.refresh(), 'categories': guard.categories,
                'inventory_roots': [str(base)], 'inventory_members': guard.members,
                'historical_global_inventory': 'UNKNOWN',
                'filesystem_headroom': 'NOT_MEASURED', 'managed_resource_admission': 'NOT_ASSERTED',
                'rss_peak_bytes': rss.peak, 'rss_limit_bytes': rss.limit,
                'rss_method': 'getrusage(RUSAGE_SELF).ru_maxrss; platform-normalized bytes',
                'overall_seconds': 2100, 'cleanup_reserve_seconds': 120})
            coverage_path = base/'coverage.jsonl'
            if coverage_path.exists():
                result['coverage_evidence'] = {'path': str(coverage_path),
                    'bytes': coverage_path.stat().st_size, 'sha256': controls.hash_file(coverage_path)}
            if fault == 'report':
                raise controls.Refused('injected terminal report failure')
            artifact(report_path.name, result)
        finally:
            # artifact handles were created during terminal reporting; close these too.
            for f in reversed(handles):
                if not f.closed:
                    f.close()
    return result


def verify_existing(*, report_path, identity, source_path, source_sha256, input_binding=None):
    """Verify stage reuses backup images; it never constructs a serial object."""
    source_path = Path(source_path)
    if source_path.is_symlink() or controls.hash_file(source_path) != source_sha256:
        raise controls.Refused('source backup report drift')
    source = json.loads(source_path.read_text())
    if (source.get('status') != 'PASS' or source.get('mode') not in ('OFFLINE_FAKE_ONLY', 'CANDIDATE_REHEARSAL', 'MANAGED_BACKUP_CANDIDATE')
            or source.get('device_identity') != identity or source.get('restore_ok') is not False
            or source.get('cleanup_status') != 'CLOSED'):
        raise controls.Refused('source backup evidence is not an offline completed read')
    coverage_ref = source['coverage_evidence']
    if controls.hash_file(coverage_ref['path']) != coverage_ref['sha256']:
        raise controls.Refused('source coverage drift')
    coverage = [json.loads(line) for line in Path(coverage_ref['path']).read_text().splitlines()]
    a, b = source_path.parent/'pass-a.bin', source_path.parent/'pass-b.bin'
    rss = RSS()
    rss.check()
    verified = verify.verify(a, b, coverage)
    regions = verify.partitions(a)
    if (verified['sha256'] != [source['backup_sha256'], source['readback_sha256']]
            or regions != source['partition_regions'] or verify.partitions(b) != regions):
        raise controls.Refused('source image/partition evidence drift')
    rss.check()
    base = private_directory(Path(report_path).parent)
    guard = DiskGuard(base, rss=rss)
    result = {**source, 'mode': 'OFFLINE_VERIFY_EXISTING', 'fixed_inputs': input_binding,
              'source_backup_report': {'path': str(source_path), 'sha256': source_sha256},
              'serial_open_calls': 0, 'verification': verified}
    def write(name, value):
        p = base/name
        guard.register(p, 'other')
        with private_file(p) as f:
            Sink(f, guard, 'other').write((json.dumps(value, indent=2)+'\n').encode())
        return {'path': str(p), 'bytes': p.stat().st_size, 'sha256': controls.hash_file(p)}
    result['cleanup_evidence'] = write('cleanup.json', {'serial_open_calls': 0, 'serial_closed': True,
        'device_state': 'UNKNOWN', 'disposition': 'HOLD', 'mode': 'OFFLINE_VERIFY_EXISTING'})
    result['resource_evidence'] = write('resources.json', {'rss_peak_bytes': rss.peak,
        'rss_limit_bytes': rss.limit, 'allocated_bytes': guard.refresh(),
        'source_images': [str(a), str(b)], 'new_flash_reads': 0})
    write(Path(report_path).name, result)
    return result
