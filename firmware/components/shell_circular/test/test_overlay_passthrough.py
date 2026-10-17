"""Empty SystemTop screens must let touches reach the underlying surface."""
import json
from pathlib import Path
import unittest

OWNER = Path(__file__).resolve().parents[1]


class OverlayPassthroughTest(unittest.TestCase):
    def test_empty_overlay_screens_do_not_capture_input(self):
        assets = {asset['id']: asset for asset in
                  json.loads((OWNER / 'resources/gui.json').read_text())['assets']}
        for flow in ('quick_settings_flow', 'overlay_flow'):
            for screen_id in assets[flow]['screens']:
                screen = assets[screen_id]
                if screen.get('children'):
                    continue
                with self.subTest(screen=screen_id):
                    # Mounting clears HIDDEN on the active screen, including
                    # a flow's initial/closed screen. Hidden is not an input fence.
                    self.assertIs(screen.get('commonProps', {}).get('clickable'), False)
                    self.assertIs(screen.get('commonProps', {}).get('scrollable'), False)


if __name__ == '__main__':
    unittest.main()
