// NASA maps are generated losslessly from the locked source. See ../NOTICE.
#include "orbit_textures.hpp"
#include "orbit_texture_data.hpp"
#include <bit>
#ifdef ESP_PLATFORM
#include "esp_heap_caps.h"
#include "miniz.h"
#else
#include <zlib.h>
#endif
namespace espocket::orbit {
bool detail::inflate_texture(std::span<const uint8_t> compressed, std::span<uint16_t> output) noexcept
{
    static_assert(std::endian::native == std::endian::little);
    if (compressed.empty() || output.size() != texture_pixels) return false;
    auto *bytes = reinterpret_cast<uint8_t *>(output.data());
#ifdef ESP_PLATFORM
    // The ROM decompressor contains large Huffman tables. Keep them off the
    // 6 KiB worker stack and release them before any frame is rendered.
    auto *state = static_cast<tinfl_decompressor *>(heap_caps_malloc(
        sizeof(tinfl_decompressor), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (!state) return false;
    tinfl_init(state);
    size_t consumed = compressed.size(), produced = output.size_bytes();
    const auto status = tinfl_decompress(state, compressed.data(), &consumed,
        bytes, bytes, &produced, TINFL_FLAG_PARSE_ZLIB_HEADER | TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF);
    heap_caps_free(state);
    return status == TINFL_STATUS_DONE && consumed == compressed.size() && produced == output.size_bytes();
#else
    // Host rendering uses the same complete-stream, exact-length contract.
    uLong consumed = compressed.size();
    uLongf produced = output.size_bytes();
    const int status = uncompress2(bytes, &produced, compressed.data(), &consumed);
    return status == Z_OK && consumed == compressed.size() && produced == output.size_bytes();
#endif
}
bool load_texture(Kind kind, std::span<uint16_t> output) noexcept
{
    return detail::inflate_texture(detail::packed_texture(kind), output);
}
}
