#!/usr/bin/env python3
"""Codex Stop adapter: preview the existing planner, then request bounded continuation.

Only the verified Orchestrator binding is affected. SQLite is opened mode=ro;
planner bookkeeping is discarded in an in-memory overlay. The hook dispatches
nothing, invokes no owner CLI, and writes only its separate supervision memo.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

import control
from state import Store, WorkflowError, canonical_json, primary_root


class ReadOnlyProjection:
    """Run the existing policy against a read snapshot without opening writable Store.

    Overlay writes support the planner's own read-after-write bookkeeping, but
    are never SQL, persisted, or used to admit work. They disappear on return.
    """
    check_coordinator = Store.check_coordinator
    check_capacity = Store.check_capacity

    def __init__(self, root):
        self.root = Path(root).resolve()
        # The planner validates immutable record locations and may record an
        # invalidated device receipt while it evaluates a read-only snapshot.
        # Keep those paths rooted in the same runtime directory as Store, but
        # never create files from this projection.
        self.runtime_dir = self.root / '.agent-runtime'
        self.overlay = {}

    @contextmanager
    def transaction(self):
        path = self.root / '.agent-runtime/state.sqlite3'
        if not path.is_file() or path.is_symlink():
            raise ValueError('existing regular execution journal required')
        db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=1)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            yield db
        finally:
            db.rollback()
            db.close()

    def read(self, db, kind, key):
        if (kind, key) in self.overlay:
            return json.loads(canonical_json(self.overlay[kind, key]))
        return Store.read(db, kind, key)

    def rows(self, db, kind):
        rows = {row['id']: json.loads(row['payload']) for row in db.execute(
            'SELECT id,payload FROM objects WHERE kind=?', (kind,))}
        rows.update({key: value for (name, key), value in self.overlay.items() if name == kind})
        return [json.loads(canonical_json(rows[key])) for key in sorted(rows)]

    def put(self, db, kind, key, payload):
        self.overlay[kind, key] = json.loads(canonical_json(payload))

    def save_record(self, db, kind, key, payload):
        """Record planner bookkeeping only in the in-memory overlay.

        ``device.absence_waits`` invalidates stale receipts while planning.
        A real Store writes an immutable record and indexes it in SQLite; a
        read-only projection must expose the same read-after-write behavior
        without touching either persistent surface.
        """
        if not all(part and part.replace('-', '').replace('_', '').isalnum()
                   for part in (kind, key)):
            raise WorkflowError('Record kind/id must be a simple identifier')
        if self.read(db, kind, key):
            raise WorkflowError('Immutable record already exists')
        path = self.runtime_dir / 'records' / kind / (key + '.json')
        content = (canonical_json(payload) + '\n').encode()
        reference = {**payload, 'record_path': str(path),
                     'record_sha256': hashlib.sha256(content).hexdigest()}
        self.put(db, kind, key, reference)
        return reference

    @staticmethod
    def event(db, kind, payload):
        pass  # No event is appended to the execution journal.


def readonly_plan(root, binding, at, event=None):
    store = ReadOnlyProjection(root)
    with store.transaction() as db:
        owner = store.read(db, 'control', 'coordinator')
    if not owner or (owner.get('owner'), owner.get('generation')) != (binding['owner'], binding['generation']):
        return None, '绑定的 owner/generation 已变化；保留现场并核对接管。'
    if event is not None:
        validate_binding(binding)
        if (event.get('hook_event_name') != 'Stop' or
                event.get('session_id') != binding['session_id'] or
                not isinstance(event.get('turn_id'), str) or not event['turn_id'] or
                primary_root(Path(event['cwd'])) != Path(root).resolve()):
            raise ValueError('Stop execution context does not match binding/project/turn')
        # This comes from the current host Stop event, NOT a native observation
        # or completed-turn evidence. Only this disposable projection carries it;
        # recovery failures, retry_at and progress evidence stay unchanged.
        store._stop_turn_context = (binding['owner'], binding['generation'],
                                    binding['session_id'], event['turn_id'])
    if owner.get('stopping'):
        return {'actions': [], 'waiting': [{'reason': 'Coordinator stopping'}], 'can_finish': True}, ''
    plan = control.plan(store, binding['owner'], binding['generation'], binding['session_id'], at=at)
    progress = store.overlay.get(('progress', f"{binding['session_id']}:{binding['generation']}"), {})
    return plan, progress.get('material_evidence', '')


def validate_binding(binding):
    if not isinstance(binding, dict):
        raise ValueError('Stop binding must be an object')
    for key in ('session_id', 'owner'):
        if not isinstance(binding.get(key), str) or not binding[key] or not all(
            c.isalnum() or c in '-_' for c in binding[key]):
            raise ValueError('invalid Stop binding ' + key)
    for key, minimum, maximum in [('generation', 1, 10**9),
                                  ('max_unchanged_continuations', 1, 3),
                                  ('cooldown_seconds', 600, 3600)]:
        if type(binding.get(key)) is not int or not minimum <= binding[key] <= maximum:
            raise ValueError('invalid Stop binding ' + key)


def memo_path(root, binding):
    root = Path(root).resolve()
    path = root / '.agent-runtime/supervision'
    for part in (root / '.agent-runtime', path):
        if part.is_symlink():
            raise ValueError('Stop memo directory must not be a symlink')
    path.mkdir(parents=True, exist_ok=True)
    result = path / f"stop-hook-{binding['session_id']}-{binding['generation']}.json"
    if result.is_symlink():
        raise ValueError('Stop memo must not be a symlink')
    return result


def save_memo(path, payload):
    fd, name = tempfile.mkstemp(prefix='.stop-hook-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def decide(plan, material, previous, binding, event, at):
    # Follow operations do not prove their processes have ended. A device recovery
    # alone cannot keep recursively waking the owner. Other independent actions
    # remain eligible; the existing planner retains pauses and retry boundaries.
    def effective(item):
        if item.get('action') == 'repair_stalled_action':
            return effective(item.get('pending_action', {}))
        return item.get('next_action', item.get('action'))
    actions = [item for item in plan.get('actions', []) if effective(item) not in {
        'wait_retry', 'follow_operation', 'follow_check', 'follow_native', 'follow_pr_ci', 'reconcile_device'}]
    identity = [{key: item[key] for key in ('action', 'ticket', 'claim', 'delivery', 'next_action',
                                          'pr', 'head_sha', 'fault_id') if key in item}
                for item in actions]
    digest = hashlib.sha256(canonical_json([identity, material]).encode()).hexdigest()
    now = control.instant(at)
    same = previous.get('evidence_sha256') == digest
    count = previous.get('unchanged_continuations', 0) if same else 0
    retry = previous.get('retry_not_before') if same else None
    result = {}
    status = 'waiting' if plan.get('waiting') or plan.get('actions') else 'complete'
    duplicate = same and event.get('turn_id') and previous.get('turn_id') == event['turn_id']
    if actions and duplicate and previous.get('status') == 'continued':
        # A second Stop invocation for the same turn is the continuation we
        # already requested. Returning ``block`` again would recursively keep
        # the same turn alive forever when its action is externally blocked
        # (for example, a DNS failure). Preserve the first decision and enter
        # the existing bounded cooldown so the next native wake can retry it.
        retry = retry or (now + timedelta(seconds=binding['cooldown_seconds'])).isoformat()
        status = 'stalled'
        result = {'systemMessage': '同一 Orchestrator 回合的 Stop 续接已重复；已停止递归续接并进入有界退避，保留原动作与证据。'}
    if actions:
        cooling = retry and now < control.instant(retry)
        if cooling or count >= binding['max_unchanged_continuations']:
            if retry and not cooling:
                count = 0
                retry = None
            else:
                retry = retry or (now + timedelta(seconds=binding['cooldown_seconds'])).isoformat()
                status = 'stalled'
                result = {'systemMessage': 'Orchestrator 连续 Stop 续接仍无执行进展；已保存故障证据并进入有界退避，交由 Tech Lead 监督恢复。'}
        if status != 'stalled':
            count += 1
            status = 'continued'
            selected = canonical_json(actions[:3])[:2200]
            result = {'decision': 'block', 'reason':
                      '使用 agent-team-start，以 Orchestrator 身份继续当前已授权工作。'
                      '宿主 Stop 检查发现仍有可执行动作：' + selected +
                      '。先核对现有执行和证据，落实具体动作或记录真实阻塞；'
                      '健康在途工作使用原生等待，不重复派工。不释放未知占用，不扩大权限，'
                      '保留暂停、设备和审批边界。shell exit 0 不能代替任务推进。'}
    record = dict(schema_version=1, session_id=binding['session_id'], generation=binding['generation'],
                  observed_at=at, turn_id=event.get('turn_id'), stop_hook_active=event.get('stop_hook_active'),
                  status=status, evidence_sha256=digest, unchanged_continuations=count,
                  retry_not_before=retry, actions=identity, read_only=True)
    return result, record


def handle(event, root, binding, at=None):
    if not isinstance(event, dict) or not isinstance(binding, dict):
        return {'systemMessage': 'Stop adapter requires object event and binding.'}
    if event.get('hook_event_name') != 'Stop' or event.get('session_id') != binding.get('session_id'):
        return {}
    if event.get('permission_mode') == 'plan':
        return {}
    invocation = None
    observed = {}
    try:
        validate_binding(binding)
        if primary_root(Path(event['cwd'])) != Path(root).resolve():
            return {}
        at = at or datetime.now(timezone.utc).isoformat()
        path = memo_path(root, binding)
        invocation = path.with_name(f"stop-invocation-{binding['session_id']}-{binding['generation']}.json")
        if invocation.is_symlink():
            raise ValueError('Stop invocation memo must not be a symlink')
        observed = dict(schema_version=1, session_id=binding['session_id'],
                        generation=binding['generation'], observed_at=at,
                        turn_id=event.get('turn_id'), status='entered', read_only=True)
        save_memo(invocation, observed)
        if not isinstance(event.get('turn_id'), str) or not event['turn_id']:
            raise ValueError('Stop event requires turn_id')
        plan, material = readonly_plan(root, binding, at, event)
        if plan is None:
            save_memo(invocation, dict(observed, status='binding_changed', decision='allow'))
            return {'systemMessage': material}
        previous = json.loads(path.read_text()) if path.exists() else {}
        if not isinstance(previous, dict):
            raise ValueError('Stop memo must be an object')
        output, record = decide(plan, material, previous, binding, event, at)
        save_memo(path, record)
        save_memo(invocation, dict(observed, status='decided', decision=output.get('decision', 'allow')))
        return output
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, WorkflowError,
            subprocess.SubprocessError) as error:
        if invocation is not None and observed:
            try:
                save_memo(invocation, dict(observed, status='failed', error=str(error)[:500]))
            except OSError:
                pass  # The model-visible error still reports an unavailable memo.
        return {'systemMessage': 'Orchestrator Stop 检查失败，未改变执行现场；需要监督核查：' + str(error)[:500]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binding', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        event = json.load(sys.stdin)
        binding = json.loads(args.binding.read_text())
        root = Path(__file__).resolve().parents[2]
        output = handle(event, root, binding)
    except (OSError, ValueError, TypeError) as error:
        output = {'systemMessage': 'Stop adapter input/configuration error: ' + str(error)[:500]}
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
