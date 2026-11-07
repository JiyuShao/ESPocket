"""Validate the approved Launcher artwork independently of weather content icons."""
import hashlib
import json
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[4]
LAUNCHER = ROOT / 'firmware/native_apps/weather/resources/launcher'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LauncherIconTest(unittest.TestCase):
    def test_approved_artwork_and_native_image_set(self):
        self.assertEqual(digest(LAUNCHER / 'source/weather.svg'),
                         '2abc71d5234165b51aa4412ec298dd5b7ee4eea373360c7b1d69040ea28cbe93')
        png = LAUNCHER / 'res/images/launcher_icon.png'
        self.assertEqual(digest(png),
                         '3181920379caca1334876e6a3b392baa0dc4cb48daa8c25b3c32b137b15b09b9')
        data = png.read_bytes()
        self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(data[12:16], b'IHDR')
        # RGBA, 8 bits per channel: alpha is retained for Launcher composition.
        self.assertEqual(struct.unpack('>IIBBBBB', data[16:29]), (64, 64, 8, 6, 0, 0, 0))
        self.assertEqual(json.loads((LAUNCHER / 'resource-package.json').read_text()),
                         {'app_id': 'espocket.app.weather'})
        self.assertEqual(json.loads((LAUNCHER / 'res/images/index.json').read_text()), {
            'type': 'imageSet', 'images': [{'id': 'launcher_icon', 'src': 'launcher_icon.png',
                                          'width': 64, 'height': 64}]})

    def test_generator_manifest_tracks_weather_and_all_existing_outputs(self):
        manifest = json.loads((ROOT / 'scripts/firmware/icons/manifest.json').read_text())
        weather = [entry for entry in manifest['outputs'] if entry['name'] == 'weather']
        self.assertEqual(len(weather), 1)
        self.assertEqual(ROOT / weather[0]['svg'], LAUNCHER / 'source/weather.svg')
        self.assertEqual(ROOT / weather[0]['png'], LAUNCHER / 'res/images/launcher_icon.png')
        for entry in manifest['outputs']:
            with self.subTest(icon=entry['name']):
                self.assertEqual((entry['width'], entry['height']), (64, 64))
                for kind in ('svg', 'png'):
                    self.assertEqual(digest(ROOT / entry[kind]), entry[kind + '_sha256'])
        self.assertEqual(digest(ROOT / manifest['header']), manifest['header_sha256'])

    def test_original_colored_weather_content_is_preserved(self):
        expected = {
            'clear': '7af440127393325e209deb58d40850d5aad5c7152d78e1bb7ae07fa8ea4b39d9',
            'overcast': '71d37c70b9206c668088e0e193e133c8175d05f00bbe6b44d35361ea38629fdb',
            'partly_cloudy': 'c46b7fb19f9a4db26fbf8ab4025d20eac0a8c7beb3081274324afba02bd83075',
            'rain': '8be0efc542310ab7471617191465da5ca8eb0ae96a2cc863bbb6df5835f6456b',
            'snow': 'fbe2245546eeae4556cee57168e4326132babfafc849e4922d95ec1049f7a5e2',
            'thunder': '2899f032ca00f7546ad56658a4c1f727cd3b4d940f235c5e3193cb9f0eb2da9c',
        }
        for name, sha256 in expected.items():
            with self.subTest(condition=name):
                self.assertEqual(digest(LAUNCHER / f'res/weather/icon_{name}.png'), sha256)


if __name__ == '__main__':
    unittest.main()
