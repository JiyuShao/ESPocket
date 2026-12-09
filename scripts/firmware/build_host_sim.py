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
    parser.add_argument('--product-fixture', action='store_true',
                        help='configure the audited real ESPocket product fixture')
    parser.add_argument('--reference-fixture', type=Path)
    parser.add_argument('--product-root', type=Path)
    parser.add_argument('--input-root', type=Path)
    parser.add_argument('--crypto-root', type=Path)
    args = parser.parse_args()
    build = args.build_dir.resolve()
    configure = ['cmake', '-S', str(ROOT / 'firmware/host'), '-B', str(build)]
    if args.real_fixture and args.product_fixture:
        parser.error('--real-fixture and --product-fixture are mutually exclusive')
    if args.real_fixture:
        if not args.input_root or not args.crypto_root:
            parser.error('--real-fixture requires --input-root and --crypto-root')
        configure += [
            '-DESPOCKET_HOST_ENABLE_REAL_FIXTURE=ON',
            f'-DINPUT_ROOT={args.input_root.resolve()}',
            f'-DCRYPTO_ROOT={args.crypto_root.resolve()}',
        ]
    elif args.product_fixture:
        required = {
            '--reference-fixture': args.reference_fixture,
            '--product-root': args.product_root,
            '--input-root': args.input_root,
            '--crypto-root': args.crypto_root,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            parser.error('--product-fixture requires ' + ', '.join(missing))
        configure += [
            '-DESPOCKET_HOST_ENABLE_REAL_PRODUCT_FIXTURE=ON',
            f'-DREFERENCE_FIXTURE={args.reference_fixture.resolve()}',
            f'-DPRODUCT_ROOT={args.product_root.resolve()}',
            f'-DINPUT_ROOT={args.input_root.resolve()}',
            f'-DCRYPTO_ROOT={args.crypto_root.resolve()}',
        ]
    subprocess.run(configure, check=True)
    target = ('espocket_host_production_fixture' if args.real_fixture
              else 'espocket_host_real_product_fixture' if args.product_fixture
              else 'espocket_sim')
    subprocess.run(['cmake', '--build', str(build), '--target', target, '-j2'], check=True)


if __name__ == '__main__':
    main()
