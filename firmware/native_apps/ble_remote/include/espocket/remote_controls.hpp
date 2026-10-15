#pragma once
#include "espocket/mouse_model.hpp"
#include <optional>

namespace espocket::remote {
enum class Action { mode, settings, host, sensitivity, pair, forget, confirm_forget, back };
class Controls {
public:
    bool menu = false, confirming = false;
    bool captured() const { return menu || pressed_.has_value(); }
    void cancel() { down_=false; pressed_.reset(); have_sequence_ = false; wait_release_ = true; }
    void reset() { menu = confirming = false; cancel(); }
    std::optional<Action> advance(bool valid,bool cancelled,uint32_t sequence,const std::vector<hid::Point> &points)
    {
        if (!valid || cancelled) { cancel(); return {}; }
        if (have_sequence_ && sequence == sequence_) return {};
        have_sequence_ = true; sequence_ = sequence;
        if (wait_release_) { if(points.empty()) { wait_release_=false; down_=false; } return {}; }
        if (points.empty()) { auto out=pressed_; pressed_.reset(); down_=false; return out; }
        if (points.size()!=1) { pressed_.reset(); wait_release_=true; return {}; }
        const auto &p=points.front(); auto hit=hit_test(p.x,p.y);
        if (!down_) { down_=true; track_=p.track_id; pressed_=hit; }
        else if (p.track_id != track_ || pressed_ != hit) { pressed_.reset(); wait_release_=true; }
        return {};
    }
private:
    std::optional<Action> hit_test(int x,int y) const
    {
        if(x<115 || x>351) return {};
        if(!menu) {
            if(y>=85 && y<135) return Action::mode;
            if(y>=345 && y<395) return Action::settings;
            return {};
        }
        if(confirming) {
            if(y>=205 && y<250) return Action::confirm_forget;
            if(y>=290 && y<335) return Action::back;
            return {};
        }
        if(y>=125 && y<165) return Action::host;
        if(y>=170 && y<210) return Action::sensitivity;
        if(y>=215 && y<255) return Action::pair;
        if(y>=260 && y<300) return Action::forget;
        if(y>=315 && y<355) return Action::back;
        return {};
    }
    std::optional<Action> pressed_;
    bool down_=false, wait_release_=true, have_sequence_=false;
    int track_=0;
    uint32_t sequence_=0;
};
}
