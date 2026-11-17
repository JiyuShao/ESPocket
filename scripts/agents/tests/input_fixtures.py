"""Real committed rules, policy and assigned snapshots for admission fixtures."""
from pathlib import Path
import uuid

import assigned_inputs as inputs
from state import git


def rules(root):
    for name in inputs.RULES:
        path = Path(root) / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('# Fixture rule\n')


def policy(store, baseline):
    git(store.root, 'update-ref', 'refs/remotes/origin/develop', baseline)
    inputs.configure(store, 'main', 1, baseline, baseline, 'Committed offline fixture contract')


def package(store, value, *, synchronize=True):
    """Prepare explicit fixture inputs before a real claim, never bypass validation."""
    root = Path(value['worktree'])
    if synchronize and root.is_dir() and root != store.root and (root / '.git').exists():
        # Existing tests change tracker states in primary; publish those intended
        # fixture changes into the assigned commit before creating its manifest.
        changed = []
        for source in sorted(store.root.glob('.scratch/*/issues/*.md')):
            name = source.relative_to(store.root)
            target = root / name
            if not target.exists() or source.read_bytes() != target.read_bytes():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
                changed.append(str(name))
        if changed:
            git(root, 'add', '--', *changed)
            git(root, 'commit', '-qm', 'Publish assigned fixture ticket inputs')
        value['baseline'] = git(root, 'rev-parse', 'HEAD')
    manifest = store.runtime_dir / ('fixture-inputs-' + uuid.uuid4().hex + '.json')
    value['inputs_manifest'] = inputs.create(store, value, manifest)
    return value
