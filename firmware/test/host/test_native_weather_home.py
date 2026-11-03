"""Static host contract for the Native Weather home registration."""
from pathlib import Path
import unittest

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


if __name__ == "__main__":
    unittest.main()
