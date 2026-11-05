"""Filesystem admission and narrowly owned, reproducible check snapshot cleanup.

Declared disk is a future peak reservation, never evidence that released bytes
have disappeared. Filesystem free space includes retained caches and archives.
"""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess


MIB = 1024 * 1024


def admission(runtime_dir, reserved_mb, requested_mb, extra_mb=0):
    free = shutil.disk_usage(runtime_dir).free
    required = (reserved_mb + requested_mb + extra_mb) * MIB
    return {'filesystem_free_bytes': free, 'outstanding_peak_bytes': reserved_mb * MIB,
            'next_peak_bytes': requested_mb * MIB, 'extra_peak_bytes': extra_mb * MIB, 'required_free_bytes': required,
            'admitted': free >= required}


def allocated_bytes(root, max_entries=100000):
    """Stat-only bounded inventory; do not follow links or duplicate hardlinks."""
    seen, total, count = set(), 0, 0
    pending = [Path(root)]
    while pending:
        path = pending.pop()
        stat = path.lstat()
        count += 1
        if count > max_entries:
            return None
        identity = (stat.st_dev, stat.st_ino)
        if identity in seen:
            continue
        seen.add(identity)
        total += getattr(stat, 'st_blocks', 0) * 512
        if path.is_dir() and not path.is_symlink():
            with os.scandir(path) as entries:
                for entry in entries:
                    if count + len(pending) >= max_entries:
                        return None
                    pending.append(Path(entry.path))
    return total


def cleanup_snapshot(store, operation, db=None):
    """Only remove an explicitly owned terminal detached Git source copy.

    Unknown ignored files (including final outputs), modified source, untracked
    evidence, active/unknown operations and legacy unregistered paths stay put.
    No recursive generic cache deletion or archival is performed.
    """
    owned = operation.get('rebuildable_snapshot')
    if not owned or operation.get('status') != 'released':
        return None
    path = Path(owned['path'])
    result = {'path': str(path), 'status': 'retained', 'retained_bytes': None,
              'inventory_basis': 'st_blocks allocation; shared extents are not attributed'}
    try:
        parent = store.runtime_dir / 'snapshots'
        if parent.is_symlink() or path.is_symlink() or path.parent != parent or path.name != owned['check_id']:
            raise ValueError('Snapshot ownership/path mismatch')
        if not path.exists():
            return {**result, 'status': 'absent', 'retained_bytes': 0}
        if db is None:
            raise ValueError('Transactional ownership inspection required')
        for kind in ('claim', 'operation'):
            for item in store.rows(db, kind):
                if item.get('id') == operation['id'] or item.get('status') == 'released':
                    continue
                other = item.get('worktree') or item.get('rebuildable_snapshot', {}).get('path')
                if other:
                    other = Path(other).resolve()
                    actual = path.resolve()
                    if other == actual or other in actual.parents or actual in other.parents:
                        raise ValueError('Snapshot overlaps an active or unknown owner')
        result['retained_bytes'] = allocated_bytes(path)
        def git(*args):
            return subprocess.check_output(['git', '-C', str(path), *args], text=True,
                                           stderr=subprocess.PIPE).strip()
        if Path(git('rev-parse', '--show-toplevel')).resolve() != path.resolve():
            raise ValueError('Not a snapshot worktree root')
        common = git('rev-parse', '--path-format=absolute', '--git-common-dir')
        expected = subprocess.check_output(['git', '-C', str(store.root), 'rev-parse',
                    '--path-format=absolute', '--git-common-dir'], text=True).strip()
        if Path(common).resolve() != Path(expected).resolve():
            raise ValueError('Snapshot repository mismatch')
        if git('rev-parse', 'HEAD') != owned['commit'] or git('branch', '--show-current'):
            raise ValueError('Snapshot identity changed')
        if Path(git('rev-parse', '--absolute-git-dir')).joinpath('locked').exists():
            raise ValueError('Snapshot worktree is locked')
        copies = owned.get('ignored_dependencies', [])
        allowed = {'firmware/managed_components', 'firmware/components/gen_bmgr_codes'}
        copy_paths, retained_copies = [], []
        for copy in copies:
            try:
                relative = copy['path']
                if relative not in allowed:
                    raise ValueError('Unrecognized dependency copy')
                target = path / relative
                if any((path / Path(*Path(relative).parts[:index])).is_symlink()
                       for index in range(1, len(Path(relative).parts) + 1)):
                    raise ValueError('Symlink in dependency path')
                manifest = hashlib.sha256()
                count = 0
                # Bound the scan before hashing; never inspect a whole SDK/cache.
                pending, files, logical_bytes = [target], [], 0
                while pending:
                    entry = pending.pop()
                    count += 1
                    if count > 100000 or entry.is_symlink():
                        raise ValueError('Dependency copy inventory unsafe or too large')
                    if entry.is_dir():
                        with os.scandir(entry) as children:
                            for child in children:
                                if count + len(pending) >= 100000:
                                    raise ValueError('Dependency copy inventory too large')
                                pending.append(Path(child.path))
                    elif entry.is_file():
                        logical_bytes += entry.stat().st_size
                        files.append(entry)
                    else:
                        raise ValueError('Unknown dependency entry')
                if logical_bytes != copy['bytes']:
                    raise ValueError('Dependency copy size changed')
                for entry in sorted(files):
                    digest = hashlib.sha256()
                    with entry.open('rb') as stream:
                        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                            digest.update(chunk)
                    manifest.update(entry.relative_to(target).as_posix().encode())
                    manifest.update(b'\0'); manifest.update(digest.hexdigest().encode()); manifest.update(b'\0')
                if len(files) != copy['files'] or manifest.hexdigest() != copy['manifest_sha256']:
                    raise ValueError('Dependency copy changed; preserve possible final output')
                copy_paths.append(target)
            except (OSError, ValueError, KeyError, TypeError) as error:
                retained_copies.append({"path": copy.get("path"), "reason": str(error)})
        # NUL output handles spaces/newlines without interpreting filenames.
        entries = git('status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignored=matching')
        permitted = {str(target.relative_to(path)) + '/' for target in copy_paths}
        preserve_snapshot = bool(retained_copies) or any(entry and (not entry.startswith('!! ') or entry[3:] not in permitted)
                                for entry in entries.split('\0'))
        if preserve_snapshot and not copy_paths:
            raise ValueError('Snapshot has modified, untracked or unknown ignored content; ' + str(retained_copies))
        # A successful leader exit can leave an escaped background child.
        # Inspect actual open files/cwd immediately before deletion. Missing or
        # denied inspection is uncertainty, never proof of idleness.
        probe = subprocess.run(['ps', '-axo', 'pid=,command='], text=True,
                               capture_output=True, timeout=10)
        if probe.returncode or probe.stderr or not probe.stdout.strip():
            raise ValueError('Process inspection unavailable')
        opened = subprocess.run(['lsof', '-nP', '-a', '+D', str(path)], text=True,
                                capture_output=True, timeout=15)
        if opened.returncode != 1 or opened.stdout.strip() or opened.stderr.strip():
            raise ValueError('Snapshot is in use or open-file inspection unavailable')
        free_before = shutil.disk_usage(store.runtime_dir).free
        removed_copies = []
        for target in copy_paths:
            shutil.rmtree(target)
            removed_copies.append(str(target.relative_to(path)))
        if preserve_snapshot:
            free_after = shutil.disk_usage(store.runtime_dir).free
            return {**result, 'removed_copies': removed_copies, 'retained_copies': retained_copies,
                    'retained_bytes': allocated_bytes(path),
                    'reason': 'Snapshot source and unknown/final content retained; verified copies removed',
                    'filesystem_free_before_bytes': free_before, 'filesystem_free_after_bytes': free_after,
                    'filesystem_free_delta_bytes': free_after - free_before}

        # Git removal without --force provides a second dirty/locked check.
        subprocess.run(['git', '-C', str(store.root), 'worktree', 'remove', str(path)],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        free_after = shutil.disk_usage(store.runtime_dir).free
        return {**result, 'status': 'removed', 'removed_copies': removed_copies,
                'removed_allocated_bytes': result['retained_bytes'],
                'filesystem_free_before_bytes': free_before, 'filesystem_free_after_bytes': free_after,
                'filesystem_free_delta_bytes': free_after - free_before, 'retained_bytes': 0}
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        if path.exists() and not path.is_symlink():
            try:
                result['retained_bytes'] = allocated_bytes(path)
            except OSError:
                result['retained_bytes'] = None
        return {**result, 'reason': str(error)}
