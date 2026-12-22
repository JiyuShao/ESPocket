"""Embed exact production JSON and generate the actual built-in member policy."""
import hashlib
import json
from pathlib import Path
import re
import sys

product = Path(sys.argv[1]) / 'firmware'
output = Path(sys.argv[2])
output.mkdir(parents=True, exist_ok=True)
resources = {
    'espocket_dark_theme': product / 'components/espocket_system/resources/dark_theme.json',
    'espocket_light_theme': product / 'components/espocket_system/resources/light_theme.json',
    'shell_gui': product / 'components/shell_circular/resources/gui.json',
}
for app in ('hello', 'bubble_wrap', 'brick_breaker', 'pinball', 'water', 'solar_system', 'gravity_maze', 'ble_remote', 'nes_mario', 'weather'):
    resources[app + '_gui'] = product / 'native_apps' / app / 'resources/gui.json'
resources['hello_card'] = product / 'native_apps/hello/resources/card.json'
assembly = ['.section __TEXT,__const' if sys.platform == 'darwin' else '.section .rodata']
inventory = {}
for name, path in resources.items():
    symbol = '_binary_' + name + '_json'
    data = path.read_bytes() + b'\0'
    assembly += ['.globl ' + symbol + '_start', symbol + '_start:']
    for pos in range(0, len(data), 32):
        assembly.append('.byte ' + ','.join(map(str, data[pos:pos + 32])))
    assembly += ['.globl ' + symbol + '_end', symbol + '_end:']
    inventory[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
(output / 'resources.cpp').write_text('asm(' + json.dumps('\n'.join(assembly) + '\n') + ');\n')
apps_file = product / 'runtime_apps/builtin_apps.cmake'
apps = re.search(r'set\(espocket_builtin_apps\s+([^)]*)\)', apps_file.read_text()).group(1).split()
production_cmake = product / 'components/espocket_system/CMakeLists.txt'
text = production_cmake.read_text()
begin = text.index('include("${PROJECT_DIR}/runtime_apps/builtin_apps.cmake")')
end = text.index('target_include_directories(${COMPONENT_LIB} PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")', begin)
# Complete unmodified production CMake block, executed by the actual configure.
(output / 'builtin-policy.cmake').write_text(text[begin:end])
inventory[str(production_cmake)] = hashlib.sha256(production_cmake.read_bytes()).hexdigest()
for app in apps:
    root = product / 'runtime_apps' / app / 'src'
    package_id = json.loads((root / 'manifest.json').read_text())['package']['id']
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if not path.is_file() or relative.parts[0] in ('data', 'files', 'cache'):
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        inventory[str(path)] = digest
(output / 'resource-inputs.json').write_text(json.dumps(inventory, indent=2, sort_keys=True) + '\n')
