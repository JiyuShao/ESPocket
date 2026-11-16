#include "shell_internal.hpp"
namespace espocket {
bool CircularShell::assistant_input_available() const
{
    if(!context_ || quick_settings_open() || (host_.display_on && !host_.display_on()))return false;
    if(keyboard_state_){std::lock_guard lock(keyboard_state_->mutex);
        if(keyboard_state_->request_id!=esp_brookesia::system::core::INVALID_KEYBOARD_REQUEST_ID)return false;}
    if(message_dialog_state_){std::lock_guard lock(message_dialog_state_->mutex);
        if(message_dialog_state_->request_id!=esp_brookesia::system::core::INVALID_MESSAGE_DIALOG_REQUEST_ID)return false;}
    if(loading_state_){std::lock_guard lock(loading_state_->mutex);if(loading_state_->overlay)return false;}
    return true;
}
void CircularShell::set_assistant_status(std::string_view text)
{
    if(!context_)return;
    const bool visible=!text.empty() && assistant_input_available();
    if(visible!=assistant_status_visible_){
        auto changed=context_->gui().trigger_screen_flow("assistant_status_flow",
            visible?"show_assistant_status":"hide_assistant_status");
        if(changed)assistant_status_visible_=visible;
    }
    if(visible && text!=assistant_status_text_){
        if(context_->gui().set_text("/assistant_status/text",std::string(text)))assistant_status_text_=text;
    }
}
}
