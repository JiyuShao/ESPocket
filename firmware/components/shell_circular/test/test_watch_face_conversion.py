"""Bounded binary conversion and real LVGL 9 resource compilation."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

OWNER = Path(__file__).resolve().parents[1]
ROOT = OWNER.parents[2]
spec = importlib.util.spec_from_file_location('watchfaces', ROOT / 'scripts/firmware/watchfaces/convert.py')
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)
verifier_spec = importlib.util.spec_from_file_location('verify_watch_faces', OWNER / 'tools/verify_watch_faces.py')
verifier = importlib.util.module_from_spec(verifier_spec)
verifier_spec.loader.exec_module(verifier)


def fixture(optional=False):
    records = [(25, 0, 0, 0, 0, 0, 360, 360, 0x001f, 0),
               (0, 0x8a, 1, 0, 140, 150, 8, 100, 0, 0),
               (1, 0x8a, 1, 0, 160, 150, 8, 100, 0, 0)]
    if optional:
        records.append((14, 0x8a, 1, 0, 180, 200, 8, 100, 0, 0))
    output = bytearray(struct.pack('<I', len(records)))
    payload = bytearray()
    for i, record in enumerate(records):
        if i:
            start = 4 + len(records) * 20 + len(payload)
            record = (*record[:-2], start, start)
            payload.extend(b''.join(struct.pack('<H', (frame + 1) * 1000) * 80 for frame in range(10)))
        output.extend(struct.pack('<4B4H2I', *record))
    return bytes(output + payload)


def entry(path, data, face_id='tiger'):
    return dict(id=face_id, name=face_id.title(), source='synthetic test fixture',
                authorization='project-owned generated test pattern; not Chronos artwork',
                sha256=converter.digest(data), path=path.name, width=360, height=360,
                foreground_transparency='black-key')


class WatchFaceConversionTest(unittest.TestCase):
    def test_catalog_initialization_has_bounded_stack(self):
        # Compile the shipped catalog: a vector initializer_list materializes
        # every string-bearing resource on the startup stack before copying it.
        # A small parser fixture cannot expose growth with the actual catalog.
        with tempfile.TemporaryDirectory(prefix='watchface-catalog-stack-') as directory:
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-O2', '-c', '-DLV_CONF_SKIP',
                '-Wframe-larger-than=4096', '-Werror=frame-larger-than',
                '-I', str(ROOT / 'firmware/managed_components/lvgl__lvgl'),
                '-I', str(OWNER / 'test/support/overlay'), '-I', str(OWNER / 'include'),
                '-I', str(OWNER / 'src'), str(OWNER / 'src/generated/watch_face_catalog.cpp'),
                '-o', str(Path(directory) / 'catalog.o'),
            ], check=True)

    def test_native_indexed_rows_match_visible_pixels_and_alpha(self):
        # Compile the locked decoder's actual row routine, including odd-width
        # packing and partial-row offsets. External LVGL services are unused.
        lvgl = ROOT / 'firmware/managed_components/lvgl__lvgl'
        decoder = (lvgl / 'src/libs/bin_decoder/lv_bin_decoder.c').read_text()
        start = decoder.rindex('static lv_result_t decode_indexed_line(')
        end = decoder.index('static lv_fs_res_t fs_read_file_at(', start)
        cases = []
        for count in (2, 4, 16, 256):
            width, height = 37, 19
            values = [i % count for i in range(width * height)]
            alpha = bytes(0 if i == 0 else 255 for i in values)
            source = b''.join(struct.pack('<H', i * 109) for i in values) + alpha
            encoded = converter.encode_image(source, width, height)
            self.assertEqual(encoded['format'], {2: 'I1', 4: 'I2', 16: 'I4', 256: 'I8'}[count])
            byte_values = ','.join(str(i) for i in encoded['data'])
            expected = ','.join(str(i * 109) for i in values)
            cases.append('''{
                alignas(4) const uint8_t data[] = {%s};
                const uint16_t expected[] = {%s};
                const auto *palette = reinterpret_cast<const lv_color32_t *>(data);
                for (int y = 0; y < %d; ++y) {
                    lv_color32_t out[%d]{};
                    assert(decode_indexed_line(LV_COLOR_FORMAT_%s, palette, 1, %d,
                        data + %d + y * %d, out) == LV_RESULT_OK);
                    for (int x = 1; x < %d; ++x) {
                        const auto pixel = out[x - 1];
                        const auto original = expected[y * %d + x];
                        assert(pixel.alpha == (original ? 255 : 0));
                        if (pixel.alpha) assert(((pixel.red >> 3) << 11 |
                            (pixel.green >> 2) << 5 | (pixel.blue >> 3)) == original);
                    }
                }
            }''' % (byte_values, expected, height, width, encoded['format'], width - 1,
                    4 * count, encoded['stride'], width, width))
        rich = b''.join(struct.pack('<H', i) for i in range(300)) + b'\xff' * 300
        self.assertEqual(converter.encode_image(rich, 20, 15)['format'], 'RGB565A8')
        with tempfile.TemporaryDirectory(prefix='watchface-native-indexed-') as directory:
            directory = Path(directory)
            source = directory / 'decode.cpp'
            source.write_text('#include "lvgl.h"\n#include <cassert>\n' + decoder[start:end] +
                              '\nint main() {\n' + '\n'.join(cases) + '\n}\n')
            binary = directory / 'decode'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-O2', '-DLV_CONF_SKIP',
                            '-I', str(lvgl), str(source), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

    def test_checked_in_catalog_provenance_and_artifacts(self):
        verifier.verify(OWNER, ROOT / 'scripts/firmware/watchfaces/convert.py')
        with tempfile.TemporaryDirectory(prefix='watchface-build-gate-') as directory:
            copied = Path(directory)
            shutil.copytree(OWNER / 'src/generated', copied / 'src/generated')
            shutil.copytree(OWNER / 'resources/watchfaces', copied / 'resources/watchfaces')
            source = copied / 'src/generated/watch_face_catalog.cpp'
            source.write_text(source.read_text() + '\n// stale or edited artifact\n')
            with self.assertRaisesRegex(ValueError, 'artifact hash mismatch'):
                verifier.verify(copied)

    def test_binary_boundaries_and_explicit_unsupported_components(self):
        data = fixture()
        for corrupted in (b'', b'\xff' * 4, data[:20], data[:-10]):
            with self.assertRaises(converter.InvalidFace):
                converter.parse(corrupted, 360, 360, 'black-key')
        for kind in (0xfd, 0x1d, 0x0d, 0x26, 0xff):
            corrupted = bytearray(data); corrupted[24] = kind
            with self.assertRaisesRegex(converter.InvalidFace, 'unsupported component'):
                converter.parse(corrupted, 360, 360, 'black-key')
        corrupted = bytearray(data); struct.pack_into('<I', corrupted, 40, 1)
        with self.assertRaisesRegex(converter.InvalidFace, 'outside input payload'):
            converter.parse(corrupted, 360, 360, 'black-key')
        for geometry in ((360, 412), (466, 466), (0, 0)):
            with self.assertRaises(converter.InvalidFace):
                converter.parse(data, *geometry, 'black-key')

    def test_multilingual_selection_validates_all_variants(self):
        # Reuse bounded real pixel storage, with two different weekday groups.
        source = fixture()
        records = [list(struct.unpack_from('<4B4H2I', source, 4 + i * 20)) for i in range(3)]
        records += [records[1].copy(), records[2].copy()]
        for record in records[1:]:
            record[-2] += 40; record[-1] += 40
        data = bytearray(struct.pack('<I', 5) + b''.join(struct.pack('<4B4H2I', *r) for r in records) + source[64:])
        for offset in (64, 84):
            struct.pack_into('<4B4H', data, offset, 6, 0x87, 0, 0x82, 140, 150, 8, 70)
        with self.assertRaisesRegex(converter.InvalidFace, 'explicit weekday_variant'):
            converter.parse(data, 360, 360, 'black-key')
        for variant in (0, 1):
            layers, omitted, _ = converter.parse(data, 360, 360, 'black-key', variant)
            self.assertEqual(layers[3]['node'], f'layer_{variant + 3}')
            self.assertEqual(len(layers[3]['images']), 7)
            self.assertEqual(omitted[0]['component'], 4 - variant)
        for invalid in (-1, 2, True, '1'):
            with self.assertRaisesRegex(converter.InvalidFace, 'explicit weekday_variant'):
                converter.parse(data, 360, 360, 'black-key', invalid)
        broken = bytearray(data); struct.pack_into('<I', broken, 80, 1)
        with self.assertRaisesRegex(converter.InvalidFace, 'outside input payload'):
            converter.parse(broken, 360, 360, 'black-key', 1) # Unselected resource is still checked.
        broken = bytearray(data); broken[87] = 0
        with self.assertRaisesRegex(converter.InvalidFace, 'inconsistent multilingual'):
            converter.parse(broken, 360, 360, 'black-key', 1)
        broken = bytearray(data); broken[67] = 0x83
        with self.assertRaisesRegex(converter.InvalidFace, 'truncated multilingual'):
            converter.parse(broken, 360, 360, 'black-key', 1)
        # Real dials position each language separately. All variants still
        # undergo their own geometry and payload validation.
        relocated = bytearray(data)
        struct.pack_into('<HH', relocated, 88, 190, 160)
        layers, _, _ = converter.parse(relocated, 360, 360, 'black-key', 1)
        self.assertEqual((layers[3]['x'], layers[3]['y']), (246, 207))
        struct.pack_into('<H', relocated, 88, 359)
        with self.assertRaisesRegex(converter.InvalidFace, 'outside source canvas'):
            converter.parse(relocated, 360, 360, 'black-key', 0)

    def test_rectangle_requires_explicit_circle_fit_and_preserves_corners(self):
        data = bytearray(fixture())
        struct.pack_into('<HH', data, 12, 240, 280)
        with self.assertRaisesRegex(converter.InvalidFace, 'explicit 240x280 circle-fit'):
            converter.parse(data, 240, 280, 'black-key')
        layers, _, _ = converter.parse(data, 240, 280, 'black-key', layout='circle-fit')
        background = layers[0]
        self.assertEqual((background['x'], background['y'], background['width'], background['height']),
                         (81, 56, 304, 354))
        self.assertTrue(all(background['images'][0][304 * 354 * 2:]))
        for value in (-1, 65, True, '8'):
            with self.assertRaisesRegex(converter.InvalidFace, 'canvas_inset'):
                converter.parse(data, 240, 280, 'black-key', layout='circle-fit', canvas_inset=value)

    def test_transparent_border_trimming_preserves_all_frame_composites(self):
        # Different glyphs use different edges; trim their common empty border.
        images = []
        for pixel in (6, 13):
            color, alpha = bytearray(40), bytearray(20)
            color[pixel * 2:pixel * 2 + 2] = b'\xff\xff'
            alpha[pixel] = 255
            images.append(bytes(color + alpha))
        layer = dict(node='glyph', field='Minute', divisor=1, x=200, y=200,
                     width=5, height=4, images=images)
        trimmed = converter.trim_layer(layer)
        self.assertEqual((trimmed['x'], trimmed['y'], trimmed['width'], trimmed['height']), (201, 201, 3, 2))
        for index in (0, 1):
            original_frame = {**layer, 'field': 'Static', 'images': [images[index]]}
            trimmed_frame = {**trimmed, 'field': 'Static', 'images': [trimmed['images'][index]]}
            self.assertEqual(converter.preview([original_frame]), converter.preview([trimmed_frame]))
        # Repeated digit positions share pixel resources and their expanded
        # budget; screen placement alone does not create another bitmap.
        repeated = bytearray(fixture())
        struct.pack_into('<H', repeated, 48, 144) # Equal rounded glyph width at another position.
        layers, _, budget = converter.parse(repeated, 360, 360, 'black-key')
        self.assertEqual(layers[1]['images'], layers[2]['images'])
        self.assertLess(budget, sum(len(image) for layer in layers for image in layer['images']))

    def test_metadata_hotspots_and_empty_static_placeholders(self):
        data = bytearray(fixture(True))
        # Known removed metadata has no image resource. Invalid addresses must
        # never be read; an unknown type with the same bytes must still fail.
        for kind in (23, 250, 0xfb):
            struct.pack_into('<4B4H2I', data, 64, kind, 10, 0, 0, 0, 0, 0, 0, 0xffffffff, 0)
            layers, omitted, _ = converter.parse(data, 360, 360, 'black-key')
            self.assertEqual(len(layers), 3)
            self.assertEqual(omitted, [{'component': 3, 'type': kind}])
        struct.pack_into('<4B4H2I', data, 64, 9, 1, 0, 0, 0, 0, 0, 0, 0xffffffff, 0)
        self.assertEqual(converter.parse(data, 360, 360, 'black-key')[1][0]['reason'], 'empty static placeholder')
        struct.pack_into('<H', data, 72, 1)
        with self.assertRaisesRegex(converter.InvalidFace, 'invalid frame geometry'):
            converter.parse(data, 360, 360, 'black-key')

    def test_explicit_static_omission_preserves_other_layers_and_checks_payload(self):
        data = bytearray(fixture(True))
        data[64] = 9; data[65] = 1
        kept, _, _ = converter.parse(data, 360, 360, 'black-key')
        filtered, omitted, _ = converter.parse(data, 360, 360, 'black-key',
                                              omit_static_components={'3': 'reviewed nonessential overlay'})
        self.assertEqual(filtered, kept[:3])
        self.assertEqual(omitted[0]['reason'], 'reviewed nonessential overlay')
        for policy in ({'0': 'background'}, {'1': 'dynamic'}, {'99': 'missing'}, {'3': ''}):
            with self.assertRaises(converter.InvalidFace):
                converter.parse(data, 360, 360, 'black-key', omit_static_components=policy)
        struct.pack_into('<I', data, 80, 1)
        with self.assertRaisesRegex(converter.InvalidFace, 'outside input payload'):
            converter.parse(data, 360, 360, 'black-key', omit_static_components={'3': 'reviewed'})

    def test_pixels_optional_filter_and_circle(self):
        layers, omitted, budget = converter.parse(fixture(True), 360, 360, 'black-key')
        self.assertEqual(len(layers), 3)
        self.assertEqual(omitted, [{'component': 3, 'type': 14}])
        self.assertGreater(budget, 466 * 466 * 3)
        background = layers[0]['images'][0]
        self.assertEqual(background[:2], b'\x1f\x00') # Blue; native RGB565, no legacy swap.
        self.assertEqual(background[466 * 466 * 2], 0) # Outside circle.
        self.assertEqual(background[466 * 466 * 2 + 233 * 466 + 233], 255)
        data = bytearray(fixture()); data[-1600:] = b'\0' * 1600
        keyed, _, _ = converter.parse(data, 360, 360, 'black-key')
        opaque, _, _ = converter.parse(data, 360, 360, 'opaque')
        self.assertEqual([layer['node'] for layer in keyed], ['layer_0', 'layer_1'])
        size = len(opaque[-1]['images'][0]) // 3
        self.assertEqual(set(opaque[-1]['images'][0][2 * size:]), {255})

    def test_reviewed_component_edits_are_bounded_and_preserve_source(self):
        data = fixture()
        checksum = converter.digest(data)
        original, _, _ = converter.parse(data, 360, 360, 'black-key')
        policy = {'0': {'reason': 'remove unsupported static art',
                        'fills': [{'rect': [175, 175, 10, 10], 'rgb565': 0}]},
                  '1': {'reason': 'move a real time glyph into the safe area',
                        'position': [210, 180], 'scale': .8}}
        edited, _, _ = converter.parse(data, 360, 360, 'black-key', component_edits=policy)
        self.assertEqual(converter.digest(data), checksum)
        self.assertEqual(edited[2], original[2])
        self.assertEqual((edited[1]['x'], edited[1]['y']), (210, 180))
        self.assertNotEqual(edited[0]['images'], original[0]['images'])
        for policy in ({'99': {'reason': 'missing'}}, {'0': {'reason': ''}},
                       {'0': {'reason': 'bad', 'surprise': True}},
                       {'1': {'reason': 'erase dynamic', 'fills': []}},
                       {'0': {'reason': 'outside', 'fills': [{'rect': [359, 0, 2, 2], 'rgb565': 0}]}},
                       {'1': {'reason': 'outside', 'position': [465, 465]}},
                       {'1': {'reason': 'invalid scale', 'scale': float('nan')}}):
            with self.subTest(policy=policy), self.assertRaises(converter.InvalidFace):
                converter.parse(data, 360, 360, 'black-key', component_edits=policy)

    def test_static_regions_reflow_without_stretching_or_bypassing_validation(self):
        policy = {'0': {'reason': 'reflow artwork for round display', 'regions': [
            {'rect': [40, 60, 100, 50], 'position': [133, 183], 'width': 200}]}}
        layers, _, _ = converter.parse(fixture(), 360, 360, 'black-key', component_edits=policy,
                                       canvas_rgb565=0)
        self.assertEqual((layers[0]['node'], layers[0]['width'], layers[0]['height']),
                         ('layer_0_region_0', 200, 100))
        for region in ({'rect': [350, 0, 20, 20], 'position': [0, 0], 'width': 20},
                       {'rect': [0, 0, 50, 100], 'position': [0, 0], 'width': 466}):
            with self.assertRaises(converter.InvalidFace):
                converter.parse(fixture(), 360, 360, 'black-key', component_edits={
                    '0': {'reason': 'bad region', 'regions': [region]}})
        for color in (-1, 65536, True, '#000000'):
            with self.assertRaises(converter.InvalidFace):
                converter.parse(fixture(), 360, 360, 'black-key', canvas_rgb565=color)
        # Cropping may not mask a corrupted dynamic resource elsewhere.
        with self.assertRaisesRegex(converter.InvalidFace, 'outside input payload'):
            converter.parse(fixture()[:-10], 360, 360, 'black-key', component_edits=policy)

    def test_selector_bakes_smaller_pixels_and_keeps_live_fields(self):
        # The decoder's native-size contract also applies to the enclosing
        # host: container zoom would resample the entire live clock subtree.
        gui = json.loads((OWNER / 'resources/gui.json').read_text())
        def nodes(value):
            if isinstance(value, dict):
                yield value
                for child in value.values():
                    yield from nodes(child)
            elif isinstance(value, list):
                for child in value:
                    yield from nodes(child)
        host = next(n for n in nodes(gui) if n.get('id') == 'dial_host')
        self.assertNotIn('zoom', host.get('commonProps', {}))
        self.assertNotIn('commonProps.zoom', host.get('bindings', {}))
        layers, _, _ = converter.parse(fixture(), 360, 360, 'black-key')
        small = converter.selector_layers(layers)
        nodes = converter.template('fixture_selector', small, selector=True)['node']['children'][1:]
        for node, original, reduced in zip(nodes, layers, small):
            self.assertEqual(node['bindings']['imageProps.src'], 'frame')
            self.assertEqual(node['bindings']['style.opacity'], 'opacity')
            self.assertNotIn('zoom', node['imageProps'])
            self.assertLess(reduced['width'], original['width'])
            self.assertEqual(len(reduced['images']), len(original['images']))
            self.assertEqual(reduced['field'], original['field'])
            self.assertEqual(node['commonProps']['hidden'], original['field'] != 'Static')

    def test_review_gate_order_failures_and_real_lvgl9_compilation(self):
        with tempfile.TemporaryDirectory(prefix='watchface-conversion-') as directory:
            directory = Path(directory)
            source = directory / 'test.bin'; data = fixture(); source.write_bytes(data)
            manifest = directory / 'inputs.json'
            tiger, space = entry(source, data), entry(source, data, 'space')
            manifest.write_text(json.dumps({'faces': [tiger, entry(source, data, 'tiger_selector')]}))
            with self.assertRaisesRegex(ValueError, 'collide with derived selector'):
                converter.convert(manifest, directory / 'collision')
            missing = dict(entry(source, data, 'a_clean_outline'), path='missing.bin')
            manifest.write_text(json.dumps({'faces': [space, missing, tiger]}))
            report = converter.convert(manifest, directory / 'review')
            self.assertTrue(report['all_failed'])
            self.assertEqual([f['status'] for f in report['faces']], ['needs_review', 'failed', 'needs_review'])
            for metadata in (space, tiger):
                metadata['preview_sha256'] = report['faces'][0]['preview_sha256']
                metadata['selector_preview_sha256'] = report['faces'][0]['selector_preview_sha256']
            manifest.write_text(json.dumps({'faces': [space, missing, tiger]}))
            output = directory / 'generated'
            report = converter.convert(manifest, output)
            self.assertFalse(report['all_failed'])
            self.assertEqual([f.get('success_sequence') for f in report['faces']], [0, None, 1])
            second = converter.convert(manifest, directory / 'repeat')
            self.assertEqual(report, second)
            component = directory / 'component'
            inputs = component / 'resources/watchfaces'
            inputs.mkdir(parents=True)
            shutil.copyfile(manifest, inputs / 'inputs.json')
            shutil.copyfile(source, inputs / source.name)
            shutil.copytree(output, component / 'src/generated')
            verifier.verify(component)
            (inputs / source.name).write_bytes(b'changed input after conversion')
            with self.assertRaisesRegex(ValueError, 'input file hash mismatch'):
                verifier.verify(component)
            png = (output / 'tiger.png').read_bytes()
            self.assertEqual(struct.unpack_from('>II', png, 16), (466, 466))
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-fsyntax-only', '-DLV_CONF_SKIP',
                '-Wmissing-field-initializers', '-Werror=missing-field-initializers',
                '-I', str(ROOT / 'firmware/managed_components/lvgl__lvgl'),
                '-I', str(OWNER / 'test/support/overlay'), '-I', str(OWNER / 'include'),
                '-I', str(OWNER / 'src'), str(output / 'watch_face_catalog.cpp'),
            ], check=True)
            tiger['sha256'] = '0' * 64
            manifest.write_text(json.dumps({'faces': [tiger]}))
            failed = converter.convert(manifest, directory / 'bad-hash')
            self.assertTrue(failed['all_failed'])
            self.assertIn('SHA-256 mismatch', failed['faces'][0]['reason'])
