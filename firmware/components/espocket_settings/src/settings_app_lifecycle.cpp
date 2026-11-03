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

SettingsApp::~SettingsApp()
{
    if (settings_preparation_) {
        std::lock_guard lock(settings_preparation_->mutex);
        settings_preparation_->live = false;
        settings_preparation_->result.reset();
    }
}

#include "app/lifecycle.ipp"

} // namespace esp_brookesia::app::settings
