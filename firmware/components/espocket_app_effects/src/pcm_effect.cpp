#include "espocket/pcm_effect.hpp"
#include "brookesia/service_helper/media/audio.hpp"
#include "esp_timer.h"
#include <algorithm>

namespace espocket {
namespace {
using Decoder = esp_brookesia::service::AudioDecoder;
using Playback = esp_brookesia::service::helper::AudioPlayback;
}
bool PcmEffect::play(std::span<const int16_t> pcm)
{
    poll();
    try {
        if (source_ || pcm.empty() || pcm.size() > 48'000 || !Playback::is_available()) return false;
        // Playback owns persisted mute/volume and may have stopped after Settings closed.
        playback_binding_ = esp_brookesia::service::ServiceManager::get_instance().bind("AudioPlayback");
        if (!playback_binding_.is_valid() || !Playback::is_running()) { close(); return false; }
        const auto muted = Playback::call_function_sync<bool>(Playback::FunctionId::GetMute,
            esp_brookesia::service::helper::Timeout(20));
        if (!muted || *muted) { close(); return false; }
        binding_ = esp_brookesia::service::ServiceManager::get_instance().bind("AudioDecoder0");
        auto *decoder = Decoder::get_instance(0);
        if (!binding_.is_valid() || !decoder) { close(); return false; }
        const auto outputs = decoder->get_outputs();
        const auto output = std::find_if(outputs.begin(), outputs.end(), [](const auto &out) { return out.role == "speaker"; });
        if (output == outputs.end()) { close(); return false; }
        output_ = output->name;
        auto source = decoder->register_source({.name = name_, .role = "effect", .preferred_outputs = {output_}, .priority = -100});
        if (!source) { close(); return false; }
        source_ = *source;
        if (!decoder->request_output(*source_, output_) || !decoder->set_active_source(output_, name_)) {
            close(); return false;
        }
        esp_brookesia::service::AudioStreamConfig config;
        config.general = {.channels = 1, .sample_bits = 16, .sample_rate = 16000, .frame_duration = 20};
        // One bounded queue item borrows Flash; this does not allocate a PCM copy.
        config.queue_size_bytes = pcm.size_bytes();
        if (!decoder->open_stream(*source_, output_, config)) { close(); return false; }
        released_ = std::make_shared<std::atomic<int64_t>>(0);
        started_ = esp_timer_get_time();
        duration_ = static_cast<int64_t>(pcm.size()) * 1'000'000 / 16000;
        auto result = decoder->write_stream_borrowed(*source_, output_,
            esp_brookesia::service::RawBuffer(pcm.data(), pcm.size_bytes()),
            [released = released_](auto result) {
                released->store(result == esp_brookesia::service::AudioWriteResult::Written ?
                    std::max<int64_t>(1, esp_timer_get_time()) : -1, std::memory_order_release);
            }, 0);
        if (result != esp_brookesia::service::AudioWriteResult::Written) { close(); return false; }
        return true;
    } catch (...) { close(); return false; }
}
void PcmEffect::poll()
{
    if (!source_) return;
    auto *decoder = Decoder::get_instance(0);
    if (!decoder || !binding_.is_valid()) { close(); return; }
    const auto active = decoder->get_active_source(output_);
    const auto released = released_ ? released_->load(std::memory_order_acquire) : -1;
    const auto now = esp_timer_get_time();
    if (!active || *active != name_ || released < 0 || now - started_ > duration_ + 1'000'000 ||
        (released > 0 && now >= std::max(started_ + duration_, released) + 100'000)) close();
}
void PcmEffect::close()
{
    auto *decoder = Decoder::get_instance(0);
    if (source_ && binding_.is_valid() && decoder) {
        (void)decoder->close_stream(*source_, output_);
        (void)decoder->release_output(*source_, output_);
        (void)decoder->unregister_source(*source_);
    }
    source_.reset(); released_.reset(); output_.clear(); binding_.release();
    playback_binding_.release();
}
}
