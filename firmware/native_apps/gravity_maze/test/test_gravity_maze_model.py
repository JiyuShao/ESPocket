import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMU = ROOT.parents[1] / "components" / "espocket_imu"


def run(code):
    with tempfile.TemporaryDirectory(prefix="gravity-maze-test-") as directory:
        d = Path(directory)
        source = d / "test.cpp"
        binary = d / "test"
        source.write_text(code)
        subprocess.run([
            os.environ.get("CXX", "clang++"), "-std=c++23", "-Wall", "-Wextra", "-Werror",
            "-I", str(ROOT / "include"), "-I", str(IMU / "include"), str(source),
            str(ROOT / "src" / "gravity_maze_model.cpp"), str(IMU / "src" / "imu_source.cpp"),
            "-o", str(binary),
        ], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)


class GravityMazeModelTest(unittest.TestCase):
    def test_touch_fallback_bounces_and_scores(self):
        run(r'''
#include <cassert>
#include <cmath>
#include "espocket/gravity_maze_model.hpp"
using namespace espocket::gravity_maze;
int main() {
    Model model; int sequence = 0;
    model.advance(0, true, false, ++sequence, {}); // release gate
    model.advance(25, true, false, ++sequence, {{400, 233, 1}});
    assert(model.state().velocity_x > 0.01f && std::fabs(model.state().velocity_y) < 0.01f);
    auto &state = const_cast<State &>(model.state());
    state.marble_x = state.hole_x; state.marble_y = state.hole_y;
    model.advance(25, true, false, ++sequence, {});
    assert(state.score == 1);
    state.marble_x = 233; state.marble_y = 434; state.velocity_x = 0; state.velocity_y = 4;
    model.advance(25, true, false, ++sequence, {});
    assert(state.marble_y < 434 && state.velocity_y < 0);
}
''')

    def test_fresh_imu_moves_without_pointer_interrupts(self):
        run(r'''
#include <cassert>
#include "espocket/gravity_maze_model.hpp"
using namespace espocket::gravity_maze;
using espocket::imu::Sample;
int main() {
    Model model;
    Sample sample{.accel_x_mg=0, .accel_y_mg=0, .accel_z_mg=1000,
        .timestamp_us=1000, .generation=1, .accel_valid=true};
    // A stationary interrupt-only touch controller has no new pointer report.
    model.advance(25, false, true, 0, {}, sample);
    sample.accel_y_mg=-500;sample.timestamp_us+=25000;
    model.advance(25, false, true, 0, {}, sample);
    assert(model.state().marble_x < Model::center);
    const auto x=model.state().marble_x;
    sample.timestamp_us+=25000;
    model.advance(25, true, false, 1, {}, sample);
    sample.timestamp_us+=25000;
    model.advance(25, true, false, 1, {}, sample);
    assert(model.state().marble_x < x);
    // Cancelling pointer access must never admit a held fallback touch.
    Model fallback;fallback.advance(25, false, true, 0, {{400,233,1}});
    assert(fallback.state().marble_x==Model::center && fallback.state().marble_y==Model::center);
}
''')

    def test_sample_units_reference_and_sequence_cancellation(self):
        run(r'''
#include <cassert>
#include "espocket/gravity_maze_model.hpp"
using namespace espocket::gravity_maze;
using espocket::imu::Sample;
int main() {
    Model model; int sequence = 0; model.advance(0, true, false, ++sequence, {});
    Sample sample{.accel_x_mg=0, .accel_y_mg=0, .accel_z_mg=1000, .accel_valid=true};
    model.advance(25, true, false, ++sequence, {}, sample);
    sample.accel_y_mg = -500;
    model.advance(25, true, false, ++sequence, {}, sample);
    const auto y = model.state().velocity_x;
    model.advance(25, true, false, sequence, {}, sample);
    assert(model.state().velocity_x < y); // IMU sampling does not depend on pointer sequence
    const auto moving = model.state().velocity_x;
    model.advance(0, false, true, ++sequence, {{100,100,1}}, sample);
    assert(model.state().velocity_x == moving); // zero elapsed cancels input without advancing physics
}
''')

    def test_screen_directions_after_neutral_reference(self):
        run(r"""
#include <cassert>
#include <cmath>
#include "espocket/gravity_maze_model.hpp"
using namespace espocket::gravity_maze;
auto tilt(float ax, float ay) {
 Model model;
 espocket::imu::Sample sample{.accel_z_mg=1000,.accel_valid=true};
 model.advance(0,true,false,1,{},sample);
 sample.accel_x_mg=ax;sample.accel_y_mg=ay;
 model.advance(25,true,false,1,{},sample);
 return model.state();
}
int main() {
 // Vertical-inversion regression; screen Y increases towards the bottom.
 const auto down=tilt(500,0),up=tilt(-500,0);
 assert(down.marble_y>Model::center && down.velocity_y>0);
 assert(up.marble_y<Model::center && up.velocity_y<0);
 const auto right=tilt(0,500),left=tilt(0,-500);
 assert(right.marble_x>Model::center && left.marble_x<Model::center);
 assert(std::fabs(down.marble_x-Model::center)<.001f);
 assert(std::fabs(right.marble_y-Model::center)<.001f);
}
""")

    def test_fixed_time_across_dispatch_rates_and_held_touch(self):
        run(r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include "espocket/gravity_maze_model.hpp"
using namespace espocket::gravity_maze;
auto run(unsigned interval,bool touch){Model m;
 espocket::imu::Sample sample{.accel_z_mg=1000,.accel_valid=true};
 m.advance(0,true,false,1,{},sample); // sample the neutral reference, no time advance
 m.advance(5,true,false,1,{},sample);
 sample.accel_y_mg=100;
 for(unsigned t=0;t<1000;){const auto dt=std::min(interval,1000-t);m.advance(dt,true,false,2,touch?std::vector<Point>{{258,233,1}}:std::vector<Point>{},touch?std::nullopt:std::optional{sample});t+=dt;}
 return m.state();}
int main(){for(bool touch:{false,true}){auto a=run(7,touch),b=run(20,touch),c=run(50,touch);
 assert(a.marble_x>Model::center && std::fabs(a.marble_y-Model::center)<.01f);
 assert(std::fabs(a.marble_x-b.marble_x)<.001f && std::fabs(a.marble_x-c.marble_x)<.001f);
 assert(std::fabs(a.velocity_x-c.velocity_x)<.001f);}
 // A stalled callback catches up at most 100ms, including collisions.
 Model stalled,bounded;for(auto *m:{&stalled,&bounded}){m->advance(0,true,false,1,{});
   auto &s=const_cast<State&>(m->state());s.marble_x=430;s.velocity_x=7;}
 stalled.advance(60000,true,false,2,{{300,233,1}});
 bounded.advance(100,true,false,2,{{300,233,1}});
 assert(stalled.state().marble_x==bounded.state().marble_x);
 assert(stalled.state().velocity_x==bounded.state().velocity_x);
 assert(stalled.state().marble_x<Model::center+Model::rim_radius);
 // Pause drops fractional time and held touch, preserving the live ball.
 Model paused;paused.advance(0,true,false,1,{});
 paused.advance(4,true,false,2,{{400,233,1}});paused.cancel_input();
 paused.advance(1,true,false,3,{{400,233,1}});
 assert(paused.state().marble_x==Model::center);
 paused.advance(4,true,false,3,{{400,233,1}});
 assert(paused.state().velocity_x==0); // held touch waits for a release
 paused.advance(0,true,false,4,{});
 paused.advance(5,true,false,5,{{400,233,1}});
 assert(paused.state().velocity_x>0);
}
""")


if __name__ == "__main__":
    unittest.main()
