#pragma once
#include <atomic>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <utility>
#include "brookesia/service_audio/service_audio.hpp"
#include "brookesia/service_manager/service/manager.hpp"
namespace espocket {
// The input must live in immutable program storage for the entire firmware lifetime.
// One <=3s mono 16kHz clip; no PCM heap copy and no worker owned by the caller.
class PcmEffect {
public:
    explicit PcmEffect(std::string name) : name_(std::move(name)) {}
    ~PcmEffect() { close(); }
    PcmEffect(const PcmEffect &) = delete;
    PcmEffect &operator=(const PcmEffect &) = delete;
    bool play(std::span<const int16_t> flash_pcm);
    void poll();
    void close();
private:
    std::string name_, output_;
    esp_brookesia::service::ServiceBinding binding_;
    esp_brookesia::service::ServiceBinding playback_binding_;
    std::optional<uint32_t> source_;
    std::shared_ptr<std::atomic<int64_t>> released_;
    int64_t started_ = 0, duration_ = 0;
};
}
