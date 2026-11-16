"""Compile the fixed developer-only acceptance plan and execute its control flow.

Real Owner integration is covered separately; this does not prove device effects.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
HARNESS = r'''
#include "assistant_capability.hpp"
#include <algorithm>
#include <atomic>
#include <cassert>
#include <memory>
#include <optional>
#include <utility>
#include <functional>
#ifndef CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#define CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST 1
#endif
#define ESP_LOGI(...) ((void)0)
#define ESP_LOGE(...) ((void)0)
inline uint64_t now=100;
inline int64_t esp_timer_get_time(){return now*1000;}
namespace espocket {
struct AssistantAcceptanceState;
struct Mode{bool on=true;bool enabled()const{return on;}};
struct FakeRuntime {
 uint64_t session=0,id=0;bool waiting=false,confirmed=false,fail=false;
 bool brightness_notice=false,notice=false,block_confirmation=false;
 uint64_t notice_close_at=0;int notice_dismissals=0,unavailable=0;
 std::string current;boost::json::object arguments;
 std::vector<std::string> completed;
 std::function<void(std::string_view)> effect;
 uint64_t session_id()const{return session;}
 std::expected<std::string,std::string>dispatch(std::string_view raw){
  auto operation=boost::json::parse(raw).at("operation").as_string();session=operation=="end"?0:1;waiting=false;return "{}";
 }
 std::expected<std::string,std::string>invoke_tool(std::string_view operation,std::string_view raw){
  assert(session);
  assert(parse_capability_arguments(operation,raw)); // Production parameter contract.
  if(operation!="invocation.result"){
   const auto metadata=assistant_capabilities();
   const auto found=std::ranges::find(metadata,operation,&AssistantCapability::name);assert(found!=metadata.end());
   if(notice_close_at && now>=notice_close_at){notice=false;notice_close_at=0;}
   if(found->confirmation && (notice || block_confirmation)){
    ++unavailable;return std::unexpected("confirmation_unavailable");
   }
   current=operation;arguments=boost::json::parse(raw).as_object();++id;
   waiting=found->confirmation;confirmed=false;
   if(waiting)return capability_result(current,"WaitingConfirmation",{{"id",id}});
  }
  if(waiting && !confirmed)return capability_result(current,"WaitingConfirmation",{{"id",id}});
  waiting=false;
  if(fail)return capability_result(current,"Failed");
  boost::json::object facts;
  if(current=="device.snapshot")facts={{"device_name","ESPocket"},{"screen_timeout_seconds",30}};
  if(current=="display.brightness.get")facts={{"percent",40}};
  if(current=="audio.snapshot")facts={{"volume_percent",30},{"muted",true}};
  if(current=="time.zone.get")facts={{"timezone","UTC0"}};
  if(current=="preferences.get")facts={{"stored_theme",nullptr},{"active_theme","dark"},{"stored_language",nullptr},{"active_language","en"}};
  if(current=="watchfaces.list")facts={{"current_id","tiger"},{"faces",boost::json::array{boost::json::object{{"id","tiger"}},boost::json::object{{"id","blue_arctic"}}}}};
  if(current=="cards.get")facts={{"left",boost::json::array{}},{"right",boost::json::array{}}};
  if(brightness_notice && current=="display.brightness.set")notice=true;
  completed.push_back(current);if(effect)effect(current);return capability_result(current,"Succeeded",std::move(facts));
 }
};
struct FakeShell{FakeRuntime *runtime;std::optional<std::pair<int32_t,int32_t>>message_dialog_acceptance_target()const{return runtime->waiting || runtime->notice?std::optional(std::pair{200,200}):std::nullopt;}};
struct FakeSettings{struct Manifest{std::string id="settings";};Manifest get_manifest()const{return {};}};
struct Power{std::atomic_bool *display;bool busy(){return false;}std::expected<void,std::string>enqueue(uint64_t,uint64_t){*display=true;return {};}};
struct TouchInputStep{int32_t x,y;uint32_t elapsed;bool pressed;};
struct System{
 std::atomic_bool stopping_=false,display_on_=true,assistant_acceptance_requested_=false;
 std::unique_ptr<Mode>developer_mode_=std::make_unique<Mode>();
 std::unique_ptr<FakeRuntime>assistant_=std::make_unique<FakeRuntime>();
 std::unique_ptr<FakeShell>shell_=std::make_unique<FakeShell>(assistant_.get());
 std::unique_ptr<FakeSettings>settings_adapter_=std::make_unique<FakeSettings>();
 std::unique_ptr<Power>test_power_input_=std::make_unique<Power>(&display_on_);
 std::shared_ptr<std::atomic<uint64_t>>foreground_token_=std::make_shared<std::atomic<uint64_t>>(0);
 std::shared_ptr<AssistantAcceptanceState>assistant_acceptance_;
 System(){assistant_->effect=[this](auto op){if(op=="display.sleep")display_on_=false;};}
 std::expected<void,std::string>start_test_touch(std::vector<TouchInputStep> steps){
  assert(steps.size()==2 && steps[0].pressed && !steps[1].pressed);
  if(assistant_->notice){++assistant_->notice_dismissals;assistant_->notice_close_at=now+200;}
  else assistant_->confirmed=true;
  return {};
 }
 std::expected<void,std::string>request_home(){return {};}
 std::expected<void,std::string>request_assistant_acceptance();void tick_assistant_acceptance();
};
}
'''
TEST = r'''
#if CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
int main(){using namespace espocket;
 System system;system.developer_mode_->on=false;assert(!system.request_assistant_acceptance());system.developer_mode_->on=true;
 assert(system.request_assistant_acceptance());assert(!system.request_assistant_acceptance());
 for(int i=0;i<500;++i){now+=500;system.tick_assistant_acceptance();if(system.assistant_acceptance_ && !system.assistant_acceptance_->running)break;}
 assert(system.assistant_acceptance_ && !system.assistant_acceptance_->running && !system.assistant_acceptance_->failed);
 assert(!system.assistant_->session_id() && system.display_on_);
 auto &operations=system.assistant_->completed;
 assert(std::count(operations.begin(),operations.end(),"watchface.select")==2);
 assert(std::find(operations.begin(),operations.end(),"system.restart")==operations.end());
 assert(operations.back()=="navigation.home");
 // Actual device cadence: a completed brightness write leaves its result
 // notice visible, and its synthetic click closes asynchronously. The next
 // confirmation must wait both before the first click and during cooldown.
 System notice;notice.assistant_->brightness_notice=true;assert(notice.request_assistant_acceptance());
 for(int i=0;i<3000;++i){now+=100;notice.tick_assistant_acceptance();if(notice.assistant_acceptance_ && !notice.assistant_acceptance_->running)break;}
 assert(notice.assistant_acceptance_ && !notice.assistant_acceptance_->failed && !notice.assistant_acceptance_->running);
 assert(notice.assistant_->notice_dismissals==2 && notice.assistant_->unavailable>=4);
 assert(std::count(notice.assistant_->completed.begin(),notice.assistant_->completed.end(),"audio.volume.set")==2);
 // Input unavailable without a clickable target stays bounded by the existing
 // deadline; it must not bypass confirmation or submit the blocked write.
 System blocked;blocked.assistant_->block_confirmation=true;assert(blocked.request_assistant_acceptance());
 for(int i=0;i<1000;++i){now+=100;blocked.tick_assistant_acceptance();if(blocked.assistant_acceptance_ && !blocked.assistant_acceptance_->running)break;}
 assert(blocked.assistant_acceptance_->failed && !blocked.assistant_acceptance_->running);
 assert(blocked.assistant_->unavailable>10);
 assert(std::find(blocked.assistant_->completed.begin(),blocked.assistant_->completed.end(),"audio.mute.set")==blocked.assistant_->completed.end());
 // A failed terminal write cancels its original presentation before restore.
 System failed;assert(failed.request_assistant_acceptance());
 for(int i=0;i<500;++i){now+=500;failed.tick_assistant_acceptance();auto s=failed.assistant_acceptance_;if(s && s->prepared && !s->failed)failed.assistant_->fail=true;if(s && s->failed)failed.assistant_->fail=false;if(s && !s->running)break;}
 assert(failed.assistant_acceptance_->failed && !failed.assistant_acceptance_->running);
 assert(resource_heap_samples==24); // Three exact capability pools at begin and terminal for four suites.
}
#else
int main(){espocket::System system;assert(!system.request_assistant_acceptance());system.tick_assistant_acceptance();}
#endif
'''


class FixedAcceptanceTest(unittest.TestCase):
    def test_fixed_plan_compiles_and_restores(self):
        self.run_fixture(1)

    def test_fixture_disabled(self):
        self.run_fixture(0)

    def run_fixture(self, enabled):
        component=ROOT/'firmware/components/espocket_system'
        source=(component/'src/assistant_acceptance.cpp').read_text().replace('#include "system_internal.hpp"','')
        with tempfile.TemporaryDirectory(prefix='espocket-assistant-acceptance-') as directory:
            temp=Path(directory)
            (temp/'esp_heap_caps.h').write_text(r'''#pragma once
#if !CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#error Disabled acceptance fixture must not include the heap probe
#endif
constexpr uint32_t MALLOC_CAP_INTERNAL=1,MALLOC_CAP_8BIT=2,MALLOC_CAP_DMA=4,MALLOC_CAP_SPIRAM=8;
struct multi_heap_info_t{size_t total_free_bytes,minimum_free_bytes,largest_free_block;};
inline unsigned resource_heap_samples=0;
inline void heap_caps_get_info(multi_heap_info_t *info,uint32_t caps){
 constexpr uint32_t expected[]={3,7,10};assert(caps==expected[resource_heap_samples%3]);
 ++resource_heap_samples;*info={123456,12345,12000};
}
''')
            (temp/'test.cpp').write_text(HARNESS+source+TEST)
            (temp/'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            binary=temp/'test'
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-pthread','-Werror=missing-field-initializers','-Werror=misleading-indentation','-DBOOST_NO_USER_CONFIG',f'-DCONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST={enabled}','-I',str(temp),'-I',str(component/'src'),'-I',str(ROOT/'firmware/components/espocket_navigation/include'),'-I',str(ROOT/'firmware/managed_components/espressif__esp-boost/src'),str(component/'src/assistant_capability.cpp'),str(temp/'boost.cpp'),str(temp/'test.cpp'),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=5)


if __name__=='__main__':
    unittest.main()
