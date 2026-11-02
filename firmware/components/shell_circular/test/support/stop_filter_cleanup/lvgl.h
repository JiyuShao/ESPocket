#pragma once
#include <algorithm>
#include <cstdint>
#include <vector>
enum lv_event_code_t { LV_EVENT_CLICKED, LV_EVENT_SHORT_CLICKED, LV_EVENT_DELETE, LV_EVENT_ALL };
struct lv_point_t { int32_t x = 0, y = 0; };
enum lv_indev_state_t { LV_INDEV_STATE_RELEASED, LV_INDEV_STATE_PRESSED };
constexpr int LV_INDEV_TYPE_POINTER = 1;
struct lv_indev_t;
struct lv_event_t { lv_event_code_t code; void *user_data; };
using lv_event_cb_t = void (*)(lv_event_t *);
struct lv_event_dsc_t { lv_event_cb_t callback; void *user_data; };
struct lv_indev_data_t { lv_point_t point; lv_indev_state_t state = LV_INDEV_STATE_RELEASED; };
using lv_indev_read_cb_t = void (*)(lv_indev_t *, lv_indev_data_t *);
struct lv_indev_t {
    bool stopped = false;
    int read_changes = 0;
    lv_indev_data_t sample;
    lv_indev_read_cb_t read = nullptr;
    std::vector<lv_event_dsc_t> events;
};
inline lv_indev_t *active_input = nullptr;
inline auto lv_event_get_code(lv_event_t *event) { return event->code; }
inline void *lv_event_get_user_data(lv_event_t *event) { return event->user_data; }
inline void lv_indev_stop_processing(lv_indev_t *input) { input->stopped = true; }
inline lv_indev_t *lv_indev_get_next(lv_indev_t *input) { return input ? nullptr : active_input; }
inline int lv_indev_get_type(lv_indev_t *) { return LV_INDEV_TYPE_POINTER; }
inline lv_indev_read_cb_t lv_indev_get_read_cb(lv_indev_t *input) { return input->read; }
inline void lv_indev_set_read_cb(lv_indev_t *input, lv_indev_read_cb_t read) { input->read = read; ++input->read_changes; }
inline uint32_t lv_indev_get_event_count(lv_indev_t *input) { return input->events.size(); }
inline lv_event_dsc_t *lv_indev_get_event_dsc(lv_indev_t *input, uint32_t index) { return &input->events[index]; }
inline lv_event_cb_t lv_event_dsc_get_cb(lv_event_dsc_t *event) { return event->callback; }
inline void *lv_event_dsc_get_user_data(lv_event_dsc_t *event) { return event->user_data; }
inline void lv_indev_add_event_cb(lv_indev_t *input, lv_event_cb_t callback, lv_event_code_t, void *data) { input->events.push_back({callback, data}); }
inline uint32_t lv_indev_remove_event_cb_with_user_data(lv_indev_t *input, lv_event_cb_t callback, void *data) {
    return std::erase_if(input->events, [&](const auto &event) { return event.callback == callback && event.user_data == data; });
}
