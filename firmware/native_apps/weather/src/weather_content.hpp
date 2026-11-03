#pragma once

#include "brookesia/gui_lvgl/native_content.hpp"
#include "espocket/weather_client.hpp"
#include "lvgl.h"

namespace espocket {
class WeatherContent final : public esp_brookesia::gui::lvgl::NativeContent {
public:
    std::expected<void, std::string> attach(lv_obj_t *root) override;
    void detach() noexcept override;
    void show_loading();
    void show_snapshot(const weather::Snapshot &snapshot);
    void show_failure(std::string_view reason);
private:
    lv_obj_t *panel_ = nullptr;
    lv_obj_t *city_ = nullptr;
    lv_obj_t *icon_ = nullptr;
    lv_obj_t *temperature_ = nullptr;
    lv_obj_t *range_ = nullptr;
    lv_obj_t *humidity_ = nullptr;
    lv_obj_t *status_ = nullptr;
};
}
