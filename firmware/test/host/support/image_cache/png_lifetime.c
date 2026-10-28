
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
      fprintf(stderr, "FAIL %d %s\n", __LINE__, #x);                           \
      exit(5);                                                                 \
    }                                                                          \
  } while (0)
#define ESP_LV_ENABLE_PJPG 0
#define ESP_OK 0
#define ESP_FAIL 1
#define ESP_ERR_NO_MEM 2
#define ESP_GOTO_ON_ERROR(test, label, ...)                                    \
  do {                                                                         \
    if ((test) != ESP_OK)                                                      \
      goto label;                                                              \
  } while (0)
#define TAG "probe"
typedef int esp_err_t;
typedef int sp_image_type_t;
#define SP_IMAGE_TYPE_PNG 0
typedef struct {
  lv_draw_buf_t *tile;
  void *slice_buf;
  bool is_file;
  lv_fs_file_t file;
} sp_session_t;
static bool sp_is_sp_tag(const void *p, void *t) { return false; }
static lv_result_t sp_open_session(lv_image_decoder_dsc_t *d) {
  return LV_RESULT_INVALID;
}
static lv_draw_buf_t *qoi_decode_qoi(lv_image_decoder_dsc_t *d) { return NULL; }
static lv_draw_buf_t *jpeg_decode_jpg(lv_image_decoder_dsc_t *d) {
  return NULL;
}
static bool png_dimensions_allowed(unsigned w, unsigned h) {
  return w && h && w < 4096 && h < 4096;
}
static uint8_t *alloc_file(const char *n, uint32_t *s) { return NULL; }
static lv_color_format_t get_target_rgb_format(void) {
  return LV_COLOR_FORMAT_RGB565;
}
static lv_draw_buf_handlers_t *image_cache_draw_buf_handlers;
static lv_draw_buf_t *png_decode_rgba(lv_image_decoder_dsc_t *);
void configure_image_cache_policy(unsigned);
void release_image_cache_policy(void);
/* The codec boundary returns one deterministic RGB565 buffer. The real
 * production PNG codec/pixel conversion has first_decode separate regression.
 * This test executes the actual esp_lv_decoder open/cache/close methods
 * unchanged. */
static lv_draw_buf_t *png_decode_rgba(lv_image_decoder_dsc_t *dsc) {
  lv_draw_buf_t *decoded =
      lv_draw_buf_create_ex(image_cache_draw_buf_handlers, 2, 2,
                            LV_COLOR_FORMAT_RGB565, LV_STRIDE_AUTO);
  if (decoded) {
    uint16_t red = 0xf800;
    memcpy(decoded->data, &red, 2);
  }
  return decoded;
}
#include "esp_decoder_close.inc"
#include "esp_decoder_open.inc"
static const uint8_t png_bytes[] = {
    137, 80,  78,  71, 13, 10,  26, 10, 0,  0,  0,  13,  73,  72,  68,
    82,  0,   0,   0,  2,  0,   0,  0,  2,  8,  6,  0,   0,   0,   114,
    182, 13,  36,  0,  0,  0,   18, 73, 68, 65, 84, 120, 156, 99,  248,
    207, 192, 240, 31, 12, 129, 52, 24, 0,  0,  73, 200, 9,   247, 249,
    171, 182, 13,  0,  0,  0,   0,  73, 69, 78, 68, 174, 66,  96,  130};
static const lv_image_dsc_t tiger_image = {
    .header = {.magic = LV_IMAGE_HEADER_MAGIC,
               .cf = LV_COLOR_FORMAT_RAW_ALPHA,
               .w = 2,
               .h = 2},
    .data_size = sizeof(png_bytes),
    .data = png_bytes};
static lv_result_t info(lv_image_decoder_t *d, lv_image_decoder_dsc_t *s,
                        lv_image_header_t *h) {
  if (s->src != &tiger_image) {
    return LV_RESULT_INVALID;
  }
  *h = tiger_image.header;
  return LV_RESULT_OK;
}
static void *allocated[64];
static int live_map_count, fail_alloc;
static lv_draw_buf_malloc_cb_t original_buffer_malloc;
static lv_draw_buf_free_cb_t original_buffer_free;
static void *alloc(size_t n, lv_color_format_t cf) {
  if (fail_alloc) {
    --fail_alloc;
    return NULL;
  }
  void *p = original_buffer_malloc(n, cf);
  if (p) {
    CHECK(live_map_count < 64);
    allocated[live_map_count++] = p;
  }
  return p;
}
static void release(void *p) {
  bool found = false;
  for (int i = 0; i < live_map_count; ++i) {
    if (allocated[i] == p) {
      allocated[i] = allocated[--live_map_count];
      found = true;
      break;
    }
  }
  CHECK(found);
  original_buffer_free(p);
}
int main(void) {
  setbuf(stdout, NULL);
  lv_init();
  image_cache_draw_buf_handlers = lv_draw_buf_get_image_handlers();
  original_buffer_malloc = image_cache_draw_buf_handlers->buf_malloc_cb;
  original_buffer_free = image_cache_draw_buf_handlers->buf_free_cb;
  image_cache_draw_buf_handlers->buf_malloc_cb = alloc;
  image_cache_draw_buf_handlers->buf_free_cb = release;
  lv_image_decoder_t *decoder = lv_image_decoder_create();
  lv_image_decoder_set_info_cb(decoder, info);
  lv_image_decoder_set_open_cb(decoder, decoder_open);
  lv_image_decoder_set_close_cb(decoder, decoder_close);
  configure_image_cache_policy(512 * 1024);
  lv_image_decoder_dsc_t first_decode, second_decode;
  lv_image_decoder_args_t default_decode_args = {0};
  for (unsigned size = 0; size < 2; ++size) {
    CHECK(lv_image_decoder_open(&first_decode, &tiger_image,
                                &default_decode_args) == LV_RESULT_OK &&
          first_decode.cache_entry);
    CHECK(first_decode.decoded->header.cf == LV_COLOR_FORMAT_RGB565);
    uint16_t pixel;
    memcpy(&pixel, first_decode.decoded->data, 2);
    CHECK(pixel == 0xf800);
    CHECK(lv_image_decoder_open(&second_decode, &tiger_image,
                                &default_decode_args) == LV_RESULT_OK &&
          first_decode.cache_entry == second_decode.cache_entry);
    CHECK(live_map_count == 1 &&
          lv_cache_entry_get_ref(first_decode.cache_entry) == 2);
    lv_image_cache_resize(size ? 128 * 1024 : 0, true);
    CHECK(live_map_count == 1 &&
          lv_cache_entry_is_invalid(first_decode.cache_entry));
    memcpy(&pixel, second_decode.decoded->data, 2);
    CHECK(pixel == 0xf800);
    lv_image_decoder_close(&first_decode);
    CHECK(live_map_count == 1 &&
          lv_cache_entry_get_ref(second_decode.cache_entry) == 1);
    lv_image_decoder_close(&second_decode);
    CHECK(!live_map_count);
    lv_image_cache_resize(512 * 1024, true);
  }
  puts("PASS production PNG open/close with codec boundary; resize0/nonzero "
       "preserve two pins and final "
       "free");
  CHECK(lv_image_decoder_open(&first_decode, &tiger_image,
                              &default_decode_args) == LV_RESULT_OK);
  lv_image_cache_drop(NULL);
  CHECK(live_map_count == 1);
  lv_image_decoder_close(&first_decode);
  CHECK(!live_map_count);
  default_decode_args.no_cache = true;
  CHECK(lv_image_decoder_open(&first_decode, &tiger_image,
                              &default_decode_args) == LV_RESULT_OK &&
        !first_decode.cache_entry);
  lv_image_decoder_close(&first_decode);
  CHECK(!live_map_count);
  default_decode_args.no_cache = false;
  fail_alloc = 1;
  CHECK(lv_image_decoder_open(&first_decode, &tiger_image,
                              &default_decode_args) == LV_RESULT_INVALID &&
        !live_map_count);
  CHECK(lv_image_decoder_open(&first_decode, &tiger_image,
                              &default_decode_args) == LV_RESULT_OK);
  lv_image_decoder_close(&first_decode);
  lv_image_cache_drop(NULL);
  CHECK(!live_map_count);
  puts("PASS actual PNG drop-all/no_cache/OOM-recovery; every data allocation "
       "freed exactly once");
  release_image_cache_policy();
  image_cache_draw_buf_handlers->buf_malloc_cb = original_buffer_malloc;
  image_cache_draw_buf_handlers->buf_free_cb = original_buffer_free;
  lv_deinit();
}
