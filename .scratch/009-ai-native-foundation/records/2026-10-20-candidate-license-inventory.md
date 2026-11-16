# Unified candidate: supplied legal-document inventory

Verified on 2026-10-19 (Asia/Shanghai). The `20261020` artifact identifiers and this filename retain the earlier naming convention; they are not execution timestamps.

## Scope and result

The v47 configured build selects 80 managed third-party components. Each now has an entry in `LICENSES/manifest.json` and `LICENSES/INDEX.md`; versions and original Component Manager hashes were compared with the configured candidate. Patched local overrides retain their original package identity in this comparison. The inventory also retains one previously collected optional component, `brookesia_app_settings`, making 81 component entries in total.

This update adds 29 component entries and 35 documents relative to the preceding committed inventory:

- New candidate dependency: `esp_codec_dev` 1.5.11, with two supplied license documents.
- Earlier audio omissions: 15 components, with 16 independent legal documents and two original `dl_fft` source notices.
- Earlier video, camera, and USB omissions: 13 components, with 15 supplied legal documents. All 13 appear in v47's actual `build_components`, including 12 `LIBRARY` entries and one `CONFIG_ONLY` entry (`esp_image_effects`). Their inclusion is based on the configured build, rather than resolving unrelated optional components.

The complete inventory contains 265 copied documents and 77 npm package entries. `locked_components_not_materialized` is empty. Original bytes of all 33 new standalone legal documents were compared against the retained resolved packages. The two source notices preserve their complete leading line comments; the original source-file checksums are verified before extracting them.

`dl_fft` 0.8.0 declares MIT in metadata while its two FFT implementation source notices specify Apache-2.0; it has no separate license document. The declaration and both notices are preserved without deciding a uniform grant. This record concerns supplied materials and their provenance; it does not establish a new license grant or binary redistribution clearance.

## Source evidence

The immutable resolved source directory used for the additions is:

```text
/private/tmp/espocket-unified-v46-card-failed-20261020/firmware/managed_components
```

The archive's failed firmware compilation does not affect these original package documents. Every explicitly supplied component must match a pinned version and Component Manager hash; its manifest and legal documents must match `CHECKSUMS.json`. Missing, changed, or unpinned materials are rejected before copying.

The v47 configured build was read from:

```text
/private/tmp/espocket-product-settings-build-v5-20261018/firmware/build/project_description.json
SHA256: 8ea92c3faf69abdb7a99fa9aea07a5f1db10ef1fef642d35450e887e8ef28026

/private/tmp/espocket-product-settings-build-v5-20261018/firmware/dependencies.lock
SHA256: 3e3cc37a374bb9b75e9dd73f3923dfc44aad75adfae13cb93d1c7aa511128f44
```

`LICENSES/candidate-component-identities.json` records the additional 13 exact identities and these evidence hashes. It affects collection only; firmware locks and component resolution are unchanged. The codec and audio identities come from the maintained audio supplementary lock. Each explicit collection source has its actual directory, manifest hash, and checksum-manifest hash recorded in the generated inventory. Archive the source evidence along with the candidate.

## Reproduction and checks

From the repository root, with the retained source archive and SDK installed:

```sh
python3 - <<'PY'
import json
from pathlib import Path
import subprocess
import sys

inventory = json.loads(Path('LICENSES/manifest.json').read_text())
command = [sys.executable, 'scripts/licenses/collect.py',
           '--idf-path', '/Users/jiyu/.espressif/v6.0.1/esp-idf']
for component in inventory['components']:
    if 'collection_source' in component:
        source = component['collection_source']['directory']
        command += ['--component-source', f"{component['name']}={source}"]
subprocess.run(command, check=True)
PY
python3 -m unittest scripts/licenses/test_collect.py
python3 scripts/licenses/collect.py --check
python3 scripts/docs/check.py --markdown
git diff --check -- LICENSES scripts/licenses
```

The focused test exercises the production source validator: exact identity succeeds; unknown component, wrong version, wrong Component Manager hash, changed notice, and missing notice fail. The default `--check` verifies copied bytes and pinned collection inputs without requiring the source archive, SDK, npm installation, or a special component-source argument.

This evidence does not validate firmware execution, physical audio, or cloud provider behavior. The final fixture-disabled candidate must retain these collection inputs and recheck its component coverage before release.
