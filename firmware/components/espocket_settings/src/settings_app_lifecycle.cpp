/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */
#include "private/settings_app_internal.hpp"

#include <utility>

namespace esp_brookesia::app::settings {

using namespace detail;

SettingsApp::SettingsApp(ProductSettingsBridge bridge)
    : impl_(std::make_unique<Impl>())
{
    product_bridge_ = std::move(bridge);
}

SettingsApp::~SettingsApp() = default;

#include "app/lifecycle.ipp"

} // namespace esp_brookesia::app::settings
