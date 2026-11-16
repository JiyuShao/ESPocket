#pragma once

#include <cstdint>
#include <optional>
#include <cstdlib>

namespace espocket::weather {
// A bounded release intent, not a display/input Owner. Shell top/edge gestures
// keep priority; no intermediate view movement or additional tick source.
class PagingGesture {
public:
    enum class Phase { Press, Move, Release, Cancel };
    void input(Phase phase,int x,int y)
    {
        if(phase==Phase::Cancel) {active_=false;suppress_=true;pending_.reset();return;}
        if(x<0 || y<0 || x>466 || y>466) {active_=false;suppress_=true;return;}
        if(phase==Phase::Press) {
            if(pending_) {active_=false;suppress_=true;return;}
            origin_x_=x;origin_y_=y;suppress_=false;
            active_=true;eligible_=x>=32 && x<=434 && y>=55 && y<=420;return;
        }
        if(!active_) return;
        const auto dx=static_cast<int64_t>(x)-origin_x_,dy=static_cast<int64_t>(y)-origin_y_;
        suppress_|=dx*dx+dy*dy>100;
        if(phase==Phase::Release) {
            active_=false;
            if(eligible_ && std::abs(dx)>=55 && std::abs(dx)>std::abs(dy)*2) pending_=dx<0?1:-1;
        }
    }
    bool suppress_click() const {return suppress_ || pending_.has_value();}
    std::optional<int> take() {auto value=pending_;pending_.reset();return value;}
private:
    bool active_=false,eligible_=false,suppress_=false;
    int origin_x_=0,origin_y_=0;
    std::optional<int> pending_;
};
}
