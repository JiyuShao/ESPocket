#!/usr/bin/env python3
"""Configure and build the standalone Linux headless Host target."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--build-dir', type=Path, default=None)
    parser.add_argument('--real-fixture', action='store_true',
                        help='also configure the audited real-owner production fixture')
    parser.add_argument('--product-fixture', action='store_true',
                        help='configure the audited real ESPocket product fixture')
    parser.add_argument('--reference-fixture', type=Path)
    parser.add_argument('--product-root', type=Path)
    parser.add_argument('--input-root', type=Path)
    parser.add_argument('--crypto-root', type=Path)
    args = parser.parse_args()
    default = 'build/native' if args.product_fixture else 'build/host-sim'
    build = (args.build_dir or ROOT / default).resolve()
    env = os.environ.copy()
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
        env['ESPOCKET_PRODUCT_MANAGED_PGID'] = str(os.getpgrp())
        if not any(required.values()):
            from prepare_host_product import prepare_inputs, prepare_overlay
            from prepare_host_crypto_dependencies import verify_prepared
            reference = ROOT / 'firmware/test/host/fixtures/real_owner_lifecycle'
            sys.path.insert(0, str(reference))
            from input_preparation import verify_inputs
            pristine = verify_inputs(ROOT)
            crypto = verify_prepared(ROOT) / 'mbedtls'
            inputs = build / 'inputs'
            if inputs.exists():
                parser.error('product inputs already exist; use a fresh --build-dir')
            prepare_inputs(ROOT, pristine, inputs, build / 'patches')
            overlay = prepare_overlay(build, crypto)
            configure.append(f'-DCMAKE_C_FLAGS=-I{overlay.parent}')
            args.reference_fixture, args.product_root = reference, ROOT
            args.input_root, args.crypto_root = inputs, crypto
        elif missing := [name for name, value in required.items() if not value]:
            parser.error('--product-fixture requires ' + ', '.join(missing))
        configure += [
            '-DESPOCKET_HOST_ENABLE_REAL_PRODUCT_FIXTURE=ON',
            f'-DREFERENCE_FIXTURE={args.reference_fixture.resolve()}',
            f'-DPRODUCT_ROOT={args.product_root.resolve()}',
            f'-DINPUT_ROOT={args.input_root.resolve()}',
            f'-DCRYPTO_ROOT={args.crypto_root.resolve()}',
        ]
    subprocess.run(configure, check=True, env=env)
    target = ('espocket_host_production_fixture' if args.real_fixture
              else 'espocket_host_real_product_fixture' if args.product_fixture
              else 'espocket_sim')
    jobs = '-j4' if args.product_fixture else '-j2'
    subprocess.run(['cmake', '--build', str(build), '--target', target, jobs], check=True, env=env)
    if args.product_fixture:
        with (build / 'espocket_sim').open('rb') as binary:
            identity = {'binarySha256': hashlib.file_digest(binary, 'sha256').hexdigest(),
                        'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                        'trackedChanges': bool(subprocess.run(['git', 'diff', '--quiet', 'HEAD'], cwd=ROOT).returncode)}
        (build / 'product-build.json').write_text(json.dumps(identity, indent=2) + '\n')


if __name__ == '__main__':
    main()
