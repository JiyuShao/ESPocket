"""Hourly data and GUI projection through the real Weather source/Worker/App."""
import os
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_app import BOOST, CORE, NAVIGATION, ROOT, GUI_INCLUDES, NAV_SOURCE
from test_source import HTTP_STUB


class HourlyTest(unittest.TestCase):
    def compile_and_run(self, name, app=False):
        with tempfile.TemporaryDirectory(prefix='weather-hourly-') as directory:
            temp = Path(directory)
            contents = {'boost.cpp': '#include <boost/json/src.hpp>\n'}
            if app:
                contents.update({'brookesia/system_core.hpp': CORE,
                                 'espocket/page_navigator.hpp': NAVIGATION})
            else:
                contents.update({'esp_http_client.h': HTTP_STUB,
                                 'esp_crt_bundle.h': '#pragma once\ninline int esp_crt_bundle_attach(void*){return 0;}\n',
                                 'lwip/sockets.h': '#pragma once\n#define SHUT_RDWR 2\ninline int weather_test_shutdown(int,int){return 0;}\n#define shutdown weather_test_shutdown\n'})
            for relative, text in contents.items():
                file = temp / relative
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text)
            argv = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror',
                    '-pthread', '-DBOOST_NO_USER_CONFIG', '-I', str(temp), '-I', str(BOOST),
                    '-I', str(ROOT / 'include'), str(ROOT / 'src/weather_client.cpp'),
                    str(ROOT / 'src/weather_city.cpp'), str(temp / 'boost.cpp')]
            if app:
                argv += [str(ROOT / 'src/weather_app.cpp'), str(NAV_SOURCE),
                         *[flag for path in GUI_INCLUDES for flag in ('-I', str(path))]]
            else:
                argv += ['-DESP_PLATFORM']
            argv += [str(ROOT / 'test' / name), '-o', str(temp / 'test')]
            subprocess.run(argv, check=True, timeout=90)
            subprocess.run([str(temp / 'test')], check=True, timeout=20)

    def test_compact_round_hourly_layout(self):
        root = json.loads((ROOT / 'resources/gui.json').read_text())['assets'][0]
        nodes = {n['id']: n for n in root['children']}
        bar = nodes['hourly']
        self.assertFalse(bar['commonProps']['scrollable'])
        self.assertEqual(len(bar['children']), 8)
        for node in (nodes['hourly_title'], bar):
            frame = {k: float(node['placement'][k].removesuffix('dp'))
                     for k in ('x', 'y', 'width', 'height')}
            for x in (frame['x'], frame['x'] + frame['width']):
                for y in (frame['y'], frame['y'] + frame['height']):
                    self.assertLessEqual((x - 233) ** 2 + (y - 233) ** 2, 233 ** 2)
        for i, slot in enumerate(bar['children']):
            self.assertEqual(slot['placement']['x'], f'{i * 36}dp')
            self.assertFalse(slot['commonProps']['scrollable'])
            self.assertEqual({n['id'] for n in slot['children']},
                             {'time', 'icon', 'temperature', 'precipitation'})
            for child in slot['children']:
                self.assertNotIn('events', child)
                if child['type'] == 'label':
                    self.assertEqual(child['style']['textColor'], '${color.text.default}')

    def test_actual_http_hourly_slots_and_units(self):
        self.compile_and_run('test_hourly_source.cpp')

    def test_actual_app_hourly_lifecycle(self):
        self.compile_and_run('test_hourly_app.cpp', app=True)


if __name__ == '__main__':
    unittest.main()
