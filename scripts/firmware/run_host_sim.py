#!/usr/bin/env python3
"""Run espocket_sim as a bounded HostSupervisor and preserve attempt logs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--binary', type=Path, default=ROOT / 'build/host-sim/espocket_sim')
    parser.add_argument('--evidence', type=Path, default=ROOT / 'host-evidence')
    parser.add_argument('--profile', type=Path)
    parser.add_argument('--timeout', type=float, default=30)
    args = parser.parse_args()
    commands = [json.loads(line) for line in sys.stdin if line.strip()]
    if args.profile:
        commands = json.loads(args.profile.read_text())
    process = subprocess.Popen([str(args.binary), str(args.evidence)], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    payload = ''.join(json.dumps(command, separators=(',', ':')) + '\n' for command in commands)
    try:
        stdout, stderr = process.communicate(payload, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate()
        print(stderr, file=sys.stderr, end='')
        return 124
    print(stdout, end='')
    print(stderr, file=sys.stderr, end='')
    return process.returncode


if __name__ == '__main__':
    raise SystemExit(main())
