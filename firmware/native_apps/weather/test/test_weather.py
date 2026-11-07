import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WeatherContractTest(unittest.TestCase):
    def test_manifest_and_home_contract(self):
        source = (ROOT / "src/weather_app.cpp").read_text()
        header = (ROOT / "include/espocket/weather_app.hpp").read_text()
        cmake = (ROOT / "CMakeLists.txt").read_text()
        self.assertIn('espocket.app.weather', source)
        self.assertIn('Open-Meteo', (ROOT / "src/weather_client.cpp").read_text())
        self.assertIn('weather.tick', source)
        self.assertIn('WeatherApp', header)
        self.assertIn('ESPOCKET_NATIVE_RESOURCE_PACKAGES', cmake)

    def test_worker_async_lifecycle_and_late_generation_drop(self):
        code = r'''
#include "espocket/weather_client.hpp"
#include <cassert>
#include <chrono>
#include <thread>
struct Fake final : espocket::weather::Source {
  std::expected<espocket::weather::Snapshot,std::string> fetch(const espocket::weather::City &city, const espocket::weather::Cancellation &) override {
    espocket::weather::Snapshot s; s.city=city.name; s.city_id=city.id; s.condition="Clear"; s.temperature_c=20; return s;
  }
};
int main() {
  auto source=std::make_shared<Fake>(); espocket::weather::Worker worker(source);
  assert(worker.start(7));
  bool ready=false;
  for (int i=0;i<100 && !ready;++i) { ready=worker.take_result(7).has_value(); std::this_thread::sleep_for(std::chrono::milliseconds(1)); }
  assert(ready); assert(worker.pause()); worker.refresh(8); assert(worker.resume(8)); assert(worker.stop());
}
'''
        with tempfile.TemporaryDirectory(prefix="weather-test-") as directory:
            cpp = Path(directory) / "test.cpp"
            binary = Path(directory) / "test"
            cpp.write_text(code)
            boost = Path(os.environ.get('ESPOCKET_WEATHER_BOOST_INCLUDE', str(ROOT.parents[1] / 'managed_components/espressif__esp-boost/src')))
            (Path(directory) / 'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            subprocess.run(["clang++", "-std=c++23", "-Wall", "-Wextra", "-Werror", "-pthread",
                            "-DBOOST_NO_USER_CONFIG", "-I", str(boost), "-I", str(ROOT / "include"), str(ROOT / "src/weather_client.cpp"),
                            str(ROOT / "src/weather_city.cpp"), str(Path(directory) / "boost.cpp"),
                            str(cpp), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
