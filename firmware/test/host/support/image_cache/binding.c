#include "common.h"
static bool custom_saw_no_cache;
static lv_result_t custom_info(lv_image_decoder_t *decoder,
                               lv_image_decoder_dsc_t *descriptor,
                               lv_image_header_t *header) {
  if (descriptor->src != &tiger_image) {
    return LV_RESULT_INVALID;
  }
  *header = tiger_image.header;
  return LV_RESULT_OK;
}
static lv_result_t custom_open(lv_image_decoder_t *decoder,
                               lv_image_decoder_dsc_t *descriptor) {
  custom_saw_no_cache = descriptor->args.no_cache;
  return LV_RESULT_INVALID;
}
int main(void) {
  lv_init();
  lv_image_decoder_t *decoder = lv_image_decoder_create();
  lv_image_decoder_set_info_cb(decoder, custom_info);
  lv_image_decoder_set_open_cb(decoder, custom_open);
  configure_image_cache_policy(512 * 1024);
  lv_image_decoder_dsc_t image;
  CHECK(lv_image_decoder_open(&image, &tiger_image, &default_decode_args) ==
            LV_RESULT_INVALID &&
        custom_saw_no_cache);
  puts("PASS custom decoder with compact-looking header retains full ARGB "
       "budget");
  release_image_cache_policy();
  lv_image_decoder_delete(decoder);
  configure_image_cache_policy(512 * 1024);
  CHECK(lv_image_decoder_open(&image, &tiger_image, &default_decode_args) ==
        LV_RESULT_OK);
#if LV_BIN_DECODER_RAM_LOAD
  CHECK(image.decoded && image.decoded->header.cf == LV_COLOR_FORMAT_ARGB8888 &&
        image.args.no_cache && !image.cache_entry);
  puts("PASS RAM_LOAD full BIN cannot receive compact budget");
#else
  CHECK(!image.decoded && image.cache_entry && !image.args.no_cache);
  puts("PASS partial BIN receives compact budget");
#endif
  lv_image_decoder_close(&image);
  lv_image_cache_drop(NULL);
  release_image_cache_policy();
  lv_deinit();
}
