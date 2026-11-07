"""Details data, release paging and actual public navigation component checks."""
import json
import unittest
import test_hourly
from test_app import ROOT

class DetailsTest(unittest.TestCase):
    def test_actual_http_details(self):
        test_hourly.HourlyTest.compile_and_run(self, 'test_details_source.cpp')

    def test_app_input_and_real_navigator(self):
        test_hourly.HourlyTest.compile_and_run(self, 'test_details_app.cpp', app=True)

    def test_static_round_detail_panels(self):
        root = json.loads((ROOT / 'resources/gui.json').read_text())['assets'][0]
        nodes = {n['id']: n for n in root['children']}
        for key in ('details', 'forecast'):
            panel = nodes[key]
            self.assertTrue(panel['commonProps']['hidden'])
            self.assertFalse(panel['commonProps']['scrollable'])
            frame = {k: float(panel['placement'][k].removesuffix('dp')) for k in ('x','y','width','height')}
            for x in (frame['x'], frame['x'] + frame['width']):
                for y in (frame['y'], frame['y'] + frame['height']):
                    self.assertLessEqual((x-233)**2 + (y-233)**2, 233**2)
            for child in panel['children']:
                if child['type'] == 'label':
                    self.assertEqual(child['style']['textColor'], '${color.text.default}')
                    self.assertGreaterEqual(int(child['style']['fontSize'].removesuffix('sp')), 14)
                self.assertFalse(child['commonProps']['clickable'])
        self.assertEqual(len([n for n in nodes['forecast']['children'] if n['id'].startswith('day_')]), 7)
        actions = set()
        for node in [root, nodes['city'], nodes['details'], nodes['forecast']]:
            pointer = [event for event in node['events'] if event['action'].startswith('weather.pointer.')]
            self.assertEqual({event['type'] for event in pointer}, {'pressed','pressing','pressLost','released'})
            names = {event['action'] for event in pointer}
            self.assertEqual(len(names), 1)
            self.assertTrue(actions.isdisjoint(names))
            actions.update(names)
        def readonly(node):
            self.assertFalse(node['commonProps']['clickable'])
            for child in node.get('children', []):
                readonly(child)
        readonly(nodes['hourly'])
        for key in ('details', 'forecast'):
            for child in nodes[key]['children']:
                readonly(child)


if __name__ == '__main__':
    unittest.main()
