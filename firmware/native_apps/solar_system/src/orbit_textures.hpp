#pragma once
#include "espocket/orbit_renderer.hpp"
#include <span>
namespace espocket::orbit {
constexpr size_t texture_pixels = 512 * 256;
bool load_texture(Kind, std::span<uint16_t>) noexcept;
namespace detail {
bool inflate_texture(std::span<const uint8_t>, std::span<uint16_t>) noexcept;
}
}
