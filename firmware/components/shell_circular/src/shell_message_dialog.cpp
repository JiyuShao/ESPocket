#include "shell_overlay_internal.hpp"
#include "shell_popup_style.hpp"

namespace espocket {

std::optional<std::pair<int32_t,int32_t>> CircularShell::message_dialog_acceptance_target() const
{
#if CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    if (!message_dialog_state_) return {};
    LvglLock lock; if (!lock) return {};
    std::lock_guard state_lock(message_dialog_state_->mutex);
    auto *overlay=message_dialog_state_->overlay;
    if (!overlay || message_dialog_state_->result_pending || message_dialog_state_->suspended || message_dialog_state_->invalidated || lv_obj_has_flag(overlay,LV_OBJ_FLAG_HIDDEN)) return {};
    lv_obj_update_layout(overlay);
    auto *panel=lv_obj_get_child(overlay,0);
    auto *button=panel ? lv_obj_get_child(panel,1) : nullptr; // Body is child 0; first actual button is child 1.
    if (!button || !lv_obj_check_type(button,&lv_button_class)) return {};
    lv_area_t bounds;lv_obj_get_coords(button,&bounds);
    return std::pair<int32_t,int32_t>{(bounds.x1+bounds.x2)/2,(bounds.y1+bounds.y2)/2};
#else
    return {};
#endif
}

// Called with the LVGL lock and presentation-state mutex held.
std::expected<void, std::string> CircularShell::render_message_dialog(
    const esp_brookesia::system::core::MessageDialogOptions &options, bool display_on)
{
    if (options.buttons.size() > 3 || options.auto_close_ms < 0) {
        return std::unexpected("Unsupported message dialog options");
    }
    auto *overlay = lv_obj_create(lv_layer_top());
    if (!overlay) return std::unexpected("Failed to create message dialog overlay");
    lv_obj_remove_flag(overlay, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_size(overlay, lv_pct(100), lv_pct(100));
    lv_obj_center(overlay);
    lv_obj_set_style_bg_color(overlay, lv_color_hex(theme_color("bg.scrim")), 0);
    lv_obj_set_style_bg_opa(overlay, 160, 0);
    lv_obj_set_style_border_width(overlay, 0, 0);
    lv_obj_set_style_radius(overlay, 0, 0);
    auto *panel = lv_obj_create(overlay);
    if (!panel) { lv_obj_delete(overlay); return std::unexpected("Failed to create dialog panel"); }
    lv_obj_remove_flag(panel, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_size(panel, popup_style::PANEL_WIDTH, LV_SIZE_CONTENT);
    lv_obj_center(panel);
    lv_obj_set_style_bg_color(panel, lv_color_hex(theme_color("surface.raised")), 0);
    lv_obj_set_style_bg_opa(panel, LV_OPA_COVER, 0);
    lv_obj_set_style_border_width(panel, 0, 0);
    lv_obj_set_style_radius(panel, popup_style::RADIUS, 0);
    lv_obj_set_style_pad_all(panel, popup_style::PADDING, 0);
    lv_obj_set_style_pad_row(panel, popup_style::GAP, 0);
    lv_obj_set_flex_flow(panel, LV_FLEX_FLOW_COLUMN);
    auto *body = lv_obj_create(panel);
    auto *text = body ? lv_label_create(body) : nullptr;
    if (!body || !text) { lv_obj_delete(overlay); return std::unexpected("Failed to create dialog text"); }
    lv_obj_set_width(body, lv_pct(100));
    lv_obj_set_height(body, LV_SIZE_CONTENT);
    lv_obj_set_style_max_height(body, popup_style::BODY_MAX_HEIGHT, 0);
    lv_obj_set_style_bg_opa(body, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_width(body, 0, 0);
    lv_obj_set_style_pad_all(body, 0, 0);
    lv_obj_set_style_pad_row(body, popup_style::GAP, 0);
    lv_obj_set_flex_flow(body, LV_FLEX_FLOW_COLUMN);
    std::string content;
    using Icon = esp_brookesia::system::core::MessageDialogIcon;
    if (options.icon == Icon::Warning || options.icon == Icon::Critical) content = "!  ";
    content += options.text;
    lv_label_set_text(text, content.c_str());
    lv_label_set_long_mode(text, LV_LABEL_LONG_MODE_WRAP);
    lv_obj_set_width(text, lv_pct(100));
    lv_obj_set_style_text_color(text, lv_color_hex(theme_color("text.default")), 0);
    lv_obj_set_style_text_font(text, &lv_font_montserrat_20, 0);
    lv_obj_set_style_text_align(text, LV_TEXT_ALIGN_CENTER, 0);
    if (!options.informative_text.empty()) {
        auto *detail = lv_label_create(body);
        if (!detail) { lv_obj_delete(overlay); return std::unexpected("Failed to create dialog detail"); }
        lv_label_set_text(detail, options.informative_text.c_str());
        lv_label_set_long_mode(detail, LV_LABEL_LONG_MODE_WRAP);
        lv_obj_set_width(detail, lv_pct(100));
        lv_obj_set_style_text_color(detail, lv_color_hex(theme_color("text.muted")), 0);
        lv_obj_set_style_text_font(detail, &lv_font_montserrat_18, 0);
        lv_obj_set_style_text_align(detail, LV_TEXT_ALIGN_CENTER, 0);
    }
    using Role = esp_brookesia::system::core::MessageDialogButtonRole;
    size_t primary = options.buttons.size();
    for (size_t i = 0; i < options.buttons.size(); ++i) {
        if (options.buttons[i].role == Role::Accept || options.buttons[i].role == Role::Yes) {
            primary = i;
            break;
        }
        if (primary == options.buttons.size() && options.buttons[i].role == Role::Action) primary = i;
    }
    for (size_t i = 0; i < options.buttons.size(); ++i) {
        auto *button = lv_button_create(panel);
        auto *label = button ? lv_label_create(button) : nullptr;
        if (!button || !label) { lv_obj_delete(overlay); return std::unexpected("Failed to create dialog button"); }
        lv_obj_set_size(button, lv_pct(100), popup_style::BUTTON_HEIGHT);
        lv_obj_set_style_radius(button, popup_style::BUTTON_RADIUS, 0);
        const bool destructive = options.buttons[i].role ==
                                 esp_brookesia::system::core::MessageDialogButtonRole::Destructive;
        lv_obj_set_style_bg_color(button, lv_color_hex(theme_color(
            destructive ? "danger.fill" : i == primary ? "primary.fill" : "surface.muted")), 0);
        lv_obj_set_style_bg_color(button, lv_color_hex(theme_color(
            destructive ? "danger.fill" : i == primary ? "primary.hover" : "surface.muted")), LV_STATE_PRESSED);
        lv_obj_set_style_bg_opa(button, LV_OPA_COVER, 0);
        lv_obj_set_style_border_width(button, 0, 0);
        lv_label_set_text(label, options.buttons[i].text.c_str());
        lv_obj_set_style_text_color(label, lv_color_hex(theme_color(
            destructive ? "danger.on" : i == primary ? "primary.on" : "text.default")), 0);
        lv_obj_set_style_text_font(label, &lv_font_montserrat_18, 0);
        lv_obj_set_width(label, lv_pct(100));
        lv_label_set_long_mode(label, LV_LABEL_LONG_MODE_DOTS);
        lv_obj_set_style_text_align(label, LV_TEXT_ALIGN_CENTER, 0);
        lv_obj_center(label);
        lv_obj_add_event_cb(button, [](lv_event_t *event) {
            auto *binding = static_cast<MessageDialogState::Button *>(lv_event_get_user_data(event));
            std::lock_guard lock(binding->state->mutex);
            if (binding->state->request_id == esp_brookesia::system::core::INVALID_MESSAGE_DIALOG_REQUEST_ID ||
                    binding->state->result_pending || binding->state->invalidated || binding->state->suspended) return;
            binding->state->button_index = binding->index;
            binding->state->result_pending = true;
        }, LV_EVENT_CLICKED, &message_dialog_state_->buttons[i]);
    }
    retain_overlay_userdata(overlay, message_dialog_state_);
    if (message_dialog_state_->overlay) lv_obj_delete(message_dialog_state_->overlay);
    message_dialog_state_->overlay = overlay;
    message_dialog_state_->suspended = true;
    lv_obj_add_flag(overlay, LV_OBJ_FLAG_HIDDEN);
    message_dialog_state_->result_pending = false;
    message_dialog_state_->button_index = -1;
    message_dialog_state_->invalidated = false;
    message_dialog_state_->deadline_us = options.auto_close_ms > 0 ?
        esp_timer_get_time() + static_cast<int64_t>(options.auto_close_ms) * 1000 : 0;
    message_dialog_state_->paused_at_us = !display_on ? esp_timer_get_time() : -1;
    if (home_gesture_state_) reset_shell_gesture(*home_gesture_state_, true);
    return {};
}

std::expected<void, std::string> CircularShell::show_message_dialog(
    esp_brookesia::system::core::AppId app_id,
    esp_brookesia::system::core::MessageDialogRequestId request_id,
    const esp_brookesia::system::core::MessageDialogOptions &options)
{
    if (!context_ || !message_dialog_state_ ||
            request_id == esp_brookesia::system::core::INVALID_MESSAGE_DIALOG_REQUEST_ID) {
        return std::unexpected("Circular Shell is unavailable for message dialog");
    }
    const bool display_on = !host_.display_on || host_.display_on();
    refresh_overlay_input();
    {
        LvglLock lock;
        if (!lock) return std::unexpected("Failed to lock LVGL for message dialog");
        std::lock_guard state_lock(message_dialog_state_->mutex);
        if (message_dialog_state_->overlay && !message_dialog_state_->invalidated) return std::unexpected("Another message dialog is active");
        auto result = render_message_dialog(options, display_on);
        if (!result) return result;
        message_dialog_state_->app_id = app_id;
        message_dialog_state_->request_id = request_id;
        ESP_LOGI(SHELL_TAG, "System message dialog opened: request=%" PRIu64, request_id);
    }
    refresh_overlay_input();
    return {};
}

std::expected<void, std::string> CircularShell::update_message_dialog(
    esp_brookesia::system::core::AppId app_id,
    esp_brookesia::system::core::MessageDialogRequestId request_id,
    const esp_brookesia::system::core::MessageDialogOptions &options)
{
    if (!context_ || !message_dialog_state_) return std::unexpected("Circular Shell is unavailable");
    const bool display_on = !host_.display_on || host_.display_on();
    {
        LvglLock lock;
        if (!lock) return std::unexpected("Failed to lock LVGL for message dialog update");
        std::lock_guard state_lock(message_dialog_state_->mutex);
        if (!message_dialog_state_->overlay || message_dialog_state_->app_id != app_id ||
                message_dialog_state_->request_id != request_id) return std::unexpected("Message dialog owner mismatch");
        auto result = render_message_dialog(options, display_on);
        if (!result) return result;
    }
    refresh_overlay_input();
    return {};
}

} // namespace espocket
