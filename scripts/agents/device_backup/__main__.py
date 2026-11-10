"""Real subprocess CLI. Only explicit offline fixtures can enter this candidate."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from .package import digest, fixed_host


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--go', type=Path)
    parser.add_argument('--fault')
    parser.add_argument('--verify-source', type=Path)
    parser.add_argument('--verify-source-sha256')
    parser.add_argument('--rss-limit', type=int, default=192*1024*1024)
    args = parser.parse_args(argv)
    try:
        binding = json.loads(args.go.read_text()) if args.go else None
        # These are offline fixture credentials, never a Device GO or policy upgrade.
        if (not isinstance(binding, dict) or set(binding) != {'mode', 'device_go', 'package_manifest_sha256'}
                or binding['mode'] != 'OFFLINE_FAKE_ONLY' or binding['device_go'] is not False
                or binding['package_manifest_sha256'] != args.manifest_sha256):
            raise ValueError('NO_DEVICE_GO: explicit fixed offline fixture binding required')
        # Offline fixtures must be disposable temporary repositories, never the
        # production Store. No environment toggle enables a fake production run.
        fixture_root = Path(os.environ['ESPOCKET_DEVICE_ROOT']).resolve()
        allowed = (Path(tempfile.gettempdir()).resolve(), Path('/private/tmp'), Path('/tmp').resolve())
        if not any(fixture_root.is_relative_to(p) and fixture_root != p for p in allowed):
            raise ValueError('offline runner refuses non-temporary managed Store')
        marker_path = fixture_root/'offline-fixture.json'
        if marker_path.is_symlink():
            raise ValueError('offline fixture marker symlink')
        marker = json.loads(marker_path.read_text())
        if marker != {'kind': 'OFFLINE_FAKE_STORE', 'root': str(fixture_root)}:
            raise ValueError('explicit isolated offline Store fixture required')
        host = fixed_host(args.package, args.manifest_sha256)
        from ..device import require_managed
        from .. import device
        input_binding = {'package': str(args.package), 'manifest_sha256': args.manifest_sha256,
            'modules': {name: {'path': str(Path(module.__file__).resolve()),
                               'sha256': digest(module.__file__)}
                        for name, module in vars(host).items()},
            'bootstrap': {'path': str(Path(__file__).resolve()), 'sha256': digest(__file__)},
            'backend': {'path': str(Path(device.__file__).resolve()), 'sha256': digest(device.__file__)}}
        lease = require_managed('/dev/offline-backup', stages=('backup', 'verify'), recovery_allowed=True)
        if not lease.get('command', {}).get('recovery'):
            raise ValueError('offline fixture requires recovery read-only stage')
        if lease['command']['stage'] == 'verify':
            if not args.verify_source or not args.verify_source_sha256 or args.fault:
                raise ValueError('verify requires fixed existing backup evidence and no transport')
            result = host.runner.verify_existing(report_path=os.environ['ESPOCKET_DEVICE_REPORT'],
                identity=lease['identity'], source_path=args.verify_source,
                source_sha256=args.verify_source_sha256, input_binding=input_binding)
        else:
            if args.verify_source or args.verify_source_sha256:
                raise ValueError('backup cannot consume a verify-source')
            result = host.runner.run(report_path=os.environ['ESPOCKET_DEVICE_REPORT'],
                                     identity=lease['identity'], fault=args.fault, rss_limit=args.rss_limit, input_binding=input_binding)
        return 0 if result['status'] == 'PASS' else 2
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
