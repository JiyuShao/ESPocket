"""Probe original PNG bytes and the actual Product font selection/raster scale."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import zlib


def verify_png(path, expected_hash):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected_hash
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    compressed, position = b'', 8
    while position < len(data):
        size = struct.unpack('>I', data[position:position+4])[0]
        kind, chunk = data[position+4:position+8], data[position+8:position+8+size]
        assert zlib.crc32(kind + chunk) == struct.unpack('>I', data[position+8+size:position+12+size])[0]
        if kind == b'IHDR':
            width, height, depth, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', chunk)
            assert (width, height, depth, color, compression, filtering, interlace) == (30, 30, 8, 6, 0, 0, 0)
        if kind == b'IDAT':
            compressed += chunk
        position += size + 12
    raw = zlib.decompress(compressed)
    stride, previous, pixels = width * 4, bytearray(width * 4), []
    assert len(raw) == (stride + 1) * height
    for y in range(height):
        mode = raw[y*(stride+1)]
        row = bytearray(raw[y*(stride+1)+1:(y+1)*(stride+1)])
        assert mode in range(5)
        for x in range(stride):
            left, above, upper_left = row[x-4] if x >= 4 else 0, previous[x], previous[x-4] if x >= 4 else 0
            estimate = left + above - upper_left
            distances = (abs(estimate-left), abs(estimate-above), abs(estimate-upper_left))
            paeth = (left, above, upper_left)[distances.index(min(distances))]
            row[x] = (row[x] + (0, left, above, (left+above)//2, paeth)[mode]) & 255
        pixels.extend(tuple(row[x:x+4]) for x in range(0, stride, 4))
        previous = row
    assert any(r != g or g != b for r, g, b, a in pixels if a)
    assert any(a == 0 for r, g, b, a in pixels)
    print(f'PNG decoded byte-exact original {path.name}: {width}x{height} colored RGBA', flush=True)


def verify_temperature_font(root, components, output, font_id, font_size):
    sys.path.insert(0, str(root / 'firmware/test/host'))
    import test_product_fonts as fixture
    output.mkdir()
    shims = output / 'shims'
    for name, text in {'lvgl.h': fixture.LVGL, 'esp_lv_adapter.h': fixture.ADAPTER,
                       'brookesia/gui_lvgl/backend.hpp': fixture.BACKEND}.items():
        path = shims / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    runtime = (components/'espressif__brookesia_gui_interface/src/runtime_style.cpp').read_text()
    start = runtime.index('ResolvedStyle Runtime::Impl::resolve_style(')
    end = runtime.index('std::shared_ptr<const ResolvedStyle>', start)
    selection = (components/'espressif__brookesia_gui_lvgl/src/style_font.cpp').read_text()
    first = selection.index('const NativeFontVariant *select_native_font_variant(')
    last = selection.index('std::vector<ImageFontSize>', first)
    harness = fixture.HARNESS.replace('__RESOLVE_STYLE__', runtime[start:end])
    harness = harness[:harness.index('int main() {')]
    harness += '\nnamespace esp_brookesia::gui {\n' + selection[first:last] + '\n}\n'
    harness += '''
int main() {
 using namespace esp_brookesia::gui;
 auto product = ProductFonts::create(); assert(product); auto fonts = std::move(*product);
 auto backend = std::make_unique<Backend>(); assert(fonts->register_with(*backend));
 Runtime::Impl runtime; runtime.global_fonts = backend->resources;
 for (const auto &language : {"en", "zh_CN"}) {
  TreeRecord tree; tree.environment.language = language;
  Node temperature; temperature.style.font = FONT_ID; temperature.style.font_size = FONT_SIZE;
  auto resolved = runtime.resolve_style(tree, temperature);
  auto *variant = select_native_font_variant(resolved.resolved_font, *resolved.style.font_size);
  assert(variant && variant->native_size == FONT_SIZE);
  auto *native = reinterpret_cast<const lv_font_t *>(variant->native_src);
  assert(native->size == FONT_SIZE && !native->fallback);
 }
 backend.reset(); fonts.reset();
}
'''.replace('FONT_ID', json.dumps(font_id)).replace('FONT_SIZE', str(font_size))
    (output/'owner.cpp').write_text(harness)
    (output/'font.S').write_text('.data\n.globl _binary_espocket_cjk_otf_start\n.globl _binary_espocket_cjk_otf_end\n_binary_espocket_cjk_otf_start:\n.byte 1,2,3,4\n_binary_espocket_cjk_otf_end:\n')
    command = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-O2', '-DBOOST_NO_USER_CONFIG']
    for include in (shims, root/'firmware/components/espocket_system/src',
                    components/'espressif__brookesia_gui_interface/include',
                    components/'espressif__brookesia_lib_utils/include', components/'espressif__esp-boost/src'):
        command += ['-I', str(include)]
    subprocess.run(command + [str(root/'firmware/components/espocket_system/src/product_fonts.cpp'),
                   str(output/'owner.cpp'), str(output/'font.S'), '-o', str(output/'owner')], check=True, timeout=90)
    subprocess.run([str(output/'owner')], check=True, timeout=15)
    # Same STB implementation and em-to-pixel scale as the actual LVGL TinyTTF owner.
    raster = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define STB_TRUETYPE_IMPLEMENTATION
#include "stb_truetype_htcw.h"
int main(int argc, char **argv) {
 assert(argc == 2); auto *file = std::fopen(argv[1], "rb"); assert(file);
 std::fseek(file, 0, SEEK_END); auto size = std::ftell(file); std::rewind(file);
 std::vector<unsigned char> data(size); assert(std::fread(data.data(), 1, size, file) == size); std::fclose(file);
 stbtt_fontinfo font{}; assert(stbtt_InitFont(&font, data.data(), 0));
 for (int cp : {48,49,50,51,52,53,54,55,56,57,45,0xb0}) {
  assert(stbtt_FindGlyphIndex(&font, cp) != 0);
  int w48=0,h48=0,w32=0,h32=0;
  auto *a = stbtt_GetCodepointBitmap(&font, 0, stbtt_ScaleForMappingEmToPixels(&font, 48), cp, &w48, &h48, nullptr, nullptr);
  auto *b = stbtt_GetCodepointBitmap(&font, 0, stbtt_ScaleForMappingEmToPixels(&font, 32), cp, &w32, &h32, nullptr, nullptr);
  assert(a && b && w48 > w32 && h48 >= h32 && h48 > 0);
  std::printf("Product zh_CN U+%04X em48=%dx%d em32=%dx%d\n", cp, w48,h48,w32,h32);
  stbtt_FreeBitmap(a, nullptr); stbtt_FreeBitmap(b, nullptr);
 }
}
'''
    (output/'glyph.cpp').write_text(raster)
    subprocess.run([os.environ.get('CXX','clang++'), '-std=c++23', '-O2', '-I',
                    str(components/'lvgl__lvgl/src/libs/tiny_ttf'), str(output/'glyph.cpp'),
                    '-o', str(output/'glyph')], check=True, timeout=90)
    subprocess.run([str(output/'glyph'), str(root/'firmware/components/espocket_system/resources/fonts/espocket_cjk.otf')],
                   check=True, timeout=15)
    print('Product owner + real style/font selection chose zh_CN native48; embedded font rasterized at actual TinyTTF em48 scale.', flush=True)
