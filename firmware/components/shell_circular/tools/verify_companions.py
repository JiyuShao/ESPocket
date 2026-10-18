#!/usr/bin/env python3
"""Read-only verification of the built-in companion sources and artifacts."""
import hashlib
import json
import math
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root):
    inputs = root / 'resources/companions'
    generated = root / 'src/companions_generated'
    report = json.loads((generated / 'manifest.json').read_text())
    manifest = json.loads((inputs / 'inputs.json').read_text())
    if manifest.get('schema') != 2 or manifest.get('pcm_channels') != 1 or manifest.get('pcm_sample_rate') != 16000:
        raise ValueError('Expected reviewed 16 kHz mono inputs')
    if manifest.get('voice_policy') != 'reviewed_character_voices_only':
        raise ValueError('Expected reviewed character voice policy')
    if sha(inputs / 'inputs.json') != report['input_sha256']:
        raise ValueError('Companion input manifest changed; regenerate resources')
    if not 0 < report['stored_bytes'] <= 1536 * 1024 or not 0 < report['unique_images'] <= 512:
        raise ValueError('Companion resource budget exceeded')
    if set(report['artifacts']) != {p.name for p in generated.iterdir() if p.name != 'manifest.json'}:
        raise ValueError('Missing or unexpected companion artifact')
    for name, expected in report['artifacts'].items():
        if Path(name).name != name or sha(generated / name) != expected:
            raise ValueError('Companion artifact mismatch: ' + name)
    ids = [entry['id'] for entry in manifest['faces']]
    if len(ids) > 8 or not ids or len(set(ids)) != len(ids):
        raise ValueError('Companion stable IDs must be unique, with at most 8 roles')
    if ids != [entry['id'] for entry in report['geometry']]:
        raise ValueError('Companion order/geometry mismatch')
    audio_bytes = 0
    for entry in manifest['faces']:
        for prefix in ('', 'feed_') if 'feed_cry_path' in entry else ('',):
            gain = entry.get(prefix + 'cry_gain', 1)
            if (entry.get(prefix + 'cry_kind') != 'character_voice' or not entry.get(prefix + 'cry_language') or
                    not entry.get(prefix + 'cry_source') or '/PokeAPI/cries@' in entry[prefix + 'cry_source']):
                raise ValueError(f'Unreviewed or electronic voice source: {entry["id"]} {prefix}')
            if not isinstance(gain, (int, float)) or not math.isfinite(gain) or not 0 < gain <= 8:
                raise ValueError('Invalid reviewed voice gain')
        kinds = ['gif', 'cry', 'pcm']
        if any(key.startswith('feed_') for key in entry):
            kinds += ['feed_cry', 'feed_pcm']
        for kind in kinds:
            path = Path(entry[kind + '_path'])
            if path.is_absolute() or '..' in path.parts or sha(inputs / path) != entry[kind + '_sha256']:
                raise ValueError('Companion source mismatch')
            if kind.endswith('pcm'):
                size = (inputs / path).stat().st_size
                if size % 2 or not 0 < size <= 96000:
                    raise ValueError('PCM exceeds three second mono budget')
                audio_bytes += size
    if not 0 < audio_bytes <= 384 * 1024 or audio_bytes != report['audio_bytes']:
        raise ValueError('Companion audio budget mismatch')
    project = root.parents[2]
    if sha(project / 'scripts/firmware/watchfaces/companions.py') != report['generator_sha256']:
        raise ValueError('Companion compiler changed; regenerate resources')
    if sha(project / 'firmware/components/espocket_system/resources/fonts/espocket_cjk.otf') != report['font_sha256']:
        raise ValueError('Companion digit font changed; regenerate resources')


if __name__ == '__main__':
    verify(Path(__file__).resolve().parents[1])
