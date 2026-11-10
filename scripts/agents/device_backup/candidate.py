"""Default-disabled real managed transport candidate; never authorizes Device GO.

The normal CLI cannot select a transport plugin or fixture mode. A separate fixed
fixture driver may rehearse this same entry against an explicitly temporary Store.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from .package import digest, fixed_host

PRODUCTION_ENABLED = False
COMMAND_POLICY = {
    'version': 1, 'api_values': [0], 'passes': 2, 'bytes_each': 33554432,
    'window_bytes': 1048576, 'windows_each': 32, 'cleanup': 'close-hold-only',
    'restore_ok': False, 'rtc_exit': False, 'application_hello': False,
    'rom_spi_attach': True, 'spi_geometry': True, 'rdid_registers': True,
    'ram_stub_load': True, 'stub_flash_init': 'OPAQUE_SIDE_EFFECT',
    'rom_entry_lines': True, 'reconnect': False, 'retry': False,
}
POLICY_SHA256 = hashlib.sha256(json.dumps(COMMAND_POLICY, sort_keys=True).encode()).hexdigest()
_PROOF_NONCE = object()


def _temporary_fixture(root):
    """Prove actual Store authority before any Store construction or DB open.

    A temporary pathname/marker alone says nothing about Git's primary checkout.
    This guard is shared by both fixture CLIs; Store itself retains its production
    canonicalization contract. No directory/database is created by this check.
    """
    supplied = Path(root)
    root = supplied.resolve()
    parents = (Path(tempfile.gettempdir()).resolve(), Path('/tmp').resolve())
    if not any(root != p and root.is_relative_to(p) for p in parents):
        raise ValueError('offline fixture refuses non-temporary managed Store')
    if not supplied.is_absolute() or supplied != root or not root.is_dir():
        raise ValueError('offline fixture requires canonical root without alias/symlink')
    if any(p.is_symlink() for p in (supplied, *supplied.parents)):
        raise ValueError('offline fixture root symlink')
    from scripts.agents.state import primary_root
    if (root/'.git').is_symlink() or primary_root(root) != root:
        raise ValueError('offline fixture Store authority differs from root')
    runtime = root/'.agent-runtime'
    if runtime.is_symlink() or runtime.resolve() != runtime or (runtime.exists() and not runtime.is_dir()):
        raise ValueError('offline fixture runtime authority escape')
    for name in ('state.sqlite3', 'state.sqlite3-journal', 'state.sqlite3-wal', 'state.sqlite3-shm'):
        path = runtime/name
        if (path.is_symlink() or path.resolve() != path
                or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1))):
            raise ValueError('offline fixture database authority escape')
    marker = root/'offline-fixture.json'
    if marker.is_symlink() or json.loads(marker.read_text()) != {'kind': 'OFFLINE_FAKE_STORE', 'root': str(root)}:
        raise ValueError('offline fixture requires explicit isolated Store marker')
    return root


def _fixture_proof(root):
    # No CLI argument/env flag creates this object. It is accepted only for a
    # temporary Store and cannot expand production permissions.
    return (_PROOF_NONCE, _temporary_fixture(root))


def _preopen(binding, package_sha, *, fixture=False):
    if not isinstance(binding, dict):
        raise ValueError('NO_GO: explicit binding required')
    if binding.get('device_go') is not (False if fixture else True):
        raise ValueError('NO_GO: explicit reviewed device authority required')
    if not fixture and (os.environ.get('NO_DEVICE_GO', '').lower() == 'true' or not PRODUCTION_ENABLED):
        raise ValueError('NO_GO: production candidate disabled pending independent GO/cleanup policy')
    required = ('device_id', 'identity', 'generation', 'token_sha256', 'operation_id', 'pgid',
                'port', 'expected_image', 'owner', 'coordinator_generation', 'stage', 'observation', 'review')
    if any(not binding.get(k) for k in required):
        raise ValueError('incomplete candidate binding')
    if (binding.get('package_manifest_sha256') != package_sha or binding.get('policy_sha256') != POLICY_SHA256
            or binding.get('cleanup') != 'close-hold-only' or binding.get('api_values') != [0]
            or binding['stage'] not in ('backup', 'verify')):
        raise ValueError('candidate package/command/cleanup/stage policy differs')
    token = os.environ.get('ESPOCKET_DEVICE_TOKEN', '')
    if (not token or hashlib.sha256(token.encode()).hexdigest() != binding['token_sha256']
            or os.environ.get('ESPOCKET_DEVICE_ID') != binding['device_id']
            or os.environ.get('ESPOCKET_DEVICE_GENERATION') != str(binding['generation'])
            or os.getpgrp() != binding['pgid']):
        raise ValueError('candidate token/generation/device/process binding differs')
    ref = binding['review']
    if (not isinstance(ref, dict) or set(ref) != {'path', 'sha256'} or Path(ref['path']).is_symlink()
            or digest(ref['path']) != ref['sha256']):
        raise ValueError('candidate review reference drift')
    review = json.loads(Path(ref['path']).read_text())
    expected = {'kind': 'OFFLINE_CANDIDATE_REHEARSAL' if fixture else 'INDEPENDENT_DEVICE_ENTRY_REVIEW',
                'status': 'PASS', 'package_manifest_sha256': package_sha,
                'policy_sha256': POLICY_SHA256, 'cleanup': 'close-hold-only', 'api_values': [0]}
    if review != expected:
        raise ValueError('candidate independent review/cleanup policy differs')
    obs = binding['observation']
    wanted = {k: binding[k] for k in ('device_id', 'identity', 'generation', 'token_sha256', 'operation_id', 'pgid', 'port')}
    stamp = obs.get('observed_at_epoch') if isinstance(obs, dict) else None
    if (not isinstance(obs, dict) or any(obs.get(k) != v for k, v in wanted.items())
            or type(stamp) not in (int, float) or not 0 <= time.time()-stamp <= 60
            or obs.get('provider') != 'reviewed-passive-inventory' or obs.get('unique_identity_match') is not True):
        raise ValueError('candidate fresh port observation unbound/stale')
    return binding


def _execute(host, args, binding, *, fixture_root=None):
    """Same execution branch in real candidate and fixed subprocess rehearsal."""
    from scripts.agents import device
    fixture = fixture_root is not None
    if fixture:
        if _temporary_fixture(os.environ['ESPOCKET_DEVICE_ROOT']) != fixture_root:
            raise ValueError('fixture Store changed')
    elif not PRODUCTION_ENABLED:
        raise ValueError('production candidate disabled')
    previous = device._BACKUP_PORT_CANDIDATE_ENABLED
    try:
        if fixture:
            device._BACKUP_PORT_CANDIDATE_ENABLED = True
        lease = device.require_managed(binding['port'], device_id=binding['device_id'],
            expected_image=binding['expected_image'], stages=('backup', 'verify'), recovery_allowed=True,
            candidate_observation=binding['observation'])
    finally:
        device._BACKUP_PORT_CANDIDATE_ENABLED = previous
    command = lease.get('command') or {}
    for key, value in {'identity': binding['identity'], 'generation': binding['generation'],
                       'operation_id': binding['operation_id'], 'coordinator_owner': binding['owner'],
                       'coordinator_generation': binding['coordinator_generation']}.items():
        if lease.get(key) != value:
            raise ValueError('managed lease candidate binding differs: '+key)
    if command.get('recovery') is not True or command.get('stage') != binding['stage']:
        raise ValueError('candidate requires exact recovery backup/verify stage')
    # Passive identity and exclusive=True do not prove external ownership. Use
    # the original fail-closed blocker for the *actual* endpoint, after original
    # lease/process fences and before any serial import/constructor/open.
    try:
        blocker = device._port_blocker(binding['port'])
    except Exception as exc:
        raise ValueError('candidate active port ownership unknown') from exc
    if blocker is not None:
        raise ValueError('candidate active port refused: '+str(blocker))
    # An ownership probe can take time; do not reuse an observation that expired
    # while checking it. This also rechecks exact review/package/policy binding.
    _preopen(binding, args.manifest_sha256, fixture=fixture)

    inputs = {'package': str(args.package), 'manifest_sha256': args.manifest_sha256,
              'policy_sha256': POLICY_SHA256, 'candidate_source': {'path': __file__, 'sha256': digest(__file__)},
              'backend_source': {'path': device.__file__, 'sha256': digest(device.__file__)},
              'modules': {name: {'path': mod.__file__, 'sha256': digest(mod.__file__)}
                          for name, mod in vars(host).items()},
              'active_port_admission': {'port': binding['port'], 'provider': 'original device._port_blocker',
                                        'result': 'CLEAR', 'observation_revalidated': True},
              'transport_branch': 'late serial.Serial(port=None)', 'fixture': fixture,
              'real_device_go': False if fixture else True,
              'binding_reference': {'path': str(args.binding), 'sha256': digest(args.binding)},
              'review_reference': binding['review'], 'fresh_observation': binding['observation'],
              'managed_binding': {k: binding[k] for k in ('device_id','generation','operation_id','pgid','owner','coordinator_generation','token_sha256')}}
    if binding['stage'] == 'verify':
        if not args.verify_source or not args.verify_source_sha256:
            raise ValueError('verify reuses a fixed existing backup; no serial read')
        return host.runner.verify_existing(report_path=os.environ['ESPOCKET_DEVICE_REPORT'],
            identity=lease['identity'], source_path=args.verify_source,
            source_sha256=args.verify_source_sha256, input_binding=inputs)
    if args.verify_source or args.verify_source_sha256:
        raise ValueError('backup cannot reuse verify source')
    # First serial import occurs here, after all policy/review/managed fences.
    # No arbitrary module name/path or constructor is accepted by this CLI.
    import serial
    inputs['serial_module_origin'] = getattr(serial, '__file__', None)
    return host.runner.run(report_path=os.environ['ESPOCKET_DEVICE_REPORT'], identity=lease['identity'],
        serial_factory=serial.Serial, endpoint=binding['port'], require_identity=True,
        mode='CANDIDATE_REHEARSAL' if fixture else 'MANAGED_BACKUP_CANDIDATE', device_go=not fixture, input_binding=inputs)


def main(argv=None, *, _proof=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--binding', type=Path)
    parser.add_argument('--verify-source', type=Path)
    parser.add_argument('--verify-source-sha256')
    args = parser.parse_args(argv)
    try:
        fixture_root = None
        if _proof is not None:
            if not isinstance(_proof, tuple) or len(_proof) != 2 or _proof[0] is not _PROOF_NONCE:
                raise ValueError('invalid private fixture proof')
            fixture_root = _temporary_fixture(_proof[1])
        binding = json.loads(args.binding.read_text()) if args.binding else None
        _preopen(binding, args.manifest_sha256, fixture=fixture_root is not None)
        host = fixed_host(args.package, args.manifest_sha256)
        result = host.candidate._execute(host, args, binding, fixture_root=fixture_root)
        return 0 if result['status'] == 'PASS' else 2
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
