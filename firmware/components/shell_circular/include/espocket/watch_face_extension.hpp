#pragma once

#include "espocket/watch_face.hpp"
#include "espocket/shell_gesture.hpp"
#include "brookesia/system_core.hpp"

#include <cstdint>
#include <memory>
#include <vector>

namespace espocket {

inline constexpr unsigned WATCH_FACE_EXTENSION_API = 1;

enum class WatchFaceExtensionStatus { NotPresent, Active, Failed, Unloaded };

struct WatchFaceExtensionFrame {
    WatchFaceSnapshot snapshot;
    std::time_t utc = 0;
    int64_t now_us = 0;
    bool selected = false, visible = false, display_on = false;
    bool selecting = false, pointer_held = false;
    unsigned pressed_region = 0; // 1-based; zero means no region.
};

struct WatchFaceBinding {
    std::string node, key, value;
};

class WatchFaceExtensionHost {
public:
    virtual ~WatchFaceExtensionHost() = default;
    virtual std::expected<std::string, std::string> load(std::string_view key) = 0;
    virtual bool save(std::string_view key, std::string_view value) = 0;
    virtual bool play(std::span<const int16_t> immutable_pcm) = 0;
    virtual void service_audio(bool keep_open) = 0;
    virtual void notice(bool save_failed) = 0;
};

class WatchFaceExtension {
public:
    virtual ~WatchFaceExtension() = default;
    virtual void tick(WatchFaceExtensionHost &, const WatchFaceExtensionFrame &) = 0;
    virtual void display_changed(bool on, int64_t now_us) = 0;
    virtual void unload(WatchFaceExtensionHost &, int64_t) {}
    virtual void failed(WatchFaceExtensionHost &, std::string_view, int64_t) {}
    virtual std::vector<WatchFaceHitRegion> hit_regions() const = 0;
    virtual bool interact(WatchFaceExtensionHost &, unsigned region, int64_t now_us, std::time_t utc) = 0;
    virtual std::vector<WatchFaceBinding> bindings(const WatchFaceExtensionFrame &) const = 0;
};

struct WatchFaceExtensionProvider {
    WatchFaceDescriptor descriptor;
    std::string_view templates_json; // Array of viewTemplate assets.
    esp_brookesia::system::core::AppGuiResources (*resources)();
    std::unique_ptr<WatchFaceExtension> (*create)();
    bool provides_diagnostics = false;
};

// Supplied by the single explicitly composed module. No symbol is required by a standalone build.
WatchFaceExtensionProvider watch_face_extension_v1();

} // namespace espocket
