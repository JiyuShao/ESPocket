"""Run the locked LVGL decoder, allocator and RLE on native compressed maps."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare

spec = importlib.util.spec_from_file_location('watchfaces', ROOT / 'scripts/firmware/watchfaces/convert.py')
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)


class CompressedIndexedTest(unittest.TestCase):
    def test_production_decoder_rows_failure_cleanup_and_codec(self):
        with tempfile.TemporaryDirectory(prefix='espocket-indexed-rle-') as directory:
            work = Path(directory)
            lvgl = prepare(ROOT / 'firmware/managed_components/lvgl__lvgl',
                           ROOT / 'firmware/patches/lvgl__lvgl/9.5.0/manifest.json', work / 'lvgl')
            (work / 'lv_conf.h').write_text('''#define LV_USE_RLE 1
#define LV_BIN_DECODER_RAM_LOAD 0
#define LV_MEM_SIZE (4 * 1024 * 1024)
#define LV_USE_LOG 1
#define LV_LOG_LEVEL LV_LOG_LEVEL_WARN
#define LV_USE_ASSERT_MALLOC 0
#define LV_USE_FS_STDIO 1
#define LV_FS_STDIO_LETTER 83
#define LV_FS_STDIO_PATH ""
''')
            cases = []
            for bits in (1, 2, 4, 8):
                count, width, height = 1 << bits, 37, 77
                stride = (width * bits + 7) // 8
                palette = bytes(v for i in range(count) for v in (i, i ^ 85, i ^ 170, 0 if i == 0 else 255))
                # Include long runs and odd-width rows, with nonzero trailing bits.
                pixels = bytes((y // 9 + x // 32) % count for y in range(height) for x in range(width))
                rows = bytearray()
                for y in range(height):
                    row = bytearray(stride)
                    for x in range(width):
                        row[x * bits // 8] |= pixels[y * width + x] << (8 - bits - x * bits % 8)
                    rows.extend(row)
                raw = palette + rows
                packed, flags = converter.stored_image({'format': f'I{bits}', 'data': raw})
                self.assertEqual(flags, 'LV_IMAGE_FLAGS_COMPRESSED')
                cases.append('''{
                    static const uint8_t raw[] = {%s};
                    static const uint8_t packed[] = {%s};
                    check(raw, sizeof(raw), packed, sizeof(packed), LV_COLOR_FORMAT_I%d, %d, %d, %d);
                }''' % (','.join(map(str, raw)), ','.join(map(str, packed)), bits, width, height, stride))
            source = r'''
#include "lvgl.h"
#include "src/draw/lv_image_decoder_private.h"
#include "src/draw/lv_draw_buf_private.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>

enum { SCREEN_W = 128, SCREEN_H = 192 };
static uint32_t output[SCREEN_W * SCREEN_H];
static uint32_t reference[SCREEN_W * SCREEN_H];
static uint32_t display_rows[SCREEN_W * 7];
static lv_display_t *display;
static void flush(lv_display_t *disp, const lv_area_t *area, uint8_t *data) {
    for(int y=area->y1; y<=area->y2; ++y) {
        memcpy(output+y*SCREEN_W+area->x1, data, lv_area_get_width(area)*4);
        data += lv_area_get_width(area)*4;
    }
    lv_display_flush_ready(disp);
}
static void render(const void *image, int scale, int rotation, int parent_scale) {
    lv_obj_clean(lv_screen_active());
    lv_obj_t *parent=lv_obj_create(lv_screen_active());
    lv_obj_remove_style_all(parent); lv_obj_set_size(parent,SCREEN_W,SCREEN_H);
    lv_obj_set_style_transform_scale(parent,parent_scale,0);
    lv_obj_set_style_transform_pivot_x(parent,0,0); lv_obj_set_style_transform_pivot_y(parent,0,0);
    lv_obj_t *obj=lv_image_create(parent);
    lv_image_set_src(obj,image); lv_image_set_pivot(obj,0,0);
    lv_image_set_antialias(obj,false); lv_image_set_scale(obj,scale);
    lv_image_set_rotation(obj,rotation); lv_obj_set_pos(obj,9,3);
    lv_obj_invalidate(lv_screen_active()); lv_refr_now(display);
}
static void check_render(const lv_image_dsc_t *indexed, const uint8_t *raw) {
    int w=indexed->header.w, h=indexed->header.h, bits=lv_color_format_get_bpp(indexed->header.cf);
    uint32_t pixels[37*77]; const uint32_t *palette=(const uint32_t *)raw;
    for(int y=0;y<h;++y) for(int x=0;x<w;++x) {
        uint8_t b=raw[(1<<bits)*4+y*indexed->header.stride+x*bits/8];
        pixels[y*w+x]=palette[(b>>(8-bits-x*bits%8))&((1<<bits)-1)];
    }
    lv_image_dsc_t argb={.header={.magic=LV_IMAGE_HEADER_MAGIC,.cf=LV_COLOR_FORMAT_ARGB8888,
        .w=w,.h=h,.stride=w*4},.data_size=w*h*4,.data=(const uint8_t *)pixels};
    const int scales[]={256,171,512,768};
    for(int p=0;p<2;++p) for(int i=0;i<4;++i) for(int rot=0;rot<2;++rot) {
        render(&argb,scales[i],rot?150:0,p?171:256); memcpy(reference,output,sizeof(output));
        render(indexed,scales[i],rot?150:0,p?171:256);
        if(memcmp(reference,output,sizeof(output))) {
            fprintf(stderr,"indexed render differs: cf=%d scale=%d rotation=%d parent=%d flags=%d\n",
                indexed->header.cf,scales[i],rot?150:0,p?171:256,indexed->header.flags); abort();
        }
    }
    /* The same compressed source must survive file-backed transformed draws. */
    if(indexed->header.flags & LV_IMAGE_FLAGS_COMPRESSED) {
        render(&argb,512,0,171); memcpy(reference,output,sizeof(output));
        render("S:compressed.bin",512,0,171);
        assert(memcmp(reference,output,sizeof(output)) == 0);
    }
    lv_obj_clean(lv_screen_active());
}

static size_t free_bytes(void) {
    lv_mem_monitor_t mon; lv_mem_monitor(&mon); return mon.free_size;
}
static void *deny_map(size_t size, lv_color_format_t cf) {(void)size; (void)cf; return NULL;}
static lv_draw_buf_malloc_cb_t map_allocator;
static void *deny_argb(size_t size, lv_color_format_t cf) {
    return cf == LV_COLOR_FORMAT_ARGB8888 ? NULL : map_allocator(size,cf);
}
static void check(const uint8_t *raw, size_t raw_size, const uint8_t *packed, size_t packed_size,
                  lv_color_format_t cf, int w, int h, int stride) {
    lv_image_dsc_t plain = {.header={.magic=LV_IMAGE_HEADER_MAGIC, .cf=cf, .w=w, .h=h, .stride=stride},
                           .data_size=raw_size, .data=raw};
    lv_image_dsc_t compressed = plain;
    compressed.header.flags = LV_IMAGE_FLAGS_COMPRESSED;
    compressed.data = packed; compressed.data_size = packed_size;
    lv_image_decoder_args_t args = {.no_cache=true};
    size_t before = free_bytes();
    FILE *file=fopen("compressed.bin","wb"); assert(file != NULL);
    assert(fwrite(&compressed.header,sizeof(compressed.header),1,file)==1);
    assert(fwrite(packed,packed_size,1,file)==1); assert(fclose(file)==0);
    for(int repeat=0; repeat<6; ++repeat) {
        lv_image_decoder_dsc_t a = {0}, b = {0};
        assert(lv_image_decoder_open(&a, &plain, &args) == LV_RESULT_OK);
        assert(lv_image_decoder_open(&b, repeat%2 ? (const void *)"S:compressed.bin" : &compressed, &args) == LV_RESULT_OK);
        assert(a.decoded == NULL && b.decoded == NULL); /* No full ARGB frame. */
        for(int x=0; x<9; ++x) {
            const lv_area_t full = {.x1=x, .y1=2, .x2=w-2, .y2=h-1};
            lv_area_t area_a = {.y1=LV_COORD_MIN}, area_b = {.y1=LV_COORD_MIN};
            for(int y=full.y1; y<=full.y2; ++y) {
                assert(lv_image_decoder_get_area(&a, &full, &area_a) == LV_RESULT_OK);
                assert(lv_image_decoder_get_area(&b, &full, &area_b) == LV_RESULT_OK);
                assert(area_b.y1 == y && area_b.y2 == y);
                assert(b.decoded->header.h == 1);
                assert(memcmp(a.decoded->data,b.decoded->data,(full.x2-x+1)*4)==0);
            }
            assert(lv_image_decoder_get_area(&b, &full, &area_b) == LV_RESULT_INVALID);
        }
        lv_image_decoder_close(&a); lv_image_decoder_close(&b);
        assert(free_bytes() == before);
    }
    check_render(&plain,raw); check_render(&compressed,raw);
    before = free_bytes();
    /* Fail the full transformed ARGB allocation after successful decompression. */
    lv_draw_buf_handlers_t *full_handlers = lv_draw_buf_get_image_handlers();
    map_allocator = full_handlers->buf_malloc_cb;
    full_handlers->buf_malloc_cb = deny_argb;
    lv_image_decoder_args_t full_args = {.no_cache=true,.require_full=true};
    lv_image_decoder_dsc_t full_dsc = {0};
    assert(lv_image_decoder_open(&full_dsc,&compressed,&full_args) == LV_RESULT_INVALID);
    full_handlers->buf_malloc_cb = map_allocator;
    assert(free_bytes() == before);
    /* Reject missing headers, truncated streams, declared short output and
     * allocator exhaustion without leaking either the decoder or draw map. */
    uint8_t corrupt[8192]; assert(packed_size < sizeof(corrupt));
    for(int mode=0;mode<5;++mode) {
        memcpy(corrupt,packed,packed_size); compressed.data=corrupt;
        compressed.data_size=packed_size;
        lv_draw_buf_handlers_t *handlers = lv_draw_buf_get_image_handlers();
        lv_draw_buf_malloc_cb_t allocator = handlers->buf_malloc_cb;
        if(mode==0) compressed.data_size=11;
        if(mode==1) compressed.data_size--;
        if(mode==2) {uint32_t short_size=raw_size-1; memcpy(corrupt+8,&short_size,4);}
        if(mode==3) memset(corrupt+12,0,packed_size-12);
        if(mode==4) handlers->buf_malloc_cb=deny_map;
        lv_image_decoder_dsc_t dsc = {0};
        lv_result_t result = lv_image_decoder_open(&dsc,&compressed,&args);
        if(result == LV_RESULT_OK) lv_image_decoder_close(&dsc);
        assert(result == LV_RESULT_INVALID);
        handlers->buf_malloc_cb=allocator;
        assert(free_bytes() == before); assert(lv_mem_test()==LV_RESULT_OK);
    }
}
int main(void) {
    lv_init(); lv_image_cache_resize(0,true);
    display=lv_display_create(SCREEN_W,SCREEN_H);
    lv_display_set_color_format(display,LV_COLOR_FORMAT_ARGB8888);
    lv_display_set_buffers(display,display_rows,NULL,sizeof(display_rows),LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(display,flush);
    lv_obj_set_style_bg_color(lv_screen_active(),lv_color_hex(0x123456),0);
CASES
    lv_display_delete(display); lv_deinit(); return 0;
}
'''.replace('CASES', '\n'.join(cases))
            (work / 'test.c').write_text(source)
            (work / 'CMakeLists.txt').write_text('''cmake_minimum_required(VERSION 3.16)
project(indexed_regression C CXX)
set(CONFIG_LV_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(CONFIG_LV_BUILD_DEMOS OFF CACHE BOOL "" FORCE)
set(CONFIG_LV_USE_THORVG_INTERNAL OFF CACHE BOOL "" FORCE)
set(LV_BUILD_CONF_PATH "${CMAKE_CURRENT_SOURCE_DIR}/lv_conf.h" CACHE PATH "" FORCE)
add_subdirectory(lvgl)
add_executable(check_indexed test.c)
target_link_libraries(check_indexed PRIVATE lvgl m)
''')
            with (work / 'build.log').open('w+') as log:
                try:
                    subprocess.run(['cmake', '-S', str(work), '-B', str(work / 'build'),
                                    '-DCMAKE_BUILD_TYPE=Debug', '-DCMAKE_C_FLAGS=-fsanitize=address',
                                    '-DCMAKE_CXX_FLAGS=-fsanitize=address', '-DCMAKE_EXE_LINKER_FLAGS=-fsanitize=address'], stdout=log, stderr=log, check=True)
                    subprocess.run(['cmake', '--build', str(work / 'build'), '--target', 'check_indexed',
                                    '--parallel', '8'], stdout=log, stderr=log, check=True)
                    subprocess.run([str(work / 'build/check_indexed')], cwd=work, stdout=log, stderr=log, check=True)
                except subprocess.CalledProcessError:
                    log.seek(0)
                    self.fail(log.read()[-12000:])


if __name__ == '__main__':
    unittest.main()
