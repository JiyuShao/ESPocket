"""Execute actual Playback startup/load/apply/stop with HAL and Storage boundaries."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare
from test_audio_output_reservation import method


class AudioStartupControlsTest(unittest.TestCase):
    def test_controls_apply_after_load_or_defaults_and_fail_closed(self):
        with tempfile.TemporaryDirectory(prefix='espocket-audio-startup-') as temporary:
            folder = Path(temporary)
            name = 'espressif__brookesia_service_audio'
            audio = prepare(ROOT / 'firmware/managed_components' / name,
                            ROOT / 'firmware/patches' / name / '0.8.2/manifest.json', folder / 'audio')
            lifecycle = (audio / 'src/audio_playback.cpp').read_text()
            controls = (audio / 'src/audio_playback_control.cpp').read_text()
            methods = ''.join(method(lifecycle, signature) for signature in ('bool AudioPlayback::on_start()', 'void AudioPlayback::on_stop()'))
            methods += ''.join(method(controls, signature) for signature in (
                'void AudioPlayback::initialize_control_default_state()',
                'void AudioPlayback::load_control_data_from_storage()',
                'bool AudioPlayback::ensure_player_iface()',
                'bool AudioPlayback::apply_control_state_to_hal()',
                'std::expected<void, std::string> AudioPlayback::function_set_mute('))
            prelude = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <expected>
#include <functional>
#include <memory>
#include <optional>
#include <queue>
#include <string>
#include <string_view>
#include <type_traits>
#include <vector>
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS()
#define BROOKESIA_LOGE(...)
#define BROOKESIA_LOGI(...)
#define BROOKESIA_LOGW(...)
#define BROOKESIA_LOGD(...)
#define BROOKESIA_CHECK_NULL_RETURN(v,r,...) if(!(v)) return r
#define BROOKESIA_CHECK_FALSE_RETURN(v,r,...) if(!(v)) return r
#define BROOKESIA_SERVICE_AUDIO_PLAYBACK_VOLUME_DEFAULT 30
#define BROOKESIA_SERVICE_AUDIO_PLAYBACK_DEFAULT_MUTE false
#define BROOKESIA_SERVICE_AUDIO_PLAYBACK_VOLUME_MIN 0
#define BROOKESIA_SERVICE_AUDIO_PLAYBACK_VOLUME_MAX 100
constexpr const char *KEY_VOLUME="Volume", *KEY_MUTE="Mute";
bool storage_available=true,key_mapping_ok=true,namespace_ok=true,fail_apply=false;
std::optional<bool> persisted_mute;std::optional<int32_t> persisted_volume;
struct StorageHelper {
 static bool is_available(){return storage_available;}
 template<class T>static std::expected<T,std::string>get_key_value(const std::string&,const std::string&){
  if constexpr(std::is_same_v<T,bool>){if(persisted_mute)return *persisted_mute;}
  else {if(persisted_volume)return *persisted_volume;}
  return std::unexpected("missing or failed storage read");
 }
};
std::expected<std::string,std::string>make_storage_namespace(std::string_view){if(!namespace_ok)return std::unexpected("namespace");return "audio";}
std::expected<std::string,std::string>make_storage_key(std::string_view key){if(!key_mapping_ok)return std::unexpected("key");return std::string(key);}
uint8_t map_percentage_to_hardware(uint8_t v,int,int){return v;}
enum class AudioPlayState{Idle};
std::vector<bool> pa_writes;bool actual_pa=false;int closes=0;
struct CodecHal {
 static constexpr const char*NAME="player";
 bool is_pa_on_off_supported(){return true;}
 bool set_volume(uint8_t){return !fail_apply;}
 bool set_pa_on_off(bool enabled){if(fail_apply)return false;actual_pa=enabled;pa_writes.push_back(enabled);return true;}
};
struct PlaybackHal {
 // This declared HAL boundary starts closed, proven separately using the real
 // codec constructor. No persisted mute is copied into this fake.
 PlaybackHal(){actual_pa=false;}
 static std::string get_default_instance_name(){return "playback";}
 bool open(std::function<void(AudioPlayState)>){return true;}
 void close(){++closes;actual_pa=false;}
};
template<class T>struct Handle {
 std::shared_ptr<T> p;T*get(){return p.get();}T*operator->(){return p.get();}
 explicit operator bool()const{return bool(p);}void reset(){p.reset();}
};
namespace hal {
 namespace audio {using PlaybackIface=PlaybackHal;using CodecPlayerIface=CodecHal;}
 bool has_interface(const char*){return true;}
 template<class T>Handle<T>acquire_interface(const std::string&){return {std::make_shared<T>()};}
 template<class T>Handle<T>acquire_first_interface(){return {std::make_shared<T>()};}
}
struct PlaybackRequest{};
struct AudioPlayback {
 Handle<PlaybackHal>playback_iface_;Handle<CodecHal>player_iface_;
 AudioPlayState play_state_=AudioPlayState::Idle;bool pause_requested_=false,is_processing_queue_=false,control_data_loaded_=false;
 uint8_t desired_volume_=0;bool desired_mute_=false;std::queue<PlaybackRequest>playback_queue_;
 struct Attributes{std::string name="AudioPlayback";}attributes;
 const Attributes&get_attributes(){return attributes;}
 void on_playback_event(AudioPlayState){}void clear_pending_interrupt_playback(){}
 void cancel_playlist_scheduled_task(){}void release_url_output_if_idle(){}
 bool publish_volume_changed(){return true;}bool publish_mute_changed(){return true;}
 void save_mute_data(){persisted_mute=desired_mute_;}
 bool on_start();void on_stop();void initialize_control_default_state();void load_control_data_from_storage();
 bool ensure_player_iface();bool apply_control_state_to_hal();std::expected<void,std::string>function_set_mute(bool);
};
'''
            main = r'''
int main(){
 AudioPlayback owner;
 // No backend and no keys must still apply the deliberate unmuted default;
 // a safe closed HAL default must not leave normal playback permanently muted.
 storage_available=false;assert(owner.on_start());assert(actual_pa);owner.on_stop();
 storage_available=true;persisted_mute.reset();persisted_volume.reset();
 assert(owner.on_start());assert(actual_pa);owner.on_stop();
 namespace_ok=false;assert(owner.on_start());assert(actual_pa);owner.on_stop();namespace_ok=true;
 key_mapping_ok=false;assert(owner.on_start());assert(actual_pa);owner.on_stop();key_mapping_ok=true;
#if BROOKESIA_SERVICE_AUDIO_PLAYBACK_ENABLE_AUTO_LOAD_DATA
 persisted_mute=true;persisted_volume=30;
 for(int i=0;i<4;++i){
  pa_writes.clear();assert(owner.on_start());assert(!actual_pa);
  assert(!pa_writes.empty());for(bool enabled:pa_writes)assert(!enabled);
  owner.on_stop();assert(!actual_pa&&!owner.playback_iface_&&!owner.player_iface_);
 }
 assert(owner.on_start());assert(!actual_pa);
 assert(owner.function_set_mute(false));assert(actual_pa);
 assert(owner.function_set_mute(true));assert(!actual_pa);owner.on_stop();
#else
 persisted_mute=true;assert(owner.on_start());assert(actual_pa);owner.on_stop();
#endif
 fail_apply=true;int before=closes;assert(!owner.on_start());
 assert(!actual_pa&&!owner.playback_iface_&&!owner.player_iface_&&closes==before+1);
}
'''
            source = folder / 'test.cpp';source.write_text(prelude + methods + main)
            for auto_load in (1, 0):
                binary = folder / f'test-{auto_load}'
                subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23',
                                f'-DBROOKESIA_SERVICE_AUDIO_PLAYBACK_ENABLE_AUTO_LOAD_DATA={auto_load}',
                                str(source), '-o', str(binary)], check=True)
                subprocess.run([str(binary)], check=True, timeout=3)


if __name__ == '__main__':
    unittest.main()
