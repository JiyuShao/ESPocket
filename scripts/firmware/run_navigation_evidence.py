#!/usr/bin/env python3
"""Create an immutable offline NAV-MIN-01 layered evidence report."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
L4_MODULES = (
    'firmware.test.host.test_device_test_runner',
    'firmware.test.host.test_device_test_cli',
)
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
    command, result = run_unittest(L4_MODULES)
    text = output(result)
    negative_paths = [
        {'name': name, 'test': test, 'status': 'PASS' if result.returncode == 0 else 'UNVERIFIED'}
        for name, test in NEGATIVE_PATHS
    ]
    return {
        'status': 'PASS' if result.returncode == 0 else 'FAIL',
        'evidenceType': 'protocol-simulation',
        'command': command,
        'returnCode': result.returncode,
        'negativePaths': negative_paths,
        'reason': 'controlled transport and report-state tests passed' if result.returncode == 0
                  else 'controlled transport/report tests failed',
        'outputTail': text[-4000:],
    }


def build_report():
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
        'requirement': NAV_MIN_01,
        'generatedAt': datetime.now(timezone.utc).isoformat(),
        'sourceCommit': source_commit(),
        'status': overall,
        'layers': layers,
        'limitations': [
            'L4 protocol simulation does not execute production Shell/System/App owners.',
            'L3 NAV-MIN-01 remains unproven until a real cross-owner navigation fixture exists.',
            'L5/L6 are not executed by this offline entry.',
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='write the report to this path')
    args = parser.parse_args(argv)
    report = build_report()
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
    else:
        print(text, end='')
    return 0 if report['status'] in ('PASS', 'NOT_RUN') else 1


if __name__ == '__main__':
    raise SystemExit(main())
