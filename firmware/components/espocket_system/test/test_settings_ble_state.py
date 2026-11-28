"""Execute real System BLE read/forget callbacks; reads stay passive and failures preserve facts."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1]/'src/system_settings.cpp'


class SettingsBleStateTest(unittest.TestCase):
    def test_passive_owner_state_and_forget_ack_preserve_selection_until_receipt(self):
        text=SOURCE.read_text()
        read=text[text.index('    bridge.ble_state_read ='):text.index('    bridge.ble_pair =')]
        forget=text[text.index('    bridge.ble_forget_peer ='):text.index('    return bridge;',text.index('    bridge.ble_forget_peer ='))]
        harness=r'''
#include <algorithm>
#include <cassert>
#include <expected>
#include <functional>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <vector>
namespace hid {
enum class Phase {unavailable,starting,idle,pairing,advertising};
struct Peer {std::string identity;};
const char *error_name(int){return "io";}
}
std::string phase_name(hid::Phase p){return p==hid::Phase::pairing?"Pairing":"Idle";}
namespace esp_brookesia::app::settings {
struct ProductBlePeer {std::string identity;bool connected=false;};
struct ProductBleState {bool available=false,advertising=false,connected=false,ready=false;std::string phase,selected_peer;std::vector<ProductBlePeer> peers;};
}
struct Endpoint {
 struct Snapshot {hid::Phase phase=hid::Phase::unavailable;bool connected=false,ready=false;std::optional<hid::Peer> peer;std::vector<hid::Peer> peers;std::optional<int> error;};
 Snapshot state;int starts=0;bool fail=false;std::string queued_forget;
 Snapshot snapshot(){return state;}
 std::expected<void,int> start(){++starts;return {};}
 std::expected<void,int> forget(const std::string &p){if(fail)return std::unexpected(1);queued_forget=p;return {};}
};
struct Bridge {
 std::function<std::expected<esp_brookesia::app::settings::ProductBleState,std::string>()> ble_state_read;
 std::function<std::expected<void,std::string>(std::string)> ble_forget_peer;
};
struct System {
 std::shared_ptr<Endpoint> ble_endpoint_=std::make_shared<Endpoint>();
 std::mutex product_settings_mutex_;std::string ble_selected_peer_;
 Bridge make_bridge(){Bridge bridge;
'''+read+forget+r'''
 return bridge;}
};
int main(){System system;auto bridge=system.make_bridge();auto owner=system.ble_endpoint_;
 auto state=bridge.ble_state_read();assert(state&&!state->available&&owner->starts==0);
 owner->state.phase=hid::Phase::pairing;owner->state.peers={{"A"},{"B"}};system.ble_selected_peer_="A";
 state=bridge.ble_state_read();assert(state&&state->advertising&&state->selected_peer=="A"&&state->peers.size()==2);
 owner->state.error=1;state=bridge.ble_state_read();assert(state&&state->phase=="Failed: io");
 owner->fail=true;assert(!bridge.ble_forget_peer("A"));assert(system.ble_selected_peer_=="A");
 owner->fail=false;assert(bridge.ble_forget_peer("A"));assert(owner->queued_forget=="A"&&system.ble_selected_peer_=="A");
 state=bridge.ble_state_read();assert(state->selected_peer=="A"); // async acceptance is not deletion receipt
 owner->state.peers={{"B"}};state=bridge.ble_state_read();assert(state->selected_peer.empty());
 owner->state.peer=hid::Peer{"B"};owner->state.connected=owner->state.ready=true;
 state=bridge.ble_state_read();assert(state->selected_peer=="B"&&state->connected&&state->ready);
}
'''
        with tempfile.TemporaryDirectory(prefix='settings-ble-state-') as directory:
            d=Path(directory);(d/'test.cpp').write_text(harness)
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23',str(d/'test.cpp'),'-o',str(d/'test')],check=True)
            subprocess.run([str(d/'test')],check=True)


if __name__=='__main__':
    unittest.main()
