"""Run production remote lifecycle/control/settings with Core/hardware doubles."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
COMPONENTS=ROOT.parents[1]/'components'


def run(code):
    with tempfile.TemporaryDirectory(prefix='remote-app-test-') as directory:
        d=Path(directory);cpp=d/'test.cpp';binary=d/'test';cpp.write_text(code)
        subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-Wall','-Wextra','-Werror',
                        '-I',str(ROOT/'include'),'-I',str(COMPONENTS/'espocket_imu/include'),
                        '-I',str(COMPONENTS/'espocket_hid/include'),str(cpp),
                        str(COMPONENTS/'espocket_imu/src/imu_source.cpp'),
                        str(COMPONENTS/'espocket_hid/src/mouse_endpoint.cpp'),
                        str(COMPONENTS/'espocket_hid/src/mouse_model.cpp'),'-o',str(binary)],check=True)
        subprocess.run([str(binary)],check=True,timeout=10)


class RemoteAppTest(unittest.TestCase):
    def test_control_capture_release_cancel_and_bounded_settings(self):
        run(r'''
#include <cassert>
#include "espocket/remote_controls.hpp"
#include "espocket/remote_settings.hpp"
using namespace espocket;
int main(){
 remote::Controls c;c.advance(true,false,1,{});assert(!c.advance(true,false,2,{{233,110,1}})&&c.captured());
 assert(c.advance(true,false,3,{})==remote::Action::mode&&!c.captured());
 c.advance(true,false,4,{{233,110,2}});c.advance(false,true,5,{});assert(!c.advance(true,false,6,{}));
 c.advance(true,false,7,{{233,110,3}});c.advance(true,false,8,{{233,200,3}});assert(!c.advance(true,false,9,{}));
 c.menu=true;c.advance(true,false,10,{{233,280,4}});assert(c.advance(true,false,11,{})==remote::Action::forget);
 c.confirming=true;assert(!c.advance(true,false,12,{{233,230,5},{240,230,6}}));assert(!c.advance(true,false,13,{}));
 remote::Settings s;const std::string a="0:11:22:33:44:55:66",b="1:22:33:44:55:66:77";
 s.selected=b;s.set(a,0);s.set(b,4);auto bytes=s.save();remote::Settings copy;copy.load(bytes);
 assert(copy.selected==b&&copy.sensitivity(a)==0&&copy.sensitivity(b)==4);copy.forget(b);assert(copy.selected.empty()&&copy.sensitivity(b)==2);
 copy.load("v1\nselected ../../keys\n0:11:22:33:44:55:66 99\n");assert(copy.selected.empty()&&copy.sensitivity(a)==2);
 copy.load(std::string(3000,'a'));assert(copy.selected.empty());
}
''')

    def test_actual_lifecycle_pause_escalation_input_failure_and_host_confirmation(self):
        source=(ROOT/'src/ble_remote_app.cpp').read_text()
        methods=source[source.index('namespace {'):]
        run(r'''
#include <cassert>
#include <map>
#include <algorithm>
#include "espocket/sampling_session.hpp"
#include "espocket/remote_controls.hpp"
#include "espocket/remote_settings.hpp"
uint64_t now=1000000;int64_t esp_timer_get_time(){return now;}
namespace espocket {
struct Endpoint:hid::Endpoint {
 hid::Snapshot st{.phase=hid::Phase::ready,.session=1,.connected=true,.ready=true,
 .peer=hid::Peer{"0:11:22:33:44:55:66"},.peers={{"0:11:22:33:44:55:66"},{"1:22:33:44:55:66:77"}},.error={}};
 int starts=0,stops=0,clears=0,pairs=0,sends=0,pauses=0,disconnects=0;bool fail_send=false;std::string selected,forgot;
 std::expected<void,hid::Error>start(const std::string&key={})override{++starts;selected=key;return {};}
 std::expected<void,hid::Error>stop()override{++stops;return {};}
 std::expected<void,hid::Error>pause(hid::PausePolicy p)override{++pauses;if(p==hid::PausePolicy::disconnect)++disconnects;return {};}
 std::expected<void,hid::Error>resume()override{return {};}
 hid::Snapshot snapshot()const override{return st;}
 std::expected<void,hid::Error>send(const hid::MouseReport&,uint64_t session)override{assert(session==st.session);++sends;return fail_send?std::expected<void,hid::Error>{std::unexpected(hid::Error::io)}:std::expected<void,hid::Error>{};}
 hid::ReleaseResult clear_buttons()override{++clears;return hid::ReleaseResult::queued;}
 std::expected<void,hid::Error>pair()override{++pairs;return {};}
 std::expected<void,hid::Error>select_peer(const std::string&key)override{selected=key;return {};}
 std::expected<void,hid::Error>forget(const std::string&key)override{forgot=key;return {};}
};
struct BleRemoteContent{void paint(const hid::MouseModel&,const hid::Snapshot&,const remote::Controls&,const std::string&,const std::string&) {}};
namespace core {
using TimerId=int;struct AppPauseReasons{bool covered=false,screen_off=false,manual_pause=false;};
struct State{uint64_t instance=1;bool covered=false,screen_off=false,manual_pause=false;std::optional<uint64_t>activity_epoch=5;bool suspended()const{return covered||screen_off||manual_pause;}};
enum class StoragePathKind{AppData};struct StorageFileLocation{StoragePathKind kind;std::string volume_id,relative_path;};struct Stat{bool exists=false;size_t size=0;};
struct System {
 std::optional<State>state=State{};int activity=0,writes=0;bool fail_write=false;std::map<std::string,std::string>files;
 auto execution_state(){return state;}void report_user_activity(uint64_t,uint64_t){++activity;}
 std::expected<Stat,std::string>storage_stat(const StorageFileLocation&l){return Stat{files.contains(l.relative_path),files[l.relative_path].size()};}
 std::expected<std::string,std::string>storage_read(const StorageFileLocation&l){return files[l.relative_path];}
 std::expected<void,std::string>storage_write(const StorageFileLocation&l,std::string data){++writes;if(fail_write)return std::unexpected("write");files[l.relative_path]=data;return {};}
 std::expected<void,std::string>storage_rename(const StorageFileLocation&a,const StorageFileLocation&b){files[b.relative_path]=files[a.relative_path];files.erase(a.relative_path);return {};}
};
struct Frame{bool valid=true,cancelled=false;uint32_t sequence=1;std::vector<hid::Point>points;};
struct Gui{
 bool fail_mount=false,fail_read=false;int mounts=0,unmounts=0,paints=0;Frame frame;
 std::expected<int,std::string>mount_native_content(std::string_view,std::shared_ptr<BleRemoteContent>){++mounts;if(fail_mount)return std::unexpected("mount");return 1;}
 void unmount_native_content(int){++unmounts;}
 std::expected<Frame,std::string>read_native_pointer_frame(int){if(fail_read)return std::unexpected("read");return frame;}
 template<class F>std::expected<void,std::string>invoke_native_content(int,F f){BleRemoteContent c;f(c);++paints;return {};}
};
struct Timer{bool fail=false;int next=1,stops=0;std::expected<int,std::string>start_periodic(std::string_view,int){if(fail)return std::unexpected("timer");return next++;}void stop(int){++stops;}};
struct AppContext{System s;Gui g;Timer t;auto&system_service(){return s;}auto&gui(){return g;}auto&timer(){return t;}};
}
struct BleRemoteApp {
 hid::MouseModel model_;std::shared_ptr<hid::Endpoint>endpoint_;imu::SamplingSession imu_;
 remote::Controls controls_;remote::Settings settings_;std::string active_peer_,forget_target_,pending_forget_,message_;
 uint64_t report_session_=0;bool pending_pair_=false;std::shared_ptr<BleRemoteContent>content_;int mount_=0,timer_=0;
 uint64_t instance_=0;int64_t last_tick_us_=0;uint32_t last_sequence_=0;bool running_=false,endpoint_started_=false;
 explicit BleRemoteApp(std::shared_ptr<hid::Endpoint>e):endpoint_(e){}
 std::expected<void,std::string>on_start(core::AppContext&);std::expected<void,std::string>on_pause(core::AppContext&);
 std::expected<void,std::string>on_pause_reasons_changed(core::AppContext&,const core::AppPauseReasons&);
 std::expected<void,std::string>on_resume(core::AppContext&);std::expected<void,std::string>on_stop(core::AppContext&);
 std::expected<void,std::string>on_timer(core::AppContext&,int,std::string_view);
 std::string selected_host(const hid::Snapshot&)const;void save_settings(core::AppContext&);void perform(remote::Action,core::AppContext&);
};
''' + methods + r'''
int main(){using namespace espocket;auto e=std::make_shared<Endpoint>();BleRemoteApp app(e);core::AppContext c;
 c.s.state.reset();assert(!app.on_start(c)&&e->starts==0);c.s.state=core::State{};
 c.g.fail_mount=true;assert(!app.on_start(c)&&e->starts==0);c.g.fail_mount=false;c.t.fail=true;
 assert(!app.on_start(c)&&e->starts==0&&!app.content_);c.t.fail=false;assert(app.on_start(c)&&e->starts==1);
 auto tick=[&](std::vector<hid::Point>p){now+=15000;c.g.frame.points=p;++c.g.frame.sequence;assert(app.on_timer(c,app.timer_,"tick"));};
 tick({});tick({{233,233,1}});tick({});assert(e->sends==2); // actual production tap reports
 tick({{233,233,2}});for(int i=0;i<24;++i){now+=15000;assert(app.on_timer(c,app.timer_,"hold"));}assert(app.model_.state().button_down);
 c.s.state->covered=true;assert(app.on_pause(c));assert(e->pauses==1&&e->disconnects==0&&!app.model_.state().button_down);
 assert(app.on_pause_reasons_changed(c,{true,true,false}));assert(e->disconnects==1); // escalate while already paused
 c.s.state->covered=false;assert(app.on_resume(c));int sends=e->sends;tick({{260,233,2}});assert(e->sends==sends);tick({});
 // Actual controls: release activates Settings. No held mouse report crosses the control area.
 tick({{233,370,3}});tick({});assert(app.controls_.menu);int clears=e->clears;tick({});tick({});assert(e->clears==clears); // idle settings do not flood neutral reports
 app.perform(remote::Action::host,c);assert(e->selected=="1:22:33:44:55:66:77"&&app.settings_.selected==e->selected);
 app.perform(remote::Action::sensitivity,c);assert(app.settings_.sensitivity(e->selected)==3&&!c.s.files["mouse-settings.txt"].empty());
 app.perform(remote::Action::forget,c);assert(app.controls_.confirming&&e->forgot.empty());auto target=app.forget_target_;
 app.perform(remote::Action::back,c);assert(!app.controls_.confirming&&e->forgot.empty());
 app.perform(remote::Action::forget,c);app.perform(remote::Action::confirm_forget,c);assert(e->forgot==target);
 app.perform(remote::Action::back,c);tick({});e->fail_send=true;tick({{233,233,4}});tick({});assert(!app.message_.empty()&&!app.model_.state().button_down);
 int timer=app.timer_;assert(app.on_stop(c));int stopped=e->stops;assert(app.on_timer(c,timer,"late"));assert(e->stops==stopped&&!app.content_);
 c.s.state->instance=2;e->fail_send=false;assert(app.on_start(c));int activity=c.s.activity;assert(app.on_timer(c,timer,"old id"));assert(c.s.activity==activity);assert(app.on_stop(c));
}
''')


if __name__=='__main__':unittest.main()
