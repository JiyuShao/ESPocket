"""Settings BLE requests must reactivate the shared, explicitly paused Owner."""
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1]/'src/system_settings.cpp'


class SettingsBleResumeTest(unittest.TestCase):
    def test_production_pair_and_select_reactivate_after_disconnect(self):
        text=SOURCE.read_text()
        pair=text[text.index('    bridge.ble_pair ='):text.index('    bridge.ble_disconnect =')]
        select=text[text.index('    bridge.ble_select_peer ='):text.index('    bridge.ble_forget_peer =')]
        harness=r'''
#include <cassert>
#include <atomic>
#include <cstdint>
#include <expected>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
namespace hid { enum class Phase { idle, paused, pairing, advertising }; const char *error_name(int){return "io";} }
struct Endpoint {
    hid::Phase phase=hid::Phase::paused; bool fail=false;uint64_t cancelled=0;
    struct Snapshot {hid::Phase phase;};
    Snapshot snapshot() {return {phase};}
    std::expected<void,int> start() {return {};}
    std::expected<void,int> resume() {if(fail)return std::unexpected(1);phase=hid::Phase::idle;return {};}
    std::expected<void,int> pair() {if(phase!=hid::Phase::paused)phase=hid::Phase::pairing;return {};}
    std::expected<void,int> select_peer(std::string) {if(phase!=hid::Phase::paused)phase=hid::Phase::advertising;return {};}
};
namespace hid::detail {
struct SettingsPairingAccess {
 static std::expected<void,int> cancel(Endpoint &e,uint64_t token){e.cancelled=token;return {};}
 static std::expected<uint64_t,int> request(Endpoint &e,const std::string &identity={},bool select=false){
  if(e.fail)return std::unexpected(1);
  e.phase=select?hid::Phase::advertising:hid::Phase::pairing;
  return identity.empty()?7:8;
 }
};
}
struct Bridge {
    std::function<std::expected<void,std::string>()> ble_pair,ble_pairing_cancel;
    std::function<std::expected<void,std::string>(std::string)> ble_select_peer;
};
struct System {
    std::shared_ptr<Endpoint> ble_endpoint_=std::make_shared<Endpoint>();
    std::mutex product_settings_mutex_;std::string ble_selected_peer_;
    Bridge make_bridge() { Bridge bridge;auto pairing_token=std::make_shared<std::atomic<uint64_t>>(0);
'''+pair+select+r'''
        return bridge;
    }
};
int main() {
    System system; auto b=system.make_bridge();
    assert(b.ble_pair());
    assert(system.ble_endpoint_->phase==hid::Phase::pairing && "Pair must reactivate a paused BLE Owner");
    system.ble_endpoint_->phase=hid::Phase::paused;
    assert(b.ble_select_peer("known-peer"));
    assert(system.ble_endpoint_->phase==hid::Phase::advertising && system.ble_selected_peer_=="known-peer");
    assert(b.ble_pairing_cancel());assert(system.ble_endpoint_->cancelled==8);
    system.ble_endpoint_->phase=hid::Phase::paused;system.ble_endpoint_->fail=true;
    assert(!b.ble_pair());assert(!b.ble_select_peer("unsaved"));
    assert(system.ble_selected_peer_=="known-peer");
}
'''
        with tempfile.TemporaryDirectory(prefix='espocket-settings-ble-') as d:
            p=Path(d);(p/'test.cpp').write_text(harness)
            subprocess.run(['clang++','-std=c++23',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
            subprocess.run([str(p/'test')],check=True)
