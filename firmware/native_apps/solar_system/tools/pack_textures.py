#!/usr/bin/env python3
"""Pack the locked NASA RGB565 maps without changing any decoded pixel."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

NAMES = ('moon', 'earth', 'sun', 'jupiter')
PIXELS = 512 * 256


def pack(upstream, lock):
    identities = json.loads(Path(lock).read_text())['files']
    result = []
    for name in NAMES:
        relative = f'main/assets/orb_tex_{name}.h'
        source = (Path(upstream) / relative).read_bytes()
        identity = identities[relative]
        if len(source) != identity['bytes'] or hashlib.sha256(source).hexdigest() != identity['sha256']:
            raise ValueError(f'Locked texture source differs: {relative}')
        text = source.decode('utf-8')
        body = text[text.index('{') + 1:text.rindex('}')]
        if re.sub(r'0x[0-9a-fA-F]{4}|[\s,]', '', body):
            raise ValueError(f'Unexpected RGB565 initializer: {relative}')
        pixels = [int(value, 16) for value in re.findall(r'0x([0-9a-fA-F]{4})', body)]
        if len(pixels) != PIXELS:
            raise ValueError(f'Unexpected texture dimensions: {relative}')
        raw = struct.pack('<' + 'H' * PIXELS, *pixels)
        compressed = zlib.compress(raw, level=9)
        if zlib.decompress(compressed) != raw:
            raise ValueError(f'Texture round trip failed: {relative}')
        result.append((name, compressed, {
            'source': relative, 'sourceSha256': identity['sha256'],
            'width': 512, 'height': 256, 'rawBytes': len(raw),
            'rawSha256': hashlib.sha256(raw).hexdigest(),
            'compressedBytes': len(compressed),
            'compressedSha256': hashlib.sha256(compressed).hexdigest(),
        }))
    return result


def generate(upstream, lock, output, report):
    packed = pack(upstream, lock)
    lines = ['// Generated from locked NASA maps by tools/pack_textures.py.',
             '#pragma once', '#include <cstdint>', '#include <span>',
             'namespace espocket::orbit::detail {']
    for name, content, _ in packed:
        lines.append(f'inline constexpr uint8_t texture_{name}[] = {{')
        for start in range(0, len(content), 24):
            lines.append(','.join(f'0x{x:02x}' for x in content[start:start+24]) + ',')
        lines.append('};')
    lines += ['inline std::span<const uint8_t> packed_texture(Kind kind) {', 'switch (kind) {']
    for name, _, _ in packed:
        lines.append(f'case Kind::{name.capitalize()}: return texture_{name};')
    lines += ['}', 'return {};', '}', '}']
    Path(output).write_text('\n'.join(lines) + '\n')
    Path(report).write_text(json.dumps({'format': 'zlib-rgb565-le', 'zlibVersion': zlib.ZLIB_VERSION,
                                      'textures': [entry for _, _, entry in packed]}, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', required=True, type=Path)
    parser.add_argument('--lock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    generate(args.upstream, args.lock, args.output, args.report)
