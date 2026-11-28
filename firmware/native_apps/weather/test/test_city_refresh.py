"""Original Weather0.2.0 city/state/cache semantics through the actual Native App."""
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest

from test_app import BOOST, CORE, NAVIGATION, ROOT, GUI_INCLUDES, NAV_SOURCE


class CityRefreshTest(unittest.TestCase):
    def test_city_refresh_and_app_vertical_slice(self):
        with tempfile.TemporaryDirectory(prefix='weather-city-refresh-') as directory:
            temp = Path(directory)
            for name, text in {'brookesia/system_core.hpp': CORE,
                               'espocket/page_navigator.hpp': NAVIGATION,
                               'boost.cpp': '#include <boost/json/src.hpp>\n'}.items():
                path = temp / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            binary = temp / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror',
                '-pthread', '-DBOOST_NO_USER_CONFIG', '-I', str(temp), '-I', str(BOOST),
                *[flag for path in GUI_INCLUDES for flag in ('-I', str(path))], str(NAV_SOURCE),
                '-I', str(ROOT / 'include'), str(ROOT / 'src/weather_client.cpp'),
                str(ROOT / 'src/weather_city.cpp'), str(ROOT / 'src/weather_app.cpp'),
                str(ROOT / 'test/test_city_refresh.cpp'), str(temp / 'boost.cpp'), '-o', str(binary),
            ], check=True, timeout=90)
            subprocess.run([str(binary)], check=True, timeout=20)

    def test_actual_product_parser_in_both_themes(self):
        host = ROOT.parents[1] / 'test/host'
        sys.path.insert(0, str(host))
        from test_gui_parser_allocation import build, exercise
        inputs = os.environ.get('ESPOCKET_WEATHER_PRODUCT_INPUTS')
        dependencies = Path(inputs) if inputs else None
        component = (dependencies / 'brookesia_gui_interface' if dependencies else
                     ROOT.parents[1] / 'managed_components/espressif__brookesia_gui_interface')
        with tempfile.TemporaryDirectory(prefix='weather-city-document-') as directory:
            temp = Path(directory)
            binary = build(component, temp / 'parser', dependencies)
            staged = temp / 'res'
            shutil.copytree(ROOT / 'resources/launcher/res', staged)
            document = staged / 'gui.json'
            shutil.copy2(ROOT / 'resources/gui.json', document)
            for theme in ('light', 'dark'):
                palette = json.loads((ROOT.parents[1] / f'components/espocket_system/resources/{theme}_theme.json').read_text())
                groups = palette['assets'][0]['data']['colors']
                colors = {group + '.' + key: color for group, values in groups.items()
                          for key, color in values.items()}
                status, _, serialized = exercise(binary, document, colors=colors)
                self.assertEqual(status, 0, serialized)
                spec = json.loads(serialized)
                root = spec['screens'][0]
                picker = next(child for child in root['children'] if child['id'] == 'city_picker')
                self.assertTrue(picker['common_props']['hidden'])
                self.assertEqual(picker['style']['bg_color'], '${color.bg.base}')
                self.assertEqual(len(spec['images']), 6)
                hourly = next(child for child in root['children'] if child['id'] == 'hourly')
                self.assertEqual(len(hourly['children']), 8)
                for slot in hourly['children']:
                    self.assertEqual({child['id'] for child in slot['children']},
                                     {'time', 'icon', 'temperature', 'precipitation'})
                self.assertEqual(len(next(child for child in picker['children']
                                          if child['id'] == 'scroll')['children']), 15)

    def test_round_picker_actions_and_theme(self):
        document = json.loads((ROOT / 'resources/gui.json').read_text())
        root = document['assets'][0]
        nodes = {node['id']: node for node in root['children']}
        self.assertEqual(nodes['city']['events'][0],
            {'type': 'clicked', 'action': 'weather.city.open_picker'})
        self.assertEqual({event['type'] for event in nodes['city']['events'][1:]},
                         {'pressed', 'pressing', 'pressLost', 'released'})
        picker = nodes['city_picker']
        self.assertTrue(picker['commonProps']['hidden'])
        children = {node['id']: node for node in picker['children']}
        viewport = children['scroll']['placement']
        # A 300x300 viewport and the Cancel control both stay inside the round panel.
        for node in (children['scroll'], children['cancel']):
            frame = {k: float(node['placement'][k].removesuffix('dp'))
                     for k in ('x', 'y', 'width', 'height')}
            for x in (frame['x'], frame['x'] + frame['width']):
                for y in (frame['y'], frame['y'] + frame['height']):
                    self.assertLessEqual((x - 233) ** 2 + (y - 233) ** 2, 233 ** 2)
        self.assertEqual(viewport['width'], '300dp')
        content = children['scroll']['children']
        favorites = [n for n in content if n['id'].startswith('favorite_')]
        results = [n for n in content if n['id'].startswith('result_')]
        self.assertEqual(len(favorites), 6)
        self.assertEqual(len(results), 5)
        for index, row in enumerate(favorites):
            self.assertEqual(row['children'][0]['events'][0]['action'], f'weather.city.favorite.select.{index}')
            self.assertEqual(row['children'][1]['events'][0]['action'], f'weather.city.favorite.delete.{index}')
        def walk(node):
            yield node
            for child in node.get('children', []):
                yield from walk(child)
        for node in walk(picker):
            style = node.get('style', {})
            if 'bgColor' in style:
                self.assertEqual(style['bgColor'], '${color.bg.base}')
            if 'textColor' in style:
                self.assertEqual(style['textColor'], '${color.text.default}')
        source = (ROOT / 'src/weather_app.cpp').read_text()
        self.assertNotIn('weather.refresh.manual', source)
        self.assertNotIn('brookesia.general.weather', source)  # No implicit old Store namespace migration.


if __name__ == '__main__':
    unittest.main()
