#pragma once
#include "espocket/companion.hpp"
#include "espocket/watch_face.hpp"
#include "brookesia/system_core.hpp"
namespace espocket {
WatchFaceDescriptor companion_face_descriptor();
esp_brookesia::system::core::AppGuiResources companion_resources();
} // namespace espocket
