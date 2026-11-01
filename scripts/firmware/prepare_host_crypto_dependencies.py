#!/usr/bin/env python3
"""Prepare pinned, host-only Core crypto inputs for prepare_host_dependencies.

The normal host checks only call verify_prepared: they never fetch or install.
The versioned file inventories bind both pristine crypto and npm runtime bytes.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
LOCK = 'scripts/firmware/host-crypto-dependencies.lock.json'
PREPARE = 'python3 scripts/firmware/prepare_host_dependencies.py'


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_lock(root=ROOT):
    lock = json.loads((root / LOCK).read_text())
    if lock.get('schema') != 1:
        raise ValueError('Unsupported host crypto dependency lock schema')
    return lock


def cache_path(root=ROOT):
    return root / 'firmware/build/host-crypto'


def verify_files(directory, expected, *, npm=False):
    """Reject absent, changed, extra or redirected executable dependency bytes."""
    actual = {}
    for path in directory.rglob('*'):
        name = path.relative_to(directory).as_posix()
        if path.is_symlink():
            if npm and name.startswith('.bin/'):
                continue  # CLI links are never used by this test.
            raise ValueError(f'Host crypto input symlink is not allowed: {name}')
        if path.is_file() and not (npm and name == '.package-lock.json'):
            actual[name] = sha256(path)
    if actual != expected:
        missing = sorted(expected.keys() - actual.keys())
        extra = sorted(actual.keys() - expected.keys())
        changed = sorted(name for name in expected.keys() & actual.keys()
                         if expected[name] != actual[name])
        raise ValueError(f'Host crypto input inventory mismatch in {directory}: '
                         f'missing={missing[:3]} extra={extra[:3]} changed={changed[:3]}')


def verify_packager(directory, lock, root):
    pinned = lock['packager']
    if pinned.get('npm_omit') != ['optional']:
        raise ValueError('Host packager preparation must omit only optional dependencies')
    source = root / 'firmware/runtime_apps/hello'
    for name, field in [('package.json', 'package_json_sha256'),
                        ('package-lock.json', 'package_lock_sha256')]:
        if sha256(source / name) != pinned[field] or sha256(directory / name) != pinned[field]:
            raise ValueError(f'Host packager {name} differs from the declared input')
    npm_lock = json.loads((directory / 'package-lock.json').read_text())
    item = npm_lock['packages']['node_modules/@brookesia/packager']
    module = directory / 'node_modules/@brookesia/packager'
    identity = json.loads((module / 'package.json').read_text())
    if (item['version'] != pinned['version'] or item['integrity'] != pinned['integrity']
            or identity['version'] != pinned['version']
            or sha256(module / 'dist/index.mjs') != pinned['module_sha256']):
        raise ValueError('Host packager identity/integrity mismatch')
    verify_files(directory / 'node_modules', pinned['installed_files'], npm=True)


def verify_prepared(root=ROOT):
    """Read-only preflight used by tests; never skips, repairs or downloads."""
    root = Path(root)
    destination = cache_path(root)
    try:
        lock = load_lock(root)
        prepared = json.loads((destination / 'prepared.json').read_text())
        if prepared != {'schema': 1, 'lock_sha256': sha256(root / LOCK)}:
            raise ValueError('Prepared host crypto cache identity mismatch')
        verify_files(destination / 'mbedtls', lock['crypto']['files'])
        verify_packager(destination / 'packager', lock, root)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RuntimeError(f'Host crypto inputs are missing or changed: {error}. '
                           f'Run `{PREPARE}` (remove only the invalid host-crypto cache '
                           'after inspecting local changes).') from error
    return destination


def _copy_sdk(source, destination, pinned):
    # Local SDKs are only a transport: all copied bytes must match the fixed lock.
    # Ignore unrelated SDK metadata/ignored files; none enter the host cache.
    for name, digest in pinned['files'].items():
        path = source / name
        if path.is_symlink() or sha256(path) != digest:
            raise ValueError(f'Pinned SDK crypto source mismatch: {name}')
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)


def _download_crypto(destination, pinned):
    # Never extract archive names: copy only explicitly locked regular members.
    with tempfile.TemporaryFile() as archive_file:
        with urllib.request.urlopen(pinned['archive_url'], timeout=60) as response:
            shutil.copyfileobj(response, archive_file)
        archive_file.seek(0)
        with tarfile.open(fileobj=archive_file, mode='r:gz') as archive:
            members = archive.getmembers()
            prefix = members[0].name.split('/')[0] + '/'
            by_name = {member.name: member for member in members}
            for name in pinned['files']:
                member = by_name.get(prefix + name)
                if member is None or not member.isfile():
                    raise ValueError(f'Pinned crypto archive missing regular file: {name}')
                stream = archive.extractfile(member)
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with stream, target.open('wb') as output:
                    shutil.copyfileobj(stream, output)


def prepare(root=ROOT, sdk_source=None):
    root = Path(root)
    destination = cache_path(root)
    if destination.exists():
        verify_prepared(root)
        print(f'Locked host crypto inputs ready: {destination}')
        return destination
    lock = load_lock(root)
    for tool in ('npm', 'node'):
        if shutil.which(tool) is None:
            raise RuntimeError(f'{tool} is required for {PREPARE}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='host-crypto-prepare-', dir=destination.parent) as directory:
        stage = Path(directory) / 'inputs'
        stage.mkdir()
        source = Path(sdk_source) if sdk_source else None
        if source is None and os.environ.get('IDF_PATH'):
            source = Path(os.environ['IDF_PATH']) / 'components/mbedtls/mbedtls'
        if source is None:
            conventional = Path.home() / '.espressif/v6.0.1/esp-idf/components/mbedtls/mbedtls'
            source = conventional if conventional.is_dir() else None
        if source is not None:
            _copy_sdk(source, stage / 'mbedtls', lock['crypto'])
        else:
            _download_crypto(stage / 'mbedtls', lock['crypto'])
        verify_files(stage / 'mbedtls', lock['crypto']['files'])
        packager = stage / 'packager'
        packager.mkdir()
        for name, field in [('package.json', 'package_json_sha256'),
                            ('package-lock.json', 'package_lock_sha256')]:
            original = root / 'firmware/runtime_apps/hello' / name
            if sha256(original) != lock['packager'][field]:
                raise ValueError(f'Host packager source drift: {name}')
            shutil.copyfile(original, packager / name)
        subprocess.run(['npm', 'ci', '--prefix', str(packager), '--omit=optional', '--ignore-scripts',
                        '--no-audit', '--no-fund', '--fetch-retries=0', '--fetch-timeout=30000'],
                       check=True, timeout=300)
        verify_packager(packager, lock, root)
        (stage / 'prepared.json').write_text(json.dumps({
            'schema': 1, 'lock_sha256': sha256(root / LOCK)}, indent=2) + '\n')
        stage.rename(destination)
    verify_prepared(root)
    print(f'Locked host crypto inputs ready: {destination}')
    return destination
