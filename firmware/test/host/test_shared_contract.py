"""Checks the shared protocol mapping and Native Hello scenario contract."""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from firmware.test.shared.native_hello import run_native_hello
from firmware.test.shared.protocol import (
    DEVICE_OPERATIONS,
    DEVICE_OPERATION_ALIASES,
    HOST_CONTROL_OPERATIONS,
    normalize_evidence,
    normalize_snapshot,
)


class Client:
    def __init__(self, initial=None):
        self.calls = []
        self.initial = initial or {'surface': 'watch_face', 'display': True,
                                   'foregroundAppId': '', 'inputBusy': False}

    def snapshot(self):
        self.calls.append(('snapshot',))
        return self.initial

    def touch(self, name, expected, start, end=None):
        self.calls.append(('touch', name, expected, start, end))

    def power(self, name, expected, *, quiet_window=0):
        self.calls.append(('power', name, expected))

    def release(self):
        self.calls.append(('release',))

    def stop(self):
        self.calls.append(('stop',))


class SharedContractTests(unittest.TestCase):
    def test_host_aliases_normalize_without_overwriting_canonical_fields(self):
        self.assertEqual(DEVICE_OPERATION_ALIASES, {
            'touch': 'stimulus.touch', 'power_short': 'stimulus.powerShort',
        })
        self.assertEqual(normalize_snapshot({
            'observation_seq': 3, 'display_state': 'on',
            'foreground_app_id': 'legacy', 'page_id': 'root',
            'can_back': False,
        }), {
            'seq': 3, 'display': 'on', 'foregroundAppId': 'legacy',
            'pageId': 'root', 'canBack': False,
        })
        self.assertEqual(normalize_evidence({
            'observation_seq': 3, 'state_revision': 4,
            'observationSeq': 9,
        }), {'observationSeq': 9, 'stateRevision': 4})

    def test_host_clock_is_not_a_device_operation(self):
        self.assertIn('stimulus.powerShort', DEVICE_OPERATIONS)
        self.assertIn('stimulus.touch', DEVICE_OPERATIONS)
        self.assertNotIn('input_tick', DEVICE_OPERATIONS)
        self.assertEqual(HOST_CONTROL_OPERATIONS, {'input_tick'})

    def test_native_hello_uses_one_shared_path_and_lifecycle_boundary(self):
        client = Client()
        profile = {
            'up': ([233, 350], [233, 130]),
            'native_tap': [233, 233],
            'detail_tap': [300, 300],
            'edge_back': ([100, 100], [100, 300]),
        }
        run_native_hello(client, profile)
        self.assertEqual([call[0] for call in client.calls], [
            'snapshot', 'touch', 'touch', 'touch', 'touch', 'power', 'release', 'stop',
        ])
        self.assertEqual(client.calls[1][2]['surface'], 'launcher')
        self.assertEqual(client.calls[2][2]['foregroundAppId'], 'espocket.app.hello')
        self.assertEqual(client.calls[3][2]['pageId'], 'detail')
        self.assertEqual(client.calls[4][2]['pageId'], 'root')
        self.assertEqual(client.calls[5][2]['surface'], 'watch_face')

    def test_native_hello_does_not_stimulate_when_input_is_busy(self):
        client = Client({'surface': 'watch_face', 'display': True,
                         'foregroundAppId': '', 'inputBusy': True})
        with self.assertRaisesRegex(RuntimeError, 'occupied input'):
            run_native_hello(client, {})
        self.assertEqual(client.calls, [('snapshot',)])


if __name__ == '__main__':
    unittest.main()
