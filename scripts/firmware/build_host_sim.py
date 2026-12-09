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
    args = parser.parse_args()
    build = args.build_dir.resolve()
    subprocess.run(['cmake', '-S', str(ROOT / 'firmware/host'), '-B', str(build)], check=True)
    subprocess.run(['cmake', '--build', str(build), '--target', 'espocket_sim', '-j2'], check=True)
    print(build / 'espocket_sim')


if __name__ == '__main__':
    main()
