#include "espocket/companion.hpp"
#include "companion_resources.hpp"
#include "espocket/watch_face.hpp"
#include <set>
#include <string>
#include <cassert>
#include <algorithm>
#include <iostream>
using namespace espocket;
int main()
{
    // Binding values are registered resource IDs, unlike template expressions.
    std::set<std::string> registered;
    for(const auto &image:companion_resources().images) registered.insert(image.id);
    const auto dial=companion_face_descriptor();
    assert(dial.layers.size()==6 && dial.selector_layers.size()==6);
    WatchFaceSnapshot clock; clock.time_valid=true; clock.time.tm_hour=12; clock.time.tm_min=34;
    for(const auto &layer:dial.layers) {
        for(const auto frame:layer.frames) assert(registered.contains(std::string(frame)));
        const auto index=watch_face_frame(layer,clock); assert(index);
        if(layer.node=="hour_tens") assert(*index==1);
        if(layer.node=="hour_units") assert(*index==2);
        if(layer.node=="minute_tens") assert(*index==3);
        if(layer.node=="minute_units") assert(*index==4);
    }
    const auto assets = companion_assets();
    for(const auto &asset:assets) for(const auto &frame:asset.frames)
        assert(registered.contains(std::string(frame.image)));
    assert(assets.size() == 8);
    Companion pet(assets);
    CompanionEnvironment env{.enabled=true,.visible=true,.time_valid=true,.battery=85};
    int64_t now = 1'000'000;
    pet.tick(now,env);
    assert(pet.current()->id == 1);
    pet.tick(now+Companion::rotation_us-1,env);
    assert(pet.action()==CompanionAction::Idle);
    now += Companion::rotation_us;
    pet.tick(now,env); assert(pet.action()==CompanionAction::Exit);
    pet.display(false,now+1); assert(pet.current()->id==4);
    pet.display(false,now+2); assert(pet.current()->id==4);
    env.display_on=false;
    pet.tick(now+4LL*60*60*1'000'000,env); assert(pet.current()->id==4);
    now += 4LL*60*60*1'000'000;
    pet.display(true,now);env.display_on=true;pet.tick(now,env);
    assert(pet.action()==CompanionAction::Enter && pet.current()->id==4);
    pet.tick(now+320'000,env); assert(pet.action()==CompanionAction::Idle);
    pet.tick(now+Companion::rotation_us-1,env); assert(pet.current()->id==4);
    pet.tick(now+Companion::rotation_us,env); assert(pet.action()==CompanionAction::Exit);
    now += Companion::rotation_us + 240'000;
    pet.tick(now,env); assert(pet.current()->id==7 && pet.action()==CompanionAction::Enter);
    pet.display(false,now+1); assert(pet.current()->id==25); // A fresh real Off after ID commit.
    pet.display(true,now+2);pet.tick(now+2,env);pet.tick(now+320'002,env);
    now+=320'003;
    assert(pet.interact(CompanionAction::Feed,now,1792202880));
    assert(!pet.interact(CompanionAction::Pet,now+1,1792202880));
    assert(pet.pose(now).day==1);
    const auto saved=pet.saved();
    Companion reboot(assets);reboot.restore(saved);reboot.tick(now,env);
    assert(reboot.current()->id==25 && !reboot.dirty());
    assert(reboot.interact(CompanionAction::Pet,now,1792202880+86399));
    assert(reboot.pose(now).day==0);
    reboot.tick(now+1'200'000,env);
    assert(reboot.interact(CompanionAction::Pet,now+1'200'001,1792202880+86400));
    assert(reboot.pose(now+1'200'001).day==2);
    reboot.tick(now+2'400'001,env);
    assert(reboot.interact(CompanionAction::Pet,now+2'400'002,1792202880-86400));
    assert(reboot.pose(now+2'400'002).day==0); // Clock rollback never rewards again.
    const auto durable=reboot.saved();reboot.restore("1 25 corrupt");assert(reboot.saved()==durable);

    Companion waiting(assets);now=0;waiting.tick(now,env);
    env.pointer_held=true;waiting.tick(Companion::rotation_us,env);
    assert(waiting.current()->id==1 && waiting.action()==CompanionAction::Idle);
    assert(waiting.interact(CompanionAction::Feed,Companion::rotation_us,1792202880));
    env.pointer_held=false;waiting.tick(Companion::rotation_us+2'199'999,env);
    assert(waiting.action()==CompanionAction::Feed);
    waiting.tick(Companion::rotation_us+2'200'000,env);assert(waiting.action()==CompanionAction::Exit);
    waiting.display(false,Companion::rotation_us+2'200'001);assert(waiting.current()->id==4);

    Companion covered(assets);now=0;covered.tick(now,env);env.visible=false;
    covered.tick(Companion::rotation_us*8,env);assert(covered.current()->id==1);
    env.visible=true;covered.tick(Companion::rotation_us*8,env);assert(covered.action()==CompanionAction::Exit);
    covered.tick(Companion::rotation_us*8+240'000,env);assert(covered.current()->id==4);
    covered.tick(Companion::rotation_us*8+560'000,env);assert(covered.action()==CompanionAction::Idle);
    covered.tick(Companion::rotation_us*8+560'001,env);assert(covered.current()->id==4); // No catch-up.
    env.selecting=true;covered.tick(Companion::rotation_us*9+240'000,env);assert(covered.current()->id==4);
    env.selecting=false;env.battery=19;covered.tick(Companion::rotation_us*9+240'001,env);
    assert(covered.current()->id==7 && covered.quiet() && covered.action()==CompanionAction::Idle);
    env.battery=24;covered.tick(Companion::rotation_us*9+240'002,env);assert(covered.quiet());
    env.battery=25;covered.tick(Companion::rotation_us*9+240'003,env);assert(!covered.quiet());
    env.night=true;covered.tick(Companion::rotation_us*9+240'004,env);assert(covered.quiet());
    covered.display(false,Companion::rotation_us*9+240'005);assert(covered.current()->id==25);
    covered.display(true,Companion::rotation_us*9+240'006);covered.tick(Companion::rotation_us*9+240'006,env);
    assert(covered.action()==CompanionAction::Idle);
    env.enabled=false;covered.tick(Companion::rotation_us*9+240'007,env);
    covered.display(false,Companion::rotation_us*9+240'008);assert(covered.current()->id==25);

    // Sample every response and transition path for all eight production assets.
    env={.enabled=true,.visible=true,.time_valid=true,.battery=85};
    Companion layout(assets);now=1'000'000;layout.tick(now,env);
    size_t original_frames=0;
    for(const auto &asset:assets) {
        assert(layout.current()->id==asset.id && asset.pcm.size_bytes()<=96000);
        assert(layout.voice_pcm().data()==asset.pcm.data());
        assert(asset.feed_pcm.empty()==(asset.id!=25 && asset.id!=143));
        original_frames+=asset.frames.size();
        assert(layout.interact(CompanionAction::Feed,now,1792202880));
        const auto feeding=asset.feed_pcm.empty()?asset.pcm:asset.feed_pcm;
        assert(layout.voice_pcm().data()==feeding.data() && layout.voice_pcm().size()==feeding.size());
        const int scale=std::min(150/asset.width,150/asset.height);
        const int bottom=172;
        for(int i=0;i<=2200;i+=10) {
            const auto pose=layout.pose(now+i*1000);
            assert(bottom+pose.y_offset<=173); // Logo top=185, minimum gap=12.
            if(pose.berry_opacity) assert(pose.berry_x+28<=173 || pose.berry_y+28<=173);
            assert(pose.heart_y+24<=173);
        }
        layout.tick(now+2'200'000,env);
        assert(layout.pose(now+2'200'000).frame<asset.frames.size());
        layout.display(false,now+2'200'001);layout.display(true,now+2'200'002);
        layout.tick(now+2'200'002,env);layout.tick(now+2'520'002,env);now+=3'000'000;
    }
    assert(original_frames==436 && layout.current()->id==1);
    std::cout<<"Companion model: 436 frames, 8 roles, transitions, clock, persistence and effect geometry passed\n";
}
