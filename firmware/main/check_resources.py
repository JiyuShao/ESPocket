"""Validate the product's built-in package inputs and exact staged bytes."""
import argparse
import json
import struct
from pathlib import Path


def require(root, member):
    path = (root / member).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f'Missing or invalid built-in resource: {root}/{member}')
    return path


def check_package(source, staged=None, runtime=False):
    resource = source / 'res'
    document = json.loads(require(resource, 'root.json').read_text())
    assets = document['assets'] + [asset for variant in document.get('variants', [])
                                   for asset in variant['assets']]
    for asset in assets:
        if isinstance(asset, str):
            path = require(resource, asset)
            data = json.loads(path.read_text())
            base = path.parent
        elif isinstance(asset, dict):
            # GUI roots also support inline assets (e.g. the 466px constants).
            data = asset
            base = resource
        else:
            raise ValueError(f'Invalid asset declaration: {asset}')
        if data.get('type') == 'imageSet':
            for image in data['images']:
                require(base, image['src'])
    if runtime:
        manifest = json.loads(require(source, 'manifest.json').read_text())
        require(source, manifest['runtime']['entry'])
        if manifest['runtime']['resource_dir'] != 'res':
            raise ValueError('Built-in Runtime resource directory no longer matches product staging')
        for member in ('profile.json', 'navigation.json'):
            json.loads(require(resource, member).read_text())
        navigation = json.loads((resource / 'navigation.json').read_text())
        if navigation['appId'] != manifest['package']['id']:
            raise ValueError('Runtime navigation identity differs from manifest')
        if navigation.get('cards'):
            json.loads(require(resource, 'cards.json').read_text())
    if staged is not None:
        inputs = {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()}
        outputs = {p.relative_to(staged): p.read_bytes() for p in staged.rglob('*') if p.is_file()}
        if inputs != outputs:
            raise ValueError(f'Staged package differs from source: {staged}')


def check_native_resources(source, stage_root=None):
    """Check the icon contract consumed by Core before a Native App starts."""
    metadata = json.loads(require(source, 'resource-package.json').read_text())
    name = metadata['app_id']
    if not name.startswith('espocket.app.') or '/' in name or '..' in name:
        raise ValueError('Invalid Native resource identity')
    resource = source / 'res'
    images = json.loads(require(resource, 'images/index.json').read_text())
    if images.get('type') != 'imageSet' or len(images['images']) != 1:
        raise ValueError('Invalid Native Launcher imageSet')
    image = images['images'][0]
    data = require(resource / 'images', image['src']).read_bytes()
    if (image['id'] != 'launcher_icon' or data[:8] != b'\x89PNG\r\n\x1a\n'
            or struct.unpack('>II', data[16:24]) != (image['width'], image['height'])):
        raise ValueError('Native Launcher icon metadata differs from PNG')
    if stage_root is not None:
        staged = stage_root / name / 'res'
        inputs = {p.relative_to(resource): p.read_bytes() for p in resource.rglob('*') if p.is_file()}
        outputs = {p.relative_to(staged): p.read_bytes() for p in staged.rglob('*') if p.is_file()}
        if inputs != outputs:
            raise ValueError(f'Staged Native resources differ from source: {name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, action='append', required=True)
    parser.add_argument('--native', type=Path, action='append', default=[])
    parser.add_argument('--settings', type=Path, required=True)
    parser.add_argument('--store', type=Path, required=True)
    parser.add_argument('--stage-root', type=Path)
    args = parser.parse_args()
    packages = [(json.loads((source / 'manifest.json').read_text())['package']['id'], source, True)
                for source in args.runtime]
    packages += [
        ('brookesia.general.settings', args.settings, False),
        ('brookesia.general.app_store', args.store, False),
    ]
    for name, source, runtime in packages:
        check_package(source, args.stage_root / name if args.stage_root else None, runtime)
    for source in args.native:
        check_native_resources(source, args.stage_root)
    print('Built-in package resource integrity passed.')


if __name__ == '__main__':
    main()
