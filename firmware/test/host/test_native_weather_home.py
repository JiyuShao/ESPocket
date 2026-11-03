"""Static host contract for the Native Weather home registration."""
from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest

from test_gui_parser_allocation import build, exercise

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'native_apps/weather/test'))
from visual_probe import verify_png, verify_temperature_font

ROOT = Path(__file__).resolve().parents[2]


class NativeWeatherHomeTest(unittest.TestCase):
    def test_system_registers_weather_and_app_owns_async_fetch(self):
        system = (ROOT / "components/espocket_system/src/system.cpp").read_text()
        app = (ROOT / "native_apps/weather/src/weather_app.cpp").read_text()
        client = (ROOT / "native_apps/weather/src/weather_client.cpp").read_text()
        self.assertIn("std::make_shared<WeatherApp>()", system)
        self.assertIn('install_navigated_app(weather', system)
        self.assertIn("weather.tick", app)
        self.assertIn("generation != generation_", client)
        self.assertIn("esp_http_client_open", client)
        self.assertIn("esp_http_client_cleanup", client)

    def test_home_is_a_valid_product_gui_document_in_both_themes(self):
        # Use the real pinned parser, rather than accepting arbitrary JSON spellings.
        components = ROOT / 'managed_components'
        with tempfile.TemporaryDirectory(prefix='weather-product-document-') as directory:
            temporary = Path(directory)
            binary = build(components / 'espressif__brookesia_gui_interface', temporary / 'parser')
            # Core loads this JSON with the Native App's staged res directory as base_dir.
            staged = temporary / 'res'
            shutil.copytree(ROOT / 'native_apps/weather/resources/launcher/res', staged)
            document = staged / 'gui.json'
            shutil.copy2(ROOT / 'native_apps/weather/resources/gui.json', document)
            for theme in ('light', 'dark'):
                palette = json.loads((ROOT / f'components/espocket_system/resources/{theme}_theme.json').read_text())
                groups = palette['assets'][0]['data']['colors']
                colors = {group + '.' + key: color for group, values in groups.items()
                          for key, color in values.items()}
                status, _, serialized = exercise(binary, document, colors=colors)
                self.assertEqual(status, 0, serialized)
                parsed = json.loads(serialized)
                self.assertEqual({image['id'] for image in parsed['images']},
                                 {'icon_clear', 'icon_partly_cloudy', 'icon_overcast',
                                  'icon_rain', 'icon_snow', 'icon_thunder'})
                for image in parsed['images']:
                    self.assertTrue(Path(image['src']).is_file(), image['src'])
                screen = parsed['screens'][0]
                self.assertEqual(screen['style']['bg_color'], '${color.bg.base}')
                fields = {child['id']: child for child in screen['children']}
                self.assertEqual(fields['temperature']['style']['font_size'], 48)
                self.assertEqual(fields['temperature']['style']['font'], 'zh_CN')
                self.assertEqual(fields['status']['style']['font_size'], 16)
                self.assertEqual(fields['icon']['type'], 'Image')
                for label in fields.values():
                    if label['type'] == 'Label':
                        self.assertEqual(label['style']['text_color'], '${color.text.default}')
            provenance = json.loads((ROOT / 'native_apps/weather/resources/original-source.json').read_text())
            for asset in provenance['assets']:
                verify_png(staged / asset['staged_member'], asset['sha256'])
            verify_temperature_font(ROOT.parent, components, temporary / 'font', 'zh_CN', 48)


if __name__ == "__main__":
    unittest.main()
