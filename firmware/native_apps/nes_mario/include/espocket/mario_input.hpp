#pragma once

#include <cstdint>
#include <span>

namespace espocket::mario {

struct TouchPoint {
    int x = 0;
    int y = 0;
};

struct InputState {
    bool up = false;
    bool down = false;
    bool left = false;
    bool right = false;
    bool a = false;
    bool b = false;
    bool select = false;
    bool start = false;

    bool operator==(const InputState &) const = default;
};

// Stateful input mapping for the board's single touch point. Tilt supplies
// horizontal movement while touch supplies A/B. A bottom-to-top slide keeps B
// latched while producing A, which makes running jumps possible with one finger.
class InputMapper {
public:
    void reset();

    InputState map(
        std::span<const TouchPoint> points,
        bool imu_available,
        float right_mg,
        bool start_pressed
    );

private:
    bool imu_left_ = false;
    bool imu_right_ = false;
    bool touch_active_ = false;
    bool run_latched_ = false;
    int previous_y_ = 0;
};

// Stateless convenience mapping used by host callers that do not need the
// bottom-to-top gesture state.
InputState map_input(std::span<const TouchPoint> points, bool imu_available, float right_mg, bool start_pressed);

} // namespace espocket::mario
