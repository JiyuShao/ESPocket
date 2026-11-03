"""Execute the production endpoint worker with only the HAL interface doubled."""
import os
import json
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[2]

class BoardEndpointTest(unittest.TestCase):
    def test_async_open_pause_release_stale_session_and_stop_during_start(self):
        with tempfile.TemporaryDirectory(prefix='hid-endpoint-test-') as directory:
            d=Path(directory);patched=d/'hal'
            readonly = os.environ.get('ESPOCKET_HID_HAL_ROOT')
            if readonly:
                patched=Path(readonly)
                relative='include/brookesia/hal_adaptor/bluetooth/ble/mouse.hpp'
                manifest=json.loads((REPO/'firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json').read_text())
                self.assertEqual(hashlib.sha256((patched/relative).read_bytes()).hexdigest(),manifest['patched_files'][relative])
            else:
                subprocess.run(['python3',str(REPO/'scripts/firmware/prepare_patched_component.py'),
                                '--source',str(ROOT.parent.parent/'managed_components/espressif__brookesia_hal_adaptor'),
                                '--manifest',str(ROOT.parent.parent/'patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json'),
                                '--output',str(patched)],check=True,stdout=subprocess.DEVNULL)
            source=d/'test.cpp';source.write_text(r'''
#include <cassert>
#include <atomic>
#include <condition_variable>
#include <chrono>
#include <mutex>
#include <thread>
#include "espocket/mouse_endpoint.hpp"
#include "esp_pthread.h"
#include "esp_heap_caps.h"
#include "brookesia/hal_adaptor/bluetooth/ble/mouse.hpp"
using namespace espocket::hid;
namespace hal=esp_brookesia::hal;
using namespace std::chrono_literals;
struct Mouse:hal::bluetooth::ble::MouseIface {
 mutable std::mutex mutex;std::condition_variable wake;
 bool allow_open=true,entered=false,opened=false,fail_close=false,fail_send=false,fail_open=false,fail_disconnect=false;
 int adverts=0,releases=0,sends=0,closes=0;std::string selected;
 hal::bluetooth::ble::MouseStatus current;
 bool open()override{assert(test_hid_owner_stack_caps & MALLOC_CAP_INTERNAL);assert(!(test_hid_owner_stack_caps & MALLOC_CAP_SPIRAM));std::unique_lock l(mutex);entered=true;wake.notify_all();wake.wait(l,[&]{return allow_open;});if(fail_open)return false;opened=true;current.session++;return true;}
 bool close()override{std::lock_guard l(mutex);closes++;if(fail_close)return false;opened=false;current={};return true;}
 auto status()const->hal::bluetooth::ble::MouseStatus override{std::lock_guard l(mutex);return current;}
 bool send(uint64_t session,const std::array<uint8_t,4>&)override{std::lock_guard l(mutex);assert(opened&&session==current.session);sends++;return !fail_send;}
 bool release()override{std::lock_guard l(mutex);releases++;return current.ready();}
 bool advertise(bool pairing,const std::string&key)override{std::lock_guard l(mutex);adverts++;selected=key;current.advertising=true;current.pairing=pairing;return true;}
 bool disconnect()override{std::lock_guard l(mutex);if(fail_disconnect)return false;current.connected=current.encrypted=current.bonded=current.subscribed=false;current.session++;return true;}
 auto peers()const->std::vector<hal::bluetooth::ble::MousePeer>override{return {{"0:11:22:33:44:55:66"}};}
 bool forget(const std::string&)override{return true;}
 void connect(){std::lock_guard l(mutex);current.connected=current.encrypted=current.bonded=current.subscribed=true;current.advertising=false;current.session++;}
};
template<class F>void until(F f){auto limit=std::chrono::steady_clock::now()+2s;while(!f()){assert(std::chrono::steady_clock::now()<limit);std::this_thread::sleep_for(2ms);}}
int main(){
 auto mouse=std::make_shared<Mouse>();hal::test_interface=mouse;auto endpoint=create_board_endpoint();
 // Failure before a worker exists must expose a retryable failure, not remain starting.
 test_pthread_config_failure=true;assert(!endpoint->start());
 assert(endpoint->snapshot().phase==Phase::failed&&endpoint->snapshot().error==Error::io);
 assert(endpoint->stop());test_pthread_config_failure=false;
 assert(endpoint->start("0:11:22:33:44:55:66"));until([&]{return endpoint->snapshot().phase==Phase::advertising;});
 assert(mouse->selected=="0:11:22:33:44:55:66");mouse->connect();until([&]{return endpoint->snapshot().ready;});
 auto s=endpoint->snapshot();assert(endpoint->send({1,10,0,0},s.session));assert(endpoint->clear_buttons()==ReleaseResult::queued);
 assert(endpoint->pause());assert(!endpoint->snapshot().ready&&!endpoint->send({},s.session));assert(mouse->status().connected);
 assert(endpoint->pause(PausePolicy::disconnect));until([&]{return !mouse->status().connected;});assert(!endpoint->snapshot().ready);
 assert(endpoint->resume());until([&]{return endpoint->snapshot().phase==Phase::advertising;});mouse->connect();until([&]{return endpoint->snapshot().ready;});assert(!endpoint->send({1,0,0,0},s.session));
 mouse->fail_send=true;auto fresh=endpoint->snapshot();int releases=mouse->releases;assert(!endpoint->send({1,0,0,0},fresh.session));assert(mouse->releases>releases);mouse->fail_send=false;
 // A failed peer transition must keep the old connection unusable until a later transition succeeds.
 mouse->fail_disconnect=true;auto old=endpoint->snapshot();assert(endpoint->select_peer("0:11:22:33:44:55:66"));
 until([&]{return endpoint->snapshot().error.has_value();});assert(!endpoint->snapshot().ready);
 assert(!endpoint->send({1,0,0,0},old.session));mouse->fail_disconnect=false;
 assert(endpoint->stop());assert(!endpoint->send({},fresh.session)&&!mouse->opened);assert(endpoint->stop());
 // A failed start with completed rollback must be retryable, not a permanent cleanup error.
 mouse=std::make_shared<Mouse>();mouse->fail_open=true;hal::test_interface=mouse;endpoint=create_board_endpoint();
 assert(endpoint->start());until([&]{return endpoint->snapshot().phase==Phase::failed;});assert(endpoint->stop());
 mouse->fail_open=false;assert(endpoint->start());until([&]{return endpoint->snapshot().phase==Phase::advertising;});assert(endpoint->stop());
 // A start blocked in the real HAL never blocks the GUI caller, and stop revokes advertising.
 mouse=std::make_shared<Mouse>();mouse->allow_open=false;hal::test_interface=mouse;endpoint=create_board_endpoint();
 auto before=std::chrono::steady_clock::now();assert(endpoint->start());assert(std::chrono::steady_clock::now()-before<100ms);
 {std::unique_lock l(mouse->mutex);mouse->wake.wait(l,[&]{return mouse->entered;});}
 std::atomic_bool stopped=false;std::thread stop([&]{assert(endpoint->stop());stopped=true;});
 until([&]{return endpoint->snapshot().phase==Phase::stopping;});
 {std::lock_guard l(mouse->mutex);mouse->allow_open=true;mouse->wake.notify_all();}
 stop.join();assert(stopped&&!mouse->opened&&mouse->adverts==0&&mouse->closes==1);
 // Failed close is reported; retry retains the same Owner instead of opening a second host.
 mouse=std::make_shared<Mouse>();hal::test_interface=mouse;endpoint=create_board_endpoint();assert(endpoint->start());until([&]{return endpoint->snapshot().phase==Phase::advertising;});
 mouse->fail_close=true;assert(!endpoint->stop()&&mouse->opened);mouse->fail_close=false;assert(endpoint->start());until([&]{return endpoint->snapshot().phase==Phase::advertising;});assert(endpoint->stop()&&!mouse->opened);
 // Retry after an asynchronously failed open must reap the completed worker without an explicit stop.
 mouse=std::make_shared<Mouse>();mouse->fail_open=true;hal::test_interface=mouse;endpoint=create_board_endpoint();
 assert(endpoint->start());until([&]{return endpoint->snapshot().phase==Phase::failed;});
 {std::lock_guard l(mouse->mutex);mouse->fail_open=false;}
 assert(endpoint->start());until([&]{return endpoint->snapshot().phase==Phase::advertising;});
 // Owner failures remain observable and a subsequent Pair really runs.
 {std::lock_guard l(mouse->mutex);mouse->fail_disconnect=true;}
 assert(endpoint->pair());until([&]{return endpoint->snapshot().error==Error::io;});
 {std::lock_guard l(mouse->mutex);mouse->fail_disconnect=false;}
 assert(endpoint->pair());until([&]{return endpoint->snapshot().phase==Phase::pairing&&!endpoint->snapshot().error;});
 assert(!endpoint->select_peer("unknown-peer"));assert(endpoint->select_peer("0:11:22:33:44:55:66"));
 until([&]{return endpoint->snapshot().phase==Phase::advertising;});
 assert(endpoint->forget("0:11:22:33:44:55:66"));assert(endpoint->stop());
}
''')
            binary=d/'test'
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-Wall','-Wextra','-Werror','-pthread','-DESP_PLATFORM',
                            '-I',str(ROOT/'test/fakes'),'-I',str(patched/'include'),'-I',str(ROOT/'include'),
                            str(source),str(ROOT/'src/board_endpoint.cpp'),str(ROOT/'src/mouse_endpoint.cpp'),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=15)

if __name__=='__main__':unittest.main()
