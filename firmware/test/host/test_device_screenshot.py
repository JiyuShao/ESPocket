"""The screenshot Driver rejects corrupted/incomplete device evidence."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('capture_screen', ROOT / 'scripts/firmware/capture_device_screen.py')
DRIVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRIVER)

class CaptureClient:
    def __init__(self, defect=None):
        self.raw = bytes.fromhex('00f8e0071f00') * 100
        self.defect = defect
    def request(self, op, **parameters):
        if op == 'screenshot':
            return {'screenshot': {'width': 30, 'height': 10, 'size': 600, 'capture_id': 8,
                    'format': 'rgb565le', 'sha256': hashlib.sha256(self.raw).hexdigest()}}
        offset, length = parameters['offset'], parameters['length']
        data = self.raw[offset:offset+length]
        if self.defect == 'corruption':
            data = bytes([data[0] ^ 1]) + data[1:]
        if self.defect == 'truncation':
            data = data[:-1]
        return {'capture_id': 9 if self.defect == 'identity' else 8,
                'offset': offset + 1 if self.defect == 'offset' else offset, 'pixel_hex': data.hex()}

class DeviceScreenshotDriverTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def archive(self, profile='standalone'):
        extensions = {'profile': profile, 'count': int(profile == 'private'),
                      'redistributable': profile != 'private'}
        elf = b'\x7fELF fixture ' + profile.encode()
        elf_hash = hashlib.sha256(elf).digest()
        app = bytearray(208)
        app[0], app[23] = 0xe9, 1
        app[32:36] = bytes.fromhex('3254cdab')
        app[176:208] = elf_hash
        app += hashlib.sha256(app).digest()
        flash = {'0x60000': 'app.bin'}
        patch_inputs = json.dumps({'extensions': extensions}).encode()
        snapshot = {'product_files': {}, 'evidence_files': {
            'patch-inputs.json': hashlib.sha256(patch_inputs).hexdigest()}}
        fingerprint = hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        snapshot['input_fingerprint'] = fingerprint
        files = {
            'app.elf': elf, 'app.bin': app, 'flash_args': b'app.bin',
            'configuration/sdkconfig': b'config', 'configuration/dependencies.lock': b'lock',
            'inputs/sdkconfig.original': b'config', 'inputs/patch-inputs.json': patch_inputs,
            'inputs/input-snapshot.json': json.dumps(snapshot).encode(),
            'flasher_args.json': json.dumps({'flash_files': flash, 'app': {'file': 'app.bin', 'offset': '0x60000'}}).encode(),
            'project_description.json': b'{"project_name":"app","app_bin":"app.bin"}',
        }
        for name, contents in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        manifest = {'schema_version': 1, 'status': 'built_candidate', 'deployed': False,
                    'physical_validation': False, 'extensions': extensions,
                    'input_fingerprint': fingerprint, 'flash_files': flash,
                    'artifacts': {n: {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
                                  for n, b in files.items()}}
        path = self.root / 'manifest.json'
        path.write_text(json.dumps(manifest))
        return path, manifest, elf_hash.hex()[:9]

    def test_archive_requires_exact_public_profile_input_and_artifacts(self):
        path, manifest, image = self.archive()
        candidate, proof = DRIVER.screenshot_candidate(path, image)
        self.assertEqual(candidate['input_fingerprint'], manifest['input_fingerprint'])
        self.assertEqual(proof['elf_sha256'], manifest['artifacts']['app.elf']['sha256'])
        with self.assertRaisesRegex(ValueError, 'Expected image differs'):
            DRIVER.screenshot_candidate(path, '000000000')
        del manifest['artifacts']['inputs/patch-inputs.json']
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'complete candidate artifact inventory'):
            DRIVER.screenshot_candidate(path, image)

    def test_private_and_relabeled_candidates_are_rejected(self):
        path, manifest, image = self.archive('private')
        with self.assertRaisesRegex(ValueError, 'blocked from screenshot'):
            DRIVER.screenshot_candidate(path, image)
        manifest['extensions'] = {'profile': 'standalone', 'count': 0, 'redistributable': True}
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'archived build profile'):
            DRIVER.screenshot_candidate(path, image)

    @unittest.skipUnless(os.getenv('ESPOCKET_TEST_PRIVATE_CANDIDATE'), 'Requires an actual composed candidate archive')
    def test_real_private_elf_and_app_cannot_be_relabelled(self):
        archive = Path(os.environ['ESPOCKET_TEST_PRIVATE_CANDIDATE'])
        shutil.copytree(archive, self.root, dirs_exist_ok=True)
        path = self.root / 'manifest.json'
        manifest = json.loads(path.read_text())
        self.assertEqual(manifest['extensions']['profile'], 'private')
        elf = next(name for name in manifest['artifacts'] if name.endswith('.elf'))
        expected = manifest['artifacts'][elf]['sha256'][:9]
        manifest['extensions'] = {'profile': 'standalone', 'count': 0, 'redistributable': True}
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'archived build profile'):
            DRIVER.screenshot_candidate(path, expected)

    def test_no_screenshot_without_running_image_proof(self):
        _, _, image = self.archive()
        _, proof = DRIVER.screenshot_candidate(self.root / 'manifest.json', image)
        client = DRIVER.UsbTestClient(None, None)
        reply = {'image_identity': image, 'capabilities': [], 'elf_sha256': proof['elf_sha256']}
        with patch.object(client, 'request', return_value=reply) as request:
            with self.assertRaisesRegex(DRIVER.DeviceTestError, 'image_sha256 differs'):
                client.hello(image, image_proof=proof)
        request.assert_called_once_with('hello', image_proof=True)

    def test_screenshot_cli_requires_candidate_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([
                'python3', str(ROOT / 'scripts/firmware/capture_device_screen.py'),
                '--port', '/dev/null', '--expected-image', 'test-image',
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('--candidate-manifest', result.stderr)

    def test_chunks_digest_and_primary_colors(self):
        client = CaptureClient()
        meta, raw = DRIVER.download_frame(client)
        self.assertEqual(raw, client.raw)
        self.assertEqual(meta['capture_id'], 8)
        self.assertEqual(DRIVER.rgb565_to_rgb(bytes.fromhex('00f8e0071f00')), bytes([255,0,0,0,255,0,0,0,255]))
        png = DRIVER.encode_png(3, 1, DRIVER.rgb565_to_rgb(raw[:6]))
        self.assertEqual(png[:8], b'\x89PNG\r\n\x1a\n')
    def test_corrupted_evidence_is_never_a_successful_capture(self):
        for defect in ['corruption', 'truncation', 'identity', 'offset']:
            with self.subTest(defect=defect), self.assertRaises(DRIVER.DeviceTestError):
                DRIVER.download_frame(CaptureClient(defect))

if __name__ == '__main__':
    unittest.main()
