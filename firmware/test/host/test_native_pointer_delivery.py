"""Verify the production per-mount delivery gate and existing Shell arbiter."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare


class NativePointerDeliveryTest(unittest.TestCase):
    def test_cancel_resume_and_two_fingers(self):
        with tempfile.TemporaryDirectory(prefix='native-pointer-') as directory:
            work = Path(directory)
            component = 'espressif__brookesia_gui_interface'
            gui = prepare(ROOT / 'firmware/managed_components' / component,
                          ROOT / 'firmware/patches' / component / '0.8.2/manifest.json', work / 'gui')
            source = work / 'test.cpp'
            source.write_text(r'''
#include <cassert>
#include "brookesia/gui_interface/native_pointer.hpp"
#include "espocket/shell_gesture.hpp"
using namespace esp_brookesia::gui;
NativePointerFrame sample(uint32_t seq, bool pressed=false) {
    NativePointerFrame f;f.sequence=seq;f.valid=true;
    if(pressed)f.points={{10,20,1},{30,40,2}};
    return f;
}
int main(){
    NativePointerDelivery delivery;
    assert(delivery.filter(sample(1,true),1).cancelled);
    assert(delivery.filter(sample(1),1).cancelled); // same-sequence empty is not acknowledgement
    assert(!delivery.filter(sample(2),1).cancelled);
    auto two=delivery.filter(sample(3,true),1);assert(!two.cancelled && two.points.size()==2);
    auto one=sample(4,true);one.points.pop_back();assert(delivery.filter(one,1).points.size()==1);
    auto denied=delivery.filter(sample(5,true),std::nullopt);assert(denied.cancelled && denied.points.empty());
    assert(delivery.filter(sample(6,true),1).cancelled);
    assert(!delivery.filter(sample(7),1).cancelled);
    assert(delivery.filter(sample(8,true),1).points.size()==2);
    // An overlay was opened AND closed while the App did not poll.
    assert(delivery.filter(sample(9,true),2).cancelled);
    assert(!delivery.filter(sample(10),2).cancelled);
    auto invalid=sample(11,true);invalid.valid=false;assert(delivery.filter(invalid,2).cancelled);
    assert(delivery.filter(sample(12,true),2).cancelled);
    assert(!delivery.filter(sample(13),2).cancelled);
    // Sequence wrap does not use an unsafe ordered comparison.
    assert(delivery.filter(sample(UINT32_MAX,true),3).cancelled);
    assert(!delivery.filter(sample(0),3).cancelled);
    espocket::ShellGestureState state;
    assert(espocket::native_pointer_access_epoch(state,true,true));
    assert(!espocket::native_pointer_access_epoch(state,false,true));
    assert(!espocket::native_pointer_access_epoch(state,true,false));
    for(auto* flag:{&state.modal_active,&state.keyboard_active,&state.consumed,&state.pointer_cancel_pending}){
        flag->store(true);assert(!espocket::native_pointer_access_epoch(state,true,true));flag->store(false);
    }
    state.surface.store(espocket::ShellSurface::QuickSettings);
    assert(!espocket::native_pointer_access_epoch(state,true,true));
    state.surface.store(espocket::ShellSurface::WatchFace);
    auto epoch=*espocket::native_pointer_access_epoch(state,true,true);
    espocket::reset_shell_gesture(state,true);assert(state.input_epoch.load()!=epoch);
    state.consumed.store(false);
    espocket::process_shell_gesture(state,{.phase=espocket::ShellGesturePhase::Press},{.app_visible=true});
    espocket::process_shell_gesture(state,{.phase=espocket::ShellGesturePhase::Pressing,
        .direction=espocket::ShellGestureDirection::Down,.start_y=1,.distance_px=100001},{.app_visible=true});
    assert(!espocket::native_pointer_access_epoch(state,true,true));
    assert(state.input_epoch.load()!=epoch);
}
''')
            shell = ROOT / 'firmware/components/shell_circular'
            binary = work / 'test'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                            '-I', str(gui / 'include'), '-I', str(shell / 'include'),
                            str(source), str(shell / 'src/shell_gesture.cpp'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)

    def test_synthetic_press_reaches_an_existing_native_mount(self):
        with tempfile.TemporaryDirectory(prefix='native-synthetic-pointer-') as directory:
            work = Path(directory)
            component = 'espressif__brookesia_gui_interface'
            gui = prepare(ROOT / 'firmware/managed_components' / component,
                          ROOT / 'firmware/patches' / component / '0.8.2/manifest.json', work / 'gui')
            shell = ROOT / 'firmware/components/shell_circular'
            text = (shell / 'src/shell_navigation.cpp').read_text()
            inject = text[text.index('std::expected<void, std::string> CircularShell::inject_synthetic_touch('):
                          text.index('std::expected<void, std::string> CircularShell::finish_synthetic_touch(')]
            header = (shell / 'include/espocket/circular_shell.hpp').read_text()
            start = header.index('    struct CallbackState {')
            callback_state = header[start:header.index('    };', start) + len('    };')]
            source = work / 'test.cpp'
            source.write_text(r'''
#include <cassert>
#include <expected>
#include <memory>
#include <mutex>
#include <string>
#include "brookesia/gui_interface/native_pointer.hpp"
#include "espocket/shell_gesture.hpp"
using namespace esp_brookesia::gui;
namespace espocket {
struct DisplayService {
 struct TouchPoint {int32_t x,y;};
 int injections=0;
 static DisplayService &get_instance(){static DisplayService instance;return instance;}
 std::expected<void,std::string> inject_touch(const std::string &,int32_t,int32_t){++injections;return {};}
 std::expected<void,std::string> inject_touch(const std::string &,std::vector<TouchPoint>){++injections;return {};}
};
struct CircularShell {
''' + callback_state + r'''
 std::shared_ptr<CallbackState> callback_state_=std::make_shared<CallbackState>();
 // This partial boundary starts in the Running Instance state set by on_start.
 CircularShell(){callback_state_->owner=this;}
 std::shared_ptr<ShellGestureState> home_gesture_state_=std::make_shared<ShellGestureState>();
 std::string touch_output_name_="display";ShellTouchTracker synthetic_touch_tracker_;
 std::expected<void,std::string> handle_gesture(const ShellGestureEvent &event){
  process_shell_gesture(*home_gesture_state_,event,{.app_visible=true});return {};
 }
 std::expected<void,std::string> inject_synthetic_touch(int32_t,int32_t,bool,bool);
};
''' + inject + r'''
}
int main(){
 espocket::CircularShell shell;auto &state=*shell.home_gesture_state_;
 NativePointerDelivery delivery;
 auto epoch=espocket::native_pointer_access_epoch(state,true,true);
 NativePointerFrame frame;frame.valid=true;frame.sequence=1;
 assert(delivery.filter(frame,epoch).cancelled);
 ++frame.sequence;assert(!delivery.filter(frame,epoch).cancelled);
 // A new ordinary press must not revoke an already released Native mount.
 assert(shell.inject_synthetic_touch(233,134,true,true));
 ++frame.sequence;frame.points={{233,134,1}};
 auto press=delivery.filter(frame,espocket::native_pointer_access_epoch(state,true,true));
 assert(!press.cancelled && press.points.size()==1);
 const auto injections=espocket::DisplayService::get_instance().injections;
 const auto epoch_before_denial=state.input_epoch.load();
 state.pending_gesture=9;
 for(bool missing_callback:{false,true}){
  if(missing_callback)shell.callback_state_.reset();
  else shell.callback_state_->owner=nullptr;
  auto denied=shell.inject_synthetic_touch(233,134,true,true);
  assert(!denied && denied.error()=="invalid_state");
  assert(espocket::DisplayService::get_instance().injections==injections);
  assert(state.pending_gesture==9 && state.synthetic_input_active);
  assert(state.input_epoch==epoch_before_denial);
 }
}
''')
            binary = work / 'test'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                            '-I', str(gui / 'include'), '-I', str(shell / 'include'),
                            str(source), str(shell / 'src/shell_gesture.cpp'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)

    def test_synthetic_sequence_primes_release_before_native_menu_press(self):
        with tempfile.TemporaryDirectory(prefix='native-synthetic-sequence-') as directory:
            work = Path(directory)
            gui = prepare(ROOT / 'firmware/managed_components/espressif__brookesia_gui_interface',
                          ROOT / 'firmware/patches/espressif__brookesia_gui_interface/0.8.2/manifest.json', work / 'gui')
            source = work / 'test.cpp'
            source.write_text(r'''
#include <cassert>
#include "brookesia/gui_interface/native_pointer.hpp"
#include "espocket/touch_input_sequence.hpp"
#include "espocket/orbit_input.hpp"
using namespace esp_brookesia::gui;
using namespace espocket;
int main(){
 TestInputQueue queue; NativePointerDelivery delivery; orbit::Input input;
 NativePointerFrame frame;frame.valid=false;frame.sequence=0;
 bool selected=false,cleaned=false,cleanup_cancelled=false;uint32_t sequence=0;
 auto neutral=[&](const TouchInputStep&)->std::expected<void,std::string>{
  frame.valid=true;frame.sequence=++sequence;frame.points.clear();return {};
 };
 TouchInputSequence touch(queue,[&](const TouchInputStep& step,bool)->std::expected<void,std::string>{
  frame.valid=true;frame.sequence=++sequence;frame.points.clear();
  if(step.pressed)frame.points={{step.x,step.y,1}};return {};
 },[&](bool cancelled)->std::expected<void,std::string>{cleanup_cancelled=cancelled;cleaned=true;return {};},neutral);
 assert(touch.start({{233,134,0,true},{233,134,80,false}},466,466,0));
 // The real device has no valid hardware sample until its first interrupt.
 // Poll the real delivery gate and menu input while the raw test sequence runs.
 for(uint64_t now=0;now<=400;now+=10){
  assert(touch.tick(now));
  auto delivered=delivery.filter(frame,1);
  std::vector<orbit::Point> points;
  for(auto p:delivered.points)points.push_back({p.x,p.y,p.track_id});
  auto result=input.read(delivered.valid,delivered.cancelled,delivered.sequence,points,false);
  if(result.selection){assert(*result.selection==orbit::Kind::Moon);selected=true;}
 }
 assert(selected && cleaned && !cleanup_cancelled && !queue.busy());
 bool cancelled=false;unsigned presses=0;
 TouchInputSequence failed(queue,[&](const TouchInputStep&,bool)->std::expected<void,std::string>{
  ++presses;return {};
 },[&](bool value)->std::expected<void,std::string>{cancelled=value;return {};},
 [&](const TouchInputStep&)->std::expected<void,std::string>{return std::unexpected("io");});
 assert(failed.start({{233,134,0,true},{233,134,80,false}},466,466,0));
 assert(!failed.tick(0) && cancelled && presses==0 && !queue.busy());
 assert(touch.start({{233,134,0,true},{233,134,80,false}},466,466,1000));
 assert(touch.tick(1000)); // A cancelled preparation must remove its override too.
 assert(touch.cancel() && cleanup_cancelled && !queue.busy());
}
''')
            adapter = ROOT / 'firmware/components/espocket_test_adapter'
            binary = work / 'test'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23',
                            '-I', str(gui / 'include'), '-I', str(adapter / 'include'),
                            '-I', str(ROOT / 'firmware/native_apps/solar_system/include'),
                            str(source), str(adapter / 'src/touch_input_sequence.cpp'),
                            str(adapter / 'src/test_input_queue.cpp'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)

    def test_existing_pointer_manager_publishes_assigned_cache(self):
        with tempfile.TemporaryDirectory(prefix='native-pointer-cache-') as directory:
            work = Path(directory)
            component = 'espressif__brookesia_gui_lvgl'
            lvgl = prepare(ROOT / 'firmware/managed_components' / component,
                           ROOT / 'firmware/patches' / component / '0.8.5/manifest.json', work / 'lvgl')
            text = (lvgl / 'src/port/private/multi_touch_pointer.hpp').read_text()
            getter = text[text.index('    NativePointerFrame cached_pointer_frame() const'):
                          text.index('    static size_t resolve_input_count(')]
            slot = text[text.index('    struct Slot {'):text.index('    static constexpr int32_t NEAREST_MATCH_DISTANCE_PX')]
            assignment = text[text.index('    void assign_snapshot_points('):
                              text.index('#if LVGL_VERSION_MAJOR >= 9 && LV_USE_GESTURE_RECOGNITION\n    void update_gesture_recognizers')]
            # Stub only boundary structs; execute actual slot assignment and cache projection.
            source = work / 'test.cpp'
            source.write_text(r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <limits>
#include <optional>
#include <vector>
using lv_coord_t=int32_t;
struct lv_point_t {int32_t x=0,y=0;};
struct NativePointerPoint {int32_t x,y;uint8_t track_id;};
struct NativePointerFrame {std::vector<NativePointerPoint> points;uint32_t sequence=0;uint64_t updated_at_ms=0;bool valid=false,cancelled=true;};
namespace service {struct Display {struct TouchPoint {int16_t x,y;uint8_t track_id=0;};};}
struct Manager {
 static constexpr size_t MAX_INPUT_COUNT=5,INVALID_SLOT=5;
 static constexpr int32_t NEAREST_MATCH_DISTANCE_PX=96;
''' + slot + getter + assignment + r'''
 std::array<Slot,MAX_INPUT_COUNT> slots_{};size_t input_count_=5;uint8_t next_synthetic_track_id_=1;
 bool sample_valid_=true,has_snapshot_sequence_=true;
 struct Snapshot {uint32_t sequence=8;uint64_t updated_at_ms=100;bool valid=true;}snapshot_;
};
int main(){
 Manager m;m.assign_snapshot_points({{100,100,1},{300,300,2}});
 auto f=m.cached_pointer_frame();assert(f.valid && f.sequence==8 && f.updated_at_ms==100 && f.points.size()==2);
 m.assign_snapshot_points({{320,310,2}});f=m.cached_pointer_frame();assert(f.points.size()==1 && f.points[0].track_id==2);
 assert(f.points[0].x==320 && f.points[0].y==310);
 m.assign_snapshot_points({});assert(m.cached_pointer_frame().points.empty());
 m.sample_valid_=false;assert(!m.cached_pointer_frame().valid);
 m.sample_valid_=true;m.snapshot_.valid=false;assert(!m.cached_pointer_frame().valid);
}
''')
            binary = work / 'test'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', str(source), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)
            self.assertNotIn('get_touch_snapshot', getter)
