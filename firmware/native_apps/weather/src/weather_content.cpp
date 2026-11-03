#include "weather_content.hpp"

#include <string>

namespace espocket {
namespace {
lv_obj_t *label(lv_obj_t *root, const char *text, int size, lv_align_t align, int y)
{
    auto *value = lv_label_create(root);
    if (!value) return nullptr;
    lv_label_set_text(value, text);
    lv_obj_set_style_text_font(value, LV_FONT_DEFAULT, 0);
    lv_obj_set_style_text_color(value, lv_color_white(), 0);
    lv_obj_set_style_text_align(value, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_opa(value, LV_OPA_COVER, 0);
    lv_obj_align(value, align, 0, y);
    if (size > 0) lv_obj_set_style_text_line_space(value, size, 0);
    return value;
}
}

std::expected<void, std::string> WeatherContent::attach(lv_obj_t *root)
{
    panel_ = lv_obj_create(root);
    if (!panel_) return std::unexpected("Weather panel allocation failed");
    lv_obj_remove_style_all(panel_);
    lv_obj_remove_flag(panel_, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_remove_flag(panel_, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_size(panel_, 466, 466);
    lv_obj_center(panel_);
    lv_obj_set_style_bg_color(panel_, lv_color_black(), 0);
    lv_obj_set_style_bg_opa(panel_, LV_OPA_COVER, 0);
    city_ = label(panel_, "Weather", 18, LV_ALIGN_TOP_MID, 20);
    icon_ = label(panel_, "--", 24, LV_ALIGN_CENTER, -105);
    temperature_ = label(panel_, "--°", 42, LV_ALIGN_CENTER, -35);
    range_ = label(panel_, "最高 --°  最低 --°", 18, LV_ALIGN_CENTER, 40);
    humidity_ = label(panel_, "湿度 --%", 18, LV_ALIGN_CENTER, 75);
    status_ = label(panel_, "准备天气数据…", 16, LV_ALIGN_BOTTOM_MID, -22);
    if (!city_ || !icon_ || !temperature_ || !range_ || !humidity_ || !status_)
        return std::unexpected("Weather label allocation failed");
    return {};
}

void WeatherContent::show_loading() { if (status_) lv_label_set_text(status_, "正在获取天气…"); }

void WeatherContent::show_snapshot(const weather::Snapshot &snapshot)
{
    if (!city_) return;
    lv_label_set_text(city_, snapshot.city.c_str());
    lv_label_set_text(icon_, snapshot.icon.c_str());
    const auto temperature = std::to_string(snapshot.temperature_c) + "°";
    const auto range = "最高 " + std::to_string(snapshot.high_c) + "°  最低 " + std::to_string(snapshot.low_c) + "°";
    const auto humidity = "湿度 " + std::to_string(snapshot.humidity_percent) + "%";
    lv_label_set_text(temperature_, temperature.c_str());
    lv_label_set_text(range_, range.c_str());
    lv_label_set_text(humidity_, humidity.c_str());
    lv_label_set_text(status_, snapshot.stale ? "数据已过期" : snapshot.condition.c_str());
}

void WeatherContent::show_failure(std::string_view reason)
{
    if (!status_) return;
    std::string text = "天气不可用：";
    text.append(reason);
    lv_label_set_text(status_, text.c_str());
}

void WeatherContent::detach() noexcept
{
    panel_ = city_ = icon_ = temperature_ = range_ = humidity_ = status_ = nullptr;
}
}
