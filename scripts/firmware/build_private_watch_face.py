#!/usr/bin/env python3
"""Explicitly compose exactly one trusted, locked watch-face module for local use."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from build_patched_firmware import ROOT, build_prepared, stage
from prepare_patched_component import inventory

SLOT = 'components/shell_circular/.composed_watch_face'
MANIFEST = 'watch-face.json'
SAFE_PATH = re.compile(r'(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*')


def read_json(data):
    def unique(items):
        mapping = dict(items)
        if len(mapping) != len(items):
            raise ValueError('Duplicate manifest or lock field')
        return mapping
    return json.loads(data, object_pairs_hook=unique)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def revision(root):
    return subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()


def validate(root, external, lock_path, workspace):
    if external.is_symlink() or lock_path.is_symlink():
        raise ValueError('Symlink extension root or lock is not allowed')
    external = external.resolve(strict=True)
    if not external.is_dir() or any(p == external or p in external.parents or external in p.parents
                                    for p in (root.resolve(), workspace.resolve())):
        raise ValueError('Extension, core and build trees must be separate')
    lock_bytes = lock_path.read_bytes()
    lock = read_json(lock_bytes)
    if set(lock) != {'schema', 'core_commit', 'extension_commit', 'manifest_sha256'} or lock['schema'] != 1:
        raise ValueError('Unexpected Watch Face lock schema')
    for key, repo in (('core_commit', root), ('extension_commit', external)):
        if not re.fullmatch(r'[0-9a-f]{40}', lock[key]) or revision(repo) != lock[key]:
            raise ValueError(f'Wrong or unlocked {key}')
        scope = ['firmware', 'scripts/firmware'] if repo == root else ['.']
        if subprocess.check_output(['git', '-C', str(repo), 'status', '--porcelain',
                                    '--untracked-files=all', '--', *scope], text=True).strip():
            raise ValueError(f'{key} has uncommitted build inputs')
    files, total = {}, 0
    for path in sorted(external.rglob('*')):
        name = path.relative_to(external).as_posix()
        if not SAFE_PATH.fullmatch(name) or path.is_symlink():
            raise ValueError('Unsafe extension path')
        if path.is_dir():
            continue
        if not path.is_file() or len(files) >= 1024:
            raise ValueError('Unexpected extension inventory or file type')
        total += path.stat().st_size
        if total > 20 * 1024 * 1024:
            raise ValueError('Extension input exceeds the 20 MiB staging budget')
        data = path.read_bytes()
        if len(data) != path.stat().st_size:
            raise ValueError('Extension input changed during validation')
        files[name] = data
    manifest_bytes = files[MANIFEST]
    if sha(manifest_bytes) != lock['manifest_sha256']:
        raise ValueError('Extension manifest does not match lock')
    manifest = read_json(manifest_bytes)
    if set(manifest) != {'kind', 'api', 'version', 'id', 'templates', 'sources', 'verify', 'files'}:
        raise ValueError('Unexpected extension manifest fields')
    if manifest['kind'] != 'watch_face' or type(manifest['api']) is not int or manifest['api'] != 1:
        raise ValueError('Unsupported Watch Face extension API')
    if not re.fullmatch(r'[a-z0-9_]{1,48}', manifest['id']) or not re.fullmatch(r'\d+\.\d+\.\d+', manifest['version']):
        raise ValueError('Invalid extension ID or version')
    tracked = subprocess.check_output(['git', '-C', str(external), 'ls-files', '-z', '--', '.']).decode().split('\0')
    if set(tracked) - {''} != set(files):
        raise ValueError('Extension inventory must match the committed files')
    if manifest['files'] != {name: sha(data) for name, data in files.items() if name != MANIFEST}:
        raise ValueError('Extension inventory/hash mismatch')
    sources = manifest['sources']
    if (not isinstance(sources, list) or not sources or len(sources) != len(set(sources)) or
        any(name not in files or not name.startswith('src/') or not name.endswith('.cpp') for name in sources)):
        raise ValueError('Invalid extension source list')
    templates_name = manifest['templates']
    if not templates_name.startswith('resources/') or not templates_name.endswith('.json'):
        raise ValueError('Invalid extension template path')
    verify_name = manifest['verify']
    if verify_name not in files or not verify_name.startswith('tools/') or not verify_name.endswith('.py'):
        raise ValueError('Invalid extension verifier path')
    templates = read_json(files[templates_name])
    if not isinstance(templates, list) or not templates or len(templates) > 4:
        raise ValueError('Expected 1–4 extension view templates')
    shell = root / 'firmware/components/shell_circular'
    static_faces = read_json((shell / 'resources/watchfaces/inputs.json').read_bytes())['faces']
    base_templates = read_json((shell / 'resources/gui.json').read_bytes())['assets']
    taken = {entry['id'] for entry in base_templates if 'id' in entry}
    taken.update(name for item in static_faces for name in ('watch_' + item['id'], 'watch_' + item['id'] + '_selector'))
    if manifest['id'] in {item['id'] for item in static_faces}:
        raise ValueError('Extension ID collides with a built-in face')
    for item in templates:
        if (item['type'] != 'viewTemplate' or not re.fullmatch(r'[a-z0-9_]{1,64}', item['id']) or item['id'] in taken):
            raise ValueError('Invalid or duplicate extension template ID')
        taken.add(item['id'])
    return lock, lock_bytes, manifest, files


def composer(root, external, lock_path, workspace):
    lock, lock_bytes, manifest, files = validate(root, external, lock_path, workspace)

    def compose(firmware):
        slot = firmware / SLOT
        slot.mkdir()
        for name, data in files.items():
            path = slot / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        if inventory(slot) != {name: sha(data) for name, data in files.items()}:
            raise ValueError('Staged extension inventory changed')
        # The selected module is trusted native source. Run its resource-specific checks
        # only after validating the entire snapshot against the reviewed lock.
        subprocess.run([sys.executable, '-I', '-B', str(slot / manifest['verify']),
                        '--core', str(root)], check=True)
        (slot / 'watch_face_extension_template.json').write_bytes(files[manifest['templates']])
        (slot / 'composition.lock.json').write_bytes(lock_bytes)
        (slot / 'sources.cmake').write_text(
            'set(extension_sources ' + ' '.join(f'"${{extension_dir}}/{name}"' for name in manifest['sources']) + ')\n'
            'set(extension_includes "${extension_dir}/include" "${extension_dir}/src")\n'
            'set(extension_templates "${extension_dir}/watch_face_extension_template.json")\n'
            'set(extension_dependencies espocket_app_effects)\n')
        cmake = slot.parent / 'CMakeLists.txt'
        text = cmake.read_text()
        marker = '# ESPOCKET_EXPLICIT_WATCH_FACE_SLOT'
        if text.count(marker) != 1:
            raise ValueError('Core does not have a unique explicit Watch Face slot')
        cmake.write_text(text.replace(marker, 'set(extension_dir "${CMAKE_CURRENT_LIST_DIR}/.composed_watch_face")\n'
                                      'include("${extension_dir}/sources.cmake")'))
        return {'profile': 'private', 'count': 1, 'redistributable': False,
                'extension_id': manifest['id'], 'extension_version': manifest['version'], **lock}

    return compose


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('workspace', 'sdkconfig', 'managed-components', 'extension-root', 'lock'):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    try:
        compose = composer(ROOT, args.extension_root, args.lock, args.workspace)
        stage(ROOT, args.workspace, args.sdkconfig, managed_components=args.managed_components, compose=compose)
        if not args.prepare_only:
            print(f'Built local private candidate (do not distribute): {build_prepared(args.workspace, "production")}')
    except (ValueError, TypeError, KeyError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Private composition failed: {error}\n')


if __name__ == '__main__':
    main()
