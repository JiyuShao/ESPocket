"""Fixed assigned inputs for new admissions; shares the existing fenced Store.

CLI: run.py inputs --root ROOT configure --owner OWNER --generation N
       --canonical-develop SHA --rules-commit SHA --reason TEXT
     run.py inputs --root ROOT create --contract JSON --output JSON
     run.py inputs --root ROOT validate --contract JSON
Configure reads committed rules, never primary working files. Create returns the
inputs_manifest {path,sha256} to add to the task contract. Existing claims do not
acquire this policy retroactively. No runtime scheduler or resource is created.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from state import Store, WorkflowError, canonical_json, git, now, primary_root

RULES = ('AGENTS.md', 'GLOSSARY.md', 'docs/agents/team.md', 'docs/agents/coordinator.md',
         'docs/agents/executor.md', 'docs/agents/control.md', 'docs/agents/execution-cycle.md',
         'docs/agents/execution-status.md', 'docs/agents/issue-tracker.md', '.codex/config.toml')
RETIRED = '.scratch/039-parallel-delivery'


def retired(path):
    return path == RETIRED or path.startswith(RETIRED + '/')


def sha(content):
    return hashlib.sha256(content).hexdigest()


def commit(root, value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{40}', value):
        raise WorkflowError('Input commits must be full lowercase Git SHAs')
    if git(root, 'rev-parse', value + '^{commit}') != value:
        raise WorkflowError('Input commit unavailable')
    return value


def ancestor(root, base, head):
    result = subprocess.run(['git', '-C', str(root), 'merge-base', '--is-ancestor', base, head],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise WorkflowError('Assigned inputs must descend from canonical develop and accepted rules commit')


def file(root, relative):
    if (not isinstance(relative, str) or not relative or Path(relative).is_absolute()
            or any(p in {'.', '..', '.git', '.agent-runtime'} for p in relative.split('/'))):
        raise WorkflowError('Input paths must be literal repository-relative files')
    root = Path(root).resolve()
    path = root / relative
    # Reject symlinks even when they resolve inside the checkout.
    if any(part.is_symlink() for part in [path, *path.parents] if part != root.parent):
        raise WorkflowError('Input symlink is not an assigned file: ' + relative)
    if not path.resolve().is_relative_to(root) or not path.is_file():
        raise WorkflowError('Missing assigned input or path escapes worktree: ' + relative)
    return path


def committed_rules(root, revision):
    result = {}
    for name in RULES:
        mode = git(root, 'ls-tree', revision, '--', name).split()
        if not mode or mode[0] not in {'100644', '100755'}:
            raise WorkflowError('Accepted rules commit lacks regular rule file: ' + name)
        result[name] = sha(subprocess.check_output(['git', '-C', str(root), 'show', revision + ':' + name]))
    return result


def configure(store, owner, generation, canonical_develop, rules_commit, reason, accepted_dependency=None):
    if type(generation) is not int or generation < 1:
        raise WorkflowError('Fixed input policy needs a positive integer coordinator generation')
    if not isinstance(reason, str) or not reason.strip():
        raise WorkflowError('Fixed input policy needs an acceptance reason')
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        canonical_develop = commit(store.root, canonical_develop)
        # Canonical is the actual origin/develop tracking ref, never a local feature SHA.
        if git(store.root, 'rev-parse', 'refs/remotes/origin/develop') != canonical_develop:
            raise WorkflowError('Canonical develop differs from actual refs/remotes/origin/develop')
        rules_commit = commit(store.root, rules_commit)
        ancestor(store.root, canonical_develop, rules_commit)
        if rules_commit != canonical_develop:
            if accepted_dependency is None:
                raise WorkflowError('Rules ahead of canonical need an explicitly accepted dependency commit')
            accepted_dependency = commit(store.root, accepted_dependency)
            ancestor(store.root, canonical_develop, accepted_dependency)
            ancestor(store.root, accepted_dependency, rules_commit)
        value = {'schema_version': 1, 'canonical_develop': canonical_develop,
                 'rules_commit': rules_commit, 'accepted_dependency': accepted_dependency, 'rules': committed_rules(store.root, rules_commit),
                 'repository': str(store.root), 'owner': owner, 'coordinator_generation': generation,
                 'reason': reason, 'configured_at': now()}
        value['policy_sha256'] = sha(canonical_json(value).encode())
        store.put(db, 'control', 'admission-inputs', value)
        store.event(db, 'admission-inputs-configured', value)
        return value


def snapshot(store, db, contract):
    policy = store.read(db, 'control', 'admission-inputs')
    if not policy:
        raise WorkflowError('New claims require configured canonical assigned input policy')
    current = store.read(db, 'control', 'coordinator')
    if policy['owner'] != current['owner'] or policy['coordinator_generation'] != current['generation']:
        raise WorkflowError('Fixed input policy owner/generation is stale; configure after takeover')
    if git(store.root, 'rev-parse', 'refs/remotes/origin/develop') != policy['canonical_develop']:
        raise WorkflowError('Canonical develop reference drift; configure accepted inputs again')
    root = Path(contract['worktree'])
    if (not root.is_absolute() or root.is_symlink() or not root.is_dir() or root.resolve() == store.root
            or Path(git(root, 'rev-parse', '--show-toplevel')).resolve() != root.resolve()):
        raise WorkflowError('Input root must be an independent worktree root')
    if primary_root(root) != store.root:
        raise WorkflowError('Assigned input worktree belongs to another repository')
    head = git(root, 'rev-parse', 'HEAD')
    if head != contract['baseline'] or git(root, 'branch', '--show-current') != contract['branch']:
        raise WorkflowError('Assigned input HEAD/branch drift')
    ancestor(root, policy['rules_commit'], head)
    if (not isinstance(contract["context"], list) or not contract["context"]
            or len(contract["context"]) > 256
            or any(not isinstance(name, str) for name in contract["context"])):
        raise WorkflowError("Assigned context must contain 1 to 256 relative file paths")
    names = sorted(set([contract['ticket'], *contract['context'], *RULES]))
    hashes = {name: sha(file(root, name).read_bytes()) for name in names}
    if any(hashes[name] != value for name, value in policy['rules'].items()):
        raise WorkflowError('Assigned rules differ from accepted rules commit')
    # Working files must equal the fixed commit even when ignored/assume-unchanged.
    for name, digest in hashes.items():
        mode = git(root, 'ls-tree', head, '--', name).split()
        if not mode or mode[0] not in {'100644', '100755'}:
            raise WorkflowError('Assigned input is absent from fixed commit: ' + name)
        content = subprocess.check_output(['git', '-C', str(root), 'show', head + ':' + name])
        if sha(content) != digest:
            raise WorkflowError('Assigned input differs from fixed commit: ' + name)
    return {'schema_version': 1, 'policy_sha256': policy['policy_sha256'],
            'canonical_develop': policy['canonical_develop'], 'rules_commit': policy['rules_commit'],
            'repository': str(store.root), 'worktree': str(root.resolve()), 'head': head,
            'branch': contract['branch'], 'ticket': contract['ticket'],
            'context': contract['context'], 'files': hashes}


def create(store, contract, output):
    with store.transaction() as db:
        value = snapshot(store, db, contract)
    output = Path(output)
    if not output.is_absolute():
        raise WorkflowError('Manifest output requires an absolute path')
    content = (canonical_json(value) + '\n').encode()
    with output.open('xb') as stream:
        stream.write(content)
    return {'path': str(output), 'sha256': sha(content)}


def validate(store, db, contract):
    reference = contract.get('inputs_manifest')
    if (not isinstance(reference, dict) or set(reference) != {'path', 'sha256'}
            or not isinstance(reference['path'], str) or not Path(reference['path']).is_absolute()
            or not isinstance(reference['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', reference['sha256'])):
        raise WorkflowError('New claims require an absolute inputs_manifest path and SHA256')
    path = Path(reference['path'])
    if path.is_symlink():
        raise WorkflowError('Manifest cannot be a symlink')
    try:
        if path.stat().st_size > 1024 * 1024:
            raise WorkflowError("Assigned manifest size exceeds bounded schema")
        content = path.read_bytes()
        value = json.loads(content)
    except (OSError, ValueError) as error:
        raise WorkflowError('Assigned manifest unavailable or invalid') from error
    if not isinstance(value, dict) or type(value.get('schema_version')) is not int or value['schema_version'] != 1:
        raise WorkflowError('Unsupported assigned manifest schema_version')
    if len(content) > 1024 * 1024 or sha(content) != reference['sha256']:
        raise WorkflowError('Assigned manifest hash/size mismatch')
    if value != snapshot(store, db, contract):
        raise WorkflowError('Assigned manifest differs from actual fixed inputs')
    return value


def migrate_retired(store, owner, generation, reason):
    if not reason.strip():
        raise WorkflowError('Retired effort migration needs a reason')
    with store.transaction() as db:
        store.check_coordinator(db, owner, generation)
        changes = {}
        for key in ('coordinator', 'managed-efforts'):
            value = store.read(db, 'control', key)
            if value is not None:
                before = value.get('efforts', [])
                value['efforts'] = [e for e in before if not retired(e)]
                store.put(db, 'control', key, value)
                changes[key] = {'before': before, 'after': value['efforts']}
        result = {'owner': owner, 'generation': generation, 'reason': reason, 'changes': changes}
        store.event(db, 'retired-efforts-migrated', result)
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True)
    sub = parser.add_subparsers(dest='command', required=True)
    config = sub.add_parser('configure', help='Fence canonical develop and accepted committed rules')
    migration = sub.add_parser('migrate-retired', help='Remove retired039 from active effort projections only')
    for child in (config, migration):
        child.add_argument('--owner', required=True)
        child.add_argument('--generation', type=int, required=True)
        child.add_argument('--reason', required=True)
    config.add_argument('--canonical-develop', required=True)
    config.add_argument('--rules-commit', required=True)
    config.add_argument('--accepted-dependency', help='Owner-accepted SOURCE dependency; no remote merge claim')
    for name in ('create', 'validate'):
        child = sub.add_parser(name)
        child.add_argument('--contract', type=Path, required=True)
        if name == 'create':
            child.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if not (primary_root(args.root) / ".agent-runtime/state.sqlite3").is_file():
            raise WorkflowError("Input commands require an initialized fenced coordinator")
        store = Store(args.root)
        if args.command == 'configure':
            result = configure(store, args.owner, args.generation, args.canonical_develop, args.rules_commit, args.reason, args.accepted_dependency)
        elif args.command == 'migrate-retired':
            result = migrate_retired(store, args.owner, args.generation, args.reason)
        else:
            contract = json.loads(args.contract.read_text())
            if args.command == 'create':
                result = create(store, contract, args.output)
            else:
                with store.transaction() as db:
                    result = validate(store, db, contract)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (WorkflowError, OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
