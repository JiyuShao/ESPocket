# Third-party license texts

[English README](../README.md) · [中文 README](../README_CN.md) · [Third-party notices](../THIRD_PARTY_NOTICES.md) · [Full index](INDEX.md) · [Source and SHA-256 inventory](manifest.json)

This directory preserves supplied licenses, copyright notices, and selected source-header notices for ESPocket's dependencies, fonts, local adaptations, and build tools. Original document bytes are retained; upstream Markdown and reStructuredText license files use `.md.txt` and `.rst.txt` suffixes. The project's own license remains [Apache-2.0](../LICENSE).

The inventory includes optional libraries, examples, SDK components, and development packages. It is a source-document collection, not an inventory of code linked into a particular firmware image. A license declaration without an accompanying document is recorded separately in the [index](INDEX.md). Copying a license does not establish rights to unrelated content.

## Main licenses and conditions

This table highlights terms that are easy to overlook. The linked original texts govern; the table does not replace them.

| Material | Preserved texts | Distribution considerations |
| --- | --- | --- |
| ESP-IDF and Brookesia project code | [ESP-IDF](esp-idf/LICENSE), [Brookesia System Core](managed/espressif__brookesia_system_core/license.txt) | Apache-2.0: preserve applicable licenses, copyright and attribution notices; mark modified files and carry applicable NOTICE content. Bundled libraries retain their own terms. |
| LVGL | [MIT](managed/lvgl__lvgl/LICENCE.txt), [embedded-library map](managed/lvgl__lvgl/COPYRIGHTS.md.txt) | Retain MIT copyright and permission notices. Fonts and embedded libraries have separate licenses. |
| LVGL XML specification / editor documentation | [XML specification terms](managed/lvgl__lvgl/docs/src/xml/xml/license.rst.txt), [editor licensing pointer](managed/lvgl__lvgl/docs/src/xml/editor/license.rst.txt) | Separate from the library's MIT license. The supplied specification permits LVGL firmware use but restricts public editors, generators, converters, and similar tools without written permission. Inclusion of these documents does not mean ESPocket uses the editor or specification. |
| QuickJS-NG | [Engine MIT license](managed/espressif__quickjs-ng/quickjs-ng/LICENSE), [Espressif port header](headers/QuickJS-port-source-header.txt) | Preserve the engine authors' notices and the port's Apache-2.0 notices. The port declares MIT AND Apache-2.0. |
| esp-boost | [Project notice](managed/espressif__esp-boost/license.txt), [Boost Software License 1.0](standard/BSL-1.0.txt) | Apache-2.0 for project code; Boost-derived portions retain BSL-1.0 and individual source notices. |
| ESP-SR | [ESPRESSIF MIT License](managed/espressif__esp-sr/LICENSE) | Its permission is for use on Espressif Systems products. This is not an unrestricted standard MIT grant. |
| FreeType | [License selection](managed/espressif__freetype/freetype/LICENSE.TXT), [FTL](managed/espressif__freetype/freetype/docs/FTL.TXT), [GPLv2 alternative](managed/espressif__freetype/freetype/docs/GPLv2.TXT) | ESPocket selects the FTL option for FreeType when included. Preserve source notices, document modifications, and include the FreeType credit in binary distribution documentation. Embedded contributions keep their own notices listed in the index. |
| Nofrendo / Brookesia NES | [Wrapper Apache-2.0](managed/espressif__brookesia_emulation_nes/license.txt), [author credits](managed/espressif__brookesia_emulation_nes/license.nofrendo.txt), [source header](headers/Nofrendo-source-header.txt), [supplied COPYING](managed/espressif__brookesia_emulation_nes/src/nofrendo/COPYING), [Library GPL v2 text](standard/LGPL-2.0.txt) | The source header specifies Library GPL v2, but COPYING contains GPL v2. Both are preserved; the discrepancy remains unresolved. Assess applicable source, relinking, and combined-work obligations before binary redistribution. Emulator licenses grant no rights to game ROMs. |
| The-Badge adaptations, Waveshare driver, watch-face converter reference | [Local adaptations and references](INDEX.md#local-adaptations-and-references) | Preserve each supplied MIT / Apache-2.0 license and applicable notices. Solar System image credits remain separate from app code. |
| npm development tools | [Package-by-package inventory](INDEX.md#build-time-npm-packages) | Keep supplied notices with redistributed tools. Packages that only declare a license are identified; a standard text does not reconstruct a missing upstream copyright notice. Platform-specific packages not installed here are also identified. |

FreeType credit for distributions containing it: **Portions of this software are copyright © 1996–2026 The FreeType Project (https://freetype.org). All rights reserved.** This software is based in part on the work of the FreeType Team. The years are retained from the collected version's [source header](headers/FreeType-source-header.txt).

## Fonts

| Font material | Copyright / original text | Applicable terms |
| --- | --- | --- |
| Montserrat, supplied with LVGL | Copyright 2011 The Montserrat Project Authors — [OFL-1.1](fonts/Montserrat/OFL.txt) | Preserve copyright and OFL with redistributed font data, including converted resources. |
| Source Han Sans SC / ESPocket CJK subset | Adobe copyright and Reserved Font Name “Source” — [upstream text](fonts/SourceHanSansSC/LICENSE.txt), [local subset license](local/firmware/components/espocket_system/resources/fonts/OFL.txt), [subset manifest](../firmware/components/espocket_system/resources/fonts/manifest.json) | OFL-1.1; the locally modified subset is named ESPocket CJK. Respect the reserved-name rule for modified versions. |
| Font Awesome 5 glyphs / Free assets | Copyright 2022 Fonticons, Inc.; Reserved Font Name “Font Awesome” — [supplied license and notices](fonts/FontAwesome5/LICENSE.txt), [CC BY 4.0 legal code](standard/CC-BY-4.0.txt) | The supplied license distinguishes OFL-1.1 for font files, CC BY 4.0 for SVG/JS icons, and MIT for other code. Apply the relevant asset terms; CC BY requires attribution, a license reference, and identification of changes. |

OFL permits embedding, modification, redistribution, and commercial use subject to its conditions. Font software cannot be sold by itself; redistributed original or modified fonts remain under OFL and retain their copyright and license. Modified fonts must respect any Reserved Font Names. Documents and screenshots created using the fonts are not required to adopt OFL. These font notices do not license fonts embedded in independently downloaded watch faces.

## Materials without established redistribution permission

The [third-party notices](../THIRD_PARTY_NOTICES.md) remain the source for provenance and unresolved rights: Pokémon artwork and recordings, Chronos watch-face artwork and embedded fonts, and the extracted AI Chatbot / Calculator app packages. No new license is assigned to these materials by this collection. Public availability, attribution, or a community repository's license cannot grant rights that its contributor does not own.

## Updating and verifying

Resolve the project's firmware dependencies with ESP-IDF and install the locked Hello app development dependencies (`npm ci` in `firmware/runtime_apps/hello`) before collecting. With ESP-IDF activated, run from the repository root:

```bash
python3 scripts/licenses/collect.py --idf-path "$IDF_PATH"
python3 scripts/licenses/collect.py --check
python3 scripts/docs/check.py --markdown
```

When the product candidate resolves a supplementary component outside the root cache, provide that resolved directory explicitly. For example, append `--component-source espressif/esp_codec_dev=/absolute/path/to/candidate/firmware/managed_components/espressif__esp_codec_dev` to the collection command. The collector requires the exact pinned version and Component Manager hash, then binds the supplied `CHECKSUMS.json` bytes to the independently retained digest in [component-source-references.json](component-source-references.json) before checking legal documents and the component manifest. A missing reference or changed checksum manifest fails closed, including when a notice and its local checksum are changed together. It records the collection directory and metadata hashes in the manifest; `$COMPONENT_SOURCE/<component>/...` document sources refer to that recorded directory. Keep the candidate evidence containing the resolved package when archiving the collection.

The retained reference file covers the current 80 pinned component identities and records the independent check, commit, tree, and command-log hashes used to establish them. That check verified legacy package directory hashes or compared modern packages with a fresh official registry reference; modern Component Manager pins need not equal legacy directory hashes. The retained snapshot's marker, version, and all 25,866 checksum entries were rechecked offline before retaining these digests. To update an identity, independently resolve and verify its official reference, retain the verification evidence, and review the reference digest change before collecting. Never create the expected digest from the supplied override being validated. The small `esp_codec_dev` test fixture under `scripts/licenses/fixtures/` contains the original metadata and legal documents from this retained reference; it exercises the production validator without SDK installation or downloads.

[candidate-component-identities.json](candidate-component-identities.json) records additional component identities selected by the configured candidate build, with hashes of its resolved lock and build description. This file is evidence for legal-document collection; it does not control firmware dependency resolution. Its identities and the maintained audio supplementary lock must agree with any overlapping root-lock entry.

The [2026-10-20 collection record](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F009-ai-native-foundation%2F%22) lists the configured component coverage, retained source archive, and reproducible collection command.

`dl_fft` 0.8.0 declares MIT in its component manifest, but its two FFT implementation source notices specify Apache-2.0 and it supplies no separate license document. Both original source notices are retained under `managed/espressif__dl_fft/source-notices/`; the inventory preserves the metadata declaration without inferring a uniform grant from it.

The collector uses Python's standard library, reads resolved local packages, and regenerates the copies, index, and manifest without downloading dependencies. The canonical supplementary texts retain their publisher URLs and hashes in [standard/sources.json](standard/sources.json). `--check` verifies saved document hashes and dependency-input hashes, including the maintained audio supplementary lock, candidate collection identities, and retained component-source references, without an installed SDK or npm packages; it does not discover licenses in changed source files. Review new dependencies and source notices when updating the locks.

Include the relevant license texts and third-party notices with a source or binary release. Carrying this directory alone does not fulfill additional obligations such as supplying corresponding source or permitting relinking where required.

## 中文说明

本目录集中保存已找到的第三方许可证原文、版权声明及部分源码头声明，可从[完整索引](INDEX.md)查看各依赖。MIT、Apache-2.0 和 OFL 等通常允许按条件使用与商用；仍需保留原文及版权信息，并履行各自的修改说明、署名等要求。

字体重点：Montserrat、思源黑体与 Font Awesome 的字体部分按 OFL 保留许可；禁止单独售卖字体，修改后须遵守保留名称规则。Font Awesome 的 SVG/JS 图标另有 CC BY 4.0 条件。ESP-SR 的使用范围受 Espressif 产品条款限制；Nofrendo 源码头与 COPYING 的许可不一致仍待澄清。

**补齐许可证不代表所有素材均获授权。** 宝可梦、Chronos 表盘及未附许可的外部应用包继续按[第三方说明](../THIRD_PARTY_NOTICES.md)记录边界；不能因本项目使用 Apache-2.0 就将这些素材视为可自由发布。
