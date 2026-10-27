#include "shell_overlay_internal.hpp"
#include "watch_face_catalog.hpp"
#include "companion_resources.hpp"
#include "brookesia/service_helper/system/storage.hpp"
#include <cmath>

using namespace espocket;
using namespace esp_brookesia::system::core;
using Storage = esp_brookesia::service::helper::Storage;
namespace espocket {
const std::array<CompanionFrame, 2> pet_frames = {{{"pet_0",100},{"pet_1",200}}};
const std::array<CompanionAsset, 2> pets = {{
    {1,"Bulbasaur",37,38,233,120,pet_frames,{}},
    {4,"Charmander",41,42,233,120,pet_frames,{}}
}};
const std::array<WatchFaceDescriptor, 1> faces = {{{"tiger","TIGER","watch_tiger",{}}}};
std::span<const WatchFaceDescriptor> watch_face_catalog() { return faces; }
std::span<const CompanionAsset> companion_assets() { return pets; }
WatchFaceDescriptor companion_face_descriptor() {
    return {"pokemon_companions","Pokemon Companions","watch_pokemon",{},"watch_pokemon",{}};
}
}

int main()
{
    // Production Release arbitration owns both tap targets and preserves navigation.
    ShellGestureState input;
    input.watch_face_available = true; input.companion_active = true;
    input.companion_left = 165; input.companion_right = 300;
    input.companion_top = 40; input.companion_bottom = 177;
    input.launcher_return_threshold = 93;
    const auto sequence = [&](int x, int y, int end_x, int end_y,
                              ShellGestureContext context = {}) {
        ShellGestureEvent event{.start_y=y,.stop_y=y,.time_ms=1000,.start_x=x,.stop_x=x};
        process_shell_gesture(input,event,context);
        assert(input.pointer_held.load() == context.display_on);
        event.phase = ShellGesturePhase::Release;
        event.stop_x=end_x; event.stop_y=end_y;
        event.distance_px=std::hypot(end_x-x,end_y-y);
        process_shell_gesture(input,event,context);
        assert(!input.pointer_held.load());
        return static_cast<GestureIntent>(input.pending_gesture.exchange(0));
    };
    assert(sequence(233,100,233,100)==GestureIntent::CompanionPet);
    assert(sequence(233,233,233,233)==GestureIntent::CompanionFeed);
    assert(sequence(233,350,233,350)==GestureIntent::None);
    assert(sequence(233,175,233,183)==GestureIntent::None); // Cross the pet boundary, under 10px.
    assert(sequence(233,100,233,100,{.display_on=false})==GestureIntent::None);
    input.modal_active=true;
    assert(sequence(233,100,233,100)==GestureIntent::None);
    input.modal_active=false; input.watch_face_selecting=true;
    assert(sequence(233,100,233,100)==GestureIntent::WatchFaceConfirm);
    input.watch_face_selecting=false;
    ShellGestureEvent event{.start_y=100,.stop_y=100,.time_ms=2000,.start_x=233,.stop_x=233};
    process_shell_gesture(input,event,{});
    event.phase=ShellGesturePhase::Pressing; event.distance_px=11;
    process_shell_gesture(input,event,{});
    event.phase=ShellGesturePhase::Release; event.distance_px=0;
    process_shell_gesture(input,event,{});
    assert(!input.pending_gesture.load()); // Returning to the target cannot restore a click.
    event.phase=ShellGesturePhase::Press; event.time_ms=3000;
    process_shell_gesture(input,event,{});
    event.phase=ShellGesturePhase::Release; event.distance_px=120;
    event.direction=ShellGestureDirection::Left; event.stop_x=113;
    process_shell_gesture(input,event,{});
    assert(input.pending_gesture.exchange(0)==static_cast<uint8_t>(GestureIntent::BrightnessCard));
    event={.start_y=100,.stop_y=100,.time_ms=4000,.start_x=233,.stop_x=233};
    process_shell_gesture(input,event,{});
    event.phase=ShellGesturePhase::Pressing; event.time_ms=4600;
    process_shell_gesture(input,event,{});
    assert(input.pending_gesture.exchange(0)==static_cast<uint8_t>(GestureIntent::WatchFaceSelect));
    event.phase=ShellGesturePhase::Release;
    process_shell_gesture(input,event,{});
    assert(!input.pending_gesture.load());

    bool display=true;
    ShellHost host; host.display_on=[&]{return display;}; host.app_visible=[]{return false;};
    AppContext context; CircularShell shell(1,host);
    Storage::stored="pokemon_companions";
    assert(shell.on_start(context));
    shell.poll_watch_face();
    assert(shell.watch_face_selection_.current()->id=="pokemon_companions");
    assert(shell.companion_.current()->id==1 && shell.home_gesture_state_->companion_active.load());
    const std::string path="/watch_face/dial_host/dial_pokemon_companions/";
    assert(context.g.bindings.at(path+"date:text")=="Date unavailable");
    assert(context.g.bindings.at(path+"unknown_time:hidden")=="false");
    assert(context.g.bindings.at(path+"battery:text")=="?");
    assert(context.g.bindings.at(path+"sprite:zoom")=="768");
    assert(context.g.bindings.at(path+"sprite:frame")=="pet_0");
    ShellGestureEvent press{.start_y=233,.stop_y=233,.time_ms=1000,.start_x=233,.stop_x=233};
    process_shell_gesture(*shell.home_gesture_state_,press,{}); shell.poll_watch_face();
    assert(context.g.bindings.at(path+"ball_press:opacity")=="48");
    assert(shell.companion_.action()==CompanionAction::Idle && !shell.companion_.dirty());
    press.phase=ShellGesturePhase::Release;
    process_shell_gesture(*shell.home_gesture_state_,press,{});
    assert(shell.home_gesture_state_->pending_gesture.exchange(0)==static_cast<uint8_t>(GestureIntent::CompanionFeed));
    shell.interact_companion(GestureIntent::CompanionPet);
    assert(shell.companion_.action()==CompanionAction::Pet && !shell.companion_.dirty());
    now+=1'200'000; shell.poll_watch_face();
    shell.watch_face_time_synced_=true; shell.watch_face_battery_=80;
    shell.poll_watch_face();
    assert(context.g.bindings.at(path+"unknown_time:hidden")=="true");
    assert(context.g.bindings.at(path+"battery:text")=="80%");
    shell.interact_companion(GestureIntent::CompanionFeed);
    assert(shell.companion_.pose(now).day==1);
    shell.render_companion(path.substr(0,path.size()-1),false,now+300'000);
    assert(context.g.bindings.at(path+"heart_day:opacity")!="0");
    Storage::fail_write=true;
    shell.poll_watch_face();
    assert(shell.companion_.dirty() && Storage::pet_attempts==1 && Storage::pet_writes==0);
    assert(context.g.texts.at("/watch_face/diagnostic")=="Not saved");
    now+=4'000'000; shell.poll_watch_face(); assert(Storage::pet_attempts==1);
    Storage::fail_write=false;
    now+=1'000'000; shell.poll_watch_face();
    assert(!shell.companion_.dirty() && Storage::pet_writes==1 && Storage::stored=="pokemon_companions");
    assert(context.g.texts.at("/watch_face/diagnostic").empty());

    assert(shell.select_watch_face(GestureIntent::WatchFaceSelect)); shell.poll_watch_face();
    shell.interact_companion(GestureIntent::CompanionFeed);
    assert(shell.companion_.action()==CompanionAction::Idle);
    assert(context.g.bindings.at("/watch_face/dial_host/dial_pokemon_companions_selector:face_zoom")=="171");
    assert(shell.confirm_watch_face_selection()); shell.poll_watch_face();
    assert(shell.companion_.current()->id==1); // Selector confirmation and Home never count as Off.

    display=false; shell.watch_face_display_changed(false);
    assert(shell.companion_.current()->id==4);
    shell.watch_face_display_changed(false); shell.poll_watch_face();
    assert(shell.companion_.current()->id==4 && !shell.companion_.dirty());
    display=true; shell.watch_face_display_changed(true); shell.poll_watch_face();
    assert(shell.companion_.current()->id==4);
    now+=320'000; shell.poll_watch_face();
    const auto start=now;
    shell.home_gesture_state_->pointer_held=true;
    now=start+Companion::rotation_us; shell.poll_watch_face();
    assert(shell.companion_.current()->id==4 && shell.companion_.action()==CompanionAction::Idle);
    shell.home_gesture_state_->pointer_held=false;
    shell.watch_face_battery_=19; shell.poll_watch_face();
    assert(shell.companion_.current()->id==1); // Quiet rotation is a static swap.
    assert(shell.show_surface(ShellSurface::QuickSettings)); shell.poll_watch_face();
    const auto retained=shell.companion_.saved();
    shell.interact_companion(GestureIntent::CompanionPet);
    assert(shell.companion_.saved()==retained && !shell.home_gesture_state_->companion_active.load());
    assert(shell.dismiss_quick_settings()); shell.poll_watch_face();
    assert(shell.on_stop(context));
    assert(!shell.companion_initialized_ && !shell.companion_sound_ && context.g.views.empty());
    assert(shell.on_start(context)); shell.poll_watch_face();
    assert(shell.companion_.saved()==retained); // Species and individual day survive a new Shell instance.
    assert(shell.on_stop(context));
}
