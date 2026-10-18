"""Verify the one-touch plus tilt mapping used by the Mario App."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MarioInputTest(unittest.TestCase):
    def test_mapping(self):
        source = r'''
#include <cassert>
#include <vector>
#include "espocket/mario_input.hpp"
int main() {
    using namespace espocket::mario;
    std::vector<TouchPoint> none;
    auto state = map_input(none, true, 300, true);
    assert(state.right && state.start && !state.a && !state.b);
    std::vector<TouchPoint> jump{{233, 120}};
    state = map_input(jump, true, -300, false);
    assert(state.left && state.a && !state.b && !state.start);
    std::vector<TouchPoint> run{{233, 350}};
    state = map_input(run, false, 0, false);
    assert(state.b && !state.left && !state.right);
    std::vector<TouchPoint> fallback{{80, 350}};
    state = map_input(fallback, false, 0, false);
    assert(state.left && state.b);

    std::vector<TouchPoint> start{{233,415}};
    state = map_input(start,true,0,false);
    assert(state.start && !state.a && !state.b);
    state = map_input(none,true,0,false);
    assert(!state.start);
    InputMapper mapper;
    std::vector<TouchPoint> lower{{233, 350}};
    std::vector<TouchPoint> upper{{233, 120}};
    state = mapper.map(lower, true, 0, false);
    assert(state.b && !state.a);
    state = mapper.map(upper, true, 0, false);
    assert(state.a && state.b); // bottom-to-top slide produces a running jump
    state = mapper.map(none, true, 0, false);
    assert(!state.a && !state.b);
    state = mapper.map(upper, true, 0, false);
    assert(state.a && !state.b); // a fresh top tap is a normal jump

    state = mapper.map(none, true, 300, false);
    assert(state.right);
    state = mapper.map(none, true, 210, false);
    assert(state.right); // hysteresis prevents chatter near the threshold
    state = mapper.map(none, true, 100, false);
    assert(!state.right);
}
'''
        with tempfile.TemporaryDirectory(prefix="nes-mario-input-") as directory:
            directory = Path(directory)
            cpp = directory / "test.cpp"
            binary = directory / "test"
            cpp.write_text(source)
            subprocess.run([
                os.environ.get("CXX", "clang++"), "-std=c++23", "-Wall", "-Wextra", "-Werror",
                "-I", str(ROOT / "include"), str(ROOT / "src/mario_input.cpp"), str(cpp), "-o", str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
