"""Exercise the production ESP HTTP path with deterministic transport responses."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BOOST = Path(os.environ.get('ESPOCKET_WEATHER_BOOST_INCLUDE', str(ROOT.parents[1] / 'managed_components/espressif__esp-boost/src')))

HTTP_STUB = r'''
#pragma once
#include <algorithm>
#include <atomic>
#include <condition_variable>
#include <mutex>
#include <cstring>
#include <string>
#include <vector>
using esp_err_t = int;
using esp_http_client_handle_t = void *;
constexpr int ESP_OK = 0;
struct esp_http_client_config_t {
 const char *url = nullptr; int timeout_ms = 0; int buffer_size = 0;
 esp_err_t (*crt_bundle_attach)(void *) = nullptr;
};
namespace transport {
inline std::string body,air_body,active_body; inline std::vector<std::string> urls; inline std::vector<size_t> received; inline size_t offset = 0; inline int status = 200;
inline int chunk = 37, open_error = 0, read_error_at = -1, headers = -2;
inline bool complete = true, cleaned = false, closed = false, tls = false;
inline std::string url;
inline bool block_read=false,read_entered=false,canceled=false;
inline std::mutex mutex; inline std::condition_variable changed;
inline void reset(std::string value) {
 body = std::move(value); air_body.clear(); urls.clear(); received.clear(); offset = 0; status = 200; chunk = 37;
 open_error = 0; read_error_at = -1; headers = -2; complete = true;
 cleaned = closed = tls = false; block_read=read_entered=canceled=false;
}
}
inline void *esp_http_client_init(const esp_http_client_config_t *c) {
 transport::url = c->url; transport::urls.push_back(transport::url); transport::active_body=transport::url.find("air-quality-api.")!=std::string::npos?transport::air_body:transport::body; transport::offset=0; transport::tls = c->crt_bundle_attach != nullptr;
 return reinterpret_cast<void *>(1);
}
inline int esp_http_client_open(void *, int) { return transport::open_error; }
inline long long esp_http_client_fetch_headers(void *) {
 return transport::headers == -2 ? static_cast<long long>(transport::active_body.size()) : transport::headers;
}
inline int esp_http_client_get_status_code(void *) { return transport::status; }
inline bool esp_http_client_is_complete_data_received(void *) {
 return transport::complete && transport::offset == transport::active_body.size();
}
inline int esp_http_client_read(void *, char *out, int maximum) {
 {std::unique_lock lock(transport::mutex);
  if(transport::block_read){transport::read_entered=true;transport::changed.notify_all();
   transport::changed.wait(lock,[]{return transport::canceled;});return -1;}}
 if (transport::read_error_at >= 0 && transport::offset >= static_cast<size_t>(transport::read_error_at)) return -1;
 auto n = std::min({static_cast<size_t>(maximum), static_cast<size_t>(transport::chunk),
                    transport::active_body.size() - transport::offset});
 std::memcpy(out, transport::active_body.data() + transport::offset, n);
 transport::offset += n; return static_cast<int>(n);
}
inline int esp_http_client_get_socket(void *) {return 17;}
inline int esp_http_client_close(void *) { transport::closed = true; transport::received.push_back(transport::offset); return 0; }
inline int esp_http_client_cleanup(void *) { transport::cleaned = true; return 0; }
'''


class SourceTest(unittest.TestCase):
    def test_actual_http_response_and_schema(self):
        with tempfile.TemporaryDirectory(prefix='weather-source-') as directory:
            temp = Path(directory)
            (temp / 'esp_http_client.h').write_text(HTTP_STUB)
            (temp / 'esp_crt_bundle.h').write_text(
                '#pragma once\ninline int esp_crt_bundle_attach(void *) { return 0; }\n')
            (temp / 'lwip').mkdir()
            (temp / 'lwip/sockets.h').write_text(
                '#pragma once\n#define SHUT_RDWR 2\n'
                'inline int weather_test_shutdown(int socket,int) {if(socket!=17)return -1;'
                'std::lock_guard lock(transport::mutex);transport::canceled=true;'
                'transport::changed.notify_all();return 0;}\n#define shutdown weather_test_shutdown\n')
            (temp / 'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            binary = temp / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror',
                '-pthread', '-DESP_PLATFORM', '-DBOOST_NO_USER_CONFIG', '-I', str(temp),
                '-I', str(ROOT / 'include'), '-I', str(BOOST),
                str(ROOT / 'src/weather_client.cpp'), str(ROOT / 'src/weather_city.cpp'), str(ROOT / 'test/test_source.cpp'),
                str(temp / 'boost.cpp'), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)

    def test_home_uses_product_theme_and_real_font_sizes(self):
        document = json.loads((ROOT / 'resources/gui.json').read_text())
        root = document['assets'][0]
        self.assertEqual(root['style']['bgColor'], '${color.bg.base}')
        labels = {node['id']: node for node in root['children']}
        self.assertEqual(set(labels), {'city', 'icon', 'temperature', 'range', 'humidity', 'status', 'city_picker', 'hourly', 'hourly_title', 'details', 'forecast'})
        self.assertEqual(labels['icon']['type'], 'image')
        self.assertEqual(labels['icon']['bindings'], {'imageProps.src': 'imageProps.src', 'commonProps.hidden': 'commonProps.hidden'})
        for key, size in {'city': 18, 'temperature': 48, 'range': 18,
                          'humidity': 18, 'status': 16}.items():
            self.assertEqual(labels[key]['style']['fontSize'], f'{size}sp')
            self.assertEqual(labels[key]['style']['font'], '${font.zh_CN}' if key == 'temperature' else '${font.default}')
            self.assertEqual(labels[key]['style']['textColor'], '${color.text.default}')
            self.assertEqual(labels[key]['bindings'], {'labelProps.text': 'labelProps.text', **({'commonProps.hidden':'commonProps.hidden'} if key != 'city' else {})})


if __name__ == '__main__':
    unittest.main()
