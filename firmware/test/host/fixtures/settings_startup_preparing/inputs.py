"""Reconstruct exact locked sources, then apply the caller's ordered patches.

Only files touched by a patch are copied. Other input bytes remain read-only
references to the independently verified frozen descriptor.
"""
import hashlib
import json
from pathlib import Path
import re


def digest(data):
    return hashlib.sha256(data).hexdigest()


def patch_files(text):
    names = [line[6:] for line in text.splitlines() if line.startswith('+++ b/')]
    for name in names:
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Unsafe patch path')
    return names


def reverse_patch(root, text):
    # Reverse exact unified hunks; never invoke a fuzzy external patch utility.
    lines = text.splitlines(keepends=True)
    cursor = 0
    while cursor < len(lines):
        old = lines[cursor].rstrip('\n')
        new = lines[cursor + 1].rstrip('\n')
        if not (old.startswith('--- a/') or old == '--- /dev/null') or not new.startswith('+++ b/'):
            raise ValueError('Unsupported frozen patch header')
        name = new[6:]
        path = root / name
        original = path.read_text().splitlines(keepends=True)
        result, consumed = [], 0
        cursor += 2
        while cursor < len(lines) and lines[cursor].startswith('@@ '):
            match = re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*\n', lines[cursor])
            if not match:
                raise ValueError('Invalid frozen hunk')
            a, ac, b, bc = map(int, (match[1], match[2] or 1, match[3], match[4] or 1))
            start = max(0, b - 1)
            if start < consumed or start > len(original):
                raise ValueError('Invalid reverse hunk coordinates')
            result.extend(original[consumed:start])
            if max(0, a - 1) != len(result):
                raise ValueError('Reverse output coordinate mismatch')
            consumed = start
            cursor += 1
            removed = added = 0
            while cursor < len(lines) and lines[cursor][:1] in (' ', '+', '-') and not lines[cursor].startswith('--- '):
                kind, content = lines[cursor][0], lines[cursor][1:]
                if kind in (' ', '+'):
                    if consumed >= len(original) or original[consumed] != content:
                        raise ValueError(f'Frozen reverse context mismatch: {name}:{consumed+1}')
                    consumed += 1
                    removed += 1
                if kind in (' ', '-'):
                    result.append(content)
                    added += 1
                cursor += 1
            if (removed, added) != (bc, ac):
                raise ValueError('Reverse hunk length mismatch')
        result.extend(original[consumed:])
        if old == '--- /dev/null':
            if result:
                raise ValueError('Reverse creation did not become empty')
            path.unlink()
        else:
            path.write_text(''.join(result))


def prepare_inputs(repository, descriptor, output, apply_exact_patch):
    frozen = Path(descriptor['base'])
    verified = {str(Path(item['path'])): item['sha256'] for item in descriptor['verified_references']}
    receipts = []
    dependency_lock = repository / 'firmware/dependencies.lock'
    locked = dict(re.findall(r'^  ([^ \n]+):\n    component_hash: ([0-9a-z]+)$', dependency_lock.read_text(), re.M))
    output.mkdir()
    for component in descriptor['components']:
        source = Path(component['path'])
        name = component['name']
        old_manifest = frozen / 'patches' / name / 'manifest.json'
        namespace = name if name == 'lvgl__lvgl' else 'espressif__' + name
        matches = list((repository / 'firmware/patches' / namespace).glob('*/manifest.json'))
        if len(matches) > 1:
            raise ValueError('Ambiguous current manifest: ' + namespace)
        key = namespace.replace('__', '/', 1)
        if (source / '.component_hash').read_text().strip() != locked.get(key):
            raise ValueError('Current dependency lock identity mismatch: ' + name)
        target = output / name
        frozen_files = {}
        for path in source.rglob('*'):
            if path.is_file():
                value = digest(path.read_bytes())
                if verified.get(str(path)) != value:
                    raise ValueError('Unbound dependency source: ' + str(path))
                frozen_files[path.relative_to(source).as_posix()] = value
        if not matches:
            if old_manifest.exists():
                raise ValueError('Removed patch set needs explicit support: ' + name)
            checksums = json.loads((source / 'CHECKSUMS.json').read_text())
            expected = {item['path']: item['hash'] for item in checksums['files']}
            for metadata in ('.component_hash', 'CHECKSUMS.json'):
                expected[metadata] = frozen_files[metadata]
            if frozen_files != expected:
                raise ValueError('Unpatched registry source inventory mismatch: ' + name)
            target.symlink_to(source, target_is_directory=True)
            receipts.append(dict(component=name, mode='verified-unpatched-reference', source_files=frozen_files, patched_files=frozen_files))
            continue
        if not old_manifest.is_file():
            raise ValueError('Missing source reconstruction manifest: ' + name)
        # Old metadata is only a reconstruction recipe. Its output must match
        # every source hash in the caller's current authoritative manifest.
        old = json.loads(old_manifest.read_text())
        current_path = matches[0]
        current = json.loads(current_path.read_text())
        if current['registry_component_hash'] != locked.get(key):
            raise ValueError('Current patch manifest registry identity mismatch: ' + name)
        old_patches, current_patches, touched = [], [], set()
        for manifest, directory, destination in ((old, old_manifest.parent, old_patches), (current, current_path.parent, current_patches)):
            for item in manifest['patches']:
                patch = directory / item['file']
                if digest(patch.read_bytes()) != item['sha256']:
                    raise ValueError('Patch hash mismatch: ' + str(patch))
                destination.append(patch)
                touched.update(patch_files(patch.read_text()))
        # Preserve directory structure; symlink only individual unchanged files.
        target.mkdir()
        for path in sorted(source.rglob('*')):
            relative = path.relative_to(source)
            destination = target / relative
            if path.is_dir():
                destination.mkdir(exist_ok=True)
            elif path.is_file():
                if verified.get(str(path)) != digest(path.read_bytes()):
                    raise ValueError('Unbound dependency source: ' + str(path))
                # The production resource checker requires contained real files.
                # Materialize only Store's small package, never a dependency tree.
                if relative.as_posix() in touched or (name == 'brookesia_app_store' and relative.parts[0] == 'package'):
                    destination.write_bytes(path.read_bytes())
                else:
                    destination.symlink_to(path)
        for patch in reversed(old_patches):
            reverse_patch(target, patch.read_text())
        actual = {p.relative_to(target).as_posix(): digest(p.read_bytes()) for p in target.rglob('*') if p.is_file()}
        if actual != current['source_files']:
            raise ValueError('Current locked source inventory mismatch: ' + name)
        for patch in current_patches:
            apply_exact_patch(target, patch)
        actual = {p.relative_to(target).as_posix(): digest(p.read_bytes()) for p in target.rglob('*') if p.is_file()}
        if 'patched_files' in current and actual != current['patched_files']:
            raise ValueError('Current complete patched inventory mismatch: ' + name)
        receipts.append(dict(component=name, reconstruction_manifest=str(old_manifest),
                             reconstruction_manifest_sha256=digest(old_manifest.read_bytes()),
                             reversed_patches=[dict(path=str(p), sha256=digest(p.read_bytes())) for p in reversed(old_patches)],
                             manifest=str(current_path), manifest_sha256=digest(current_path.read_bytes()),
                             source_files=current['source_files'], patched_files=actual,
                             patches=[dict(path=str(p), sha256=digest(p.read_bytes())) for p in current_patches]))
    return dict(dependencies_lock=str(dependency_lock), dependencies_lock_sha256=digest(dependency_lock.read_bytes()), components=receipts)
