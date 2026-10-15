#pragma once
#include <array>
#include "brookesia/gui_lvgl/native_content.hpp"
#include "espocket/mouse_model.hpp"
#include "espocket/remote_controls.hpp"
#include "lvgl.h"
namespace espocket {
class BleRemoteContent final : public esp_brookesia::gui::lvgl::NativeContent {
public:
    std::expected<void,std::string> attach(lv_obj_t *root) override;
    void detach() noexcept override;
    void paint(const hid::MouseModel &,const hid::Snapshot &,const remote::Controls &,
               const std::string &host,const std::string &message);
private:
    lv_obj_t *root_=nullptr;
    std::array<lv_obj_t*,7> labels_{};
    std::array<std::string,7> texts_{};
    std::array<int,7> positions_{};
    std::array<bool,7> visible_{};
};
}
