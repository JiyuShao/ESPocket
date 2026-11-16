#include "espocket/settings_navigation_adapter.hpp"

#include <array>
#include <utility>

#include "esp_log.h"

namespace espocket {
namespace {
constexpr char TAG[] = "ESPocket.Settings";
constexpr std::string_view CONTENT_FLOW = "settings_content";
constexpr std::string_view BACK_ACTION = "settings.header.back";
constexpr std::array<std::pair<std::string_view, std::string_view>, 14> PAGE_IDS{{
    {"settings_home", "settings.root"},
    {"my_device", "settings.device"},
    {"wifi", "settings.wifi"},
    {"wifi_connect", "settings.wifi_connect"},
    {"sound", "settings.sound"},
    {"display", "settings.display"},
    {"more", "settings.more"},
    {"language", "settings.language"},
    {"time_zone", "settings.time_zone"},
    {"debug", "settings.debug"},
    {"power", "settings.power"},
    {"about", "settings.about"},
    {"ble", "settings.ble"},
    {"developer", "settings.developer"},
}};
} // namespace

using AppContext = esp_brookesia::system::core::AppContext;

SettingsNavigationAdapter::SettingsNavigationAdapter(
    std::shared_ptr<esp_brookesia::system::core::IApp> app
) : app_(std::move(app)), app_id_(app_->get_manifest().id) {}

esp_brookesia::system::core::AppManifest SettingsNavigationAdapter::get_manifest() const
{
    return app_->get_manifest();
}

esp_brookesia::system::core::AppGuiDescriptor SettingsNavigationAdapter::get_gui_descriptor() const
{
    return app_->get_gui_descriptor();
}

std::expected<void, std::string> SettingsNavigationAdapter::on_install(AppContext &context)
{
    std::lock_guard lock(mutex_);
    return app_->on_install(context);
}

void SettingsNavigationAdapter::on_uninstall(AppContext &context)
{
    std::lock_guard lock(mutex_);
    context_ = nullptr;
    paused_ = false;
    edge_enabled_.store(false, std::memory_order_release);
    app_->on_uninstall(context);
}

std::expected<void, std::string> SettingsNavigationAdapter::on_start(AppContext &context)
{
    std::lock_guard lock(mutex_);
    context_ = nullptr;
    paused_ = false;
    edge_enabled_.store(false, std::memory_order_release);
    auto result = app_->on_start(context);
    if (result) {
        context_ = &context;
        paused_ = false;
        refresh_availability();
    }
    return result;
}

std::expected<void, std::string> SettingsNavigationAdapter::on_pause(AppContext &context)
{
    std::lock_guard lock(mutex_);
    // Core has already suspended execution, even when the callback fails.
    // Keep the live GUI Owner available for foreground restoration projection.
    paused_ = true;
    edge_enabled_.store(false, std::memory_order_release);
    return app_->on_pause(context);
}

std::expected<void, std::string> SettingsNavigationAdapter::on_resume(AppContext &context)
{
    std::lock_guard lock(mutex_);
    paused_ = true;
    edge_enabled_.store(false, std::memory_order_release);
    auto result = app_->on_resume(context);
    if (result) {
        context_ = &context;
        paused_ = false;
    }
    refresh_availability();
    return result;
}

std::expected<void, std::string> SettingsNavigationAdapter::on_stop(AppContext &context)
{
    std::lock_guard lock(mutex_);
    context_ = nullptr;
    paused_ = false;
    edge_enabled_.store(false, std::memory_order_release);
    return app_->on_stop(context);
}

std::expected<void, std::string> SettingsNavigationAdapter::on_action(
    AppContext &context, std::string_view action
)
{
    std::lock_guard lock(mutex_);
    if (action == BACK_ACTION) {
        return request_back();
    }
    auto result = app_->on_action(context, action);
    refresh_availability();
    return result;
}

std::expected<void, std::string> SettingsNavigationAdapter::on_timer(
    AppContext &context, esp_brookesia::system::core::TimerId timer_id, std::string_view name
)
{
    std::lock_guard lock(mutex_);
    auto result = app_->on_timer(context, timer_id, name);
    refresh_availability();
    return result;
}

std::expected<PageSnapshot, std::string> SettingsNavigationAdapter::snapshot() const
{
    std::lock_guard lock(mutex_);
    if (!context_) {
        return std::unexpected("not_started");
    }
    auto screen = context_->gui().get_screen_flow_state(CONTENT_FLOW);
    if (!screen) {
        return std::unexpected("settings_flow_unavailable");
    }
    for (const auto &[upstream_id, page_id] : PAGE_IDS) {
        if (*screen == upstream_id) {
            return PageSnapshot{
                .app_id = app_id_,
                .page_id = std::string(page_id),
                .can_back = upstream_id != "settings_home",
                .back_pending = false,
            };
        }
    }
    return std::unexpected("unknown_settings_page: " + *screen);
}

namespace {
constexpr std::pair<std::string_view,std::string_view> ASSISTANT_PAGE_ACTIONS[] = {
    {"settings.root", "settings.open.home"}, {"settings.device", "settings.open.device"},
    {"settings.wifi", "settings.open.wifi"}, {"settings.sound", "settings.open.sound"},
    {"settings.display", "settings.open.display"}, {"settings.more", "settings.open.more"},
    {"settings.language", "settings.open.language"}, {"settings.time_zone", "settings.open.time_zone"},
    {"settings.power", "settings.open.power"}, {"settings.about", "settings.open.about"},
    {"settings.ble", "settings.open.ble"},
};
}
bool SettingsNavigationAdapter::supports_page(std::string_view page_id) {
    for (const auto &[id, action] : ASSISTANT_PAGE_ACTIONS) if (id == page_id) return true;
    return false;
}
std::expected<void,std::string> SettingsNavigationAdapter::open_page(std::string_view page_id) {
    std::lock_guard lock(mutex_);
    if (!context_) return std::unexpected("not_started");
    if (paused_) return std::unexpected("paused");
    for (const auto &[id, action] : ASSISTANT_PAGE_ACTIONS) {
        if (id != page_id) continue;
        auto result = app_->on_action(*context_, action);
        refresh_availability();
        return result;
    }
    return std::unexpected("unsupported_settings_page");
}

std::expected<void, std::string> SettingsNavigationAdapter::request_back()
{
    std::lock_guard lock(mutex_);
    if (paused_) return std::unexpected("paused");
    auto page = snapshot();
    if (!page) {
        refresh_availability();
        return std::unexpected(page.error());
    }
    if (!page->can_back) {
        return std::unexpected("at_root");
    }
    auto result = app_->on_action(*context_, BACK_ACTION);
    refresh_availability();
    return result;
}

bool SettingsNavigationAdapter::edge_back_enabled() const
{
    return edge_enabled_.load(std::memory_order_acquire);
}

void SettingsNavigationAdapter::refresh()
{
    std::lock_guard lock(mutex_);
    refresh_availability();
}

void SettingsNavigationAdapter::refresh_availability()
{
    auto page = snapshot();
    edge_enabled_.store(!paused_ && page && page->can_back, std::memory_order_release);
    const auto error = page ? std::string{} : page.error();
    if (!error.empty() && error != last_error_) {
        ESP_LOGW(TAG, "Settings Page adapter unavailable: %s", error.c_str());
    }
    last_error_ = error;
}

} // namespace espocket
