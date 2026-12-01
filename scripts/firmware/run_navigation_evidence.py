#!/usr/bin/env python3
"""Create an immutable offline NAV-MIN-01 layered evidence report."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
L3_PROBE = 'firmware.test.host.test_real_owner_lifecycle'
NAV_MIN_01 = 'NAV-MIN-01'
NEGATIVE_PATHS = (
    ('ack_without_owner_transition',
     'test_wait_times_out_when_owner_never_changes_despite_ack'),
    ('protocol_error_no_retry', 'test_protocol_error_is_not_automatically_retried'),
    ('nonadvancing_sequence', 'test_nonadvancing_sequence_and_invalid_boolean_fail'),
    ('cleanup_failure', 'test_cleanup_failure_still_collects_final_snapshot'),
    ('initial_busy_rejected', 'test_scenarios_reject_initial_busy_input_without_stimulus'),
)


def source_state():
    raw_status = subprocess.run(
        ['git', 'status', '--porcelain=v1', '--untracked-files=all'],
        cwd=ROOT, capture_output=True, text=True, check=True).stdout
    # Multica's checkout metadata is outside the product source tree.
    status = '\n'.join(
        line for line in raw_status.splitlines()
        if not (line.endswith(' CLAUDE.md') or line.startswith('?? .multica/')))
    digest = hashlib.sha256(status.encode()).hexdigest()
    if status:
        raise RuntimeError('source tree is dirty; run from a clean checkout')
    commit = source_commit()
    tree = subprocess.run(
        ['git', 'rev-parse', f'{commit}^{{tree}}'],
        cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    return {'commit': commit, 'tree': tree, 'status': 'clean', 'statusSha256': digest}


def run_unittest(modules):
    command = [sys.executable, '-B', '-m', 'unittest', '-v', *modules]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    return command, result


def output(result):
    return '\n'.join(part for part in (result.stdout, result.stderr) if part)


def source_commit():
    result = subprocess.run(
        ['git', 'rev-parse', '--verify', 'HEAD'],
        cwd=ROOT, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def l3_report():
    command, result = run_unittest((L3_PROBE,))
    text = output(result)
    dependency_blocked = 'Locked lifecycle inputs not ready' in text
    if dependency_blocked:
        status = 'BLOCKED'
        probe_status = 'BLOCKED'
        reason = 'locked Host dependencies are not materialized'
    elif result.returncode:
        status = 'FAIL'
        probe_status = 'FAIL'
        reason = 'real Owner lifecycle probe failed'
    else:
        status = 'NOT_RUN'
        probe_status = 'PASS'
        reason = 'available fixture passed, but it is not the NAV-MIN-01 navigation chain'
    return {
        'status': status,
        'probeStatus': probe_status,
        'coverageStatus': 'NOT_COVERED',
        'evidenceType': 'host-business-owner-chain',
        'command': command,
        'returnCode': result.returncode,
        'reason': reason,
        'coverageGap': (
            'The available fixture exercises Core/Runtime/QuickJS/GUI lifecycle only; '
            'it does not connect CircularShell, System, PageNavigator and HelloApp for NAV-MIN-01.'
        ),
        'outputTail': text[-4000:],
    }


def l4_report():
    results = []
    for name, test in NEGATIVE_PATHS:
        module = 'firmware.test.host.test_device_test_runner.DeviceTestRunnerTests.' + test
        command, result = run_unittest((module,))
        text = output(result)
        ran = re.search(r'^Ran 1 test(?: in .+)?$', text, re.MULTILINE)
        skipped = re.search(r'\bskipped=', text)
        passed = result.returncode == 0 and ran and not skipped and 'OK' in text
        results.append({
            'name': name, 'test': test,
            'status': 'PASS' if passed else 'UNVERIFIED',
            'command': command, 'returnCode': result.returncode,
            'ranOneTest': bool(ran), 'skipped': bool(skipped),
            'outputTail': text[-1000:],
        })
    passed = all(item['status'] == 'PASS' for item in results)
    return {
        'status': 'PASS' if passed else 'FAIL',
        'evidenceType': 'protocol-simulation',
        'negativePaths': results,
        'reason': 'each negative path ran independently without skip' if passed
                  else 'one or more negative paths were missing, skipped, or failed',
    }


def build_report(source):
    layers = {
        'L3': l3_report(),
        'L4': l4_report(),
        'L5': {'status': 'NOT_RUN', 'evidenceType': 'synthetic-input',
               'reason': 'offline entry does not connect a device'},
        'L6': {'status': 'NOT_RUN', 'evidenceType': 'physical-input',
               'reason': 'offline entry does not perform physical acceptance'},
    }
    statuses = [layer['status'] for layer in layers.values()]
    overall = 'FAIL' if 'FAIL' in statuses else 'BLOCKED' if 'BLOCKED' in statuses else \
              'NOT_RUN' if 'NOT_RUN' in statuses else 'PASS'
    return {
        'schemaVersion': 1,
        'attempt': str(uuid.uuid4()),
        'requirement': NAV_MIN_01,
        'generatedAt': datetime.now(timezone.utc).isoformat(),
        'sourceCommit': source['commit'],
        'sourceTree': source,
        'status': overall,
        'layers': layers,
        'limitations': [
            'L4 protocol simulation does not execute production Shell/System/App owners.',
            'L3 NAV-MIN-01 remains unproven until a real cross-owner navigation fixture exists.',
            'L5/L6 are not executed by this offline entry.',
        ],
    }


def exit_code(status):
    return 0 if status == 'PASS' else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='write the report to this path')
    args = parser.parse_args(argv)
    if args.output and args.output.exists():
        parser.error(f'output already exists; refusing to overwrite: {args.output}')
    source = source_state()
    report = build_report(source)
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        try:
            with args.output.open('x', encoding='utf-8') as stream:
                stream.write(text)
        except FileExistsError:
            parser.error(f'output already exists; refusing to overwrite: {args.output}')
    else:
        print(text, end='')
    return exit_code(report['status'])


if __name__ == '__main__':
    raise SystemExit(main())
