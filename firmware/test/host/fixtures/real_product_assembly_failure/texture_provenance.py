"""Audit the current production direct-header Solar texture graph (no generator)."""
import hashlib
import json
from pathlib import Path
import re
import shlex


def texture_source_report(product, frozen_product, compile_commands, generated):
    product = Path(product).resolve()
    solar = Path('firmware/native_apps/solar_system')
    source = solar / 'src/orbit_textures.cpp'
    headers = [solar / f'resources/orb_tex_{name}.h'
               for name in ('moon', 'earth', 'sun', 'jupiter')]
    # A stale generated report must never become evidence for this source graph.
    for name in ('texture-process.json', 'orbit_texture_data.json'):
        if (Path(generated) / name).exists():
            raise ValueError(f'Unexpected obsolete texture generator artifact: {name}')
    files = {}
    for relative in (source, *headers):
        path = product / relative
        data = path.read_bytes()
        sha256 = hashlib.sha256(data).hexdigest()
        if frozen_product.get(relative.as_posix()) != sha256:
            raise ValueError(f'Frozen Product texture input changed or missing: {relative}')
        files[relative.as_posix()] = {'sha256': sha256, 'bytes': len(data)}
    includes = re.findall(r'^\s*#\s*include\s*"([^\"]+)"',
                          (product / source).read_text(), re.MULTILINE)
    actual_headers = {((product / source).parent / name).resolve()
                      for name in includes if 'orb_tex_' in name}
    if actual_headers != {product / path for path in headers}:
        raise ValueError('Production texture TU must directly include all four locked headers')
    matches = []
    for entry in compile_commands:
        directory = Path(entry['directory'])
        path = Path(entry['file'])
        if not path.is_absolute():
            path = directory / path
        if path.resolve() == product / source:
            matches.append(entry)
    if len(matches) != 1:
        raise ValueError('Expected exactly one production orbit_textures.cpp compile entry')
    entry = matches[0]
    arguments = entry.get('arguments') or shlex.split(entry['command'])
    compiled = [Path(arguments[index + 1]) for index, arg in enumerate(arguments[:-1]) if arg == '-c']
    if len(compiled) != 1 or (Path(entry['directory']) / compiled[0]).resolve() != product / source:
        raise ValueError('Texture compile entry does not compile the production TU')
    return {'kind': 'production-direct-headers', 'texture_generator': None,
            'graph_change': 'Removed obsolete pack_textures generator; production TU includes four locked headers directly.',
            'files': files, 'translation_unit': entry,
            'frozen_product_inventory_sha256': hashlib.sha256(
                json.dumps(frozen_product, sort_keys=True, separators=(',', ':')).encode()).hexdigest()}
