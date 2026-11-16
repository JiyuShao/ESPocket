
#include "lvgl.h"
#include "src/libs/rle/lv_rle.h"
#include "src/misc/cache/instance/lv_image_cache.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
extern unsigned image_cache_test_decompressions;
void configure_image_cache_policy(unsigned);
void release_image_cache_policy(void);
static uint16_t display_rows[466 * 8], rendered_frame[466 * 466],
    reference_frame[466 * 466];
static int flush_count;
static void flush(lv_display_t *display, const lv_area_t *area,
                  uint8_t *pixels) {
  for (int y = area->y1; y <= area->y2; ++y) {
    memcpy(rendered_frame + y * 466 + area->x1, pixels,
           2 * (area->x2 - area->x1 + 1));
    pixels += 2 * (area->x2 - area->x1 + 1);
  }
  (void)area;
  (void)pixels;
  ++flush_count;
  lv_display_flush_ready(display);
}
const uint8_t watch_tiger_0_0_data[] = {
#include "watch_tiger_0_0.inc"
};
const lv_image_dsc_t watch_tiger_0_0 = {
    .header = {.magic = LV_IMAGE_HEADER_MAGIC,
               .cf = LV_COLOR_FORMAT_I8,
               .flags = LV_IMAGE_FLAGS_COMPRESSED,
               .w = 466,
               .h = 466,
               .stride = 466,
               .reserved_2 = 0},
    .data_size = sizeof(watch_tiger_0_0_data),
    .data = watch_tiger_0_0_data,
    .reserved = NULL,
    .reserved_2 = NULL};

int main(void) {
  lv_init();
  configure_image_cache_policy(512 * 1024);
  lv_display_t *display = lv_display_create(466, 466);
  lv_display_set_color_format(display, LV_COLOR_FORMAT_RGB565);
  lv_display_set_buffers(display, display_rows, NULL, sizeof(display_rows),
                         LV_DISPLAY_RENDER_MODE_PARTIAL);
  lv_display_set_flush_cb(display, flush);
  lv_obj_t *image = lv_image_create(lv_screen_active());
  lv_image_set_src(image, &watch_tiger_0_0);
  lv_obj_set_pos(image, 0, 0);
  for (int i = 0; i < 2; ++i) {
    image_cache_test_decompressions = 0;
    flush_count = 0;
    clock_t start = clock();
    lv_obj_invalidate(lv_screen_active());
    lv_refr_now(display);
    if (image_cache_test_decompressions != (i == 0 ? 1u : 0u)) {
      return 4;
    }
    printf("frame=%d decompressions=%u flush_count=%d cpu_ms=%.3f\n", i,
           image_cache_test_decompressions, flush_count,
           1000.0 * (clock() - start) / CLOCKS_PER_SEC);
  }
  memcpy(reference_frame, rendered_frame, sizeof(rendered_frame));
  static uint8_t plain[466 * 466 + 1024];
  unsigned decoded = lv_rle_decompress(watch_tiger_0_0.data + 12,
                                       watch_tiger_0_0.data_size - 12, plain,
                                       sizeof(plain), 1);
  if (decoded != sizeof(plain)) {
    return 2;
  }
  lv_image_dsc_t raw = watch_tiger_0_0;
  raw.header.flags = 0;
  raw.data = plain;
  raw.data_size = sizeof(plain);
  lv_image_set_src(image, &raw);
  for (int i = 0; i < 2; ++i) {
    image_cache_test_decompressions = 0;
    flush_count = 0;
    clock_t start = clock();
    lv_obj_invalidate(lv_screen_active());
    lv_refr_now(display);
    printf("raw_frame=%d decompressions=%u flush_count=%d cpu_ms=%.3f "
           "pixel_parity=%d\n",
           i, image_cache_test_decompressions, flush_count,
           1000.0 * (clock() - start) / CLOCKS_PER_SEC,
           memcmp(reference_frame, rendered_frame, sizeof(rendered_frame)) ==
               0);
    if (memcmp(reference_frame, rendered_frame, sizeof(rendered_frame))) {
      return 3;
    }
  }
  lv_display_delete(display);
  release_image_cache_policy();
  lv_deinit();
}
