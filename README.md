# ESPocket

**A lightweight application platform for ESP-powered smart devices.**

[![Host checks](https://github.com/JiyuShao/ESPocket/actions/workflows/host-check.yml/badge.svg)](https://github.com/JiyuShao/ESPocket/actions/workflows/host-check.yml)
[![Firmware build](https://github.com/JiyuShao/ESPocket/actions/workflows/firmware-build.yml/badge.svg)](https://github.com/JiyuShao/ESPocket/actions/workflows/firmware-build.yml)
[![Project code: Apache-2.0](https://img.shields.io/badge/project_code-Apache--2.0-blue.svg)](LICENSE)

**English** · [简体中文](README_CN.md)

ESPocket brings a watch face, system navigation, apps, and device services together on a small touchscreen. Build apps in C++ or JavaScript, give them a place in the same launcher, and share a consistent approach to Home, Back, pause, and wake.

Built on [ESP-Brookesia](https://github.com/espressif/esp-brookesia), ESPocket provides the product experience and integration. Brookesia supplies the application framework, runtimes, GUI, services, and hardware abstraction. The first implementation is **Circular Shell**, designed for the Waveshare ESP32-S3-Touch-AMOLED-1.75C.

**Development status:** V0.x is under active development. Hardware coverage, app behavior, and device acceptance are tracked in the [Matt/GitHub Issues](https://github.com/JiyuShao/ESPocket-Private/issues). Some included apps and watch-face assets have unresolved redistribution rights; read the [third-party notices](THIRD_PARTY_NOTICES.md) before publishing source bundles or firmware.

[Get started](#getting-started) · [Explore the apps](#apps) · [Develop an app](#app-development) · [Documentation](#documentation) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Screenshot gallery

A monochrome system interface with app icons and watch-face artwork in color. These frames come from running development builds, cropped to the 466 × 466 circular display. Click an image to view its original size. The private Wi-Fi name is redacted.

[Home Space](#home-space) · [Watch faces](#watch-faces) · [Companion interactions](#companion-interactions) · [Control Center & Settings](#control-center-and-settings) · [App Store & development examples](#app-store-and-development-examples) · [Games](#games) · [Tools & interactive toys](#tools-and-interactive-toys)

### Home Space

| Pokémon Companions | Watch-face selector | Control Center · Quick Settings |
| :---: | :---: | :---: |
| [<img src="docs/assets/readme/companion-home.png" alt="Pokémon Companions" width="220">](docs/assets/readme/companion-home.png) | [<img src="docs/assets/readme/watch-face-selector.png" alt="Watch-face selector" width="220">](docs/assets/readme/watch-face-selector.png) | [<img src="docs/assets/readme/quick-settings.png" alt="Control Center · Quick Settings" width="220">](docs/assets/readme/quick-settings.png) |

| Launcher · system & Runtime | Launcher · games & tools | Launcher · more apps |
| :---: | :---: | :---: |
| [<img src="docs/assets/readme/launcher.png" alt="Launcher · system & Runtime" width="220">](docs/assets/readme/launcher.png) | [<img src="docs/assets/readme/launcher-games.png" alt="Launcher · games & tools" width="220">](docs/assets/readme/launcher-games.png) | [<img src="docs/assets/readme/launcher-more.png" alt="Launcher · more apps" width="220">](docs/assets/readme/launcher-more.png) |

The launcher uses a three-column, two-row grid. Swipe between pages or tap the bottom pager to cycle groups. Quick Settings appears as Control Center, with Wi-Fi, mute, a brightness slider, and a Settings shortcut.

### Watch faces

The four static faces were sourced through [Chronos Dials](https://chronos.ke/dials). Each name links to its original share page. ESPocket adapts these resources to the circular display and live time/battery data. Chronos is the source catalog; original authorship and underlying asset rights require separate verification.

| [TIGER](https://chronos.ke/dials?share=0b2a257d5bc9e29403bb796d830acbd7) | [Blue Arctic](https://chronos.ke/dials?share=30390c0cbf27afd72c599e05d235485a) | [A Clean Outline](https://chronos.ke/dials?share=81137bc0581740d17aa68a1ec1cbaed8) | [BatSlap](https://chronos.ke/dials?share=0c5731999ed4308c631b42f951b7d3d7) |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/watch-face-tiger.png" alt="TIGER" width="220">](docs/assets/readme/watch-face-tiger.png) | [<img src="docs/assets/readme/watch-face-blue-arctic.png" alt="Blue Arctic" width="220">](docs/assets/readme/watch-face-blue-arctic.png) | [<img src="docs/assets/readme/watch-face-clean-outline.png" alt="A Clean Outline" width="220">](docs/assets/readme/watch-face-clean-outline.png) | [<img src="docs/assets/readme/watch-face-batslap.png" alt="BatSlap" width="220">](docs/assets/readme/watch-face-batslap.png) |

### Companion interactions

| Pet · heart response | Feed · berry response |
| :---: | :---: |
| [<img src="docs/assets/readme/companion-pet.png" alt="Pet · heart response" width="220">](docs/assets/readme/companion-pet.png) | [<img src="docs/assets/readme/companion-feed.png" alt="Feed · berry response" width="220">](docs/assets/readme/companion-feed.png) |

<details>
<summary>View all eight companion characters</summary>

| Eevee | Snorlax | Bulbasaur | Charmander |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/companion-eevee.png" alt="Eevee" width="220">](docs/assets/readme/companion-eevee.png) | [<img src="docs/assets/readme/companion-snorlax.png" alt="Snorlax" width="220">](docs/assets/readme/companion-snorlax.png) | [<img src="docs/assets/readme/companion-bulbasaur.png" alt="Bulbasaur" width="220">](docs/assets/readme/companion-bulbasaur.png) | [<img src="docs/assets/readme/companion-charmander.png" alt="Charmander" width="220">](docs/assets/readme/companion-charmander.png) |

| Squirtle | Pikachu | Psyduck | Gengar |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/companion-squirtle.png" alt="Squirtle" width="220">](docs/assets/readme/companion-squirtle.png) | [<img src="docs/assets/readme/companion-pikachu.png" alt="Pikachu" width="220">](docs/assets/readme/companion-pikachu.png) | [<img src="docs/assets/readme/companion-psyduck.png" alt="Psyduck" width="220">](docs/assets/readme/companion-psyduck.png) | [<img src="docs/assets/readme/companion-gengar.png" alt="Gengar" width="220">](docs/assets/readme/companion-gengar.png) |

</details>

The interaction and eight-character samples use earlier development captures. Pokémon is experimental third-party character content. See the [source and rights notice](THIRD_PARTY_NOTICES.md#pokémon-companions); display or attribution does not establish redistribution permission.

### Control Center and Settings

| Settings | Mute · on | Brightness · slider | Wi-Fi · off |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/settings.png" alt="Settings" width="220">](docs/assets/readme/settings.png) | [<img src="docs/assets/readme/quick-settings-muted.png" alt="Mute · on" width="220">](docs/assets/readme/quick-settings-muted.png) | [<img src="docs/assets/readme/quick-settings-brightness.png" alt="Brightness · slider" width="220">](docs/assets/readme/quick-settings-brightness.png) | [<img src="docs/assets/readme/quick-settings-wifi-off.png" alt="Wi-Fi · off" width="220">](docs/assets/readme/quick-settings-wifi-off.png) |

### App Store and development examples

| App Store · catalog | Hello · Native App | Hello · JavaScript Runtime |
| :---: | :---: | :---: |
| [<img src="docs/assets/readme/app-store.png" alt="App Store · catalog" width="220">](docs/assets/readme/app-store.png) | [<img src="docs/assets/readme/hello-native.png" alt="Hello · Native App" width="220">](docs/assets/readme/hello-native.png) | [<img src="docs/assets/readme/hello-runtime.png" alt="Hello · JavaScript Runtime" width="220">](docs/assets/readme/hello-runtime.png) |

App Store shows the app catalog. The two Hello Reference Apps demonstrate Native and JavaScript Runtime interfaces and page navigation.

### Games

| Brick Breaker | Bubble Wrap | Pinball | Gravity Maze |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/brick-breaker.png" alt="Brick Breaker" width="220">](docs/assets/readme/brick-breaker.png) | [<img src="docs/assets/readme/bubble-wrap.png" alt="Bubble Wrap" width="220">](docs/assets/readme/bubble-wrap.png) | [<img src="docs/assets/readme/pinball.png" alt="Pinball" width="220">](docs/assets/readme/pinball.png) | [<img src="docs/assets/readme/gravity-maze.png" alt="Gravity Maze" width="220">](docs/assets/readme/gravity-maze.png) |

### Tools and interactive toys

| Calculator · JavaScript Runtime | BLE Remote · touchpad | Water · tilt & touch | Solar System · planet selection |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/calculator.png" alt="Calculator · JavaScript Runtime" width="220">](docs/assets/readme/calculator.png) | [<img src="docs/assets/readme/ble-remote.png" alt="BLE Remote · touchpad" width="220">](docs/assets/readme/ble-remote.png) | [<img src="docs/assets/readme/water.png" alt="Water · tilt & touch" width="220">](docs/assets/readme/water.png) | [<img src="docs/assets/readme/solar-system-menu.png" alt="Solar System · planet selection" width="220">](docs/assets/readme/solar-system-menu.png) |

Individual apps may use English or Chinese labels. Solar System currently shows its selection menu. Updated captures of AI Chatbot, the side Cards, the planet viewer, detailed Settings pages, and system overlays are pending; other launcher entries do not imply that every app is validated.

## What you can build on

- **An interface for round displays.** A watch face anchors Home Space, with Quick Settings above, a launcher below, and content Cards to either side. The launcher arranges up to six entries in a three-column, two-row grid, with a bottom pager and horizontal swipes between groups.
- **C++ and JavaScript apps.** Native Apps compile into firmware; Runtime Apps load from Brookesia packages. Both use the same product navigation and lifecycle rules.
- **Shared system behavior.** Home returns to the watch face, Back stays within an app, and temporary system controls preserve the underlying app's state while its running instance remains valid.
- **Device services.** Apps integrate with display, touch, audio, Wi-Fi, storage, and time services. Native examples also explore IMU input and BLE HID through the platform's adapters.
- **A path from examples to your own apps.** The repository includes reference apps, games, interactive toys, app packaging tools, host checks, and device test tools.

### AI Native direction

ESPocket's [AI Native design](docs/design/product/02-ai-native.md) defines how an Assistant can read registered context, request actions, and observe events through the same owners and permissions used by the UI. This is an evolving design and integration effort. The included AI Chatbot uses Brookesia's Agent services; online features require the selected provider's configuration or credentials.

## Apps

| Area | Included examples |
| --- | --- |
| System | Settings, App Store, Quick Settings, and watch-face selection |
| Games | [Super Mario](firmware/native_apps/nes_mario/README.md), [Bubble Wrap](firmware/native_apps/bubble_wrap/README.md), [Brick Breaker](firmware/native_apps/brick_breaker/README.md), [Pinball](firmware/native_apps/pinball/README.md), [Gravity Maze](firmware/native_apps/gravity_maze/README.md) |
| Interactive toys | [Water](firmware/native_apps/water/README.md), [Solar System](firmware/native_apps/solar_system/README.md) |
| Device input | [BLE Remote](firmware/native_apps/ble_remote/README.md), with touchpad and IMU-based air-mouse modes |
| Runtime Apps | Hello, [Calculator](firmware/runtime_apps/calculator/README.md), [AI Chatbot](firmware/runtime_apps/ai_chatbot/README.md) |

The app READMEs describe behavior, provenance, and validation limits. Many games and toys are adapted from [The-Badge](https://github.com/curisama/The-Badge); Settings and App Store build on Espressif's work. See [credits and licensing](#credits-and-licensing) for the distinction between project code and third-party content.

## Getting started

### Hardware and tools

| Item | Current development target |
| --- | --- |
| Board | Waveshare ESP32-S3-Touch-AMOLED-1.75C |
| MCU | ESP32-S3 |
| Display | 1.75-inch, 466 × 466 AMOLED touchscreen |
| ESP-IDF | 6.0.1 |
| Target / board selector | `esp32s3` / `esp32_s3_touch_amoled_1_75c` |

Install and activate [ESP-IDF](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32s3/get-started/) before building. Python 3 runs the repository tools. Node.js 22 is used for Runtime App packaging and host tests; host C++ tests also need a C++23 compiler and CMake.

ESPocket's product model can support other device forms; the board above is the current implementation target.

### Build the firmware

Clone the project:

```bash
git clone https://github.com/JiyuShao/ESPocket.git
cd ESPocket
```

With ESP-IDF 6.0.1 activated, resolve dependencies and generate the board configuration:

```bash
idf.py -C firmware set-target esp32s3
idf.py -C firmware reconfigure

board_path="$PWD/firmware/managed_components/espressif__brookesia_hal_boards/boards/waveshare/esp32_s3_touch_amoled_1_75c"
idf.py -C firmware gen-bmgr-config -b "$board_path"
```

Build a product candidate in a new directory outside the checkout:

```bash
python3 scripts/firmware/build_patched_firmware.py \
  --workspace /tmp/espocket-patched-build \
  --sdkconfig firmware/sdkconfig
```

The product build applies the maintained, version-locked upstream fixes in an isolated workspace. Output is collected in `/tmp/espocket-patched-build/candidate/`. Use a new workspace path for each build.

For flashing, updating an existing device, and preserving installed apps and user data, follow the [firmware guide](firmware/README.md). The generated LittleFS image is a fresh filesystem; updating an existing device requires the documented backup and migration procedure.

### Find your way around

- Swipe up from the watch face to open the launcher. Tap the bottom pager to cycle groups, or swipe left and right to move between groups.
- Swipe down from the top edge to open Control Center (Quick Settings) for brightness, Wi-Fi, and mute. Close it to return to the previous valid screen.
- Swipe left and right from the watch face to explore Cards.
- Short-press PWR to return Home. At the watch face, short-press again to turn the display off; press to wake.
- Long-press the watch face to enter its selector.

The full interaction rules live in the [interaction model](docs/design/product/03-interaction-model.md).

## App development

**Native Apps** live in [`firmware/native_apps/`](firmware/native_apps/). Start with the Hello reference app, then explore the games for custom drawing, controlled touch input, and sensor integration.

**Runtime Apps** live in [`firmware/runtime_apps/`](firmware/runtime_apps/). Each maintained app owns its JavaScript, declarative GUI resources, and navigation declarations. Layout changes belong in the app's resources; third-party rectangular apps use a general safe viewport on the circular display.

To package the maintained Chatbot and Calculator apps, first install the locked SDK:

```bash
cd firmware/runtime_apps/hello
npm ci
cd ../../..
python3 scripts/firmware/prepare_local_runtime_apps.py
```

Packages are written to each app's `dist/` directory. These are unsigned development packages; installation through Core requires developer mode. Publishing packages also requires the appropriate redistribution rights and [release inputs](docs/development/runtime-release.md).

Start with the [development contracts](docs/development/README.md) for navigation, Cards, suspension, native rendering, device input, and resource budgets.

## Documentation

Most detailed project documentation is currently in Chinese, with API names and code in English.

| Read | For |
| --- | --- |
| [Documentation index](docs/README.md) | Finding the authoritative document for a topic |
| [Product design](docs/design/product/README.md) | User experience and product contracts |
| [Architecture](docs/design/architecture/README.md) | System boundaries, lifecycle, and diagrams |
| [Architecture decisions](docs/adr/README.md) | Decisions and their tradeoffs |
| [Development contracts](docs/development/README.md) | App APIs and device test protocols |
| [Firmware guide](firmware/README.md) | Setup, builds, updates, and tests |
| [Project vocabulary](GLOSSARY.md) | Shared terminology |
| [Matt/GitHub Issues](https://github.com/JiyuShao/ESPocket-Private/issues) | Specs, tickets, dependencies, and acceptance evidence |
| [Repository scripts](scripts/README.md) | Checks, diagnostics, and maintenance tools |

## Contributing

Contributions to apps, device support, tests, documentation, and translations are welcome. Read the relevant design documents and [work items](https://github.com/JiyuShao/ESPocket-Private/issues) before making a change. Contributor and agent conventions are linked from [AGENTS.md](AGENTS.md).

For documentation changes, run:

```bash
python3 scripts/docs/check.py --markdown
```

For firmware changes, prepare the host dependencies as described in the [firmware guide](firmware/README.md), then run:

```bash
python3 scripts/check.py
```

Pull requests should explain the change and its validation. Keep host checks, full firmware builds, and device acceptance results distinct. Include source and license information for any new third-party code or assets.

## Credits and licensing

ESPocket builds on work from many projects and contributors:

| Project | Role in ESPocket |
| --- | --- |
| [ESP-Brookesia](https://github.com/espressif/esp-brookesia) | Application framework, Runtime, services, GUI integration, Settings, and App Store |
| [ESP-IDF](https://github.com/espressif/esp-idf) | ESP platform SDK, operating-system integration, networking, and device support |
| [LVGL](https://github.com/lvgl/lvgl) and [QuickJS-NG](https://github.com/quickjs-ng/quickjs) | Embedded graphics and JavaScript execution |
| [Waveshare](https://github.com/waveshareteam) | Target hardware, touch support, and QMI8658 driver |
| [The-Badge](https://github.com/curisama/The-Badge) | Source material for several games and interactive toys |
| [Chronos Dials](https://chronos.ke/dials) | Source catalog for TIGER, Blue Arctic, A Clean Outline, and BatSlap; individual share links appear in the gallery |
| [esp32-lvgl-watchface](https://github.com/fbiego/esp32-lvgl-watchface) | Reference for the watch-face binary converter |
| [Source Han Sans](https://github.com/adobe-fonts/source-han-sans) and Montserrat | Chinese and Latin typography |

ESPocket's original code is licensed under [Apache License 2.0](LICENSE). Third-party code, fonts, artwork, audio, and app packages retain their own terms. The [third-party notices](THIRD_PARTY_NOTICES.md) document sources, retained licenses, and unresolved distribution rights, including the experimental **Pokémon Companions** watch face. Attribution does not grant permission to redistribute third-party content.

See the [license texts and usage conditions](LICENSES/README.md) for dependency and font licenses, copyright notices, and a source/hash inventory. Preserve the applicable notices with distributions. ESP-SR has a hardware-use restriction, and Nofrendo's supplied license statements need clarification before binary redistribution.

ESPocket is an independent project. References to upstream projects, hardware vendors, and Pokémon do not imply affiliation or endorsement.
