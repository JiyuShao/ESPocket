"""Static host contract for the Native Weather home registration."""
from pathlib import Path
import json
import tempfile
import unittest

from test_gui_parser_allocation import build, exercise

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
            binary = build(components / 'espressif__brookesia_gui_interface', Path(directory) / 'parser')
            document = ROOT / 'native_apps/weather/resources/gui.json'
            for theme in ('light', 'dark'):
                palette = json.loads((ROOT / f'components/espocket_system/resources/{theme}_theme.json').read_text())
                groups = palette['assets'][0]['data']['colors']
                colors = {group + '.' + key: color for group, values in groups.items()
                          for key, color in values.items()}
                status, _, serialized = exercise(binary, document, colors=colors)
                self.assertEqual(status, 0, serialized)
                screen = json.loads(serialized)['screens'][0]
                self.assertEqual(screen['style']['bg_color'], '${color.bg.base}')
                fields = {child['id']: child for child in screen['children']}
                self.assertEqual(fields['temperature']['style']['font_size'], 48)
                self.assertEqual(fields['status']['style']['font_size'], 16)
                for label in fields.values():
                    self.assertEqual(label['style']['text_color'], '${color.text.default}')


if __name__ == "__main__":
    unittest.main()
