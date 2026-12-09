#!/usr/bin/env python3
"""Configure and build the standalone Linux headless Host target."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--build-dir', type=Path, default=ROOT / 'build/host-sim')
    parser.add_argument('--real-fixture', action='store_true',
                        help='also configure the audited real-owner production fixture')
    parser.add_argument('--input-root', type=Path)
    parser.add_argument('--crypto-root', type=Path)
    args = parser.parse_args()
    build = args.build_dir.resolve()
    configure = ['cmake', '-S', str(ROOT / 'firmware/host'), '-B', str(build)]
    if args.real_fixture:
        if not args.input_root or not args.crypto_root:
            parser.error('--real-fixture requires --input-root and --crypto-root')
        configure += [
            '-DESPOCKET_HOST_ENABLE_REAL_FIXTURE=ON',
            f'-DINPUT_ROOT={args.input_root.resolve()}',
            f'-DCRYPTO_ROOT={args.crypto_root.resolve()}',
        ]
    subprocess.run(configure, check=True)
    target = 'espocket_host_production_fixture' if args.real_fixture else 'espocket_sim'
    subprocess.run(['cmake', '--build', str(build), '--target', target, '-j2'], check=True)


if __name__ == '__main__':
    main()
