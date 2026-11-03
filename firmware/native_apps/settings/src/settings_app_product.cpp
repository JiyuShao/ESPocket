#include "private/settings_app_internal.hpp"

#include <algorithm>
#include <array>
#include <sstream>
#include <utility>

namespace esp_brookesia::app::settings {

using namespace detail;

namespace {

constexpr uint32_t DEFAULT_TIMEOUT_SECONDS = 30;
constexpr std::array<uint32_t, 6> TIMEOUT_OPTIONS = {0, 15, 30, 60, 120, 300};

uint32_t normalize_timeout(uint32_t value)
{
    return *std::min_element(
        TIMEOUT_OPTIONS.begin(), TIMEOUT_OPTIONS.end(),
        [value](uint32_t left, uint32_t right) {
            const auto left_distance = left > value ? left - value : value - left;
            const auto right_distance = right > value ? right - value : value - right;
            return left_distance < right_distance;
        }
    );
}

std::string optional_mv(const std::optional<uint32_t> &value)
{
    return value.has_value() ? std::to_string(*value) + " mV" : "--";
}

std::string optional_percent(const std::optional<uint8_t> &value)
{
    return value.has_value() ? std::to_string(*value) + "%" : "--";
}

} // namespace

void SettingsApp::cancel_product_refresh_timer(system::core::AppContext &context)
{
    const auto timer_id = std::exchange(product_refresh_timer_id_, system::core::INVALID_TIMER_ID);
    if (timer_id != system::core::INVALID_TIMER_ID && !context.timer().stop(timer_id)) {
        BROOKESIA_LOGW("Failed to stop product Settings refresh timer: %1%", timer_id);
    }
}

std::expected<void, std::string> SettingsApp::update_product_refresh_timer(system::core::AppContext &context)
{
    if (!product_refresh_active_ || (current_page_ != PAGE_POWER && current_page_ != PAGE_BLE)) {
        cancel_product_refresh_timer(context);
        return {};
    }
    if (product_refresh_timer_id_ != system::core::INVALID_TIMER_ID) return {};
    auto timer = context.timer().start_periodic(PRODUCT_REFRESH_TIMER_NAME, 1000);
    if (!timer) return std::unexpected(timer.error());
    product_refresh_timer_id_ = *timer;
    return {};
}

std::expected<void, std::string> SettingsApp::on_pause(system::core::AppContext &context)
{
    product_refresh_active_ = false;
    cancel_product_ble_pairing();
    cancel_product_ble_confirmation(context);
    cancel_product_refresh_timer(context);
    return {};
}

std::expected<void, std::string> SettingsApp::on_resume(system::core::AppContext &context)
{
    product_refresh_active_ = true;
    auto timer_result = update_product_refresh_timer(context);
    if (!timer_result) return timer_result;
    return refresh_product_state(context);
}

std::expected<void, std::string> SettingsApp::refresh_product_battery_state(
    system::core::AppContext &context
)
{
    product_ui_state_.battery_level = localized_text(current_locale_, "text.unavailable");
    product_ui_state_.battery_state = localized_text(current_locale_, "text.unavailable");
    product_ui_state_.power_source = localized_text(current_locale_, "text.unavailable");
    product_ui_state_.battery_voltage = "--";
    product_ui_state_.battery_vbus = "--";
    product_ui_state_.battery_charge_config = localized_text(current_locale_, "text.unavailable");

    if (!device_service_binding_.is_valid() || !DeviceHelper::is_running()) {
        return context.gui().set_binding_values({
            {"/power/page/status_card/battery_level/value", "labelProps.text", product_ui_state_.battery_level},
            {"/power/page/status_card/battery_state/value", "labelProps.text", product_ui_state_.battery_state},
            {"/power/page/status_card/power_source/value", "labelProps.text", product_ui_state_.power_source},
            {"/power/page/status_card/voltage/value", "labelProps.text", product_ui_state_.battery_voltage},
            {"/power/page/status_card/vbus/value", "labelProps.text", product_ui_state_.battery_vbus},
            {"/power/page/status_card/charge_config/value", "labelProps.text", product_ui_state_.battery_charge_config},
        });
    }

    auto state_result = DeviceHelper::call_function_sync<boost::json::object>(
        DeviceHelper::FunctionId::GetPowerBatteryState,
        service::helper::Timeout(DEVICE_SERVICE_TIMEOUT_MS)
    );
    auto config_result = DeviceHelper::call_function_sync<boost::json::object>(
        DeviceHelper::FunctionId::GetPowerBatteryChargeConfig,
        service::helper::Timeout(DEVICE_SERVICE_TIMEOUT_MS)
    );
    DeviceHelper::PowerBatteryState state;
    DeviceHelper::PowerBatteryChargeConfig config;
    if (state_result && BROOKESIA_DESCRIBE_FROM_JSON(state_result.value(), state)) {
        product_ui_state_.battery_level = optional_percent(state.percentage);
        product_ui_state_.battery_state = BROOKESIA_DESCRIBE_ENUM_TO_STR(state.charge_state);
        product_ui_state_.power_source = BROOKESIA_DESCRIBE_ENUM_TO_STR(state.power_source);
        product_ui_state_.battery_voltage = optional_mv(state.voltage_mv);
        product_ui_state_.battery_vbus = optional_mv(state.vbus_voltage_mv);
    }
    if (config_result && BROOKESIA_DESCRIBE_FROM_JSON(config_result.value(), config)) {
        std::ostringstream text;
        text << (config.enabled ? localized_text(current_locale_, "enabled") :
                 localized_text(current_locale_, "disabled"));
        if (config.target_voltage_mv != 0) text << " " << config.target_voltage_mv << " mV";
        if (config.charge_current_ma != 0) text << ", " << config.charge_current_ma << " mA";
        product_ui_state_.battery_charge_config = text.str();
    }

    return context.gui().set_binding_values({
        {"/power/page/status_card/battery_level/value", "labelProps.text", product_ui_state_.battery_level},
        {"/power/page/status_card/battery_state/value", "labelProps.text", product_ui_state_.battery_state},
        {"/power/page/status_card/power_source/value", "labelProps.text", product_ui_state_.power_source},
        {"/power/page/status_card/voltage/value", "labelProps.text", product_ui_state_.battery_voltage},
        {"/power/page/status_card/vbus/value", "labelProps.text", product_ui_state_.battery_vbus},
        {"/power/page/status_card/charge_config/value", "labelProps.text", product_ui_state_.battery_charge_config},
    });
}

std::expected<void, std::string> SettingsApp::refresh_product_ble_state(
    system::core::AppContext &context
)
{
    product_ui_state_.ble = {};
    if (product_bridge_.ble_state_read) {
        auto state = product_bridge_.ble_state_read();
        if (state) product_ui_state_.ble = std::move(*state);
        else product_ui_state_.ble.phase = state.error();
    }
    std::string phase = !product_ui_state_.ble.phase.empty() ? product_ui_state_.ble.phase :
                        localized_text(current_locale_, "ble_unavailable");
    std::string connection = product_ui_state_.ble.connected ?
                              localized_text(current_locale_, "ble_connected") :
                              localized_text(current_locale_, "ble_not_connected");
    std::string peers;
    for (size_t i = 0; i < product_ui_state_.ble.peers.size(); ++i) {
        if (i != 0) peers += ", ";
        peers += product_ui_state_.ble.peers[i].identity;
        if (product_ui_state_.ble.peers[i].connected) peers += " *";
    }
    if (peers.empty()) peers = localized_text(current_locale_, "ble_no_paired_devices");
    auto result = context.gui().set_binding_values({
        {"/ble/page/status_card/state/value", "labelProps.text", phase},
        {"/ble/page/status_card/connection/value", "labelProps.text", connection},
        {"/ble/page/status_card/advertising/value", "labelProps.text",
         product_ui_state_.ble.advertising ? localized_text(current_locale_, "enabled") :
         localized_text(current_locale_, "disabled")},
        {"/ble/page/paired_card/peers/value", "labelProps.text", peers},
        {"/ble/page/paired_card/selected/value", "labelProps.text",
         product_ui_state_.ble.selected_peer.empty() ? "--" : product_ui_state_.ble.selected_peer},
    });
    if (!result) return result;
    return {};
}

std::expected<void, std::string> SettingsApp::refresh_product_state(system::core::AppContext &context)
{
    product_ui_state_.screen_timeout_seconds = product_bridge_.screen_timeout_read ?
        normalize_timeout(product_bridge_.screen_timeout_read()) : DEFAULT_TIMEOUT_SECONDS;
    product_ui_state_.developer_mode = product_bridge_.developer_mode_read &&
                                        product_bridge_.developer_mode_read();
    product_ui_state_.device_name = product_bridge_.device_name_read ?
                                     product_bridge_.device_name_read() : std::string{};

    std::vector<gui::BindingValueUpdate> updates;
    if (current_page_ == PAGE_DISPLAY) {
        add_binding_update(updates, "/display/page/timeout_card/timeout_row/slider", "value",
                           std::to_string(product_ui_state_.screen_timeout_seconds));
        const auto value = product_ui_state_.screen_timeout_seconds == 0 ?
            localized_text(current_locale_, "screen_timeout_never") :
            std::to_string(product_ui_state_.screen_timeout_seconds) + " s";
        add_binding_update(updates, "/display/page/timeout_card/timeout_row/title", "labelProps.text",
                           localized_text(current_locale_, "screen_timeout") + ": " + value);
    }
    if (current_page_ == PAGE_DEVICE) {
        add_binding_update(updates, "/my_device/page/summary_card/device_value", "labelProps.text",
                           product_ui_state_.device_name);
    }
    if (current_page_ == PAGE_DEVELOPER) {
        add_binding_update(updates, "/developer/page/developer_card/developer_mode/toggle", "checked",
                           product_ui_state_.developer_mode ? "true" : "false");
    }
    if (!updates.empty()) {
        auto result = context.gui().set_binding_values(updates);
        if (!result) return result;
    }
    if (current_page_ == PAGE_POWER) return refresh_product_battery_state(context);
    if (current_page_ == PAGE_BLE) return refresh_product_ble_state(context);
    if (current_page_ == PAGE_ABOUT) {
        const auto info = context.system_service().get_system_info();
        std::string board = localized_text(current_locale_, "text.unavailable");
        if (device_service_binding_.is_valid() && DeviceHelper::is_running()) {
            auto board_result = DeviceHelper::call_function_sync<boost::json::object>(
                DeviceHelper::FunctionId::GetBoardInfo,
                service::helper::Timeout(DEVICE_SERVICE_TIMEOUT_MS)
            );
            DeviceHelper::BoardInfo board_info;
            if (board_result && BROOKESIA_DESCRIBE_FROM_JSON(board_result.value(), board_info)) {
                board = board_info.name.empty() ? board_info.chip : board_info.name;
            }
        }
        return context.gui().set_binding_values({
            {"/about/page/about_card/system/value", "labelProps.text", info.name},
            {"/about/page/about_card/version/value", "labelProps.text", info.version},
            {"/about/page/about_card/board/value", "labelProps.text", board},
            {"/about/page/about_card/settings/value", "labelProps.text", "ESPocket Settings"},
        });
    }
    return {};
}

void SettingsApp::handle_product_device_name_click(system::core::AppContext &context)
{
    if (device_name_keyboard_request_id_ != system::core::INVALID_KEYBOARD_REQUEST_ID) return;
    const auto initial = product_ui_state_.device_name.empty() ?
                         std::string("ESPocket") : product_ui_state_.device_name;
    auto request = context.system_service().show_keyboard(
        system::core::KeyboardRequestOptions{
            .title = localized_text(current_locale_, "device_name"),
            .placeholder = localized_text(current_locale_, "device_name_placeholder"),
            .initial_text = initial,
            .max_length = 32,
            .password = false,
            .mode = "text",
            .allowed_modes = {"text", "upper", "number", "special"},
        },
        [this](const system::core::KeyboardResult &result) {
            handle_product_device_name_keyboard_result(result);
        }
    );
    if (request) device_name_keyboard_request_id_ = *request;
}

void SettingsApp::handle_product_device_name_keyboard_result(const system::core::KeyboardResult &result)
{
    if (result.request_id != device_name_keyboard_request_id_) return;
    device_name_keyboard_request_id_ = system::core::INVALID_KEYBOARD_REQUEST_ID;
    if (!result.confirmed || result.text.empty() || !product_bridge_.device_name_set) return;
    auto save = product_bridge_.device_name_set(result.text);
    if (!save) {
        if (context_) ensure_message_dialog(*context_, localized_text(current_locale_, "device_name_save_failed"),
                                            system::core::MessageDialogIcon::Warning, 2500);
        return;
    }
    product_ui_state_.device_name = result.text;
    if (context_) (void)refresh_product_state(*context_);
}

void SettingsApp::handle_product_timeout_event(const gui::Event &event)
{
    if (!product_bridge_.screen_timeout_set) return;
    const auto value = event.get_double("value");
    if (!value) return;
    const auto seconds = normalize_timeout(static_cast<uint32_t>(std::clamp(*value, 0.0, 300.0)));
    auto result = product_bridge_.screen_timeout_set(seconds);
    if (!result) {
        BROOKESIA_LOGW("Failed to save screen timeout: %1%", result.error());
        if (context_) {
            (void)refresh_product_state(*context_);
            ensure_message_dialog(*context_, localized_text(current_locale_, "screen_timeout_save_failed"),
                                  system::core::MessageDialogIcon::Warning, 2500);
        }
        return;
    }
    product_ui_state_.screen_timeout_seconds = seconds;
    if (context_) (void)refresh_product_state(*context_);
}

void SettingsApp::handle_product_developer_event(const gui::Event &event)
{
    if (!product_bridge_.developer_mode_set) return;
    const auto checked = event.get_bool("checked");
    if (!checked) return;
    auto result = product_bridge_.developer_mode_set(*checked);
    if (!result) {
        BROOKESIA_LOGW("Failed to update developer mode: %1%", result.error());
        return;
    }
    product_ui_state_.developer_mode = *checked;
}

std::expected<void, std::string> SettingsApp::show_product_prompt(
    system::core::AppContext &context, bool factory_reset
)
{
    product_prompt_kind_ = factory_reset ? Impl::ProductPromptKind::FactoryReset :
                                           Impl::ProductPromptKind::Restart;
    ensure_message_dialog(
        context,
        localized_text(current_locale_, factory_reset ? "factory_reset_confirm" : "restart_confirm"),
        system::core::MessageDialogIcon::Question,
        0,
        {
            {.text = localized_text(current_locale_, "yes"), .role = system::core::MessageDialogButtonRole::Accept},
            {.text = localized_text(current_locale_, "no"), .role = system::core::MessageDialogButtonRole::Reject},
        }
    );
    if (message_dialog_request_id_ == system::core::INVALID_MESSAGE_DIALOG_REQUEST_ID) {
        product_prompt_kind_ = Impl::ProductPromptKind::None;
        return std::unexpected("Failed to show product confirmation dialog");
    }
    return {};
}

void SettingsApp::handle_product_prompt_result(
    system::core::AppContext &context, bool factory_reset,
    const system::core::MessageDialogResult &result
)
{
    product_prompt_kind_ = Impl::ProductPromptKind::None;
    if (result.reason != system::core::MessageDialogCloseReason::Button || result.button_index != 0) return;
    if (factory_reset && product_bridge_.factory_reset) {
        auto reset = product_bridge_.factory_reset();
        if (!reset) {
            ensure_message_dialog(context, localized_text(current_locale_, "factory_reset_failed") + ": " + reset.error(),
                                  system::core::MessageDialogIcon::Warning, 3000);
            return;
        }
    }
    if (!restart_iface_) {
        show_restart_failure(context, "Restart interface is unavailable");
        return;
    }
    auto restart = restart_iface_->restart();
    if (!restart) show_restart_failure(context, restart.error());
}

void SettingsApp::cancel_product_ble_pairing()
{
    if (!product_bridge_.ble_pairing_cancel) return;
    if (auto result = product_bridge_.ble_pairing_cancel(); !result) {
        BROOKESIA_LOGW("Failed to cancel Settings BLE pairing intent: %1%", result.error());
    }
}

void SettingsApp::cancel_product_ble_confirmation(system::core::AppContext &context)
{
    if (product_prompt_kind_ != Impl::ProductPromptKind::BleForget) return;
    product_prompt_kind_ = Impl::ProductPromptKind::None;
    pending_ble_forget_peer_.clear();
    hide_message_dialog_if_visible(context);
}

void SettingsApp::handle_product_ble_forget_result(
    system::core::AppContext &context, const system::core::MessageDialogResult &result)
{
    auto peer = std::exchange(pending_ble_forget_peer_, {});
    product_prompt_kind_ = Impl::ProductPromptKind::None;
    if (result.reason != system::core::MessageDialogCloseReason::Button || result.button_index != 0 || peer.empty()) return;
    const auto forgotten = product_bridge_.ble_forget_peer ? product_bridge_.ble_forget_peer(std::move(peer)) :
                           std::expected<void, std::string>(std::unexpected("BLE forget is unavailable"));
    if (!forgotten) ensure_message_dialog(context, forgotten.error(), system::core::MessageDialogIcon::Warning, 2500);
    (void)refresh_product_ble_state(context);
}

void SettingsApp::handle_product_ble_action(system::core::AppContext &context, std::string_view action)
{
    std::expected<void, std::string> result;
    if (action == ACTION_PRODUCT_BLE_PAIR) {
        if (product_bridge_.ble_pair) result = product_bridge_.ble_pair();
        else result = std::unexpected("BLE pairing is unavailable");
    } else if (action == ACTION_PRODUCT_BLE_DISCONNECT) {
        if (product_bridge_.ble_disconnect) result = product_bridge_.ble_disconnect();
        else result = std::unexpected("BLE disconnect is unavailable");
    } else if (action == ACTION_PRODUCT_BLE_FORGET) {
        auto selected = product_ui_state_.ble.selected_peer;
        if (selected.empty() && product_ui_state_.ble.peers.size() == 1) {
            selected = product_ui_state_.ble.peers.front().identity;
        }
        if (selected.empty() || !product_bridge_.ble_forget_peer) {
            result = std::unexpected("No paired BLE device is selected");
        } else {
            // Bind confirmation to this peer, even if a periodic refresh changes selection.
            pending_ble_forget_peer_ = std::move(selected);
            product_prompt_kind_ = Impl::ProductPromptKind::BleForget;
            ensure_message_dialog(context,
                localized_text(current_locale_, "ble_forget_confirm") + " " + pending_ble_forget_peer_,
                system::core::MessageDialogIcon::Question, 0,
                {{.text = localized_text(current_locale_, "yes"), .role = system::core::MessageDialogButtonRole::Accept},
                 {.text = localized_text(current_locale_, "no"), .role = system::core::MessageDialogButtonRole::Reject}});
            if (message_dialog_request_id_ == system::core::INVALID_MESSAGE_DIALOG_REQUEST_ID) {
                product_prompt_kind_ = Impl::ProductPromptKind::None;
                pending_ble_forget_peer_.clear();
            }
            return;
        }
    } else if (action == ACTION_PRODUCT_BLE_SELECT) {
        if (product_ui_state_.ble.peers.empty() || !product_bridge_.ble_select_peer) {
            result = std::unexpected("No paired BLE device is selected");
        } else {
            size_t next = 0;
            for (size_t i = 0; i < product_ui_state_.ble.peers.size(); ++i) {
                if (product_ui_state_.ble.peers[i].identity == product_ui_state_.ble.selected_peer) {
                    next = (i + 1) % product_ui_state_.ble.peers.size();
                    break;
                }
            }
            result = product_bridge_.ble_select_peer(product_ui_state_.ble.peers[next].identity);
        }
    } else {
        return;
    }
    if (!result) {
        ensure_message_dialog(context, result.error(), system::core::MessageDialogIcon::Warning, 2500);
    } else {
        (void)refresh_product_ble_state(context);
    }
}

} // namespace esp_brookesia::app::settings
