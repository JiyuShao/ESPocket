#include "common.h"

int main(void) {
  setbuf(stdout, NULL);
  lv_init();
  lv_draw_buf_handlers_t *handlers = lv_draw_buf_get_image_handlers();
  original_buffer_malloc = handlers->buf_malloc_cb;
  original_buffer_free = handlers->buf_free_cb;
  handlers->buf_malloc_cb = allocate_tracked_map;
  handlers->buf_free_cb = free_tracked_map;
  configure_image_cache_policy(512 * 1024);
  lv_image_decoder_dsc_t first_decode, second_decode, third_decode;
  image_cache_test_decompressions = 0;
  open_tiger(&first_decode, &default_decode_args);
  open_tiger(&second_decode, &default_decode_args);
  CHECK(image_cache_test_decompressions == 1 &&
        first_decode.cache_entry == second_decode.cache_entry &&
        first_decode.user_data != second_decode.user_data);
  CHECK(lv_cache_entry_get_ref(first_decode.cache_entry) == 2 &&
        live_map_count == 1);
  decode_row(&first_decode, 0);
  uint8_t first_row_pixels[466 * 4];
  memcpy(first_row_pixels, first_decode.decoded->data,
         sizeof(first_row_pixels));
  decode_row(&second_decode, 2);
  CHECK(first_decode.decoded != second_decode.decoded);
  CHECK(!memcmp(first_row_pixels, first_decode.decoded->data,
                sizeof(first_row_pixels)));
  lv_image_cache_drop(&tiger_image);
  CHECK(live_map_count == 1 &&
        lv_cache_entry_is_invalid(first_decode.cache_entry));
  decode_row(&first_decode, 3);
  lv_image_decoder_close(&first_decode);
  CHECK(live_map_count == 1 &&
        lv_cache_entry_get_ref(second_decode.cache_entry) == 1);
  lv_image_cache_resize(0, true);
  decode_row(&second_decode, 4);
  lv_image_decoder_close(&second_decode);
  CHECK(live_map_count == 0);
  puts("PASS two opens independent rows; drop/resize(0) retain pins; last "
       "close frees map");
  lv_image_cache_resize(512 * 1024, true);
  image_cache_test_decompressions = 0;
  open_tiger(&first_decode, &default_decode_args);
  lv_image_decoder_close(&first_decode);
  CHECK(live_map_count == 1);
  lv_image_decoder_args_t uncached_args = default_decode_args;
  uncached_args.no_cache = true;
  open_tiger(&second_decode, &uncached_args);
  CHECK(!second_decode.cache_entry && live_map_count == 2 &&
        image_cache_test_decompressions == 2);
  lv_image_decoder_close(&second_decode);
  CHECK(live_map_count == 1);
  open_tiger(&third_decode, &default_decode_args);
  CHECK(image_cache_test_decompressions == 2);
  lv_image_decoder_close(&third_decode);
  lv_image_cache_drop(&tiger_image);
  CHECK(live_map_count == 0);
  puts("PASS no_cache bypasses cache and keeps existing map intact");
  image_cache_test_decompressions = 0;
  open_tiger(&first_decode, &default_decode_args);
  lv_cache_entry_t *original_entry = first_decode.cache_entry;
  lv_image_decoder_args_t aligned_args = default_decode_args;
  aligned_args.stride_align = true;
  open_tiger(&second_decode, &aligned_args);
  CHECK(image_cache_test_decompressions == 2 &&
        first_decode.cache_entry != second_decode.cache_entry &&
        lv_cache_entry_is_invalid(original_entry));
  decode_row(&first_decode, 5);
  decode_row(&second_decode, 5);
  CHECK(first_decode.decoded->data_size == second_decode.decoded->data_size &&
        !memcmp(first_decode.decoded->data, second_decode.decoded->data,
                first_decode.decoded->data_size));
  lv_image_decoder_close(&first_decode);
  CHECK(live_map_count == 1);
  lv_image_decoder_close(&second_decode);
  lv_image_cache_drop(NULL);
  CHECK(!live_map_count);
  puts("PASS incompatible args invalidate old entry without disrupting active "
       "dsc");
  // Same source require_full must never consume compact map; policy keeps
  // oversized full_args map uncached.
  open_tiger(&first_decode, &default_decode_args);
  lv_image_decoder_close(&first_decode);
  lv_image_decoder_args_t full_args = default_decode_args;
  full_args.require_full = true;
  open_tiger(&second_decode, &full_args);
  CHECK(second_decode.decoded &&
        second_decode.decoded->header.cf == LV_COLOR_FORMAT_ARGB8888 &&
        !second_decode.cache_entry && second_decode.args.no_cache);
  lv_image_decoder_close(&second_decode);
  CHECK(!live_map_count);
  open_tiger(&first_decode, &default_decode_args);
  lv_image_decoder_close(&first_decode);
  lv_image_decoder_args_t indexed_args = default_decode_args;
  indexed_args.use_indexed = true;
  CHECK(lv_image_decoder_open(&second_decode, &tiger_image, &indexed_args) ==
        LV_RESULT_INVALID);
  CHECK(!live_map_count);
  puts("PASS require_full uses ARGB; unsupported use_indexed cannot reuse "
       "compact map");
  // Cache too small_image must preserve uncached correctness, not fail because
  // insertion is optional.
  lv_image_cache_resize(100, true);
  image_cache_test_decompressions = 0;
  open_tiger(&first_decode, &default_decode_args);
  CHECK(!first_decode.cache_entry && live_map_count == 1);
  decode_row(&first_decode, 1);
  lv_image_decoder_close(&first_decode);
  CHECK(!live_map_count);
  open_tiger(&second_decode, &default_decode_args);
  lv_image_decoder_close(&second_decode);
  CHECK(image_cache_test_decompressions == 2 && !live_map_count);
  puts("PASS cache insertion failure falls back uncached");
  lv_image_cache_resize(512 * 1024, true);
  map_failures_remaining = 1;
  CHECK(lv_image_decoder_open(&first_decode, &tiger_image,
                              &default_decode_args) == LV_RESULT_INVALID);
  CHECK(!live_map_count);
  open_tiger(&first_decode, &default_decode_args);
  decode_row(&first_decode, 1);
  lv_image_decoder_close(&first_decode);
  lv_image_cache_drop(NULL);
  CHECK(!live_map_count);
  puts("PASS compact allocation OOM cleans up and next open recovers");
  // Ordinary full_args BIN cache also releases its pin after disabling caching.
  static uint8_t small_data[1024 + 16 * 16];
  lv_image_dsc_t small_image = {.header = {.magic = LV_IMAGE_HEADER_MAGIC,
                                           .cf = LV_COLOR_FORMAT_I8,
                                           .w = 16,
                                           .h = 16,
                                           .stride = 16},
                                .data_size = sizeof(small_data),
                                .data = small_data};
  CHECK(lv_image_decoder_open(&first_decode, &small_image, &full_args) ==
            LV_RESULT_OK &&
        first_decode.cache_entry);
  CHECK(lv_cache_entry_get_ref(first_decode.cache_entry) == 1);
  lv_image_cache_resize(0, true);
  CHECK(lv_cache_entry_is_invalid(first_decode.cache_entry));
  lv_image_decoder_close(&first_decode);
  puts("PASS ordinary full decoded BIN cache releases disabled-cache pin");
  release_image_cache_policy();
  handlers->buf_malloc_cb = original_buffer_malloc;
  handlers->buf_free_cb = original_buffer_free;
  lv_deinit();
  puts("PASS all lifecycle checks");
}
