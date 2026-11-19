# Third-party software and asset notices

[English README](README.md) · [中文 README](README_CN.md)

ESPocket's original code is licensed under [Apache-2.0](LICENSE). This license does not replace the licenses of incorporated code, dependencies, fonts, app packages, artwork, or audio. Third-party trademarks remain with their respective owners.

This document maps major sources and licensing boundaries. Supplied license texts and copyright notices are collected in the [license guide](LICENSES/README.md), [full index](LICENSES/INDEX.md), and [source/hash inventory](LICENSES/manifest.json). The collection includes optional and build-only dependencies; it does not determine that a particular firmware image is cleared for redistribution. Exact dependencies are selected by [dependencies.lock](firmware/dependencies.lock), [the main component manifest](firmware/main/idf_component.yml), and [the additional product dependency lock](firmware/store-app-dependencies.json). A release must retain the notices and satisfy the terms of the components and assets it actually contains.

## Framework and libraries

| Source | Use | License boundary |
| --- | --- | --- |
| [ESP-IDF](https://github.com/espressif/esp-idf) | Platform SDK, RTOS integration, networking, and drivers | ESP-IDF project code is [Apache-2.0](LICENSES/esp-idf/LICENSE); bundled components have their own [notices and licenses](LICENSES/INDEX.md#sdk-texts). |
| [ESP-Brookesia](https://github.com/espressif/esp-brookesia) | System Core, Runtime, GUI integration, services, Agent integration, Settings, and App Store | Brookesia component code is [Apache-2.0](LICENSES/managed/espressif__brookesia_system_core/license.txt). Embedded dependencies and external app packages require separate review. |
| [LVGL](https://github.com/lvgl/lvgl) | GUI rendering | [MIT](LICENSES/managed/lvgl__lvgl/LICENCE.txt) for LVGL code; bundled fonts and [third-party libraries](LICENSES/managed/lvgl__lvgl/COPYRIGHTS.md.txt) retain separate terms. The optional [XML specification](LICENSES/managed/lvgl__lvgl/docs/src/xml/xml/license.rst.txt) has separate restrictions on public UI tools; it is not covered by the library's MIT grant. |
| [QuickJS-NG](https://github.com/quickjs-ng/quickjs) | JavaScript engine used by Brookesia Runtime JS | Engine [MIT text and copyright notices](LICENSES/managed/espressif__quickjs-ng/quickjs-ng/LICENSE); the Espressif port declares MIT AND Apache-2.0 and retains its [Apache-2.0 source notice](LICENSES/headers/QuickJS-port-source-header.txt). |
| [libpng](http://www.libpng.org/pub/png/libpng.html) and [zlib](https://zlib.net/) | Image decoding and compression dependencies | PNG Reference Library License version 2 and the zlib license, respectively. Preserve their own notices. |
| [esp-boost](https://github.com/espressif/esp-boost) | C++ utility and asynchronous infrastructure | [Apache-2.0 project notice](LICENSES/managed/espressif__esp-boost/license.txt), with Boost-derived portions under [BSL-1.0](LICENSES/standard/BSL-1.0.txt); inspect individual file headers. |
| [esp_littlefs](https://github.com/joltwallet/esp_littlefs) and [littlefs](https://github.com/littlefs-project/littlefs) | Filesystem integration and implementation | The ESP-IDF binding is MIT; littlefs has its own BSD-3-Clause terms. |
| [FreeType](https://freetype.org/) | Font dependency of the display stack | Upstream offers [FTL or GPLv2](LICENSES/managed/espressif__freetype/freetype/LICENSE.TXT). ESPocket selects [FTL](LICENSES/managed/espressif__freetype/freetype/docs/FTL.TXT) when included; preserve its credits and separate embedded-contribution notices. |
| [ESP-SR](https://github.com/espressif/esp-sr) | Speech-related dependency of the Agent/audio stack | The supplied [ESPRESSIF MIT License](LICENSES/managed/espressif__esp-sr/LICENSE) limits its permission to use on Espressif products. Do not describe it as unrestricted standard MIT. |
| Nofrendo through [Brookesia's NES component](https://github.com/espressif/esp-brookesia) | NES emulation dependency | The [wrapper](LICENSES/managed/espressif__brookesia_emulation_nes/license.txt) is Apache-2.0. Nofrendo's [source header](LICENSES/headers/Nofrendo-source-header.txt) specifies Library GPL v2, while its supplied [COPYING](LICENSES/managed/espressif__brookesia_emulation_nes/src/nofrendo/COPYING) contains GPL v2. This discrepancy remains unresolved; both texts and [Library GPL v2](LICENSES/standard/LGPL-2.0.txt) are preserved. Assess applicable source, relinking, and combined-work obligations before binary redistribution. Emulator licensing does not grant rights to game ROMs. |

Managed components are fetched by ESP-IDF Component Manager. Their license files and nested source headers remain authoritative. A component's presence in a dependency tree does not establish that every optional feature is enabled or linked.

ESPocket's maintained [upstream patches](firmware/patches/README.md) modify locked dependency copies during product builds. Those changes do not replace upstream copyrights or licenses. The local [Settings component](firmware/native_apps/settings/README.md) is adapted from Espressif's implementation and retains its [Apache-2.0 license](firmware/native_apps/settings/license.txt).

For distributions containing FreeType: Portions of this software are copyright © 1996–2026 The FreeType Project (https://freetype.org). All rights reserved. This software is based in part on the work of the FreeType Team. See the [collected source header](LICENSES/headers/FreeType-source-header.txt) and [FTL terms](LICENSES/managed/espressif__freetype/freetype/docs/FTL.TXT).

## Build and conversion dependencies

The [npm inventory](LICENSES/INDEX.md#build-time-npm-packages) records the locked Hello app development toolchain, its installed package notices, and platform-specific packages not installed on this host. Some Brookesia tools declare Apache-2.0 without supplying a LICENSE document; the collection includes the [standard text](LICENSES/standard/Apache-2.0.txt) and preserves package metadata without inventing missing copyright statements. Development-tool licenses do not grant rights to app resources processed by those tools.

## Games, device support, and imagery

Several Native Apps are adapted from [curisama/The-Badge](https://github.com/curisama/The-Badge), with the source revision and selected-file hashes retained in [upstream.lock.json](firmware/native_apps/badge/upstream.lock.json). ESPocket adapts the original app logic to its own navigation, input, lifecycle, and device-service boundaries.

- Bubble Wrap, Brick Breaker, Pinball, Water, and Solar System retain their upstream MIT notices in their respective app directories. The locked [upstream MIT license](firmware/native_apps/badge/upstream/LICENSE) also documents the reference source used for the migration.
- Gravity Maze and BLE Remote draw on the same migration sources. Individual files and selected upstream examples may have additional notices; the MIT license is not a replacement for those notices.
- The Waveshare QMI8658 driver is retained under [Apache-2.0](firmware/components/espocket_imu/upstream/license.txt). Its locked source and integration are described in the [IMU README](firmware/components/espocket_imu/README.md).
- Solar System uses NASA-origin planet textures with source-specific credits in its [NOTICE](firmware/native_apps/solar_system/NOTICE). Those image credits are separate from the MIT app code. NASA and JPL do not endorse ESPocket.

The README screenshots depict ESPocket development builds. App and resource credits continue to apply to the depicted content.

## Fonts and conversion tools

- **Source Han Sans SC:** the subset named ESPocket CJK is derived from the font shipped with the locked LVGL source. Its [OFL-1.1 text](firmware/components/espocket_system/resources/fonts/OFL.txt), [upstream Adobe notice](LICENSES/fonts/SourceHanSansSC/LICENSE.txt), and [source/subset manifest](firmware/components/espocket_system/resources/fonts/manifest.json) are retained in the repository. Modified font names must respect the Reserved Font Name “Source”.
- **Montserrat:** Latin typography comes from LVGL's built-in fonts. Copyright 2011 The Montserrat Project Authors; the [SIL OFL-1.1 text](LICENSES/fonts/Montserrat/OFL.txt) is separate from LVGL's MIT code license and must accompany redistributed font resources.
- **Font Awesome:** LVGL's built-in Montserrat resources also include Font Awesome 5 symbol glyphs. The [Fonticons copyright and license](LICENSES/fonts/FontAwesome5/LICENSE.txt) distinguish OFL-1.1 for fonts, [CC-BY-4.0](LICENSES/standard/CC-BY-4.0.txt) for SVG/JS icons, and MIT for other code. Retain applicable notices and respect the Reserved Font Name “Font Awesome”.
- **Watch-face converter:** the binary-layout reference is [fbiego/esp32-lvgl-watchface](https://github.com/fbiego/esp32-lvgl-watchface), with its [MIT license](scripts/firmware/watchfaces/upstream/LICENSE) retained alongside the locked reference. That license covers the reference code, not arbitrary watch-face artwork, fonts, or binary files processed by the converter. See the [conversion guide](scripts/firmware/watchfaces/README.md).

OFL permits embedding and commercial use subject to its conditions: retain the license and copyright, do not sell the font by itself, keep redistributed modified fonts under OFL, and respect Reserved Font Names. Documents and screenshots made with these fonts do not have to adopt OFL. These notices do not license fonts embedded in independently downloaded watch faces.

## External app packages and watch-face assets

### AI Chatbot and Calculator

These maintained local adaptations originate from JavaScript and GUI resources extracted from official Brookesia App Store packages. Their provenance records explicitly state that no LICENSE file accompanied the packages and that upstream redistribution terms have not been established:

- [AI Chatbot provenance](firmware/runtime_apps/ai_chatbot/upstream.json)
- [Calculator provenance](firmware/runtime_apps/calculator/upstream.json)

Do not assume Brookesia's framework license licenses these external app packages. Obtain applicable permission or replace the affected content before redistributing it. Successful packaging or installation is a technical result, not a grant of redistribution rights.

### Imported static watch faces

The four imported static faces were sourced through the [Chronos Dials catalog](https://chronos.ke/dials). The [watch-face input manifest](firmware/components/shell_circular/resources/watchfaces/inputs.json) records each original file, hash, and ESPocket adaptation. The original share pages are:

| Face | Source |
| --- | --- |
| TIGER | [Chronos share page](https://chronos.ke/dials?share=0b2a257d5bc9e29403bb796d830acbd7) |
| Blue Arctic | [Chronos share page](https://chronos.ke/dials?share=30390c0cbf27afd72c599e05d235485a) |
| A Clean Outline | [Chronos share page](https://chronos.ke/dials?share=81137bc0581740d17aa68a1ec1cbaed8) |
| BatSlap | [Chronos share page](https://chronos.ke/dials?share=0c5731999ed4308c631b42f951b7d3d7) |

Chronos is credited as the source catalog, not asserted to own or license every uploaded design. ESPocket adapts the supplied faces for its circular display, data bindings, and supported fields. No permission from the original artwork or font rights holders for public redistribution has been established. A user's request to adapt a file is not evidence of the original rights holder's permission to publish it. Original artwork, embedded fonts, recognizable characters, and generated image arrays require their own rights review before distribution.

### Pokémon Companions

The experimental companion watch face uses Pokémon Black/White sprites hosted by [PokeAPI/sprites](https://github.com/PokeAPI/sprites) and the character recordings listed below. The [input manifest](firmware/components/shell_circular/resources/companions/inputs.json) records upstream revisions, recording sources, language evidence, and hashes. The repository contains source media and derived images/audio; generated resources are compiled into the firmware. The earlier PokeAPI electronic cries have been removed from the current companion inputs and generated audio.

The Eevee, Charmander candidate, and two Snorlax recordings come from Quartet_shi's [Japanese (JP) Assists, Pokemon, and Stage Hazards](https://gamebanana.com/sounds/87334) pack for Super Smash Bros. Ultimate. The author credits Nintendo/Bandai Namco for the original sounds and describes porting them from Japanese. The input manifest preserves the archive hash, individual bank/cue names, source WAV hashes, and derived PCM hashes. This community source does not replace the underlying recording owners' rights.

The two Pikachu recordings come from BruhLookAtThis's [(Pikachu) Melee Voice/SFX](https://gamebanana.com/sounds/45234) pack, which credits Nintendo for the original assets. They retain the `vc_pikachu_001` and `vc_pikachu_appeal03` bank/cue mapping, original WAV hashes, archive hash, and derived PCM hashes in the input manifest. The pack describes Melee originals without claiming a specific language; the recordings were selected through user audition.

Bulbasaur's recording is a short excerpt from uploader 霍顿's [Japanese Bulbasaur animation clip](https://www.bilibili.com/video/BV1Xs411M7iD/), associated with the original series episode 50. Only the anonymous player's public 30-second preview was used; the selected recording spans 4.35–5.05 seconds. The uploader identifies it as Japanese but is not the original Pokémon publisher.

Squirtle's recording comes from plumbingsoon's [All Japanese Voices](https://gamebanana.com/sounds/67926) pack for Super Smash Bros. Ultimate, bank `vc_pzenigame_c00.nus3audio`, cue `vc_pzenigame_change_appear`. It is a Japanese character performance used in a game, not an electronic cry or an animation episode recording.

Psyduck's recording comes from verified [Netflix Japan's Pokémon Concierge clip](https://www.tiktok.com/@netflixjapan/video/7545024487012584734), using 5.05–5.95 seconds of its original audio track. [Hiroshi Kousaka's agency profile](https://aksent.co.jp/profile/kousaka_hiroshi/) identifies his Japanese Psyduck role in that production. This is not attributed to the TV animation's voice actor.

Gengar's recording is ABSOLPLAYZ's [Gengar Voice Clip 1](https://tuna.voicemod.net/sound/4fa355cf-5214-4ec3-a9c0-b69603ef6603), selected through user audition. Its original production and spoken language are unverified; the site's `inLanguage: en` metadata is not evidence of Japanese speech. The input manifest preserves this uncertainty.

At the pinned sprite revision, the [sprite license](https://github.com/PokeAPI/sprites/blob/289e842364648ec0495ae4ba12f48d5cbfbf670b/LICENCE.txt) includes CC0 text while explicitly stating that the image contents are copyright The Pokémon Company. The [PokeAPI cry license](https://github.com/PokeAPI/cries/blob/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/LICENSE) used by the earlier electronic audio made the same distinction. CC0 cannot waive rights its declarant does not hold and does not grant trademark rights. These repository declarations do not establish a permission chain from the Pokémon rights holders to ESPocket.

**Pokémon character artwork, game audio, names, and related trademarks are not licensed by ESPocket's Apache-2.0 license. No permission from the Pokémon rights holders for this project's redistribution has been established.** A public download location, an API's software license, attribution, or a noncommercial label does not supply that permission. The platform code and locally written companion behavior do not confer ownership of the underlying characters or recordings.

Before publishing a source bundle or firmware containing these materials, obtain appropriate permission or replace/remove both the original and derived media from the distribution. Disabling the watch face alone does not remove assets already present in a repository or firmware image. Renaming it or resampling the audio does not resolve the underlying rights issue.

See the [Pokémon IP review](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F031-chronos-dials-research%2F%22) for official sources, scenario-specific risks, and practical options. This notice records the boundary; it does not grant a license or establish that distribution is lawful.
