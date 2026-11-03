# ESPocket Settings App

* [中文版本](./README_CN.md)
* [Changelog](./CHANGELOG.md)

## Overview

This directory is ESPocket's product-owned copy of the ESP-Brookesia Settings App 0.8.3.
It keeps the upstream Settings pages and adds the product bridge used by ESPocket System for
screen timeout, device naming, power details, restart/factory reset, BLE pairing management,
and an explicit Developer options page. The Native App is built only from `firmware/native_apps/settings`; the
registry `brookesia_app_settings` copy is not used by the product firmware.

The upstream implementation and license remain documented in `license.txt` and the component
metadata. Product behavior is documented in the ESPocket System adapter and its `ProductSettingsBridge`.

## How to Use

### Environment Requirements

Please refer to the following documentation:

- [ESP-Brookesia Programming Guide - Versioning](https://docs.espressif.com/projects/esp-brookesia/en/latest/getting_started.html#getting-started-versioning)
- [ESP-Brookesia Programming Guide - Development Environment Setup](https://docs.espressif.com/projects/esp-brookesia/en/latest/getting_started.html#getting-started-dev-environment)

### Product integration

`espocket_system` owns the bridge callbacks and installs `SettingsApp` through
`SettingsNavigationAdapter`. Keep the Settings resource package and adapter route table in
sync when adding a page.

`upstream.json` records the source pin and license. `CHECKSUMS.json` describes the original upstream archive, not the modified product tree. Product bytes and resources are reviewed and verified from the fixed Git tree.
