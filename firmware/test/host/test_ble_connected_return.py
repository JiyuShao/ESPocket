"""Connected real Profile/Endpoint teardown, including synchronous NimBLE events.

This Host component seam is not a physical peer or complete Product acceptance.
"""
import os
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
HID = ROOT / 'firmware/components/espocket_hid'
FIXTURE = ROOT / 'firmware/test/host/fixtures/ble_connected_return'


def run(argv, **kwargs):
    print('COMMAND ' + json.dumps([str(value) for value in argv]), flush=True)
    return subprocess.run(argv, **kwargs)


class BleConnectedReturnTest(unittest.TestCase):
    def test_connected_release_and_stop_accept_synchronous_notify_tx(self):
        with tempfile.TemporaryDirectory(prefix='ble-connected-return-') as directory:
            attempt = Path(directory)
            hal = attempt / 'hal'
            source = Path(os.environ.get('ESPOCKET_BLE_HAL_SOURCE',
                                        ROOT / 'firmware/managed_components/espressif__brookesia_hal_adaptor'))
            run(['python3', str(ROOT / 'scripts/firmware/prepare_patched_component.py'),
                            '--source', str(source), '--manifest',
                            str(ROOT / 'firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json'),
                            '--output', str(hal)], check=True, stdout=subprocess.DEVNULL)
            # Existing transport/store fake, with the omitted synchronous event
            # supplied by NimBLE ble_gatts_notify_custom -> ble_gap_notify_tx_event.
            transport = (HID / 'test/fakes/nimble_fake.hpp').read_text()
            transport = transport.replace('#include <array>', '#include <array>\n#include <functional>')
            transport = transport.replace('inline int ble_gatts_notify_custom(',
                                          'inline std::function<void(ble_gap_event*)> notify_callback;\n'
                                          '#define BLE_GAP_EVENT_NOTIFY_TX 5\n'
                                          'inline int ble_gatts_notify_custom(')
            transport = transport.replace('notifications.push_back(a);return 0;',
                                          'notifications.push_back(a);'
                                          'if(notify_callback){ble_gap_event e{};e.type=BLE_GAP_EVENT_NOTIFY_TX;notify_callback(&e);}'
                                          'return 0;')
            (attempt / 'nimble_fake.hpp').write_text(transport)
            (attempt / 'esp_timer.h').write_text('#pragma once\n#include "nimble_fake.hpp"\n')
            binary = attempt / 'connected-return'
            run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                            '-Wall', '-Wextra', '-Werror', '-DESP_PLATFORM',
                            '-I', str(attempt), '-I', str(HID / 'test/fakes'),
                            '-I', str(hal / 'include'), '-I', str(hal / 'src/bluetooth/ble'),
                            '-I', str(HID / 'include'), str(FIXTURE / 'lifecycle.cpp'),
                            str(HID / 'src/board_endpoint.cpp'), str(HID / 'src/mouse_endpoint.cpp'),
                            str(hal / 'src/bluetooth/ble/mouse_profile.cpp'), '-o', str(binary)], check=True)
            control = run([str(binary), 'old-transport-control'], capture_output=True,
                                     text=True, timeout=3)
            self.assertEqual(control.returncode, 0, control.stderr)
            self.assertIn('STOP_COMPLETE', control.stdout)
            print('OLD_TRANSPORT_CONTROL raw=' + str(control.returncode) + '\n' + control.stdout, flush=True)
            try:
                actual = run([str(binary)], capture_output=True, text=True, timeout=3)
            except subprocess.TimeoutExpired as error:
                self.fail('Connected release/stop blocked: ' + str(error.stdout))
            self.assertEqual(actual.returncode, 0, actual.stderr)
            self.assertIn('NOTIFY_TX_CALLBACK_EXIT', actual.stdout)
            self.assertIn('STOP_COMPLETE', actual.stdout)


if __name__ == '__main__':
    unittest.main()
