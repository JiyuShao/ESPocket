"""Real HID Owner, controlled HAL barriers; cancellation never owns a connection."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[2]


class SettingsPairingLifecycleTest(unittest.TestCase):
    def test_active_pairing_cancel_preserves_connections(self):
        readonly = os.environ.get('ESPOCKET_HID_HAL_ROOT')
        if readonly is not None:
            hal_root = Path(readonly)
        else:
            directory = self.enterContext(tempfile.TemporaryDirectory(prefix='hid-settings-hal-'))
            hal_root = Path(directory) / 'hal'
            subprocess.run(['python3', str(REPO / 'scripts/firmware/prepare_patched_component.py'),
                            '--source', str(ROOT.parent.parent / 'managed_components/espressif__brookesia_hal_adaptor'),
                            '--manifest', str(ROOT.parent.parent / 'patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json'),
                            '--output', str(hal_root)], check=True, stdout=subprocess.DEVNULL)
        relative = 'include/brookesia/hal_adaptor/bluetooth/ble/mouse.hpp'
        manifest = json.loads((REPO / 'firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json').read_text())
        self.assertEqual(hashlib.sha256((hal_root / relative).read_bytes()).hexdigest(), manifest['patched_files'][relative])
        source = r'''
#include <cassert>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
#include <stdexcept>
#include <source_location>
#include <cstdio>
#include <cstdlib>
#include "espocket/mouse_endpoint.hpp"
#include "brookesia/hal_adaptor/bluetooth/ble/mouse.hpp"
#include "espocket/detail/settings_pairing.hpp"
using espocket::hid::detail::SettingsPairingAccess;
using namespace espocket::hid;
using namespace std::chrono_literals;
namespace hal=esp_brookesia::hal;
struct Mouse:hal::bluetooth::ble::MouseIface {
 mutable std::mutex mutex;mutable std::condition_variable wake;
 bool block_open=false,open_entered=false,block_stop=false,stop_entered=false,fail_stop=false,unsupported=false,fail_open=false,throw_stop=false,block_peers=false;mutable bool peers_entered=false;
 std::atomic_int adverts=0,stops=0,disconnects=0,closes=0,forgets=0;
 hal::bluetooth::ble::MouseStatus current;
 bool open()override{std::unique_lock l(mutex);open_entered=true;wake.notify_all();wake.wait(l,[&]{return !block_open;});return !fail_open;}
 bool close()override{std::lock_guard l(mutex);++closes;current={};return true;}
 auto status()const->hal::bluetooth::ble::MouseStatus override{std::lock_guard l(mutex);return current;}
 bool send(uint64_t,const std::array<uint8_t,4>&)override{return true;}
 bool release()override{return true;}
 bool advertise(bool pairing,const std::string&)override{std::lock_guard l(mutex);++adverts;current.advertising=true;current.pairing=pairing;return true;}
 bool stop_advertising_only()override{std::unique_lock l(mutex);++stops;stop_entered=true;wake.notify_all();wake.wait(l,[&]{return !block_stop;});if(throw_stop)throw std::runtime_error("stop-only failure");if(unsupported)return hal::bluetooth::ble::MouseIface::stop_advertising_only();if(fail_stop)return false;current.advertising=current.pairing=false;return true;}
 bool disconnect()override{std::lock_guard l(mutex);++disconnects;current.connected=current.advertising=current.pairing=false;return true;}
 auto peers()const->std::vector<hal::bluetooth::ble::MousePeer>override{std::unique_lock l(mutex);if(block_peers){peers_entered=true;wake.notify_all();wake.wait(l,[&]{return !block_peers;});}return {{"peer-A"}};}
 bool forget(const std::string&)override{std::lock_guard l(mutex);++forgets;return true;}
 void connect(bool gate_peers=false){std::lock_guard l(mutex);block_peers=gate_peers;peers_entered=false;current.connected=current.encrypted=current.bonded=current.subscribed=true;current.advertising=current.pairing=false;++current.session;}
};
template<class F>void until(F f,std::source_location where=std::source_location::current()){auto end=std::chrono::steady_clock::now()+2s;while(!f()){if(std::chrono::steady_clock::now()>=end){fprintf(stderr,"Owner wait timed out at line %u\n",where.line());abort();}std::this_thread::sleep_for(2ms);}}
int main(){
 auto mouse=std::make_shared<Mouse>();hal::test_interface=mouse;auto e=create_board_endpoint();
 auto lease=SettingsPairingAccess::request(*e);assert(lease);
 until([&]{return e->snapshot().phase==Phase::pairing;});
 assert(SettingsPairingAccess::cancel(*e,*lease));
 until([&]{return !mouse->status().advertising;});
 assert(mouse->disconnects==0&&mouse->closes==0&&mouse->forgets==0);
 assert(e->stop());
 // Cancel queued work while actual open is blocked: no implicit startup advertisement.
 mouse=std::make_shared<Mouse>();mouse->block_open=true;hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);
 {std::unique_lock l(mouse->mutex);mouse->wake.wait(l,[&]{return mouse->open_entered;});}
 assert(SettingsPairingAccess::cancel(*e,*lease));assert(SettingsPairingAccess::cancel(*e,*lease));
 {std::lock_guard l(mouse->mutex);mouse->block_open=false;mouse->wake.notify_all();}
 until([&]{return e->snapshot().phase==Phase::idle;});assert(mouse->adverts==0&&mouse->disconnects==0&&mouse->stops==0);assert(e->stop());
 // A connection already completed belongs to the shared Owner, not the stale lease.
 mouse=std::make_shared<Mouse>();hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing;});
 mouse->connect();until([&]{return e->snapshot().ready;});assert(SettingsPairingAccess::cancel(*e,*lease));
 assert(mouse->status().connected&&mouse->disconnects==0&&mouse->stops==0&&mouse->closes==0);
 // Another temporary Pair while connected is harmless too.
 auto another=SettingsPairingAccess::request(*e);assert(another);until([&]{return e->snapshot().ready;});
 assert(SettingsPairingAccess::cancel(*e,*another));assert(mouse->adverts==1&&mouse->disconnects==0&&mouse->status().connected);assert(e->stop());
 // A connect that wins during actual stop-only must survive; no snapshot/disconnect race.
 mouse=std::make_shared<Mouse>();mouse->block_stop=true;hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing;});
 assert(SettingsPairingAccess::cancel(*e,*lease));
 {std::unique_lock l(mouse->mutex);mouse->wake.wait(l,[&]{return mouse->stop_entered;});}
 mouse->connect();
 {std::lock_guard l(mouse->mutex);mouse->block_stop=false;mouse->wake.notify_all();}
 until([&]{return e->snapshot().ready;});assert(mouse->status().connected&&mouse->disconnects==0&&mouse->closes==0&&mouse->forgets==0);assert(e->stop());
 // New Remote intent supersedes an old Settings token. Stale cancel cannot stop it.
 mouse=std::make_shared<Mouse>();hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing;});
 assert(e->pair());until([&]{return mouse->adverts==2;});assert(SettingsPairingAccess::cancel(*e,*lease));
 assert(mouse->stops==0&&mouse->status().advertising);assert(e->stop());
 // Remote opening while stop-only is in flight restores only its newer advertisement.
 for(bool connects:{false,true}){
  mouse=std::make_shared<Mouse>();mouse->block_stop=true;hal::test_interface=mouse;e=create_board_endpoint();
  lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing;});
  assert(SettingsPairingAccess::cancel(*e,*lease));
  {std::unique_lock l(mouse->mutex);mouse->wake.wait(l,[&]{return mouse->stop_entered;});}
  assert(e->start("peer-A"));if(connects)mouse->connect();
  {std::lock_guard l(mouse->mutex);mouse->block_stop=false;mouse->wake.notify_all();}
  if(connects){until([&]{return e->snapshot().ready;});assert(mouse->status().connected&&mouse->adverts==1);}
  else {until([&]{return e->snapshot().phase==Phase::advertising&&mouse->adverts==2;});}
  assert(SettingsPairingAccess::cancel(*e,*lease));
  assert(mouse->disconnects==0&&mouse->closes==0&&mouse->forgets==0&&mouse->stops==1);assert(e->stop());
 }
 // A paused shared Owner accepts a new private Pair without a stale reconnect request.
 mouse=std::make_shared<Mouse>();hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing;});
 assert(e->pause(PausePolicy::disconnect));until([&]{return mouse->disconnects==1;});
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing&&mouse->adverts==2;});
 assert(SettingsPairingAccess::cancel(*e,*lease));until([&]{return !mouse->status().advertising;});assert(mouse->disconnects==1);assert(e->stop());
 // Unsupported adapters and real stop failures are visible, retryable failures.
 for(int failure:{0,1,2}){
  const bool unsupported=failure==1;
  mouse=std::make_shared<Mouse>();mouse->fail_stop=failure==0;mouse->unsupported=unsupported;mouse->throw_stop=failure==2;
  hal::test_interface=mouse;e=create_board_endpoint();lease=SettingsPairingAccess::request(*e);assert(lease);
  until([&]{return e->snapshot().phase==Phase::pairing;});assert(SettingsPairingAccess::cancel(*e,*lease));
  until([&]{return e->snapshot().error==Error::io;});assert(mouse->status().advertising&&mouse->disconnects==0&&mouse->closes==0&&mouse->forgets==0);
  {std::lock_guard l(mouse->mutex);mouse->fail_stop=mouse->unsupported=mouse->throw_stop=false;}
  assert(SettingsPairingAccess::cancel(*e,*lease));until([&]{return !mouse->status().advertising&&!e->snapshot().error;});assert(e->stop());
 }
 // Saturation rejects a new lease; cancel remains accepted and cannot revoke newer Remote work.
 mouse=std::make_shared<Mouse>();mouse->block_open=true;hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);
 {std::unique_lock l(mouse->mutex);mouse->wake.wait(l,[&]{return mouse->open_entered;});}
 for(int i=0;i<4;++i)assert(e->pair());
 auto busy=SettingsPairingAccess::request(*e);assert(!busy&&busy.error()==Error::busy);
 assert(SettingsPairingAccess::cancel(*e,*lease));
 {std::lock_guard l(mouse->mutex);mouse->block_open=false;mouse->wake.notify_all();}
 until([&]{return mouse->adverts==4;});assert(mouse->stops==0);assert(e->stop());
 // New Settings intent takes responsibility for an existing temporary advertisement.
 mouse=std::make_shared<Mouse>();hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing;});
 auto next=SettingsPairingAccess::request(*e);assert(next&&*next>*lease);
 assert(SettingsPairingAccess::cancel(*e,*next));until([&]{return !mouse->status().advertising;});assert(mouse->disconnects==0);assert(e->stop());
 // Select is an explicit user transition; cancelling its temporary advertisement adds no disconnect.
 mouse=std::make_shared<Mouse>();hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing;});
 auto selection=SettingsPairingAccess::request(*e,"peer-A",true);assert(selection);
 until([&]{return e->snapshot().phase==Phase::advertising;});auto disconnects=mouse->disconnects.load();
 assert(SettingsPairingAccess::cancel(*e,*selection));until([&]{return !mouse->status().advertising;});
 assert(mouse->disconnects==disconnects&&mouse->closes==0&&mouse->forgets==0);assert(e->stop());
 // A connected snapshot must retire only its completed lease, never a newer queued selection.
 mouse=std::make_shared<Mouse>();hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::pairing;});
 mouse->connect(true);
 {std::unique_lock l(mouse->mutex);mouse->wake.wait(l,[&]{return mouse->peers_entered;});}
 selection=SettingsPairingAccess::request(*e,"peer-A",true);assert(selection);
 {std::lock_guard l(mouse->mutex);mouse->block_peers=false;mouse->wake.notify_all();}
 until([&]{return mouse->adverts==2&&e->snapshot().phase==Phase::advertising;});
 assert(SettingsPairingAccess::cancel(*e,*selection));until([&]{return !mouse->status().advertising;});assert(e->stop());
 // Stop/restart and asynchronous open failure must not reuse an old token or worker.
 mouse=std::make_shared<Mouse>();mouse->fail_open=true;hal::test_interface=mouse;e=create_board_endpoint();
 lease=SettingsPairingAccess::request(*e);assert(lease);until([&]{return e->snapshot().phase==Phase::failed;});
 {std::lock_guard l(mouse->mutex);mouse->fail_open=false;}
 next=SettingsPairingAccess::request(*e);assert(next&&*next>*lease);until([&]{return e->snapshot().phase==Phase::pairing;});
 assert(SettingsPairingAccess::cancel(*e,*lease));assert(mouse->stops==0&&mouse->status().advertising);
 assert(e->stop());auto old=*next;next=SettingsPairingAccess::request(*e);assert(next&&*next>old);
 until([&]{return e->snapshot().phase==Phase::pairing;});assert(SettingsPairingAccess::cancel(*e,old));
 assert(mouse->status().advertising);assert(SettingsPairingAccess::cancel(*e,*next));until([&]{return !mouse->status().advertising;});assert(e->stop());
}

'''
        with tempfile.TemporaryDirectory(prefix='hid-settings-lifecycle-') as directory:
            d = Path(directory)
            (d / 'test.cpp').write_text(source)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror', '-pthread', '-DESP_PLATFORM',
                            '-I', str(ROOT / 'test/fakes'), '-I', str(hal_root / 'include'), '-I', str(ROOT / 'include'),
                            str(d / 'test.cpp'), str(ROOT / 'src/board_endpoint.cpp'), str(ROOT / 'src/mouse_endpoint.cpp'), '-o', str(d / 'test')], check=True)
            subprocess.run([str(d / 'test')], check=True, timeout=20)


if __name__ == '__main__':
    unittest.main()
