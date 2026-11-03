"""Stage byte-exact production packages following firmware/main/CMakeLists.txt."""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import shutil
import sys

product, inputs, case = map(Path, sys.argv[1:])
firmware = product / 'firmware'
case.mkdir(parents=True)
stage = case / 'apps'
stage.mkdir()
spec = importlib.util.spec_from_file_location('actual_check_resources', firmware / 'main/check_resources.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
apps = re.search(r'set\(espocket_builtin_apps\s+([^)]*)\)', (firmware / 'runtime_apps/builtin_apps.cmake').read_text()).group(1).split()
packages = [(firmware / 'components/espocket_settings/package', 'brookesia.general.settings', False),
            (inputs / 'brookesia_app_store/package', 'brookesia.general.app_store', False)]
for app in apps:
    root = firmware / 'runtime_apps' / app / 'src'
    packages.append((root, json.loads((root / 'manifest.json').read_text())['package']['id'], True))
for root, name, runtime in packages:
    shutil.copytree(root, stage / name)
    checker.check_package(root, stage / name, runtime=runtime)
for root in sorted((firmware / 'native_apps').glob('*/resources/launcher')):
    name = json.loads((root / 'resource-package.json').read_text())['app_id']
    shutil.copytree(root / 'res', stage / name / 'res')
    checker.check_native_resources(root, stage)
inventory = {p.relative_to(case).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(stage.rglob('*')) if p.is_file()}
(case / 'staged-inputs.json').write_text(json.dumps(inventory, indent=2) + '\n')
print('Byte-exact production Runtime/Native/Settings/Store resources staged and checked.')
