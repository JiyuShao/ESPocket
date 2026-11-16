"""Real codec construction must keep PA closed until the Audio Owner applies controls."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare


class CodecPlayerInitialMuteTest(unittest.TestCase):
    def test_constructor_never_enables_pa_before_owner_controls(self):
        with tempfile.TemporaryDirectory(prefix='espocket-codec-initial-mute-') as temporary:
            directory = Path(temporary)
            component = 'espressif__brookesia_hal_adaptor'
            patched = prepare(ROOT / 'firmware/managed_components' / component,
                              ROOT / 'firmware/patches' / component / '0.8.4/manifest.json', directory / 'hal')
            text = (patched / 'src/audio/codec_player_impl.cpp').read_text()
            constructor = text[text.index('AudioCodecPlayerImpl::AudioCodecPlayerImpl()'):text.index('AudioCodecPlayerImpl::~AudioCodecPlayerImpl()')]
            setup = text[text.index('bool AudioCodecPlayerImpl::setup_pa_control()'):text.index('bool AudioCodecPlayerImpl::set_volume_internal(')]
            controls = text[text.index('bool AudioCodecPlayerImpl::set_pa_on_off_internal('):text.rindex('} // namespace')]
            constants = '\n'.join(re.findall(r'constexpr (?:uint8_t VOLUME_DEFAULT|bool PA_CONTROL_STATE_DEFAULT) = [^;]+;', text))
            code = r'''
#include <cassert>
#include <cstdint>
#include <mutex>
#include <vector>
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS()
#define BROOKESIA_LOGW(...)
#define BROOKESIA_LOGD(...)
#define BROOKESIA_LOGI(...)
#define BROOKESIA_CHECK_FALSE_EXIT(value,...) if (!(value)) return
#define BROOKESIA_CHECK_FALSE_RETURN(value,result,...) if (!(value)) return result
#define BROOKESIA_CHECK_ESP_ERR_RETURN(value,result,...) if ((value)!=0) return result
#define BROOKESIA_CHECK_NULL_RETURN(value,result,...) if (!(value)) return result
namespace boost {using mutex=std::mutex;template<class T>using lock_guard=std::lock_guard<T>;}
namespace audio {struct CodecPlayerIface {};}
constexpr const char *ESP_BOARD_PERIPH_NAME_GPIO_PA_CONTROL="pa", *ESP_BOARD_DEVICE_NAME_AUDIO_DAC="dac";
struct GPIO {int gpio_num=1;} gpio;
struct dev_audio_codec_config_t {struct {bool active_level=true;} pa_cfg;} config;
bool pa_present=true;std::vector<bool> writes;
bool esp_board_manager_check_name(const char*) {return pa_present;}
int esp_board_manager_get_periph_handle(const char*,void **out) {*out=&gpio;return 0;}
int esp_board_manager_get_device_config(const char*,void **out) {*out=&config;return 0;}
GPIO *get_gpio_handle(void *p){return static_cast<GPIO*>(p);}
int gpio_set_level(int,bool level){writes.push_back(level==config.pa_cfg.active_level);return 0;}
struct AudioCodecPlayerImpl:audio::CodecPlayerIface {
    std::mutex mutex_;uint8_t volume_=0;void *pa_control_handle_=nullptr;
    bool pa_control_active_level_=true,is_pa_on_=false;
    AudioCodecPlayerImpl();bool setup_codec(){return true;}bool setup_pa_control();
    bool is_pa_control_valid_internal(){return pa_control_handle_;}
    bool set_pa_on_off_internal(bool,bool);
};
''' + constants + '\n' + constructor + setup + controls + r'''
int main(){
    AudioCodecPlayerImpl muted;
    assert((writes==std::vector<bool>{false}) && "constructor enabled PA before persisted mute could load");
    assert(!muted.is_pa_on_);
    // Only the real Audio Owner's explicit unmuted target may enable PA.
    assert(muted.set_pa_on_off_internal(true,false));assert(writes.back());
    assert(muted.set_pa_on_off_internal(false,false));assert(!writes.back());
    writes.clear();config.pa_cfg.active_level=false;
    AudioCodecPlayerImpl inverted;
    assert((writes==std::vector<bool>{false}));assert(!inverted.is_pa_on_);
    writes.clear();pa_present=false;
    AudioCodecPlayerImpl absent;assert(writes.empty());
}
'''
            cpp = directory / 'test.cpp';cpp.write_text(code)
            binary = directory / 'test'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread', str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=3)


if __name__ == '__main__':
    unittest.main()
