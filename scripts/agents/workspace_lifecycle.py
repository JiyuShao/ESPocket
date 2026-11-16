#!/usr/bin/env python3
"""Read-only inventory and owner-fenced retries of existing terminal cleanup.

This is an adapter to the existing journal/storage contract, not a scheduler.
Unregistered legacy directories, branches and managed worktrees are inventory only.
"""
from datetime import datetime, timezone
from functools import lru_cache
import argparse
import hashlib
import os
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

from state import Store, WorkflowError, new_id, now, primary_root
import storage

MAX_BATCH = 8
MAX_SNAPSHOT_ENTRIES = 4096
PROTECTION_MAX_AGE_SECONDS = 600


def _objects(db):
    return [(row[0], row[1], json.loads(row[2])) for row in
            db.execute('SELECT kind,id,payload FROM objects ORDER BY kind,id')]


@lru_cache(maxsize=16384)
def _resolved(value):
    return Path(value).resolve()


def _paths(value, prefix=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _paths(child, (*prefix, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _paths(child, (*prefix, str(index)))
    elif isinstance(value, str) and value.startswith('/'):
        yield prefix, _resolved(value)


def _overlaps(left, right):
    return left == right or left in right.parents or right in left.parents


def worktrees(root):
    raw = subprocess.check_output(['git', '-C', str(root), 'worktree', 'list',
                                   '--porcelain', '-z'])
    entries, current = [], {}
    for field in raw.decode('utf-8', 'surrogateescape').split('\0'):
        if not field:
            if current:
                entries.append(current)
                current = {}
            continue
        key, _, value = field.partition(' ')
        current[key] = value or True
    if current:
        entries.append(current)
    return entries


def inventory(root):
    """Never constructs Store (its constructor creates/writes SQLite)."""
    root = primary_root(root)
    runtime = root / '.agent-runtime'
    db_path = runtime / 'state.sqlite3'
    if not db_path.is_file():
        raise WorkflowError('Existing execution journal required; do not initialize another runtime')
    with closing(sqlite3.connect(db_path.as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        objects = _objects(db)
    operations = [item for kind, _, item in objects if kind == 'operation']
    registered = {item['rebuildable_snapshot']['path']: item for item in operations
                  if item.get('rebuildable_snapshot')}
    directory = runtime / 'snapshots'
    paths, truncated = [], False
    if directory.is_symlink():
        raise WorkflowError('Snapshot parent is a symlink')
    if directory.exists():
        for path in directory.iterdir():
            if len(paths) == MAX_SNAPSHOT_ENTRIES:
                truncated = True
                break
            paths.append(str(path))
    trees = worktrees(root)
    retry = [{'operation_id': item['id'], 'path': path,
              'last_cleanup': item.get('storage_cleanup')}
             for path, item in registered.items()
             if item.get('status') == 'released' and Path(path).exists()]
    return {'schema_version': 1, 'observed_at': now(), 'root': str(root),
            'filesystem_free_bytes': shutil.disk_usage(runtime).free,
            'registered_snapshot_count': len(registered), 'terminal_retry_count': len(retry),
            'terminal_retries': retry,
            'unregistered_snapshot_paths': sorted(set(paths) - registered.keys()),
            'snapshot_inventory_truncated': truncated,
            'worktree_registration_count': len(trees),
            'prunable_registration_count': sum('prunable' in item for item in trees),
            'prunable_is_not_deletion_authority': True,
            'worktrees': trees}


def _validate_protection(protection, owner, generation):
    if (protection.get('schema_version') != 1 or protection.get('owner') != owner
            or protection.get('generation') != generation or not protection.get('reason')):
        raise WorkflowError('Fresh owner/generation successor protection manifest required')
    try:
        observed = datetime.fromisoformat(protection['observed_at'].replace('Z', '+00:00'))
        age = (datetime.now(timezone.utc) - observed).total_seconds()
    except (KeyError, ValueError, TypeError):
        raise WorkflowError('Invalid protection observation time') from None
    if age < 0 or age > PROTECTION_MAX_AGE_SECONDS:
        raise WorkflowError('Successor/native protection observation is stale or in the future')
    pins = protection.get('protected_paths')
    if not isinstance(pins, list):
        raise WorkflowError('Explicit protected_paths required, including an empty list if reconciled')
    for pin in pins:
        if (not isinstance(pin, dict) or not isinstance(pin.get('path'), str)
                or not Path(pin['path']).is_absolute() or not pin.get('reason')):
            raise WorkflowError('Every successor pin needs an absolute path and reason')
    return pins


def _protection_reasons(objects, operation, pins):
    path = Path(operation['rebuildable_snapshot']['path']).resolve()
    reasons = ['successor: ' + pin['reason'] for pin in pins
               if _overlaps(path, Path(pin['path']).resolve())]
    check_id = operation['rebuildable_snapshot']['check_id']
    for kind, key, item in objects:
        if kind in {'claim', 'operation'} and item.get('status') == 'released':
            continue
        if kind == 'workspace-cleanup':
            # Immutable cleanup receipts are provenance, never live inputs.
            continue
        for field, referenced in _paths(item):
            # Own completed check's directory names are provenance. Its logs,
            # artifacts and any successor's references still pin the source.
            if kind == 'check' and key == check_id and item.get('status') in {'passed', 'failed'} and not item.get('cleanup_unknown') and field in {
                    ('snapshot_worktree',), ('source_worktree',)}:
                continue
            live_owner = kind in {'claim', 'operation'} and item.get('status') != 'released'
            if (referenced == path or path in referenced.parents
                    or (live_owner and referenced in path.parents)):
                reasons.append(kind + '/' + key + ':' + '.'.join(field))
    return sorted(set(reasons))


def _locked_dependencies(store, operation):
    """Recover only fixed-commit locked inputs missed by old registrations."""
    owned = operation['rebuildable_snapshot']
    path = Path(owned['path'])
    parent = store.runtime_dir / 'snapshots'
    if (path.parent != parent or path.name != owned['check_id']
            or parent.is_symlink() or path.is_symlink()):
        raise WorkflowError('Legacy snapshot ownership/path mismatch')
    raw = subprocess.check_output(['git', '-C', str(store.root), 'show',
        owned['commit'] + ':scripts/agents/ignored-dependencies.lock.json'], timeout=10)
    lock = json.loads(raw)
    result = []
    registered = {item['path'] for item in owned.get('ignored_dependencies', [])}
    for relative in ('firmware/managed_components', 'firmware/components/gen_bmgr_codes'):
        target = path / relative
        if relative in registered or not target.exists():
            continue
        if any((path / Path(*Path(relative).parts[:i])).is_symlink()
               for i in range(1, len(Path(relative).parts) + 1)):
            raise WorkflowError('Symlink in legacy dependency')
        expected = lock.get(relative)
        if not isinstance(expected, dict) or not isinstance(expected.get('files'), list):
            raise WorkflowError('Fixed-commit dependency lock entry missing')
        pending, files, count, total = [target], [], 0, 0
        while pending:
            entry = pending.pop()
            count += 1
            if count > 100000 or entry.is_symlink():
                raise WorkflowError('Legacy dependency inventory unsafe or too large')
            if entry.is_dir():
                with os.scandir(entry) as children:
                    for child in children:
                        if count + len(pending) >= 100000:
                            raise WorkflowError('Legacy dependency inventory too large')
                        pending.append(Path(child.path))
            elif entry.is_file():
                size = entry.stat().st_size
                total += size
                if total > 2 * 1024 ** 3:
                    raise WorkflowError('Legacy dependency exceeds bounded hash budget')
                digest = hashlib.sha256()
                with entry.open('rb') as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                        digest.update(chunk)
                files.append([entry.relative_to(target).as_posix(), digest.hexdigest(), size])
            else:
                raise WorkflowError('Unknown legacy dependency entry')
        files.sort()
        manifest = hashlib.sha256()
        for name, digest, _ in files:
            manifest.update(name.encode()); manifest.update(b'\0')
            manifest.update(digest.encode()); manifest.update(b'\0')
        if files != expected['files'] or manifest.hexdigest() != expected.get('manifest_sha256'):
            raise WorkflowError('Legacy dependency differs from fixed lock; preserve contents')
        result.append({'path': relative, 'files': len(files), 'bytes': total,
                       'manifest_sha256': manifest.hexdigest(),
                       'adopted_from_commit': owned['commit'],
                       'lock_sha256': hashlib.sha256(raw).hexdigest()})
    return result


def _legacy_operation(store, db, check_id, objects):
    check = store.read(db, 'check', check_id)
    if (not check or check.get('status') not in {'passed', 'failed'}
            or check.get('cleanup_unknown') is not False):
        raise WorkflowError('Historical check must have a known terminal outcome')
    record = Path(check['record_path'])
    if hashlib.sha256(record.read_bytes()).hexdigest() != check['record_sha256']:
        raise WorkflowError('Historical check evidence hash mismatch')
    matches = [item for kind, _, item in objects if kind == 'operation'
               and isinstance(item.get('result'), dict) and item['result'].get('check_id') == check_id]
    if len(matches) != 1 or matches[0].get('status') != 'released' or matches[0].get('rebuildable_snapshot'):
        raise WorkflowError('Historical check needs one released, previously unregistered operation')
    expected = store.runtime_dir / 'snapshots' / check_id
    if check.get('snapshot_worktree') != str(expected) or '/' in check_id or not check.get('commit'):
        raise WorkflowError('Historical check snapshot identity mismatch')
    for result in check.get('results', []):
        log = Path(result['log_path'])
        if expected == log or expected in log.parents:
            raise WorkflowError('Historical evidence must be durably outside source snapshot')
        if hashlib.sha256(log.read_bytes()).hexdigest() != result['log_sha256']:
            raise WorkflowError('Historical check log hash mismatch')
    # This recovery view is never written back into the original operation.
    return {**matches[0], '_legacy_check': check_id,
            'rebuildable_snapshot': {'path': str(expected), 'check_id': check_id,
                                    'commit': check['commit']}}


def reclaim(store, owner, generation, operation_ids, protection, *, adopt_locked_dependencies=False, legacy_check_ids=()):
    """One bounded owner-only retry; no new claim, force, archive or cache rules.

    Caller must first reconcile actual native processes and successor references.
    Existing cleanup rechecks HEAD/status, owned dependency hashes and ps/lsof.
    """
    _resolved.cache_clear()
    if (not (operation_ids or legacy_check_ids) or len(operation_ids) + len(legacy_check_ids) > MAX_BATCH
            or len(set(operation_ids)) != len(operation_ids)
            or len(set(legacy_check_ids)) != len(legacy_check_ids)):
        raise WorkflowError('Select 1..8 distinct terminal operation IDs')
    pins = _validate_protection(protection, owner, generation)
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        objects = _objects(db)
        selected = []
        for key in operation_ids:
            item = store.read(db, 'operation', key)
            if not item or item.get('status') != 'released' or not item.get('rebuildable_snapshot'):
                raise WorkflowError('Only registered released snapshot operations may be retried: ' + key)
            selected.append(item)
        selected.extend(_legacy_operation(store, db, key, objects) for key in legacy_check_ids)
        if len({item['id'] for item in selected}) != len(selected):
            raise WorkflowError('Duplicate operation selected through recovery')
        adopted = {}
        if adopt_locked_dependencies:
            for item in selected:
                if not _protection_reasons(objects, item, pins):
                    adopted[item['id']] = _locked_dependencies(store, item)
        # Commit a write-ahead receipt before filesystem effects. A crash or DB
        # rollback cannot make a partially executed destructive batch invisible.
        attempt_id = new_id('workspace-cleanup')
        record_dir = store.runtime_dir / 'records' / 'workspace-cleanup-intent'
        record_dir.mkdir(parents=True, exist_ok=True)
        intent_path = record_dir / (attempt_id + '.json')
        intent = {'id': attempt_id, 'owner': owner, 'generation': generation,
                  'observed_at': now(), 'operation_ids': operation_ids, 'legacy_check_ids': list(legacy_check_ids), 'protection': protection,
                  'adopted_locked_dependencies': adopted}
        with intent_path.open('x') as stream:
            json.dump(intent, stream, ensure_ascii=False, sort_keys=True)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        _validate_protection(protection, owner, generation)
        results = []
        for operation in selected:
            reasons = _protection_reasons(objects, operation, pins)
            if reasons:
                result = {'path': operation['rebuildable_snapshot']['path'],
                          'status': 'protected', 'reasons': reasons}
            else:
                copies = adopted.get(operation['id'], [])
                if copies:
                    owned = operation['rebuildable_snapshot']
                    owned['ignored_dependencies'] = owned.get('ignored_dependencies', []) + copies
                result = storage.cleanup_snapshot(store, operation, db)
                # Keep the previous observation in the immutable new receipt;
                # reuse the established accounting field, not a second runtime.
                previous = operation.get('storage_cleanup')
                operation['storage_cleanup'] = result
                if not operation.get('_legacy_check'):
                    store.put(db, 'operation', operation['id'], operation)
                result = {**result, 'previous_cleanup': previous,
                          'adopted_locked_dependencies': copies,
                          'legacy_check': operation.get('_legacy_check')}
            results.append({'operation_id': operation['id'], **result})
        return store.save_record(db, 'workspace-cleanup', attempt_id,
            {'id': attempt_id, 'owner': owner, 'generation': generation,
             'completed_at': now(), 'intent_path': str(intent_path), 'results': results,
             'runtime_loaded_from': str(Path(__file__).resolve()),
             'runtime_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             'runtime_commit': subprocess.check_output(['git', '-C', str(Path(__file__).parent),
                 'rev-parse', 'HEAD'], text=True).strip()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    subs = parser.add_subparsers(dest='command', required=True)
    subs.add_parser('inventory', help='Read-only Git/SQLite inventory; no recursive cache scan')
    retry = subs.add_parser('reclaim', help='Owner-only bounded terminal retry through existing storage guard')
    retry.add_argument('--adopt-locked-dependencies', action='store_true')
    retry.add_argument('--owner', required=True)
    retry.add_argument('--generation', type=int, required=True)
    retry.add_argument('--operation', action='append', default=[])
    retry.add_argument('--legacy-check', action='append', default=[])
    retry.add_argument('--protection-file', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'inventory':
            result = inventory(args.root)
        else:
            # Read and validate before Store can initialize anything.
            inventory(args.root)
            protection = json.loads(args.protection_file.read_text())
            result = reclaim(Store(args.root), args.owner, args.generation, args.operation, protection,
                             adopt_locked_dependencies=args.adopt_locked_dependencies,
                             legacy_check_ids=args.legacy_check)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (WorkflowError, OSError, ValueError, sqlite3.Error, subprocess.SubprocessError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
