#ifndef ESPOCKET_IMAGE_CACHE_TEST_COMMON_H
#define ESPOCKET_IMAGE_CACHE_TEST_COMMON_H

#include "lvgl.h"
#include "src/draw/lv_draw_buf_private.h"
#include "src/draw/lv_image_decoder_private.h"
#include "src/misc/cache/instance/lv_image_cache.h"
#include "src/misc/cache/lv_cache_entry.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x)                                                               \
  do {                                                                         \
    if (!(x)) {                                                                \
      fprintf(stderr, "%s:%d %s: %s\n", __FILE__, __LINE__, __func__, #x);     \
      exit(10);                                                                \
    }                                                                          \
  } while (0)
void configure_image_cache_policy(unsigned);
void release_image_cache_policy(void);
extern unsigned image_cache_test_decompressions;
static const uint8_t tiger_image_data[] = {
#include "watch_tiger_0_0.inc"
};
static const lv_image_dsc_t tiger_image = {
    .header = {.magic = LV_IMAGE_HEADER_MAGIC,
               .cf = LV_COLOR_FORMAT_I8,
               .flags = LV_IMAGE_FLAGS_COMPRESSED,
               .w = 466,
               .h = 466,
               .stride = 466},
    .data_size = sizeof(tiger_image_data),
    .data = tiger_image_data};
static lv_draw_buf_malloc_cb_t original_buffer_malloc;
static lv_draw_buf_free_cb_t original_buffer_free;
static void *live_maps[64];
static int live_map_count, map_failures_remaining;
static void *allocate_tracked_map(size_t size, lv_color_format_t cf) {
  if (map_failures_remaining && size > 466 * 466) {
    --map_failures_remaining;
    return NULL;
  }
  void *allocation = original_buffer_malloc(size, cf);
  if (allocation && size > 466 * 466) {
    CHECK(live_map_count < 64);
    live_maps[live_map_count++] = allocation;
  }
  return allocation;
}
static void free_tracked_map(void *allocation) {
  for (int i = 0; i < live_map_count; ++i) {
    if (live_maps[i] == allocation) {
      live_maps[i] = live_maps[--live_map_count];
      break;
    }
  }
  original_buffer_free(allocation);
}
static lv_image_decoder_args_t default_decode_args = {0};
static void open_tiger(lv_image_decoder_dsc_t *descriptor,
                       lv_image_decoder_args_t *arguments) {
  CHECK(lv_image_decoder_open(descriptor, &tiger_image, arguments) ==
        LV_RESULT_OK);
}
static void decode_row(lv_image_decoder_dsc_t *descriptor, int row_index) {
  lv_area_t requested_area = {0, row_index, 465, row_index},
            decoded_area = {LV_COORD_MIN, LV_COORD_MIN, LV_COORD_MIN,
                            LV_COORD_MIN};
  CHECK(lv_image_decoder_get_area(descriptor, &requested_area, &decoded_area) ==
        LV_RESULT_OK);
  CHECK(decoded_area.y1 == row_index);
  CHECK(descriptor->decoded && descriptor->decoded->data);
}

#endif
