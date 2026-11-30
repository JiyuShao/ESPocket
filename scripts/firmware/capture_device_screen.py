#!/usr/bin/env python3
"""Capture an immutable RGB565 display frame over the developer USB protocol."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import uuid
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.agents.device import require_managed, publish_managed_report
from firmware.test.device.support.usb_test_client import UsbTestClient, DeviceTestError
from scripts.agents.integration import candidate_manifest

def download_frame(client, *, chunk_size=512):
    if type(chunk_size) is not int or not 1 <= chunk_size <= 512:
        raise ValueError('chunk_size must be 1..512')
    meta = client.request('screenshot').get('screenshot')
    if not isinstance(meta, dict) or meta.get('format') != 'rgb565le':
        raise DeviceTestError('invalid screenshot metadata')
    width, height, size, capture = (meta.get(k) for k in ('width', 'height', 'size', 'capture_id'))
    if any(type(v) is not int for v in (width, height, size, capture)) or \
            not 0 < width <= 1024 or not 0 < height <= 1024 or size != width * height * 2 or capture <= 0:
        raise DeviceTestError('invalid screenshot dimensions or capture identity')
    raw = bytearray()
    while len(raw) < size:
        offset = len(raw)
        count = min(chunk_size, size - offset)
        reply = client.request('screenshot.read', capture_id=capture, offset=offset, length=count)
        if reply.get('capture_id') != capture or reply.get('offset') != offset:
            raise DeviceTestError('screenshot chunk identity/offset mismatch')
        try:
            data = bytes.fromhex(reply['pixel_hex'])
        except (KeyError, TypeError, ValueError) as error:
            raise DeviceTestError('invalid screenshot pixels') from error
        if len(data) != count:
            raise DeviceTestError('truncated screenshot chunk')
        raw.extend(data)
    if hashlib.sha256(raw).hexdigest() != meta.get('sha256'):
        raise DeviceTestError('screenshot digest mismatch')
    return meta, bytes(raw)


def rgb565_to_rgb(raw):
    rgb = bytearray()
    for (pixel,) in struct.iter_unpack('<H', raw):
        r, g, b = pixel >> 11, (pixel >> 5) & 63, pixel & 31
        rgb.extend(((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)))
    return bytes(rgb)


def encode_png(width, height, rgb):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\x00' + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def screenshot_candidate(path, expected_image):
    if path.name != 'manifest.json' or path.is_symlink():
        raise ValueError('Pass the builder archive manifest.json')
    directory = path.parent
    candidate = candidate_manifest(directory, handoff='screenshot')
    artifacts = candidate['artifacts']
    entries = list(directory.rglob('*'))
    if any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in entries) or {
        p.relative_to(directory).as_posix() for p in entries if p.is_file()
    } != set(artifacts) | {'manifest.json'}:
        raise ValueError('Screenshot requires the complete candidate artifact inventory')
    def read_artifact(name):
        if name not in artifacts:
            raise ValueError(f'Screenshot candidate lacks {name}')
        data = (directory / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != artifacts[name]['sha256']:
            raise ValueError(f'Screenshot candidate artifact changed: {name}')
        return data

    def read_json(name):
        return json.loads(read_artifact(name))

    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != candidate['manifest_sha256']:
        raise ValueError('Screenshot candidate manifest changed')
    manifest = json.loads(data)
    snapshot = read_json('inputs/input-snapshot.json')
    evidence = snapshot.get('evidence_files', {})
    if (not isinstance(evidence, dict) or 'patch-inputs.json' not in evidence or any(
        artifacts.get('inputs/' + name, {}).get('sha256') != sha for name, sha in evidence.items()
    )):
        raise ValueError('Screenshot candidate has incomplete or changed input evidence')
    if (read_json('inputs/patch-inputs.json').get('extensions') != manifest['extensions'] or any(
        name.startswith('components/shell_circular/.composed_watch_face/')
        for name in snapshot.get('product_files', {})
    )):
        raise ValueError('Public screenshot candidate disagrees with the archived build profile')

    project = read_json('project_description.json')
    elf_hash = artifacts[project['project_name'] + '.elf']['sha256']
    if expected_image != elf_hash[:9]:
        raise ValueError('Expected image differs from the archived candidate ELF')
    app = read_json('flasher_args.json').get('app', {})
    image_file = app.get('file')
    if (not image_file or image_file != project.get('app_bin') or
            candidate['flash_files'].get(app.get('offset')) != image_file):
        raise ValueError('Screenshot candidate lacks its exact App image')
    image = read_artifact(image_file)
    # ESP-IDF: 24-byte image header, 8-byte first segment header, then
    # esp_app_desc_t (magic at +0 and ELF SHA at +144). The last 32 bytes
    # are the appended digest returned by esp_partition_get_sha256().
    if (len(image) < 240 or image[0] != 0xe9 or image[23] != 1 or
            image[32:36] != bytes.fromhex('3254cdab') or image[176:208] != bytes.fromhex(elf_hash) or
            hashlib.sha256(memoryview(image)[:-32]).digest() != image[-32:]):
        raise ValueError('Archived ESP-IDF App digest or ELF binding mismatch')
    proof = {'elf_sha256': elf_hash, 'image_sha256': image[-32:].hex()}
    return candidate, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True)
    parser.add_argument('--expected-image', required=True)
    parser.add_argument('--candidate-manifest', required=True, type=Path)
    parser.add_argument('--output', type=Path, default=Path('/private/tmp/espocket-screenshots'))
    args = parser.parse_args()
    # Obtain the managed lease before archive I/O; neither check accesses serial.
    require_managed(args.port, expected_image=args.expected_image, stages=("screenshot",))
    candidate, proof = screenshot_candidate(args.candidate_manifest, args.expected_image)
    require_managed(args.port, expected_image=args.expected_image, stages=("screenshot",),
                    screenshot_candidate=candidate)
    # Dependencies are checked before talking to the device.
    import serial
    directory = args.output.resolve() / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-') + str(uuid.uuid4()))
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    result = {'expected_image': args.expected_image, 'evidence_type': 'rendered-frame',
              'physical_panel_verified': False, 'wake_requested': False,
              'candidate_manifest_sha256': candidate['manifest_sha256'],
              'input_fingerprint': candidate['input_fingerprint']}
    with (directory / 'serial.log').open('xb') as log, \
            serial.Serial(args.port, 115200, timeout=.05, write_timeout=1) as port:
        client = UsbTestClient(port, log, timeout=8)
        try:
            result['identity'] = client.hello(args.expected_image, image_proof=proof)
            if not {'screenshot', 'screenshot.read'}.issubset(result['identity']['capabilities']):
                raise DeviceTestError('image has no screenshot capability')
            meta, raw = download_frame(client)
            (directory / 'screen.png').write_bytes(encode_png(meta['width'], meta['height'], rgb565_to_rgb(raw)))
            (directory / 'screen.rgb565').write_bytes(raw)
            result.update(status='PASS', screenshot=meta, png=str(directory / 'screen.png'))
        except Exception as error:
            result.update(status='FAIL', error=f'{type(error).__name__}: {error}')
        finally:
            try:
                client.request('release')
            except Exception as error:
                result.update(status='FAIL', cleanup_error=str(error))
    result['identity_kind'] = os.environ.get('ESPOCKET_DEVICE_IDENTITY_KIND')
    result['candidate_manifest_path'] = os.environ.get('ESPOCKET_DEVICE_MANIFEST_PATH')
    result['candidate_manifest_sha256'] = os.environ.get('ESPOCKET_DEVICE_MANIFEST_SHA256')
    result['artifact_sha256'] = os.environ.get('ESPOCKET_DEVICE_ARTIFACT_SHA256')
    (directory / 'report.json').write_text(json.dumps(result, indent=2) + '\n')
    publish_managed_report(result, port=args.port, expected_image=args.expected_image)
    print(json.dumps(result))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
