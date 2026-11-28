#!/usr/bin/env python3
"""Materialize exact registry inputs for host checks and production staging.

Includes historical patch fixtures used by regression tests, without adding them
as product dependencies. Uses IDF Component Manager 3.0.3, as in IDF 6.0.1.
"""

import argparse
import json
import tempfile
from pathlib import Path

from idf_component_tools.hash_tools.validate import (
    validate_hash_eq_hashdir, validate_hash_eq_hashfile, validate_hashfile_eq_hashdir,
)
from idf_component_tools.hash_tools.errors import HashNotEqualError
from idf_component_tools.lock.manager import LockManager
from idf_component_tools.manifest.models import SolvedComponent
from idf_component_tools.sources.fetcher import ComponentFetcher
from idf_component_tools.sources.web_service import WebServiceSource

from build_patched_firmware import (
    audio_dependencies, merge_locked_dependencies, patches_for, patch_manifest,
)
from prepare_patched_component import inventory

ROOT = Path(__file__).resolve().parents[2]


def verify_component(existing, component):
    validate_hash_eq_hashfile(str(existing), component.component_hash)
    try:
        validate_hash_eq_hashdir(str(existing), component.component_hash)
    except HashNotEqualError:
        # Modern packages can use CHECKSUMS instead of the legacy directory hash.
        # Compare a fresh official download as well; self-consistent local metadata
        # alone must not allow existing changed sources to pass.
        if not (existing / 'CHECKSUMS.json').is_file():
            raise
        with tempfile.TemporaryDirectory(prefix='espocket-registry-reference-') as directory:
            reference_root = Path(directory) / 'components'
            reference_root.mkdir()
            source = WebServiceSource(registry_url=component.source.registry_url,
                                      system_cache_path=str(Path(directory) / 'cache'))
            reference = component.model_copy(update={'source': source})
            if not ComponentFetcher(reference, reference_root).download():
                raise RuntimeError(f'{component.name} reference was not materialized')
            reference_path = reference_root / component.name.replace('/', '__')
            validate_hash_eq_hashfile(str(reference_path), component.component_hash)
            validate_hashfile_eq_hashdir(str(reference_path))
            validate_hashfile_eq_hashdir(str(existing))
            if inventory(existing) != inventory(reference_path):
                raise ValueError(f'Locked registry reference mismatch: {component.name}')


def main(destination=None):
    # IDF configuration can apply upstream compatibility patches in-place. A
    # separate destination preserves pristine inputs, never repairs that tree or
    # overwrites previous evidence. The default retains strict existing checks.
    if destination is not None:
        destination = Path(destination).resolve()
        if destination.exists():
            raise ValueError('Explicit locked-input destination must be new')
    solution = LockManager(ROOT / 'firmware/dependencies.lock').load()
    registry_components = {item.name: item for item in solution.dependencies
                           if item.source.type == 'service'}
    identities = {name: {'version': str(item.version), 'component_hash': item.component_hash}
                  for name, item in registry_components.items()}
    identities = merge_locked_dependencies(identities, audio_dependencies(ROOT))
    manifests = {}
    fixtures = (*patches_for(ROOT, 'production'), ('espressif__brookesia_app_settings', '0.8.3'))
    for component, version in fixtures:
        manifest = json.loads(patch_manifest(ROOT, component, version, 'production').read_text())
        if manifest['component'] != component or manifest['upstream_version'] != version:
            raise ValueError('Unexpected patch fixture identity')
        name = component.replace('__', '/', 1)
        identities = merge_locked_dependencies(identities, {
            name: {'version': version, 'component_hash': manifest['registry_component_hash']},
        })
        manifests[name] = manifest
    if destination is None:
        destination = ROOT / 'firmware/managed_components'
    for name, identity in sorted(identities.items()):
        if not identity['component_hash']:
            raise ValueError(f'Missing registry hash: {name}')
        component = registry_components.get(name) or SolvedComponent.fromdict({name: {
            **identity, 'source': {'type': 'service', 'registry_url': 'https://components.espressif.com'},
        }})
        existing = destination / name.replace('/', '__')
        if not existing.exists():
            destination.mkdir(parents=True, exist_ok=True)
            if not ComponentFetcher(component, destination).download():
                raise RuntimeError(f'{name} dependency was not materialized')
        if name in manifests and inventory(existing) != manifests[name]['source_files']:
            raise ValueError(f'Locked source inventory/hash mismatch: {name}')
        verify_component(existing, component)
        print(f'Locked input ready: {component.name} {component.version}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', type=Path,
                        help='new pristine registry input directory, separate from IDF configuration')
    args = parser.parse_args()
    main(args.destination)
    if args.destination is None:
        # Explicit --destination remains the pristine registry/staging operation.
        # The default host setup also prepares its declared crypto test inputs.
        from prepare_host_crypto_dependencies import prepare
        prepare(ROOT)
        # Lifecycle checks use the same exact registry bytes; they compile their
        # own task-local native libraries and never install dependencies in checks.
        import runpy
        native_inputs = runpy.run_path(str(
            ROOT / 'firmware/test/host/fixtures/real_owner_lifecycle/input_preparation.py'))
        native_inputs['verify_inputs'](ROOT)
        print('Locked real-owner lifecycle inputs ready')
