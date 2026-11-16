"""Execute maintained backend control/GAP methods against a blocked GAP transport."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[2]


def method(source, signature):
    start = source.index(signature)
    body = source.index('{', start)
    end, depth = body + 1, 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


class AdvertisingCancellationTest(unittest.TestCase):
    def test_failed_connect_restart_and_cancel_are_serialized_without_termination(self):
        readonly = os.environ.get('ESPOCKET_HID_HAL_ROOT')
        if readonly is not None:
            hal_root = Path(readonly)
        else:
            directory = self.enterContext(tempfile.TemporaryDirectory(prefix='hid-advertising-hal-'))
            hal_root = Path(directory) / 'hal'
            subprocess.run(['python3', str(REPO / 'scripts/firmware/prepare_patched_component.py'),
                            '--source', str(ROOT.parent.parent / 'managed_components/espressif__brookesia_hal_adaptor'),
                            '--manifest', str(ROOT.parent.parent / 'patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json'),
                            '--output', str(hal_root)], check=True, stdout=subprocess.DEVNULL)
        relative = 'src/bluetooth/ble/backend.cpp'
        manifest = json.loads((REPO / 'firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json').read_text())
        data = (hal_root / relative).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), manifest['patched_files'][relative])
        source = data.decode()
        signatures = ['bool start_advertising()', 'bool stop_advertising()',
                      'bool mouse_stop_advertising_only()', 'int handle_gap_event(ble_gap_event *event)',
                      'void handle_connection_event(const ble_gap_event *event)', 'void handle_stack_sync()',
                      'void handle_disconnection_event(const ble_gap_event *event)',
                      'void handle_advertising_complete(const ble_gap_event *event)']
        harness = r'''
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
#include <functional>
#include <unordered_set>
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS() ((void)0)
#define BROOKESIA_LOGI(...) ((void)0)
#define BROOKESIA_CHECK_FALSE_RETURN(condition,result,...) do {if(!(condition)) return result;} while(false)
constexpr int BLE_GAP_EVENT_CONNECT=1,BLE_GAP_EVENT_DISCONNECT=2,BLE_GAP_EVENT_ADV_COMPLETE=3,BLE_GAP_EVENT_MTU=4,BLE_GAP_EVENT_SUBSCRIBE=5,BLE_GAP_EVENT_REPEAT_PAIRING=6,BLE_GAP_REPEAT_PAIRING_IGNORE=7;
struct ble_gap_event {int type=0;struct{int status=0;uint16_t conn_handle=0;}connect;struct{struct{uint16_t conn_handle=0;int peer_id_addr=0;}conn;int reason=0;}disconnect;struct{int reason=0;}adv_complete;};
struct ble_gap_conn_desc {int peer_id_addr=0;};
int ble_hs_util_ensure_addr(int){return 0;}
int ble_hs_id_infer_auto(int,uint8_t *type){*type=0;return 0;}
int ble_gap_conn_find(uint16_t,ble_gap_conn_desc*){return 0;}
uint16_t ble_att_mtu(uint16_t){return 23;}
std::string format_peer_address(int){return "peer-A";}
namespace bluetooth::ble {
constexpr int ATT_MTU_MIN=23;
struct ConnectionInfo {uint16_t connection_id=0;std::string peer_address;uint16_t mtu=23;};
struct PeripheralIface {struct Callbacks {
 std::function<void(ConnectionInfo,bool,std::string)> on_connection_state_changed;
};};
}
struct Backend {
 uint8_t own_address_type_=0;
 std::recursive_mutex advertising_mutex_;
 std::mutex mutex_;
 bool started_=true,synced_=true,advertising_requested_=true,shutting_down_=false,mouse_profile_=true;
 struct{bool auto_restart_advertising=true;}config_;
 std::optional<bluetooth::ble::ConnectionInfo> connection_;
 std::unordered_set<int> subscribed_handles_;
 bluetooth::ble::PeripheralIface::Callbacks callbacks_;
 struct{void gap(ble_gap_event*){}}mouse_;
 std::mutex barrier;std::condition_variable wake;
 bool hold_start=true,start_entered=false,fail_stop=false;std::atomic_bool advertised=false;std::atomic_int stops=0,starts=0;
 void emit_error(const char*,int,const char*){}
 void set_advertising_state(bool value){advertised=value;}
 void handle_mtu_event(const ble_gap_event*){}
 void handle_subscription_event(const ble_gap_event*){}
 bool start_advertising_internal(){std::unique_lock l(barrier);start_entered=true;wake.notify_all();wake.wait(l,[&]{return !hold_start;});++starts;advertised=true;return true;}
 bool stop_advertising_internal(){++stops;if(fail_stop)return false;advertised=false;return true;}
'''
        harness += '\n'.join(method(source, signature) for signature in signatures)
        harness += r'''
};
int main(){using namespace std::chrono_literals;Backend b;
 // Actual failed-connect handler reads its restart intent then reaches a blocked GAP start.
 ble_gap_event failed{};failed.type=BLE_GAP_EVENT_CONNECT;failed.connect.status=1;
 std::thread callback([&]{b.handle_gap_event(&failed);});
 {std::unique_lock l(b.barrier);b.wake.wait(l,[&]{return b.start_entered;});}
 std::atomic_bool cancelling=false,cancelled=false;
 std::thread cancel([&]{cancelling=true;assert(b.mouse_stop_advertising_only());cancelled=true;});
 while(!cancelling)std::this_thread::yield();
 // Release the actual callback/start before expecting cancellation to complete.
 {std::lock_guard l(b.barrier);b.hold_start=false;b.wake.notify_all();}
 callback.join();cancel.join();assert(cancelled&&!b.advertised&&!b.advertising_requested_&&b.stops==1);
 auto starts=b.starts.load();b.handle_gap_event(&failed);assert(b.starts==starts&&!b.advertised);
 // A successful new connect remains present through stop-only and later callbacks.
 ble_gap_event connected{};connected.type=BLE_GAP_EVENT_CONNECT;connected.connect.conn_handle=9;
 b.handle_gap_event(&connected);assert(b.connection_&&b.connection_->connection_id==9&&!b.advertising_requested_);
 assert(b.mouse_stop_advertising_only());assert(b.connection_&&b.connection_->connection_id==9);
 ble_gap_event complete{};complete.type=BLE_GAP_EVENT_ADV_COMPLETE;complete.adv_complete.reason=1;
 b.handle_gap_event(&complete);assert(b.starts==starts&&!b.advertised&&b.connection_);
 b.connection_.reset();b.handle_stack_sync();assert(b.starts==starts&&!b.advertised);
 // Stop failure is returned honestly while revoking intent; no callback restarts it.
 b.connection_.reset();assert(b.start_advertising());b.fail_stop=true;assert(!b.mouse_stop_advertising_only());
 assert(!b.advertising_requested_&&b.advertised);starts=b.starts;b.handle_gap_event(&failed);assert(b.starts==starts);
 b.fail_stop=false;assert(b.mouse_stop_advertising_only());assert(!b.advertised);
 b.started_=false;assert(!b.start_advertising());
}
'''
        with tempfile.TemporaryDirectory(prefix='hid-advertising-cancel-') as directory:
            d = Path(directory)
            (d / 'test.cpp').write_text(harness)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror', '-pthread',
                            str(d / 'test.cpp'), '-o', str(d / 'test')], check=True)
            subprocess.run([str(d / 'test')], check=True, timeout=15)


if __name__ == '__main__':
    unittest.main()
