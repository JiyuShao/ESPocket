#!/usr/bin/env python3
"""Verify reviewed generated resources before configuring firmware."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root, adapter=None):
    generated = root / 'src/generated'
    inputs = root / 'resources/watchfaces/inputs.json'
    entries = json.loads(inputs.read_text())['faces']
    report = json.loads((generated / 'manifest.json').read_text())
    if report['input_manifest_sha256'] != sha(inputs):
        raise ValueError('Watch Face inputs changed; regenerate and review resources')
    if adapter and report['converter']['adapter_sha256'] != sha(adapter):
        raise ValueError('Watch Face adapter changed; regenerate resources')
    expected = report['artifacts']
    if set(expected) != {p.name for p in generated.iterdir() if p.name != 'manifest.json'}:
        raise ValueError('Unexpected or missing generated Watch Face artifacts')
    for name, checksum in expected.items():
        if Path(name).name != name or sha(generated / name) != checksum:
            raise ValueError(f'Watch Face artifact hash mismatch: {name}')
    if [entry['id'] for entry in entries] != [face['id'] for face in report['faces']]:
        raise ValueError('Watch Face input order mismatch')
    accepted = []
    for entry, result in zip(entries, report['faces']):
        if result['status'] != 'accepted':
            continue
        if not entry.get('authorization') or result['input_sha256'] != entry['sha256']:
            raise ValueError('Accepted Watch Face lacks verified input provenance')
        source = inputs.parent / entry['path']
        if not source.is_file() or sha(source) != entry['sha256']:
            raise ValueError('Accepted Watch Face input file hash mismatch')
        image = generated / f'{entry["id"]}.png'
        if result['preview_sha256'] != entry.get('preview_sha256') or sha(image) != entry['preview_sha256']:
            raise ValueError('Accepted Watch Face preview was not approved')
        selector = generated / f'{entry["id"]}_selector.png'
        if result['selector_preview_sha256'] != entry.get('selector_preview_sha256') or sha(selector) != entry['selector_preview_sha256']:
            raise ValueError('Accepted Watch Face selector preview was not approved')
        if result['success_sequence'] != len(accepted):
            raise ValueError('Watch Face success sequence is not contiguous')
        accepted.append(result)
    if report['all_failed'] != (not accepted) or report['width'] != 466 or report['height'] != 466:
        raise ValueError('Invalid Watch Face build result')
    if report['expanded_bytes'] != sum(face['expanded_bytes'] for face in accepted) or report['expanded_bytes'] > 6 * 1024 * 1024:
        raise ValueError('Invalid Watch Face resource budget')
    if not 0 <= report['stored_bytes'] <= 1536 * 1024 or report['unique_images'] < 0:
        raise ValueError('Invalid Watch Face stored resource budget')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--adapter', type=Path)
    args = parser.parse_args()
    verify(args.root, args.adapter)
