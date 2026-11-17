import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import adapter

def policy(**changes):
    value = {'request_response_bytes': 20, 'required_chip_id': 9,
             'forbidden_flags_mask': 5, 'flash_crypt_cnt_rule': 'bit_count_even',
             'supported_values': None, 'evidence': ['offline-parser-contract']}
    value.update(changes)
    return value

class SecurityGateSplit(unittest.TestCase):
    def test_preopen_accepts_unknown_api_value_but_requires_shape(self):
        got = adapter.validate_security_capture_contract(policy())
        self.assertIsNone(got['supported_values'])
    def test_preopen_rejects_missing_shape(self):
        for key, value in [('request_response_bytes', 0), ('required_chip_id', 8),
                           ('forbidden_flags_mask', 0), ('flash_crypt_cnt_rule', 'unknown')]:
            with self.subTest(key=key):
                with self.assertRaises(adapter.Refused):
                    adapter.validate_security_capture_contract(policy(**{key: value}))
    def test_optional_api_allowlist_is_validated_without_being_required(self):
        self.assertEqual(adapter.validate_security_capture_contract(policy(supported_values=[1]))['supported_values'], [1])
        with self.assertRaises(adapter.Refused):
            adapter.validate_security_capture_contract(policy(supported_values=['1']))

if __name__ == '__main__': unittest.main(verbosity=2)
