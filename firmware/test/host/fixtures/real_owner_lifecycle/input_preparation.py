"""Read-only locked native inputs; fetching belongs to prepare_host_dependencies."""
import hashlib
import json
from pathlib import Path


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_inputs(root):
    root = Path(root)
    fixture = root / 'firmware/test/host/fixtures/real_owner_lifecycle'
    lock = json.loads((fixture / 'inputs.lock.json').read_text())
    if lock['dependencies_lock_sha256'] != sha256(root / 'firmware/dependencies.lock'):
        raise ValueError('Lifecycle input declaration differs from firmware/dependencies.lock')
    components = root / 'firmware/managed_components'
    for name, identity in lock['components'].items():
        source = components / name
        try:
            if source.is_symlink() or sha256(source / 'CHECKSUMS.json') != identity['checksums_sha256']:
                raise ValueError('Checksum manifest changed')
            if (source / '.component_hash').read_text().strip() != identity['component_hash']:
                raise ValueError('Registry component identity changed')
            checksum = json.loads((source / 'CHECKSUMS.json').read_text())
            expected = {item['path']: item['hash'] for item in checksum['files']}
            expected['CHECKSUMS.json'] = identity['checksums_sha256']
            expected['.component_hash'] = sha256(source / '.component_hash')
            actual = {}
            for path in source.rglob('*'):
                if path.is_symlink():
                    raise ValueError('Redirected dependency input')
                if path.is_file():
                    actual[path.relative_to(source).as_posix()] = sha256(path)
            if actual != expected:
                raise ValueError('Missing, changed or extra native dependency bytes')
        except (OSError, ValueError, KeyError) as error:
            raise RuntimeError(f'Locked lifecycle inputs not ready: {name}: {error}. '
                               'Run python3 scripts/firmware/prepare_host_dependencies.py') from error
    return components
