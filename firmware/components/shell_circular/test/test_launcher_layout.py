"""Validate the actual Launcher resource against round-screen touch geometry."""
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

OWNER = Path(__file__).resolve().parents[1]


def rect(node):
    placement = node['placement']
    return tuple(float(str(placement[key]).removesuffix('dp'))
                 for key in ('x', 'y', 'width', 'height'))


class LauncherLayout(unittest.TestCase):
    def test_grid_and_pagination_fit_the_circle_without_overlapping_targets(self):
        document = json.loads((OWNER / 'resources/gui.json').read_text())
        launcher = next(asset for asset in document['assets'] if asset.get('id') == 'launcher')
        template = next(asset['node'] for asset in document['assets'] if asset.get('id') == 'launcher_item')
        region = next(asset['node'] for asset in document['assets'] if asset.get('id') == 'launcher_region')
        with tempfile.TemporaryDirectory(prefix='launcher-grid-layout-') as directory:
            source = Path(directory) / 'slots.cpp'
            binary = Path(directory) / 'slots'
            source.write_text('#include "espocket/launcher_pages.hpp"\n#include <iostream>\n'
                              'int main(){for(auto p:espocket::LAUNCHER_SLOTS)'
                              'std::cout<<p.x<<" "<<p.y<<"\\n";}\n')
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-I', str(OWNER / 'include'),
                            str(source), '-o', str(binary)], check=True)
            slots = [tuple(map(int, row.split())) for row in
                     subprocess.check_output([str(binary)], text=True).splitlines()]
        self.assertEqual(len(slots), 6)
        self.assertEqual(len({x for x, _ in slots}), 3)
        self.assertEqual(len({y for _, y in slots}), 2)
        self.assertEqual(slots, sorted(slots, key=lambda p: (p[1], p[0])))
        fixed = [node for node in launcher['children'] if node['type'] == 'button' and node['id'] != 'group']
        self.assertEqual([rect(node)[:2] for node in fixed], slots[:4])
        self.assertNotIn('layout', launcher)
        self.assertNotIn('layout', region)
        self.assertFalse(launcher['commonProps']['scrollable'])
        self.assertTrue(template['commonProps']['hidden'])
        self.assertEqual(template['bindings']['placement.x'], 'slotX')
        self.assertEqual(template['bindings']['placement.y'], 'slotY')
        width, height = rect(template)[2:]
        group = next(node for node in launcher['children'] if node['id'] == 'group')
        targets = [(x, y, width, height) for x, y in slots] + [rect(group)]
        for index, (x, y, width, height) in enumerate(targets):
            self.assertGreaterEqual(min(width, height), 44)
            for px, py in [(x, y), (x + width, y), (x, y + height), (x + width, y + height)]:
                self.assertLessEqual(math.hypot(px - 233, py - 233), 233)
            for ox, oy, ow, oh in targets[index + 1:]:
                self.assertFalse(x < ox + ow and x + width > ox and y < oy + oh and y + height > oy)
        for node in launcher['children']:
            if node['type'] != 'label':
                continue
            x, y, width, height = rect(node)
            for px, py in [(x, y), (x + width, y), (x, y + height), (x + width, y + height)]:
                self.assertLessEqual(math.hypot(px - 233, py - 233), 233, node['id'])


if __name__ == '__main__':
    unittest.main()
