
#include "common.h"
extern int image_cache_test_fail_at, image_cache_test_allocation_count;
extern size_t image_cache_test_allocation_sizes[];
static void fail_allocation_once(int call) {
  image_cache_test_allocation_count = 0;
  image_cache_test_fail_at = call;
}
static void allow_allocations(void) { image_cache_test_fail_at = -1; }
int main(void) {
  setbuf(stdout, NULL);
  lv_init();
  lv_draw_buf_handlers_t *handlers = lv_draw_buf_get_image_handlers();
  original_buffer_malloc = handlers->buf_malloc_cb;
  original_buffer_free = handlers->buf_free_cb;
  handlers->buf_malloc_cb = allocate_tracked_map;
  handlers->buf_free_cb = free_tracked_map;
  configure_image_cache_policy(512 * 1024);
  lv_image_decoder_dsc_t first_decode, second_decode;
  fail_allocation_once(1000);
  open_tiger(&first_decode, &default_decode_args);
  int allocation_count = image_cache_test_allocation_count;
  printf("open allocation_count=%d sizes=", allocation_count);
  for (int i = 0; i < allocation_count; ++i) {
    printf("%zu,", image_cache_test_allocation_sizes[i]);
  }
  puts("");
  allow_allocations();
  lv_image_decoder_close(&first_decode);
  lv_image_cache_drop(NULL);
  CHECK(!live_map_count);
  // Exhaustively fail each real allocation in decode and cache insertion, not
  // just size-limit fallback.
  for (int allocation_index = 0; allocation_index < allocation_count;
       ++allocation_index) {
    image_cache_test_decompressions = 0;
    fail_allocation_once(allocation_index);
    lv_result_t result = lv_image_decoder_open(&first_decode, &tiger_image,
                                               &default_decode_args);
    allow_allocations();
    if (result == LV_RESULT_OK) {
      CHECK(!first_decode.cache_entry);
      decode_row(&first_decode, 0);
      lv_image_decoder_close(&first_decode);
    }
    CHECK(!live_map_count);
    open_tiger(&second_decode, &default_decode_args);
    decode_row(&second_decode, 1);
    lv_image_decoder_close(&second_decode);
    lv_image_cache_drop(NULL);
    CHECK(!live_map_count);
    printf("PASS open alloc fail-once ordinal=%d result=%d recovery\n",
           allocation_index, result);
  }
  // A cached hit allocates only independent decoder metadata. Failure must keep
  // cached map safe.
  open_tiger(&first_decode, &default_decode_args);
  lv_image_decoder_close(&first_decode);
  CHECK(live_map_count == 1);
  fail_allocation_once(0);
  CHECK(lv_image_decoder_open(&first_decode, &tiger_image,
                              &default_decode_args) == LV_RESULT_OK);
  allow_allocations();
  CHECK(first_decode.cache_entry && live_map_count == 1);
  decode_row(&first_decode, 2);
  lv_image_decoder_close(&first_decode);
  lv_image_cache_drop(NULL);
  CHECK(!live_map_count);
  puts("PASS restore metadata OOM invalidates old entry and safely falls "
       "back/reopens");
  // Fail per-open row descriptor and pixel allocation separately, then retry
  // same active dsc.
  for (int allocation_index = 0; allocation_index < 2; ++allocation_index) {
    open_tiger(&first_decode, &default_decode_args);
    fail_allocation_once(allocation_index);
    lv_area_t full_args = {0, 1, 465, 1},
              area = {LV_COORD_MIN, LV_COORD_MIN, LV_COORD_MIN, LV_COORD_MIN};
    CHECK(lv_image_decoder_get_area(&first_decode, &full_args, &area) ==
          LV_RESULT_INVALID);
    allow_allocations();
    CHECK(live_map_count == 1);
    decode_row(&first_decode, 3);
    lv_image_decoder_close(&first_decode);
    lv_image_cache_drop(NULL);
    CHECK(!live_map_count);
    printf("PASS row allocation fail-once ordinal=%d retry and final free\n",
           allocation_index);
  }
  release_image_cache_policy();
  handlers->buf_malloc_cb = original_buffer_malloc;
  handlers->buf_free_cb = original_buffer_free;
  lv_deinit();
}
