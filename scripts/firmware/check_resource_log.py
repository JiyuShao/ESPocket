#!/usr/bin/env python3
"""Reject known memory/storage failures in a captured log; never certify margins."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from firmware.test.device.support.resource_checks import resource_failures, startup_verdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', required=True, type=Path)
    parser.add_argument('--require-startup', action='store_true')
    args = parser.parse_args()
    data = args.log.read_bytes()
    failures = resource_failures(data)
    code = 1 if failures else 0
    if args.require_startup:
        code, _ = startup_verdict(data)
    print(json.dumps({'status': {0: 'NO_KNOWN_FAILURES', 1: 'FAIL', 2: 'INCONCLUSIVE'}[code],
                      'log_sha256': hashlib.sha256(data).hexdigest(),
                      'startup_required': args.require_startup, 'failures': failures,
                      'resource_budget_validated': False}))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
