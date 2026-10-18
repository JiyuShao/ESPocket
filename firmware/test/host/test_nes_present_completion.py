"""Exercise the real panel completion handler, excluding producer enqueue events."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare
COMPONENT = 'espressif__brookesia_emulation_nes'


def exercise(component):
    text = (component / 'src/private/nes_impl.hpp').read_text()
    start = text.index('    void release_present_buffer(')
    end = text.index('    bool wait_for_present_buffers_idle()', start)
    method = text[start:end]
    source = r'''
#include <array>
#include <cassert>
#include <condition_variable>
#include <mutex>
#include <cstdint>
#define BROOKESIA_LOGW(...) ((void)0)
namespace dataflow {enum class VisualPresentResult {Presented,DroppedQueueFull,Error,DroppedNotActive,DroppedInvalidFrame};}
struct Probe {
 struct Buffer {bool busy=true;};std::array<Buffer,3>present_buffers_;
 std::mutex present_mutex_;std::condition_variable present_cv_;
 uint32_t presented_count_=0,present_drop_count_=0,present_error_count_=0;
 bool present_error_logged_=false;
 void mark_display_backpressure_locked(){}
''' + method + r'''
};
int main(){
 using R=dataflow::VisualPresentResult;Probe p;
 assert(p.presented_count_==0); // Queuing or reserving has not completed a panel frame.
 p.release_present_buffer(9,R::Presented);assert(p.presented_count_==0);
 p.release_present_buffer(0,R::DroppedQueueFull);
 p.release_present_buffer(1,R::Error);
 p.release_present_buffer(2,R::DroppedNotActive);
 p.release_present_buffer(0,R::DroppedInvalidFrame);
 assert(p.presented_count_==0&&p.present_drop_count_==1&&p.present_error_count_==1);
 p.release_present_buffer(1,R::Presented);
 assert(p.presented_count_==1&&"a real Presented callback must increment the completion count");
 assert(!p.present_buffers_[1].busy);
}
'''
    with tempfile.TemporaryDirectory(prefix='nes-completed-') as temp:
        p = Path(temp)
        (p / 'test.cpp').write_text(source)
        subprocess.run(['c++', '-std=c++23', '-O2', str(p / 'test.cpp'), '-o', str(p / 'test')],
                       check=True, capture_output=True, text=True)
        subprocess.run([str(p / 'test')], check=True, capture_output=True, text=True)


class NesPresentCompletionTest(unittest.TestCase):
    def test_original_has_no_real_completion_count(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            exercise(ROOT / 'firmware/managed_components' / COMPONENT)
        self.assertIn('real Presented callback', failure.exception.stderr)

    def test_patched_completion_drops_errors_and_invalid_index(self):
        with tempfile.TemporaryDirectory(prefix='nes-completed-patched-') as temp:
            exercise(prepare(ROOT / 'firmware/managed_components' / COMPONENT,
                             ROOT / 'firmware/patches' / COMPONENT / '0.8.2/manifest.json',
                             Path(temp) / 'nes'))


if __name__ == '__main__':
    unittest.main()
