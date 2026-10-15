import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMU = ROOT.parent / "espocket_imu"


def run(code):
    with tempfile.TemporaryDirectory(prefix="mouse-model-test-") as directory:
        d = Path(directory); source = d / "test.cpp"; binary = d / "test"; source.write_text(code)
        subprocess.run([
            os.environ.get("CXX", "clang++"), "-std=c++23", "-Wall", "-Wextra", "-Werror",
            "-I", str(ROOT / "include"), "-I", str(IMU / "include"), str(source),
            str(ROOT / "src" / "mouse_endpoint.cpp"), str(ROOT / "src" / "mouse_model.cpp"),
            str(IMU / "src" / "imu_source.cpp"), "-o", str(binary),
        ], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)


class MouseModelTest(unittest.TestCase):
    def test_report_and_boot_protocol_payloads(self):
        run(r'''
#include <array>
#include <cassert>
#include <climits>
#include "espocket/mouse_endpoint.hpp"
using namespace espocket::hid;
int main() {
  static_assert(sizeof(encode_mouse_report({})) == 4);
  static_assert(sizeof(encode_boot_mouse_report({})) == 3);
  const auto full = encode_mouse_report({255, INT_MAX, INT_MIN, INT_MIN});
  assert((full == std::array<uint8_t, 4>{7, 127, 129, 129}));
  const auto boot = encode_boot_mouse_report({255, INT_MAX, INT_MIN, INT_MAX});
  assert((boot == std::array<uint8_t, 3>{7, 127, 129}));
  const auto boundaries = encode_mouse_report({0, -127, 127, 127});
  assert((boundaries == std::array<uint8_t, 4>{0, 129, 127, 127}));
  assert((encode_mouse_report({}) == std::array<uint8_t, 4>{0, 0, 0, 0}));
  assert((encode_boot_mouse_report({0, 0, 0, 12}) == std::array<uint8_t, 3>{0, 0, 0}));
}
''')

    def test_unavailable_endpoint_fails_closed(self):
        run(r'''
#include <cassert>
#include "espocket/mouse_endpoint.hpp"
int main() { espocket::hid::UnavailableEndpoint endpoint; auto started=endpoint.start(); assert(!started&&started.error()==espocket::hid::Error::unavailable); assert(!endpoint.send({})); }
''')

    def test_trackpad_tap_drag_ring_and_cancel(self):
        run(r'''
#include <cassert>
#include <cmath>
#include "espocket/mouse_model.hpp"
using namespace espocket::hid;
int main() {
  MouseModel m; m.set_connected(true); int seq=0;
  m.advance(15,true,false,++seq,{}); m.advance(15,true,false,++seq,{{233,233,1}});
  auto click=m.advance(15,true,false,++seq,{}); assert(click.size()==2&&click[0].buttons==1&&click[1].buttons==0);
  m.advance(15,true,false,++seq,{{233,180,1}}); auto move=m.advance(15,true,false,++seq,{{260,180,1}}); assert(!move.empty()&&move[0].dx>0);
  m.advance(15,true,false,++seq,{}); m.advance(15,true,false,++seq,{{400,233,1}}); auto wheel=m.advance(15,true,false,++seq,{{400,350,1}}); assert(!wheel.empty()&&wheel[0].wheel!=0);
  m.advance(0,false,true,++seq,{{1,1,1}}); assert(!m.state().button_down);
}
''')

    def test_air_calibration_duplicate_pointer_sequence_and_no_motion_backlog(self):
        run(r'''
#include <cassert>
#include <limits>
#include "espocket/mouse_model.hpp"
using namespace espocket::hid; using espocket::imu::Sample;
int main() {
 MouseModel m;m.set_connected(true);m.toggle_mode();m.set_imu_available(true);
 m.advance(15,true,false,1,{});Sample s{.timestamp_us=1000000,.generation=1,.gyro_valid=true};
 for(int i=0;i<12;++i){s.timestamp_us+=10000;assert(m.advance(15,true,false,1,{},s).empty());}
 assert(!m.state().calibrating);s.gyro_z_dps=100;s.timestamp_us+=10000;
 auto out=m.advance(15,true,false,1,{},s);assert(!out.empty()&&out[0].dx<0);
 assert(m.advance(15,true,false,1,{},s).empty()); // same sensor sample isn't replayed
 s.gyro_z_dps=100000;s.timestamp_us+=10000;out=m.advance(15,true,false,1,{},s);assert(out.size()==1&&out[0].dx==-127);
 s.gyro_z_dps=0;s.timestamp_us+=10000;assert(m.advance(15,true,false,1,{},s).empty()); // clamped excess is discarded
 s.gyro_z_dps=std::numeric_limits<float>::quiet_NaN();s.timestamp_us+=10000;assert(m.advance(15,true,false,1,{},s).empty());
 s.gyro_z_dps=100;s.generation=2;s.timestamp_us+=10000;assert(m.advance(15,true,false,1,{},s).empty()&&m.state().calibrating);
 m.set_connected(false);assert(m.advance(50,true,false,2,{},s).empty());
}
''')

    def test_actual_held_drag_cancel_and_track_replacement(self):
        run(r'''
#include <cassert>
#include "espocket/mouse_model.hpp"
using namespace espocket::hid;
int main(){
 MouseModel m;m.set_connected(true);m.advance(15,true,false,1,{});m.advance(15,true,false,2,{{233,233,1}});
 for(int i=0;i<6;i++)assert(m.advance(50,true,false,2,{{233,233,1}}).empty());
 auto down=m.advance(50,true,false,2,{{233,233,1}});assert(down.size()==1&&down[0].buttons==1&&m.state().button_down);
 auto move=m.advance(15,true,false,3,{{260,233,1}});assert(move.size()==1&&move[0].buttons==1&&move[0].dx>0);
 auto cancelled=m.advance(15,false,true,4,{{260,233,1}});assert(cancelled.size()==1&&cancelled[0].buttons==0&&!m.state().button_down);
 assert(m.advance(50,true,false,5,{{270,233,1}}).empty()); // held input cannot rearm itself
 m.advance(15,true,false,6,{});m.advance(15,true,false,7,{{233,233,2}});
 assert(m.advance(15,true,false,8,{{234,233,3}}).empty());assert(m.advance(15,true,false,9,{}).empty()); // no synthetic click after replacing a track
 m.advance(15,true,false,10,{{233,233,4},{260,233,5}});assert(m.advance(15,true,false,11,{{260,233,5}}).empty());auto right=m.advance(15,true,false,12,{});assert(right.size()==2&&right[0].buttons==2&&right[1].buttons==0);
}
''')


if __name__ == "__main__": unittest.main()
