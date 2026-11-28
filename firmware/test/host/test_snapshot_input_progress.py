"""Run the production snapshot wait with a busy Owner and a real input sequence."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ADAPTER = ROOT / 'firmware/components/espocket_test_adapter'
SYSTEM = ROOT / 'firmware/components/espocket_system/src'


class SnapshotInputProgressTest(unittest.TestCase):
    def test_slow_owner_cannot_starve_release(self):
        source = (SYSTEM / 'system.cpp').read_text()
        marker = 'developer_mode_, [this]() -> std::expected<TestSnapshot, std::string> {'
        begin = source.index(marker) + len(marker)
        body = source[begin:source.index('\n        },', begin)]
        source = (SYSTEM / 'system_test_input.cpp').read_text()
        tick = source[source.index('std::expected<void, std::string> System::tick_test_touch()'):
                      source.index('std::expected<void, std::string> System::release_test_input()')]
        harness = r'''
#include <atomic>
#include <cassert>
#include <cstdio>
#include <memory>
#include "espocket/owner_snapshot_queue.hpp"
uint64_t now_us=0, drain_at=0;
std::function<void()> owner_poll;
uint64_t esp_timer_get_time(){return now_us;}
#define pdMS_TO_TICKS(x) (x)
#define ESP_LOGW(...) ((void)0)
void vTaskDelay(unsigned ms){now_us+=ms*1000; if(drain_at && now_us>=drain_at)owner_poll();}
namespace espocket {
struct Mode {bool enabled(){return true;}};
struct System {
 std::unique_ptr<OwnerSnapshotQueue> test_snapshots_;
 std::unique_ptr<TouchInputSequence> test_touch_input_;
 std::atomic_bool stopping_=false,display_on_=true;
 std::atomic_uint64_t test_touch_cancellation_epoch_=0;
 Mode mode;Mode* developer_mode_=&mode;
 std::shared_ptr<std::atomic_uint64_t> foreground_token_=std::make_shared<std::atomic_uint64_t>(0);
 std::expected<void,std::string> tick_test_touch();
 std::expected<TestSnapshot,std::string> await_snapshot(){
''' + body + '\n}\n};\n' + tick + r'''
}
int main(){
 using namespace espocket;
 TestInputQueue queue;System system;unsigned points=0,cleanups=0;bool cancelled=false;
 system.test_touch_input_=std::make_unique<TouchInputSequence>(queue,
 [&](const TouchInputStep&,bool)->std::expected<void,std::string>{++points;return {};},
 [&](bool abort)->std::expected<void,std::string>{cancelled=abort;++cleanups;return {};});
 system.test_snapshots_=std::make_unique<OwnerSnapshotQueue>([&]()->OwnerSnapshotQueue::Result{
  TestSnapshot s;s.input_busy=queue.busy();return s;});
 owner_poll=[&](){system.test_snapshots_->drain();};
 auto start=[&](){now_us=0;points=cleanups=0;cancelled=false;
  assert(system.test_touch_input_->start({{233,230,0,true},{233,230,700,true},{233,230,900,false}},466,466,0,
   {system.foreground_token_->load(),system.test_touch_cancellation_epoch_.load()}));};
 start();drain_at=1700000;auto sample=system.await_snapshot();auto input=system.tick_test_touch();
 if(!sample || !input || cancelled || points!=3 || cleanups!=1 || sample->input_busy){
  fprintf(stderr,"FAIL: slow snapshot starved release; points=%u cleanups=%u cancelled=%d\n",points,cleanups,cancelled);return 1;}
 // An unavailable Owner still times out at the original bound; touch must finish normally.
 start();drain_at=0;sample=system.await_snapshot();
 assert(!sample && sample.error()=="snapshot_owner_timeout" && now_us==2000000);
 assert(points==3 && cleanups==1 && !cancelled && !queue.busy());
 // Input errors remain visible; a snapshot must not hide an expired sequence.
 system.test_snapshots_=std::make_unique<OwnerSnapshotQueue>([]()->OwnerSnapshotQueue::Result{return TestSnapshot{};});
 start();now_us=1500000;sample=system.await_snapshot();
 assert(!sample && sample.error()=="timeout" && cancelled && !queue.busy());
}
'''
        with tempfile.TemporaryDirectory(prefix='snapshot-input-progress-') as directory:
            cpp = Path(directory) / 'test.cpp'
            cpp.write_text(harness)
            binary = Path(directory) / 'test'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-I', str(ADAPTER / 'include'),
                            str(cpp), str(ADAPTER / 'src/owner_snapshot_queue.cpp'),
                            str(ADAPTER / 'src/touch_input_sequence.cpp'),
                            str(ADAPTER / 'src/test_input_queue.cpp'), '-o', str(binary)], check=True)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
