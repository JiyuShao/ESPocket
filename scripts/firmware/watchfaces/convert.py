#!/usr/bin/env python3
"""Bounded build-time Chronos adapter. No network, Java execution, or device writes.

Binary interpretation derives from the MIT-licensed pinned bin2lvgl.kt alongside
this file. This adapter replaces its unsafe reads and LVGL 8 code generation.
"""

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import zlib

UPSTREAM_COMMIT = '7ba3a93b1d2882c4e990927f13c8b0a2bdafbf61'
UPSTREAM_SHA = 'c8e53cf21b28bb47bcf1ff48483b15d2a8a58d731888cbd785bf195d6324fe5d'
TARGET = 466
SELECTOR_SCALE = 312 / TARGET
MAX_INPUT = 384 * 1024
MAX_COMPONENTS = 64
MAX_FACE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 6 * 1024 * 1024
MAX_STORED_BYTES = 1536 * 1024
FIELDS = {0: 'Hour', 1: 'Minute', 2: 'Day', 3: 'Month', 6: 'Weekday',
          7: 'Year', 8: 'AmPm', 9: 'Static', 11: 'Battery', 25: 'Static', 27: 'Second'}
OPTIONAL = {10, 12, 14, 15, 16, 17, 19, 20, 21, 22, 23, 250}


class InvalidFace(ValueError):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def png(width, height, rgba):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\0' + rgba[y * width * 4:(y + 1) * width * 4] for y in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', width, height, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


def checked_slice(data, start, count, table_end):
    if start < table_end or count < 0 or start > len(data) - count:
        raise InvalidFace('resource outside input payload')
    return data[start:start + count]


def trim_layer(layer):
    """Remove only borders transparent in every frame; keep one shared origin."""
    width, height = layer['width'], layer['height']
    size = width * height
    visible = [False] * size
    for data in layer['images']:
        for i, alpha in enumerate(data[2 * size:]):
            visible[i] |= bool(alpha)
    points = [i for i, alpha in enumerate(visible) if alpha]
    if not points:
        return None
    left = min(i % width for i in points)
    right = max(i % width for i in points) + 1
    top, bottom = points[0] // width, points[-1] // width + 1
    images = []
    for data in layer['images']:
        colors = b''.join(data[(y * width + left) * 2:(y * width + right) * 2] for y in range(top, bottom))
        alpha = b''.join(data[2 * size + y * width + left:2 * size + y * width + right] for y in range(top, bottom))
        images.append(colors + alpha)
    return {**layer, 'x': layer['x'] + left, 'y': layer['y'] + top,
            'width': right - left, 'height': bottom - top, 'images': images}


def validate_edits(edits, records):
    if edits is None:
        return {}
    if not isinstance(edits, dict):
        raise InvalidFace('component_edits must be an index-to-policy object')
    for key, policy in edits.items():
        if not isinstance(key, str) or not key.isdecimal() or not 0 <= int(key) < len(records):
            raise InvalidFace('component edit requires an existing component index')
        if not isinstance(policy, dict) or not isinstance(policy.get('reason'), str) or not policy['reason'].strip():
            raise InvalidFace('component edit requires a review reason')
        if set(policy) - {'reason', 'fills', 'position', 'scale', 'regions'}:
            raise InvalidFace('unknown component edit operation')
        if 'fills' in policy:
            if FIELDS.get(records[int(key)][0]) != 'Static' or not isinstance(policy['fills'], list):
                raise InvalidFace('pixel fills require a static component')
            for fill in policy['fills']:
                if not isinstance(fill, dict) or set(fill) != {'rect', 'rgb565'}:
                    raise InvalidFace('pixel fill requires rect and rgb565')
                rect = fill['rect']
                if not isinstance(rect, list) or len(rect) != 4 or any(type(v) is not int for v in rect):
                    raise InvalidFace('pixel fill requires integer geometry')
                x, y, w, h = rect
                record = records[int(key)]
                if min(x, y) < 0 or min(w, h) <= 0 or x + w > record[6] or y + h > record[7]:
                    raise InvalidFace('pixel fill outside component')
                if type(fill['rgb565']) is not int or not 0 <= fill['rgb565'] <= 65535:
                    raise InvalidFace('pixel fill requires RGB565 color')
        if 'position' in policy:
            pos = policy['position']
            if not isinstance(pos, list) or len(pos) != 2 or any(type(v) is not int or not 0 <= v < TARGET for v in pos):
                raise InvalidFace('position requires target-canvas integer coordinates')
        scale = policy.get('scale', 1)
        if type(scale) not in (int, float) or not math.isfinite(scale) or not .25 <= scale <= 2:
            raise InvalidFace('component scale must be finite and in .25..2')
        if 'regions' in policy:
            regions = policy['regions']
            if FIELDS.get(records[int(key)][0]) != 'Static' or not isinstance(regions, list) or not 1 <= len(regions) <= 8:
                raise InvalidFace('regions require a static component and 1..8 crops')
            if 'position' in policy or 'scale' in policy:
                raise InvalidFace('regions cannot share a component position or scale')
            for region in regions:
                if not isinstance(region, dict) or set(region) != {'rect', 'position', 'width'}:
                    raise InvalidFace('region requires rect, position and width')
                rect, pos, size = region['rect'], region['position'], region['width']
                if not isinstance(rect, list) or len(rect) != 4 or any(type(v) is not int for v in rect):
                    raise InvalidFace('region requires integer source geometry')
                x, y, w, h = rect
                record = records[int(key)]
                if min(x, y) < 0 or min(w, h) <= 0 or x + w > record[6] or y + h > record[7]:
                    raise InvalidFace('region outside source component')
                if type(size) is not int or not 1 <= size <= TARGET:
                    raise InvalidFace('region width outside target canvas')
                if not isinstance(pos, list) or len(pos) != 2 or any(type(v) is not int or v < 0 for v in pos):
                    raise InvalidFace('region requires integer target position')
                if pos[0] + size > TARGET or pos[1] + round(h * size / w) > TARGET:
                    raise InvalidFace('region outside target canvas')
    return edits


def place_layer(layer, policy):
    scale = policy.get('scale', 1)
    width, height = layer['width'], layer['height']
    sw, sh = max(1, round(width * scale)), max(1, round(height * scale))
    x, y = policy.get('position', (layer['x'], layer['y']))
    if x + sw > TARGET or y + sh > TARGET:
        raise InvalidFace('edited component outside target canvas')
    images = []
    for data in layer['images']:
        color, alpha = bytearray(), bytearray()
        for yy in range(sh):
            for xx in range(sw):
                pixel = (yy * height // sh) * width + xx * width // sw
                color.extend(data[pixel * 2:pixel * 2 + 2])
                inside = (2 * (x + xx) + 1 - TARGET) ** 2 + (2 * (y + yy) + 1 - TARGET) ** 2 <= TARGET ** 2
                alpha.append(data[2 * width * height + pixel] if inside else 0)
        images.append(bytes(color + alpha))
    return trim_layer({**layer, 'x': x, 'y': y, 'width': sw, 'height': sh, 'images': images})


def region_layers(raw, width, regions, node, opaque):
    layers = []
    for index, region in enumerate(regions):
        x, y, w, h = region['rect']
        colors = b''.join(raw[(yy * width + x) * 2:(yy * width + x + w) * 2] for yy in range(y, y + h))
        alpha = bytes(255 if opaque or colors[i:i + 2] != b'\0\0' else 0 for i in range(0, len(colors), 2))
        layer = place_layer(dict(node=f'{node}_region_{index}', field='Static', divisor=1,
                                 x=0, y=0, width=w, height=h, images=[colors + alpha]),
                            {'position': region['position'], 'scale': region['width'] / w})
        if layer is None:
            raise InvalidFace('region has no visible pixels')
        layers.append(layer)
    return layers


def parse(data, width, height, transparency, weekday_variant=None, omit_static_components=None,
          layout='circle-crop', canvas_inset=0, component_edits=None, canvas_rgb565=None):
    if len(data) < 4 or len(data) > MAX_INPUT:
        raise InvalidFace('input size outside 4..393216 bytes')
    if layout not in ('circle-crop', 'circle-fit'):
        raise InvalidFace('unsupported canvas layout')
    if type(canvas_inset) is not int or not 0 <= canvas_inset <= 64:
        raise InvalidFace('canvas_inset must be an integer in 0..64')
    square = width == height and width in (240, 360, 412)
    if not square and not ((width, height) == (240, 280) and layout == 'circle-fit'):
        raise InvalidFace('requires square 240/360/412 or explicit 240x280 circle-fit input')
    scale = (TARGET - 2 * canvas_inset) / (math.hypot(width, height) if layout == 'circle-fit' else width)
    origin_x, origin_y = (TARGET - width * scale) / 2, (TARGET - height * scale) / 2
    if transparency not in ('black-key', 'opaque'):
        raise InvalidFace('explicit foreground_transparency required')
    if canvas_rgb565 is not None and (type(canvas_rgb565) is not int or not 0 <= canvas_rgb565 <= 65535):
        raise InvalidFace('canvas_rgb565 requires an RGB565 color')
    count, = struct.unpack_from('<I', data)
    end = 4 + count * 20
    if not 1 <= count <= MAX_COMPONENTS or end > len(data):
        raise InvalidFace('invalid component count or truncated table')
    records = [struct.unpack_from('<4B4H2I', data, 4 + i * 20) for i in range(count)]
    component_edits = validate_edits(component_edits, records)
    if omit_static_components is None:
        omit_static_components = {}
    if not isinstance(omit_static_components, dict):
        raise InvalidFace('static omissions must be an index-to-reason object')
    for index, reason in omit_static_components.items():
        if not isinstance(index, str) or not index.isdecimal() or not 0 < int(index) < count or not isinstance(reason, str) or not reason.strip():
            raise InvalidFace('static omission requires a non-background component index and reason')
        if FIELDS.get(records[int(index)][0]) != 'Static':
            raise InvalidFace('static omission cannot remove dynamic or unknown components')
    # Only weekday image alternatives have a defined group contract here.
    # Check every alternative's payload below, even when it is not selected.
    alternatives = {}
    cursor = 0
    while cursor < count:
        record = records[cursor]
        kind, flags, auxiliary, language, x, y, *_ = record
        if kind in FIELDS and language & 0x80:
            variants = language & 0x7f
            if kind != 6 or not 2 <= variants <= 8 or cursor + variants > count:
                raise InvalidFace(f'unsupported or truncated multilingual weekday group at {cursor}')
            if type(weekday_variant) is not int or not 0 <= weekday_variant < variants:
                raise InvalidFace('explicit weekday_variant index required for multilingual weekdays')
            for index in range(variants):
                other = records[cursor + index]
                if other[:4] != (kind, flags, auxiliary, language):
                    raise InvalidFace(f'inconsistent multilingual weekday group at {cursor}')
                alternatives[cursor + index] = index == weekday_variant
            cursor += variants
        else:
            cursor += 1
    layers, omitted, offsets = [], [], defaultdict(int)
    budget, unique_images = 0, set()
    for i in range(count):
        kind, flags, auxiliary, language, x, y, w, stacked_h, palette, payload = records[i]
        # Metadata-only optional components and hotspots need not contain image
        # geometry or pointers. Never dereference resources that we remove.
        if kind in OPTIONAL or kind == 0xfb:
            omitted.append({'component': i, 'type': kind})
            continue
        if kind not in FIELDS and kind not in OPTIONAL:
            raise InvalidFace(f'unsupported component 0x{kind:02x} at {i}')
        if kind == 9 and w == 0 and stacked_h == 0 and not language & 0x80:
            omitted.append({'component': i, 'type': kind, 'reason': 'empty static placeholder'})
            continue
        frames = flags & 0x7f if flags & 0x80 or kind == 8 else 1
        if not 1 <= frames <= 32 or not w or not stacked_h or stacked_h % frames:
            raise InvalidFace(f'invalid frame geometry at {i}')
        h = stacked_h // frames
        if w > width or h > height or x + w > width or y + h > height:
            raise InvalidFace(f'component outside source canvas at {i}')
        pixels = w * stacked_h
        if kind == 25 or (kind == 22 and flags in (0, 6)):
            raw = struct.pack('<H', palette & 0xffff) * pixels
        elif palette == payload:
            raw = checked_slice(data, payload, pixels * 2, end)
        else:
            indexes = checked_slice(data, payload, pixels, end)
            colors = checked_slice(data, palette, (max(indexes) + 1) * 2, end)
            raw = b''.join(colors[n * 2:n * 2 + 2] for n in indexes)
        policy = component_edits.get(str(i), {})
        if policy.get('fills'):
            raw = bytearray(raw)
            for fill in policy['fills']:
                fx, fy, fw, fh = fill['rect']
                row = struct.pack('<H', fill['rgb565']) * fw
                for yy in range(fy, fy + fh):
                    start = (yy * w + fx) * 2
                    raw[start:start + fw * 2] = row
        field = FIELDS[kind]
        if field == 'Static' and frames != 1:
            raise InvalidFace(f'unsupported multi-frame static component at {i}')
        if field != 'Static' and frames == 1:
            raise InvalidFace(f'dynamic component has no frame group at {i}')
        if field == 'Weekday' and frames != 7 or field == 'AmPm' and frames != 2:
            raise InvalidFace(f'unsupported label group at {i}')
        if str(i) in omit_static_components:
            omitted.append({'component': i, 'type': kind, 'reason': omit_static_components[str(i)]})
            continue
        if alternatives.get(i) is False:
            omitted.append({'component': i, 'type': kind, 'reason': 'unselected weekday variant'})
            continue
        if i == 0 and (x, y, w, h) == (0, 0, width, height) and not policy.get('regions') and \
                raw == struct.pack('<H', canvas_rgb565 or 0) * pixels:
            omitted.append({'component': i, 'type': kind, 'reason': 'uniform canvas uses native background'})
            continue
        if field == 'Battery' and auxiliary == 0:
            field = 'BatteryLevel'
        divisor = 10 ** offsets[kind] if field not in ('Static', 'BatteryLevel', 'Weekday', 'AmPm') else 1
        if divisor > 10000:
            raise InvalidFace('too many numeric positions')
        offsets[kind] += 1
        # Scale edges consistently to avoid seams between adjacent resources.
        left, top = round(origin_x + x * scale), round(origin_y + y * scale)
        sw = round(origin_x + (x + w) * scale) - left
        sh = round(origin_y + (y + h) * scale) - top
        if sw * sh * 3 * frames > MAX_FACE_BYTES:
            raise InvalidFace('expanded layer exceeds 2 MiB budget')
        images = []
        for frame in range(frames):
            color, alpha = bytearray(), bytearray()
            for yy in range(sh):
                sy = min(h - 1, yy * h // sh) + frame * h
                for xx in range(sw):
                    sx = min(w - 1, xx * w // sw)
                    pos = (sy * w + sx) * 2
                    pixel = raw[pos:pos + 2]
                    # LVGL 9 RGB565A8: native little-endian color plane, then A8.
                    color.extend(pixel)
                    inside = (2 * (left + xx) + 1 - TARGET) ** 2 + (2 * (top + yy) + 1 - TARGET) ** 2 <= TARGET ** 2
                    keyed = transparency == 'black-key' and i != 0 and pixel == b'\0\0'
                    alpha.append(255 if inside and not keyed else 0)
            images.append(bytes(color + alpha))
        layer = trim_layer({'node': f'layer_{i}', 'field': field, 'divisor': divisor,
                            'x': left, 'y': top, 'width': sw, 'height': sh, 'images': images})
        if layer is None:
            omitted.append({'component': i, 'type': kind, 'reason': 'fully transparent layer'})
            continue
        if policy and not policy.get('regions'):
            layer = place_layer(layer, policy)
            if layer is None:
                raise InvalidFace(f'edited component is outside the visible circle at {i}')
        output_layers = region_layers(raw, w, policy['regions'], f'layer_{i}',
                                      i == 0 or transparency == 'opaque') if policy.get('regions') else [layer]
        for layer in output_layers:
            for image in layer['images']:
                size = layer['width'] * layer['height']
                # Transparent RGB does not contribute visible pixels or identity.
                color = bytearray(image[:2 * size])
                for pixel, alpha in enumerate(image[2 * size:]):
                    if not alpha:
                        color[pixel * 2:pixel * 2 + 2] = b'\0\0'
                key = (layer['width'], layer['height'], bytes(color) + image[2 * size:])
                if key not in unique_images:
                    unique_images.add(key)
                    budget += len(image)
            if budget > MAX_FACE_BYTES:
                raise InvalidFace('unique expanded face exceeds 2 MiB budget')
            layers.append(layer)
    if not layers or not any(l['field'] in ('Hour', 'Minute') for l in layers):
        raise InvalidFace('face has no digital time components; analog is not implemented')
    return layers, omitted, budget


def sample_frame(layer):
    # Fixed preview values: 2026-10-17 Saturday, 10:08:36, battery 85%.
    values = {'Static': 0, 'Hour': 10, 'Minute': 8, 'Second': 36, 'Day': 17,
              'Month': 9 if len(layer['images']) == 12 else 10, 'Weekday': 5,
              'Year': 2026, 'AmPm': 0, 'Battery': 85}
    if layer['field'] == 'BatteryLevel':
        return 85 * (len(layer['images']) - 1) // 100
    if layer['field'] == 'Battery' and layer['divisor'] == 100:
        return None
    return values[layer['field']] // layer['divisor'] % len(layer['images'])


def rgb565_color(value):
    r, g, b = (value >> 11) & 31, (value >> 5) & 63, value & 31
    return bytes((r * 255 // 31, g * 255 // 63, b * 255 // 31, 255))


def preview(layers, canvas_rgb565=None, canvas_scale=1):
    rgba = bytearray(b'\0\0\0\xff' * TARGET * TARGET)
    if canvas_rgb565 is not None:
        color = rgb565_color(canvas_rgb565)
        for y in range(TARGET):
            for x in range(TARGET):
                if (2 * x + 1 - TARGET) ** 2 + (2 * y + 1 - TARGET) ** 2 <= (TARGET * canvas_scale) ** 2:
                    p = (y * TARGET + x) * 4
                    rgba[p:p + 4] = color
    for layer in layers:
        frame = sample_frame(layer)
        if frame is None:
            continue
        data = layer['images'][frame]
        size = layer['width'] * layer['height']
        for i in range(size):
            if not data[size * 2 + i]:
                continue
            value = int.from_bytes(data[i * 2:i * 2 + 2], 'little')
            r, g, b = (value >> 11) & 31, (value >> 5) & 63, value & 31
            x, y = layer['x'] + i % layer['width'], layer['y'] + i // layer['width']
            p = (y * TARGET + x) * 4
            rgba[p:p + 4] = bytes((r * 255 // 31, g * 255 // 63, b * 255 // 31, 255))
    for y in range(TARGET):
        for x in range(TARGET):
            if (2 * x + 1 - TARGET) ** 2 + (2 * y + 1 - TARGET) ** 2 > TARGET ** 2:
                rgba[(y * TARGET + x) * 4 + 3] = 0
    return png(TARGET, TARGET, rgba)


def selector_layers(layers):
    return [place_layer(layer, {'scale': SELECTOR_SCALE,
             'position': [round(TARGET / 2 + (layer[key] - TARGET / 2) * SELECTOR_SCALE)
                          for key in ('x', 'y')]}) for layer in layers]


def template(face_id, layers, canvas_rgb565=None, selector=False):
    backdrop = []
    size = round(TARGET * SELECTOR_SCALE) if selector else TARGET
    inset = (TARGET - size) // 2
    backdrop = [{'type': 'container', 'id': 'backdrop',
                 'commonProps': {'clickable': False, 'scrollable': False},
                 'bindings': {'style.opacity': 'opacity'},
                 'style': {'bgColor': '#' + rgb565_color(canvas_rgb565 or 0)[:3].hex(), 'opacity': 0,
                           'borderWidth': 0, 'radius': f'{size // 2}dp', 'padding': 0},
                 'placement': {'mode': 'absolute', 'x': inset, 'y': inset,
                               'width': f'{size}dp', 'height': f'{size}dp'}}]
    return {'type': 'viewTemplate', 'id': f'watch_{face_id}', 'node': {
        'type': 'container', 'commonProps': {'scrollable': False, 'clickable': False},
        'style': {'padding': 0, 'bgColor': '#000000', 'borderWidth': 0},
        'placement': {'mode': 'absolute', 'x': 0, 'y': 0, 'width': '466dp', 'height': '466dp'},
        'children': backdrop + [{'type': 'image', 'id': l['node'],
                      'commonProps': {'clickable': False, 'hidden': l['field'] != 'Static'},
                      'bindings': {'commonProps.hidden': 'hidden', 'imageProps.src': 'frame',
                                   'style.opacity': 'opacity'},
                      'style': {'opacity': 0},
                      'imageProps': {'src': '${image.' + f'espocket.watch_face.{face_id}.{n}.0' + '}',
                                     'innerAlign': 'default'},
                      'placement': {'mode': 'absolute', **{k: f'{l[k]}dp' for k in ('x', 'y', 'width', 'height')}}}
                     for n, l in enumerate(layers)]}}


def encode_image(data, width, height):
    """Lossless visible RGB565 colors, using LVGL's native indexed layout.

    Indexed images stream through the existing LVGL decoder one row at a time
    when RAM_LOAD is off. No new decoder or full-frame decode allocation.
    """
    size = width * height
    palette, lookup, indexes = [], {}, bytearray()
    for i in range(size):
        alpha = data[size * 2 + i]
        value = int.from_bytes(data[i * 2:i * 2 + 2], 'little') if alpha else 0
        pixel = (value, alpha)
        if pixel not in lookup:
            if len(palette) == 256:
                return {'format': 'RGB565A8', 'stride': width * 2, 'data': data}
            lookup[pixel] = len(palette)
            palette.append(pixel)
        indexes.append(lookup[pixel])
    bits = next(b for b in (1, 2, 4, 8) if len(palette) <= 1 << b)
    stride = (width * bits + 7) // 8
    encoded = bytearray()
    for value, alpha in palette:
        encoded.extend(((value & 31) * 255 // 31, ((value >> 5) & 63) * 255 // 63,
                        ((value >> 11) & 31) * 255 // 31, alpha)) # LVGL palette is BGRA.
    encoded.extend(b'\0' * ((1 << bits) - len(palette)) * 4)
    rows = bytearray(stride * height)
    for y in range(height):
        for x in range(width):
            rows[y * stride + x * bits // 8] |= indexes[y * width + x] << (8 - bits - x * bits % 8)
    encoded.extend(rows)
    if len(encoded) >= len(data):
        return {'format': 'RGB565A8', 'stride': width * 2, 'data': data}
    return {'format': f'I{bits}', 'stride': stride, 'data': bytes(encoded)}


def encoded_assets(accepted):
    assets, references = {}, {}
    for entry, layers in accepted:
        for n, layer in enumerate(layers):
            for frame, data in enumerate(layer['images']):
                encoded = encode_image(data, layer['width'], layer['height'])
                key = (layer['width'], layer['height'], encoded['format'], encoded['stride'], encoded['data'])
                if key not in assets:
                    assets[key] = (f'watch_{entry["id"]}_{n}_{frame}', encoded)
                references[(entry['id'], n, frame)] = assets[key][0]
    return assets, references


def presentations(accepted):
    result = []
    for entry, layers in accepted:
        result += [(entry, layers), ({**entry, 'id': entry['id'] + '_selector'}, selector_layers(layers))]
    return result


def expanded_budget(layers):
    return sum(len(data) for _, _, data in {
        (l['width'], l['height'], data) for l in layers for data in l['images']})


def stored_image(encoded):
    """Use LVGL's native RLE only when an indexed map becomes smaller.

    Keep encode_image raw for pixel verification and animation generators.
    Indexed compression retains its palette and row stride without expanding
    to an entire ARGB8888 frame at runtime.
    """
    data = encoded['data']
    if encoded['format'] not in ('I1', 'I2', 'I4', 'I8'):
        return data, '0'
    packed = bytearray()
    pos = 0
    while pos < len(data):
        run = 1
        while run < 127 and pos + run < len(data) and data[pos + run] == data[pos]:
            run += 1
        if run >= 2:
            packed.extend((run, data[pos]))
            pos += run
            continue
        start = pos
        pos += 1
        while pos < len(data) and pos - start < 127:
            if pos + 1 < len(data) and data[pos] == data[pos + 1]:
                break
            pos += 1
        packed.append(0x80 | (pos - start))
        packed.extend(data[start:pos])
    # LV_IMAGE_COMPRESS_RLE = 1; the native compression header is 12 bytes.
    if len(packed) + 12 >= len(data):
        return data, '0'
    return struct.pack('<III', 1, len(packed), len(data)) + packed, 'LV_IMAGE_FLAGS_COMPRESSED'


def emit(output, accepted):
    cpp = ['// Generated by scripts/firmware/watchfaces/convert.py. Do not edit.',
           '#include "watch_face_catalog.hpp"', '#include "lvgl.h"', '#include <array>',
           'namespace espocket { namespace {']
    resources, descriptors = [], []
    variants = presentations(accepted)
    assets, references = encoded_assets(variants)
    for (width, height, _, _, _), (symbol, encoded) in assets.items():
        data, flags = stored_image(encoded)
        asset = f'{symbol}.inc'
        (output / asset).write_text(',\n'.join(','.join(f'0x{b:02x}' for b in data[i:i + 32])
                                               for i in range(0, len(data), 32)) + '\n')
        cpp += [f'alignas(4) const uint8_t {symbol}_data[] = {{', f'#include "{asset}"', '};',
                f'const lv_image_dsc_t {symbol} = {{',
                f' .header = {{.magic = LV_IMAGE_HEADER_MAGIC, .cf = LV_COLOR_FORMAT_{encoded["format"]}, .flags = {flags},',
                f' .w = {width}, .h = {height}, .stride = {encoded["stride"]}, .reserved_2 = 0}},',
                f' .data_size = sizeof({symbol}_data), .data = {symbol}_data, .reserved = nullptr, .reserved_2 = nullptr}};']
    for entry, layers in variants:
        face_id = entry['id']
        layer_refs = []
        for n, layer in enumerate(layers):
            refs = []
            for frame in range(len(layer['images'])):
                symbol = references[(face_id, n, frame)]
                image_id = f'espocket.watch_face.{face_id}.{n}.{frame}'
                refs.append(json.dumps(image_id))
                resources.append(f'{{.id = {json.dumps(image_id)}, .primary_src = {{}}, .native_src = reinterpret_cast<uintptr_t>(&{symbol}), '
                                 f'.width = {layer["width"]}, .height = {layer["height"]}, .preload = false}}')
            frames_name = f'watch_{face_id}_{n}_frames'
            cpp.append(f'constexpr std::array<std::string_view, {len(refs)}> {frames_name} = {{{", ".join(refs)}}};')
            layer_refs.append(f'{{{json.dumps(layer["node"])}, WatchFaceField::{layer["field"]}, {layer["divisor"]}, {frames_name}}}')
        cpp.append(f'const std::array<WatchFaceLayer, {len(layers)}> watch_{face_id}_layers = {{{{ {", ".join(layer_refs)} }}}};')
    for entry, _ in accepted:
        face_id = entry['id']
        descriptors.append(f'{{{json.dumps(face_id)}, {json.dumps(entry["name"])}, "watch_{face_id}", '
                           f'watch_{face_id}_layers, "watch_{face_id}_selector", watch_{face_id}_selector_layers}}')
    cpp += [f'const std::array<WatchFaceDescriptor, {len(descriptors)}> catalog = {{{{ {", ".join(descriptors)} }}}};',
            '}', 'std::span<const WatchFaceDescriptor> watch_face_catalog() { return catalog; }',
            'esp_brookesia::system::core::AppGuiResources watch_face_resources() {',
            # initializer_list builds all string-bearing entries on the caller's
            # stack. Keep only one temporary alive, independent of catalog size.
            ' esp_brookesia::system::core::AppGuiResources result;',
            f' result.images.reserve({len(resources)});',
            *(' result.images.push_back(' + resource + ');' for resource in resources),
            ' return result;', '}',
            'std::string_view watch_face_templates() { return R"watchfaces(' +
            json.dumps([template(e['id'], ls, e.get('canvas_rgb565'), index % 2 == 1)
                        for index, (e, ls) in enumerate(variants)], separators=(',', ':')) + ')watchfaces"; }', '}']
    (output / 'watch_face_catalog.cpp').write_text('\n'.join(cpp) + '\n')


def convert(manifest_path, output):
    upstream = Path(__file__).parent / 'upstream/bin2lvgl.kt'
    if digest(upstream.read_bytes()) != UPSTREAM_SHA:
        raise ValueError('pinned upstream source hash mismatch')
    manifest = json.loads(manifest_path.read_text())
    entries = manifest['faces']
    ids = [e['id'] for e in entries]
    if len(ids) != len(set(ids)) or any(not re.fullmatch('[a-z][a-z0-9_]{0,47}', i) for i in ids):
        raise ValueError('unique safe stable IDs required')
    if set(ids) & {i + '_selector' for i in ids}:
        raise ValueError('Watch Face IDs collide with derived selector resources')
    if output.exists():
        raise ValueError('output must not exist; generate a fresh candidate directory')
    output.mkdir(parents=True)
    accepted, results, total = [], [], 0
    for entry in entries:
        result = {'id': entry['id'], 'name': entry['name'], 'status': 'failed'}
        results.append(result)
        try:
            for field in ('source', 'authorization', 'sha256', 'path', 'width', 'height', 'foreground_transparency'):
                if not entry.get(field):
                    raise InvalidFace(f'missing input metadata: {field}')
            if not re.fullmatch('[a-f0-9]{64}', entry['sha256']):
                raise InvalidFace('invalid SHA-256')
            source = manifest_path.parent / entry['path']
            if not source.is_file() or source.stat().st_size > MAX_INPUT:
                raise InvalidFace('input missing or oversized')
            data = source.read_bytes()
            if digest(data) != entry['sha256']:
                raise InvalidFace('SHA-256 mismatch')
            layers, omitted, budget = parse(data, entry['width'], entry['height'], entry['foreground_transparency'],
                                             entry.get('weekday_variant'), entry.get('omit_static_components'),
                                             entry.get('layout', 'circle-crop'), entry.get('canvas_inset', 0),
                                             entry.get('component_edits'), entry.get('canvas_rgb565'))
            small = selector_layers(layers)
            budget = expanded_budget(layers + small)
            if budget > MAX_FACE_BYTES:
                raise InvalidFace('face and selector exceed 2 MiB unique expanded budget')
            image = preview(layers, entry.get('canvas_rgb565'))
            (output / f'{entry["id"]}.png').write_bytes(image)
            selector_image = preview(small, entry.get('canvas_rgb565'), SELECTOR_SCALE)
            (output / f'{entry["id"]}_selector.png').write_bytes(selector_image)
            result.update(input_sha256=digest(data), source=entry['source'], authorization=entry['authorization'],
                          input_bytes=len(data), source_width=entry['width'], source_height=entry['height'],
                          foreground_transparency=entry['foreground_transparency'],
                          layout=entry.get('layout', 'circle-crop'),
                          canvas_inset=entry.get('canvas_inset', 0),
                          component_edits=entry.get('component_edits', {}),
                          canvas_rgb565=entry.get('canvas_rgb565'),
                          weekday_variant=entry.get('weekday_variant'),
                          preview_sha256=digest(image), expanded_bytes=budget, omitted=omitted)
            result['selector_preview_sha256'] = digest(selector_image)
            if entry.get('preview_sha256') != digest(image) or entry.get('selector_preview_sha256') != digest(selector_image):
                result.update(status='needs_review', reason='review PNG and record its preview_sha256 in input manifest')
                continue
            if entry['width'] == entry['height'] == 240:
                raise InvalidFace('240px is a parser baseline, not a 466px production candidate')
            if total + budget > MAX_TOTAL_BYTES:
                raise InvalidFace('catalog exceeds 6 MiB expanded resource budget')
            assets, _ = encoded_assets(presentations(accepted + [(entry, layers)]))
            if sum(len(stored_image(asset)[0]) for _, asset in assets.values()) > MAX_STORED_BYTES:
                raise InvalidFace('catalog exceeds 1.5 MiB stored resource budget')
            total += budget
            result.update(status='accepted', success_sequence=len(accepted))
            accepted.append((entry, layers))
        except (InvalidFace, OSError, KeyError, TypeError) as error:
            result['reason'] = str(error)
    emit(output, accepted)
    assets, _ = encoded_assets(presentations(accepted))
    report = {'schema': 1, 'converter': {'upstream_commit': UPSTREAM_COMMIT, 'upstream_sha256': UPSTREAM_SHA,
                                      'adapter_sha256': digest(Path(__file__).read_bytes())},
              'input_manifest_sha256': digest(manifest_path.read_bytes()), 'width': TARGET, 'height': TARGET,
              'color': 'LVGL9 lossless indexed BGRA palette; RGB565A8 fallback',
              'all_failed': not accepted, 'expanded_bytes': total,
              'stored_bytes': sum(len(stored_image(asset)[0]) for _, asset in assets.values()),
              'uncompressed_stored_bytes': sum(len(asset['data']) for _, asset in assets.values()),
              'unique_images': len(assets), 'faces': results}
    report['artifacts'] = {p.name: digest(p.read_bytes()) for p in sorted(output.iterdir()) if p.is_file()}
    (output / 'manifest.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    report = convert(args.manifest, args.output)
    print(json.dumps({'all_failed': report['all_failed'], 'faces': report['faces']}, ensure_ascii=False, indent=2))
