#!/usr/bin/env python3
"""Keep board discovery on the original locked versions before IDF solves them."""
import argparse
import json
from pathlib import Path

from build_patched_firmware import audio_dependencies, merge_locked_dependencies, pin_registry_dependencies, registry_lock
from prepare_patched_component import digest

ROOT = Path(__file__).resolve().parents[2]


def prepare(root):
    lock = root / 'firmware/dependencies.lock'
    manifest = root / 'firmware/main/idf_component.yml'
    constraints = merge_locked_dependencies(registry_lock(lock), audio_dependencies(root))
    if not constraints:
        raise ValueError('Board discovery requires locked registry constraints')
    evidence = {'registry_lock_sha256': digest(lock),
                'manifest_before_sha256': digest(manifest), 'constraints': constraints}
    text = pin_registry_dependencies(manifest.read_text(), constraints)
    manifest.write_text(text)
    evidence['manifest_after_sha256'] = digest(manifest)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(prepare(args.root.resolve()), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
