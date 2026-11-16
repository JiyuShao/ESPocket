#include "brookesia/gui_lvgl/image_decoding.hpp"
extern "C" void configure_image_cache_policy(unsigned bytes) {
  (void)esp_brookesia::gui::lvgl::configure_image_decoding({bytes, 65536});
}
extern "C" void release_image_cache_policy() {
  esp_brookesia::gui::lvgl::release_image_decoding();
}
