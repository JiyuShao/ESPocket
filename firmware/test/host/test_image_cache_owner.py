"""Run real LVGL/GUI cache ownership with stripe rendering and allocation faults.

The display, heap and PNG codec are host boundaries. No GUI/cache/decoder
lifecycle method is replaced. This does not certify PSRAM or physical timing.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SUPPORT = Path(__file__).parent / 'support/image_cache'


def exercise(root, work, lvgl_manifest=None, gui_manifest=None):
    sys.path.insert(0, str(root / 'scripts/firmware'))
    from prepare_patched_component import prepare
    lvgl = prepare(root / 'firmware/managed_components/lvgl__lvgl',
                   lvgl_manifest or root / 'firmware/patches/lvgl__lvgl/9.5.0/manifest.json',
                   work / 'lvgl')
    gui = prepare(root / 'firmware/managed_components/espressif__brookesia_gui_lvgl',
                  gui_manifest or root / 'firmware/patches/espressif__brookesia_gui_lvgl/0.8.5/manifest.json',
                  work / 'gui')
    decoder = prepare(root / 'firmware/managed_components/espressif__esp_lv_decoder',
                      root / 'firmware/patches/espressif__esp_lv_decoder/0.4.3/manifest.json',
                      work / 'decoder')
    for source in SUPPORT.iterdir():
        shutil.copyfile(source, work / source.name)
    source = (decoder / 'src/lvgl9/esp_lv_decoder.c').read_text()
    begin = source.rindex('static lv_result_t decoder_open(')
    end = source.index('static lv_result_t sp_open_session(', begin)
    (work / 'esp_decoder_open.inc').write_text(source[begin:end])
    begin = source.rindex('static void decoder_close(')
    end = source.index('static uint8_t * alloc_file(', begin)
    (work / 'esp_decoder_close.inc').write_text(source[begin:end])
    # Observation/fault injection is added only to the isolated test copy.
    source_path = lvgl / 'src/libs/bin_decoder/lv_bin_decoder.c'
    source = source_path.read_text()
    begin = source.rindex('static lv_result_t decompress_image(')
    brace = source.index('{', begin)
    source = source[:begin] + 'unsigned image_cache_test_decompressions;\n' + source[begin:brace+1] + '\n++image_cache_test_decompressions;' + source[brace+1:]
    source_path.write_text(source)
    source_path = lvgl / 'src/stdlib/lv_mem.c'
    source = source_path.read_text()
    begin = source.index('void * lv_malloc(size_t size)')
    hook = '''int image_cache_test_fail_at=-1, image_cache_test_allocation_count=0;
size_t image_cache_test_allocation_sizes[64];
static bool fail_allocation(size_t size) {
    if(image_cache_test_fail_at == -1) return false;
    int call=image_cache_test_allocation_count++;
    if(call<64) image_cache_test_allocation_sizes[call]=size;
    return call==image_cache_test_fail_at;
}
'''
    source = source[:begin] + hook + source[begin:]
    source = source.replace('    void * alloc = lv_malloc_core(size);',
                            '    if(fail_allocation(size)) return NULL;\n    void * alloc = lv_malloc_core(size);')
    source_path.write_text(source)
    (work / 'lv_conf.h').write_text('''#define LV_CONF_H
#define LV_USE_RLE 1
#define LV_BIN_DECODER_RAM_LOAD 0
#define LV_USE_STDLIB_MALLOC LV_STDLIB_CLIB
#define LV_USE_ASSERT_MALLOC 0
#define LV_CACHE_DEF_SIZE 0
#define LV_IMAGE_HEADER_CACHE_DEF_CNT 0
''')
    (work / 'CMakeLists.txt').write_text('''cmake_minimum_required(VERSION 3.16)
project(image_cache_owner C CXX)
set(CONFIG_LV_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(CONFIG_LV_BUILD_DEMOS OFF CACHE BOOL "" FORCE)
set(CONFIG_LV_USE_THORVG_INTERNAL OFF CACHE BOOL "" FORCE)
set(LV_BUILD_CONF_PATH "${CMAKE_CURRENT_SOURCE_DIR}/lv_conf.h" CACHE PATH "" FORCE)
add_subdirectory(lvgl)
foreach(case draw lifetime png_lifetime oom binding)
    add_executable(${case} ${case}.c owner.cpp gui/src/image_decoding.cpp)
    set_property(TARGET ${case} PROPERTY CXX_STANDARD 23)
    target_include_directories(${case} PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/gui/include"
        "${CMAKE_CURRENT_SOURCE_DIR}/lvgl" "${ESPOCKET_ASSETS}")
    target_link_libraries(${case} PRIVATE lvgl m)
endforeach()
''')
    binaries = ['draw', 'lifetime', 'png_lifetime', 'oom', 'binding']
    outputs = {}
    with (work / 'build.log').open('w+') as log:
        try:
            subprocess.run(['cmake', '-S', str(work), '-B', str(work / 'build'),
                            '-DCMAKE_BUILD_TYPE=Debug',
                            '-DESPOCKET_ASSETS=' + str(root / 'firmware/components/shell_circular/src/generated'),
                            '-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer',
                            '-DCMAKE_CXX_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer',
                            '-DCMAKE_EXE_LINKER_FLAGS=-fsanitize=address,undefined'],
                           stdout=log, stderr=log, check=True, timeout=60)
            subprocess.run(['cmake', '--build', str(work / 'build'), '--parallel', '8'],
                           stdout=log, stderr=log, check=True, timeout=180)
            for case in binaries:
                result = subprocess.run([str(work / 'build' / case)], cwd=work,
                                        capture_output=True, text=True, timeout=10)
                log.write(result.stdout + result.stderr)
                if result.returncode:
                    raise AssertionError(f'{case}: exit={result.returncode}\n{result.stdout}{result.stderr}')
                outputs[case] = result.stdout
        except (subprocess.SubprocessError, AssertionError):
            log.flush()
            log.seek(0)
            raise AssertionError(log.read()[-16000:])
    return outputs


class ImageCacheOwnerTest(unittest.TestCase):
    def test_real_cache_budget_rendering_pins_arguments_and_allocation_failure(self):
        with tempfile.TemporaryDirectory(prefix='espocket-image-cache-owner-') as directory:
            outputs = exercise(ROOT, Path(directory))
            self.assertIn('decompressions=1', outputs['draw'])
            self.assertIn('frame=1 decompressions=0', outputs['draw'])
            self.assertIn('pixel_parity=1', outputs['draw'])
            self.assertIn('PASS all lifecycle checks', outputs['lifetime'])
            self.assertIn('row allocation fail-once ordinal=1', outputs['oom'])
            self.assertIn('PASS custom decoder', outputs['binding'])


if __name__ == '__main__':
    unittest.main()
