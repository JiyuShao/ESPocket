"""Strict, cold-process package member verification and isolated module imports."""
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import sys
from types import SimpleNamespace


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(65536), b''):
            h.update(block)
    return h.hexdigest()


def fixed_host(root, manifest_sha256):
    root = Path(root)
    if root.is_symlink() or root.resolve() != root.absolute():
        raise ValueError('package root alias')
    manifest = root/'manifest.json'
    if manifest.is_symlink() or digest(manifest) != manifest_sha256:
        raise ValueError('manifest drift')
    data = json.loads(manifest.read_text())
    rows = data['files']
    names = [r['path'] for r in rows]
    actual = {p.name for p in root.iterdir()}
    if len(set(names)) != len(names) or actual != set(names) | {'manifest.json'}:
        raise ValueError('package member set drift')
    for row in rows:
        name = row['path']
        if Path(name).name != name or name in ('.', '..'):
            raise ValueError('package member escape')
        p = root/name
        s = p.lstat()
        if (not stat.S_ISREG(s.st_mode) or s.st_size != row['bytes']
                or digest(p) != row['sha256']):
            raise ValueError('package member drift')
    namespace = '_espocket_backup_' + manifest_sha256
    if any(n == namespace or n.startswith(namespace+'.') for n in sys.modules):
        raise ValueError('cached package refused')
    spec = importlib.util.spec_from_file_location(namespace, root/'__init__.py',
                                                submodule_search_locations=[str(root)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[namespace] = module
    spec.loader.exec_module(module)
    loaded = {name: importlib.import_module(namespace+'.'+name)
              for name in ('controls', 'plans', 'verify', 'resources', 'transport', 'fake', 'runner', 'candidate')}
    for name, mod in loaded.items():
        if Path(mod.__file__).resolve() != root/(name+'.py'):
            raise ValueError('import origin drift')
    return SimpleNamespace(**loaded)


def freeze(source, target):
    """Create a fresh immutable-input package; never edits retained packages."""
    import shutil
    target = Path(target)
    target.mkdir(mode=0o700)
    for p in sorted(Path(source).iterdir()):
        if p.is_file() and p.name != 'manifest.json':
            shutil.copyfile(p, target/p.name)
    rows = [{'path': p.name, 'bytes': p.stat().st_size, 'sha256': digest(p)}
            for p in sorted(target.iterdir())]
    (target/'manifest.json').write_text(json.dumps({'schema_version': 1, 'files': rows}, indent=2)+'\n')
    return digest(target/'manifest.json')
