#include "espocket/gravity_maze_model.hpp"
#include <algorithm>
#include <cmath>

namespace espocket::gravity_maze {
namespace {
constexpr float acceleration_scale = 0.00032f;
constexpr uint32_t step_ms = 5, maximum_catchup_ms = 100;
constexpr float step_scale = step_ms / 25.0f;
const float step_friction = std::pow(0.965f, step_scale);
constexpr float maximum_speed = 7.0f;
constexpr float hole_radius = 30.0f;
constexpr float degrees_to_radians = 0.01745329252f;
}

Model::Model() { reset(); }

void Model::reset()
{
    state_ = {};
    state_.marble_x = state_.marble_y = static_cast<float>(center);
    state_.velocity_x = state_.velocity_y = 0;
    state_.score = 0;
    have_reference_ = false;
    cancel_input();
    new_hole();
}

void Model::cancel_input()
{
    have_sequence_ = false;
    wait_release_ = true;
    accumulated_ms_ = 0; control_x_ = control_y_ = 0;
}

uint32_t Model::random()
{
    seed_ ^= seed_ << 13; seed_ ^= seed_ >> 17; seed_ ^= seed_ << 5; return seed_;
}

void Model::new_hole()
{
    const float angle = static_cast<float>(random() % 360) * degrees_to_radians;
    const float radius = 50.0f + static_cast<float>(random() % 120);
    state_.hole_x = static_cast<float>(center) + std::cos(angle) * radius;
    state_.hole_y = static_cast<float>(center) + std::sin(angle) * radius;
}

void Model::advance(uint32_t elapsed_ms, bool valid, bool cancelled, uint32_t sequence,
                   const std::vector<Point> &points, std::optional<imu::Sample> sample)
{
    const bool pointer_allowed = valid && !cancelled;
    const bool has_imu = sample && sample->accel_valid;
    const bool use_imu = has_imu || (state_.imu_available && have_reference_);
    if (!pointer_allowed) {
        if (have_sequence_ || !wait_release_) cancel_input();
        if (!use_imu) return;
    }
    const bool fresh = pointer_allowed && (!have_sequence_ || sequence != last_sequence_);
    if (fresh) { have_sequence_ = true; last_sequence_ = sequence; }
    if (wait_release_ && pointer_allowed && points.empty()) wait_release_ = false;
    if (has_imu) {
        const auto acceleration = imu::board_screen_acceleration(*sample);
        if (!have_reference_) {
            reference_x_ = acceleration.right_mg; reference_y_ = acceleration.down_mg;
            have_reference_ = true;
        }
        imu_x_ = acceleration.right_mg - reference_x_;
        imu_y_ = acceleration.down_mg - reference_y_;
    }
    if (!use_imu && fresh) {
        control_x_ = control_y_ = 0;
        if (!wait_release_ && !points.empty()) {
            control_x_ = (static_cast<float>(points.front().x) - center) * 4.0f;
            control_y_ = (static_cast<float>(points.front().y) - center) * 4.0f;
        }
    }
    if (elapsed_ms == 0) return;
    const float ax = use_imu ? imu_x_ : control_x_;
    const float ay = use_imu ? imu_y_ : control_y_;
    // Simulate the same game time regardless of timer/GUI cadence. Limit debt
    // after a stall; cancel_input also discards fractional time across pause.
    accumulated_ms_ = std::min(maximum_catchup_ms,
        accumulated_ms_ + std::min(elapsed_ms, maximum_catchup_ms));
    while (accumulated_ms_ >= step_ms) {
        accumulated_ms_ -= step_ms;
        state_.velocity_x = (state_.velocity_x + ax * acceleration_scale * step_scale) * step_friction;
        state_.velocity_y = (state_.velocity_y + ay * acceleration_scale * step_scale) * step_friction;
        const float speed = std::hypot(state_.velocity_x, state_.velocity_y);
        if (speed > maximum_speed) {
            state_.velocity_x *= maximum_speed / speed;
            state_.velocity_y *= maximum_speed / speed;
        }
        state_.marble_x += state_.velocity_x * step_scale;
        state_.marble_y += state_.velocity_y * step_scale;
        const float dx = state_.marble_x - center, dy = state_.marble_y - center;
        const float radius = std::sqrt(dx * dx + dy * dy);
        if (radius > rim_radius) {
            const float nx = dx / radius, ny = dy / radius;
            const float dot = state_.velocity_x * nx + state_.velocity_y * ny;
            state_.velocity_x = (state_.velocity_x - 2 * dot * nx) * 0.45f;
            state_.velocity_y = (state_.velocity_y - 2 * dot * ny) * 0.45f;
            state_.marble_x = center + nx * (rim_radius - 1);
            state_.marble_y = center + ny * (rim_radius - 1);
        }
        const float hx = state_.marble_x - state_.hole_x, hy = state_.marble_y - state_.hole_y;
        if (hx * hx + hy * hy < hole_radius * hole_radius) {
            ++state_.score; state_.velocity_x = state_.velocity_y = 0; new_hole();
        }
    }
}
} // namespace espocket::gravity_maze
