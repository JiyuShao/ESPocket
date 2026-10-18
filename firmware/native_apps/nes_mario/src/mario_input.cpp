#include "espocket/mario_input.hpp"

namespace espocket::mario {
namespace {

constexpr int SCREEN_CENTER = 233;
constexpr int TOUCH_LEFT_EDGE = 155;
constexpr int TOUCH_RIGHT_EDGE = 311;
constexpr float TILT_ENGAGE_MG = 260.0F;
constexpr float TILT_RELEASE_MG = 150.0F;

} // namespace

void InputMapper::reset()
{
    imu_left_ = false;
    imu_right_ = false;
    touch_active_ = false;
    run_latched_ = false;
    previous_y_ = 0;
}

InputState InputMapper::map(
    std::span<const TouchPoint> points,
    bool imu_available,
    float right_mg,
    bool start_pressed
)
{
    InputState state{.start = start_pressed};

    if (!imu_available) {
        imu_left_ = false;
        imu_right_ = false;
    } else {
        if (imu_left_) {
            if (right_mg > -TILT_RELEASE_MG) imu_left_ = false;
        } else if (!imu_right_ && right_mg < -TILT_ENGAGE_MG) {
            imu_left_ = true;
        }
        if (imu_right_) {
            if (right_mg < TILT_RELEASE_MG) imu_right_ = false;
        } else if (!imu_left_ && right_mg > TILT_ENGAGE_MG) {
            imu_right_ = true;
        }
        state.left = imu_left_;
        state.right = imu_right_;
    }

    if (points.empty()) {
        touch_active_ = false;
        run_latched_ = false;
        previous_y_ = 0;
        return state;
    }

    // CST9217 is configured for one point. Keep the mapper deterministic if a
    // synthetic test supplies more than one point.
    const auto &point = points.front();
    if (point.y >= 390 && point.y <= 442 && point.x >= TOUCH_LEFT_EDGE && point.x <= TOUCH_RIGHT_EDGE) {
        touch_active_ = false;
        run_latched_ = false;
        previous_y_ = 0;
        state.start = true;
        return state;
    }
    const bool upper = point.y < SCREEN_CENTER;
    if (touch_active_ && previous_y_ >= SCREEN_CENTER && upper) {
        run_latched_ = true;
    }
    state.a = upper;
    state.b = !upper || run_latched_;

    // If the IMU is unavailable, the outer touch bands provide a usable
    // fallback for simple movement. A/B remain available in the center.
    if (!imu_available) {
        if (point.x < TOUCH_LEFT_EDGE) state.left = true;
        else if (point.x > TOUCH_RIGHT_EDGE) state.right = true;
    }

    touch_active_ = true;
    previous_y_ = point.y;
    return state;
}

InputState map_input(std::span<const TouchPoint> points, bool imu_available, float right_mg, bool start_pressed)
{
    InputMapper mapper;
    return mapper.map(points, imu_available, right_mg, start_pressed);
}

} // namespace espocket::mario
