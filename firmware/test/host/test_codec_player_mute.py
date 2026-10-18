"""Exercise the production codec open path across externally changed PA state."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare


class CodecPlayerMuteTest(unittest.TestCase):
    def test_open_restores_pa_target_after_codec_reenables_amplifier(self):
        with tempfile.TemporaryDirectory(prefix='espocket-codec-mute-') as temporary:
            directory = Path(temporary)
            component = 'espressif__brookesia_hal_adaptor'
            patched = prepare(ROOT / 'firmware/managed_components' / component,
                              ROOT / 'firmware/patches' / component / '0.8.4/manifest.json', directory / 'hal')
            text = (patched / 'src/audio/codec_player_impl.cpp').read_text()
            methods = text[text.index('bool AudioCodecPlayerImpl::open('):text.index('bool AudioCodecPlayerImpl::set_volume(')]
            methods += text[text.index('bool AudioCodecPlayerImpl::set_volume_internal('):text.rindex('} // namespace')]
            code = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <mutex>
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS()
#define BROOKESIA_LOGD(...)
#define BROOKESIA_LOGW(...)
#define BROOKESIA_LOGI(...)
#define BROOKESIA_LOGE(...)
#define BROOKESIA_CHECK_FALSE_RETURN(expr,result,...) if (!(expr)) return result
#define BROOKESIA_CHECK_FALSE_EXECUTE(expr,unused,action) if (!(expr)) action
#define BROOKESIA_CHECK_ESP_ERR_RETURN(expr,result,...) if ((expr)!=0) return result
namespace boost {using mutex=std::mutex; template<class T> using lock_guard=std::lock_guard<T>;}
namespace audio {struct CodecPlayerIface {struct Config {int bits=16,channels=1,sample_rate=16000;};};}
struct esp_codec_dev_sample_info_t {int bits_per_sample,channel,sample_rate;};
constexpr int ESP_CODEC_DEV_OK=0; constexpr uint8_t VOLUME_MIN=0,VOLUME_MAX=100;
bool actual_pa=false, fail_gpio=false; int hw_volume=0,open_calls=0,close_calls=0,gpio_calls=0;
void* get_codec_handle(void* p){return p;}
struct GPIO {int gpio_num=1;} gpio;
GPIO* get_gpio_handle(void*){return &gpio;}
int esp_codec_dev_open(void*,esp_codec_dev_sample_info_t*){actual_pa=true;++open_calls;return 0;}
int esp_codec_dev_close(void*){actual_pa=false;++close_calls;return 0;}
int esp_codec_dev_set_out_vol(void*,int v){hw_volume=v;return 0;}
int gpio_set_level(int,bool on){++gpio_calls;if(fail_gpio)return -1;actual_pa=on;return 0;}
struct AudioCodecPlayerImpl {
    std::mutex mutex_;void* codec_handles_=this;void* pa_control_handle_=this;
    bool is_codec_opened_=false,pa_control_active_level_=true,is_pa_on_=false;uint8_t volume_=30;
    bool is_codec_valid_internal(){return codec_handles_;}
    bool is_codec_opened_internal(){return is_codec_opened_;}
    bool is_pa_control_valid_internal(){return pa_control_handle_;}
    bool open(const audio::CodecPlayerIface::Config&);void close();
    bool set_volume_internal(uint8_t,bool);bool set_pa_on_off_internal(bool,bool);
};
''' + methods + r'''
int main(){
    AudioCodecPlayerImpl player;
    assert(player.open({}));assert(!actual_pa);assert(hw_volume==30);
    player.close();assert(!actual_pa);
    assert(player.open({}));assert(!actual_pa);
    player.close();player.is_pa_on_=true;
    assert(player.open({}));assert(actual_pa);
    player.close();player.is_pa_on_=false;
    fail_gpio=true;assert(!player.open({}));assert(!player.is_codec_opened_);assert(!actual_pa);
    fail_gpio=false;assert(player.open({}));assert(!actual_pa);
    player.close();player.pa_control_handle_=nullptr;
    const int writes=gpio_calls;assert(player.open({}));assert(gpio_calls==writes);
}
'''
            cpp = directory / 'test.cpp'
            binary = directory / 'test'
            cpp.write_text(code)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread', str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=3)


if __name__ == '__main__':
    unittest.main()
