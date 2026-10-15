#include "espocket/mouse_model.hpp"
#include <algorithm>
#include <cmath>

namespace espocket::hid {
namespace {
constexpr float ring_inner = 152, wheel_degrees = 18, touch_gain = 1.8f;
constexpr uint32_t drag_hold_ms = 350;
constexpr unsigned calibration_samples = 12;
}
MouseModel::MouseModel() { reset(); }
void MouseModel::reset()
{
    state_ = {}; connected_ = false; cancel_input(); reset_air();
}
void MouseModel::reset_air()
{
    state_.calibrating = true; sample_generation_ = sample_timestamp_ = 0;
    bias_x_ = bias_y_ = 0; calibration_count_ = 0; fraction_x_ = fraction_y_ = 0;
}
void MouseModel::cancel_input()
{
    have_sequence_ = active_ = moved_ = two_finger_ = false;
    secondary_track_.reset(); wait_release_ = true; state_.button_down = false; held_ms_ = 0;
    fraction_x_ = fraction_y_ = ring_acc_ = 0; reset_air();
}
void MouseModel::set_sensitivity(uint8_t value) { state_.sensitivity = std::min<uint8_t>(value,4); }
void MouseModel::toggle_mode()
{
    cancel_input(); state_.mode = state_.mode == Mode::trackpad ? Mode::air : Mode::trackpad;
}
void MouseModel::cycle_sensitivity() { set_sensitivity((state_.sensitivity + 1) % 5); }
int MouseModel::clamp_report(int value) { return std::clamp(value,-127,127); }
float MouseModel::angle(int x,int y) { return std::atan2(float(y-center),float(x-center)) * 57.2957795f; }
std::vector<MouseReport> MouseModel::advance(uint32_t elapsed_ms,bool valid,bool cancelled,
    uint32_t sequence,const std::vector<Point> &points,std::optional<imu::Sample> sample)
{
    std::vector<MouseReport> reports;
    if (!connected_ || !valid || cancelled) {
        if (connected_ && state_.button_down) reports.push_back({});
        cancel_input(); return reports;
    }
    const bool fresh = !have_sequence_ || sequence != last_sequence_;
    have_sequence_ = true; last_sequence_ = sequence;
    if (wait_release_) {
        if (fresh && points.empty()) wait_release_ = false;
        return reports;
    }
    if (points.empty()) {
        if (active_ && fresh) {
            if (state_.button_down) reports.push_back({});
            else if (!moved_ && held_ms_ < drag_hold_ms) {
                reports.push_back({static_cast<uint8_t>(two_finger_ ? 2 : 1),0,0,0}); reports.push_back({});
            }
            active_ = false; state_.button_down = false;
        }
    } else {
        auto found = std::find_if(points.begin(),points.end(),[this](const auto&p){return p.track_id == active_track_;});
        if (active_ && found == points.end() && two_finger_ && secondary_track_) {
            found = std::find_if(points.begin(),points.end(),[this](const auto &p){return p.track_id==*secondary_track_;});
            if(found!=points.end()) active_track_=found->track_id;
        }
        if (active_ && found == points.end()) {
            if (state_.button_down) reports.push_back({});
            cancel_input(); return reports;
        }
        const auto &p = active_ ? *found : points.front();
        if (!active_ && fresh) {
            active_ = true; active_track_ = p.track_id; last_x_ = p.x; last_y_ = p.y;
            last_angle_ = angle(p.x,p.y); moved_ = false; two_finger_ = points.size()>1;
            held_ms_ = 0; ring_acc_ = 0;
            secondary_track_ = points.size()>1 ? std::optional<int>{points[1].track_id} : std::nullopt;
        } else if (active_) {
            held_ms_ = std::min(drag_hold_ms,held_ms_ + std::min<uint32_t>(elapsed_ms,50));
            if (!two_finger_ && points.size()>1) {
                const auto other=std::find_if(points.begin(),points.end(),[this](const auto &q){return q.track_id!=active_track_;});
                if(other!=points.end()) secondary_track_=other->track_id;
            }
            two_finger_ = two_finger_ || points.size()>1;
            const float radius = std::hypot(float(p.x-center),float(p.y-center));
            if (two_finger_ && state_.button_down) { reports.push_back({}); state_.button_down = false; moved_ = true; }
            if (!two_finger_ && !moved_ && radius < ring_inner && held_ms_ >= drag_hold_ms && !state_.button_down) {
                state_.button_down = true; reports.push_back({1,0,0,0});
            }
            if (fresh && state_.mode == Mode::trackpad && !two_finger_) {
                const int dx = p.x-last_x_, dy = p.y-last_y_;
                const uint8_t buttons = state_.button_down ? 1 : 0;
                if (radius >= ring_inner && !state_.button_down) {
                    float delta = angle(p.x,p.y)-last_angle_;
                    while(delta>180) delta-=360;
                    while(delta< -180) delta+=360;
                    ring_acc_ += delta;
                    const int wheel = clamp_report(static_cast<int>(ring_acc_/wheel_degrees));
                    ring_acc_ -= wheel * wheel_degrees;
                    if(wheel) reports.push_back({buttons,0,0,-wheel});
                    moved_ = moved_ || std::fabs(delta)>.5f;
                    last_x_=p.x; last_y_=p.y;
                } else if (std::abs(dx)>3 || std::abs(dy)>3) {
                    const float gain = touch_gain * (.55f+state_.sensitivity*.3f);
                    reports.push_back({buttons,clamp_report(static_cast<int>(dx*gain)),clamp_report(static_cast<int>(dy*gain)),0});
                    moved_ = true; last_x_=p.x; last_y_=p.y;
                }
                last_angle_=angle(p.x,p.y);
            }
        }
    }
    // IMU freshness is independent of pointer sequence. No gyro samples are replayed.
    if (state_.mode != Mode::air || !state_.imu_available || !sample || !sample->gyro_valid ||
        !sample->timestamp_us || !sample->generation || !std::isfinite(sample->gyro_x_dps) ||
        !std::isfinite(sample->gyro_y_dps) || !std::isfinite(sample->gyro_z_dps)) return reports;
    if (sample->generation != sample_generation_) {
        if (sample->generation < sample_generation_) return reports;
        reset_air(); sample_generation_ = sample->generation;
    }
    if (sample->timestamp_us <= sample_timestamp_) return reports;
    const uint64_t previous = sample_timestamp_; sample_timestamp_ = sample->timestamp_us;
    if (state_.calibrating) {
        if (std::fabs(sample->gyro_y_dps)>10 || std::fabs(sample->gyro_z_dps)>10) {
            bias_x_=bias_y_=0; calibration_count_=0; return reports;
        }
        bias_x_+=sample->gyro_z_dps; bias_y_+=sample->gyro_y_dps;
        if (++calibration_count_ >= calibration_samples) { bias_x_/=calibration_samples; bias_y_/=calibration_samples; state_.calibrating=false; }
        return reports;
    }
    if (!previous || sample_timestamp_-previous>100000) { reset_air(); return reports; }
    const float seconds = std::min<uint64_t>(sample_timestamp_-previous,50000)/1000000.0f;
    const float gain = 8.0f*(.55f+state_.sensitivity*.3f);
    const auto motion = [&](float rate,float &fraction) {
        if (std::fabs(rate)<.8f) { fraction=0; return 0; }
        const float delta = std::clamp(rate*gain*seconds+fraction,-127.0f,127.0f);
        const int whole = static_cast<int>(delta); fraction=delta-whole; return whole;
    };
    const int dx=motion(-(sample->gyro_z_dps-bias_x_),fraction_x_);
    const int dy=motion(sample->gyro_y_dps-bias_y_,fraction_y_);
    if(dx||dy) reports.push_back({static_cast<uint8_t>(state_.button_down?1:0),dx,dy,0});
    return reports;
}
}
