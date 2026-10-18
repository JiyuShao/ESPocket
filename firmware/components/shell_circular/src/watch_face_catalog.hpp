#pragma once

#include "espocket/watch_face.hpp"
#include "brookesia/system_core.hpp"

namespace espocket {
std::span<const WatchFaceDescriptor> watch_face_catalog();
esp_brookesia::system::core::AppGuiResources watch_face_resources();
std::string_view watch_face_templates();
} // namespace espocket
