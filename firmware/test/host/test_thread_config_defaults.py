"""Run production ThreadConfig::apply against deterministic ESP pthread defaults."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare

COMPONENT = 'espressif__brookesia_lib_utils'


def exercise(component):
    text = (component / 'src/thread_config.cpp').read_text()
    start = text.index('void ThreadConfig::apply() const')
    end = text.index('\nThreadConfig ThreadConfig::get_system_default_config()', start)
    code = r'''
#include <cassert>
#include <cstdint>
#include <cstring>
#include <string>
#define ESP_PLATFORM 1
#define CONFIG_SPIRAM 1
#define CONFIG_PTHREAD_TASK_NAME_DEFAULT "pthread"
#define MALLOC_CAP_SPIRAM 1
#define MALLOC_CAP_INTERNAL 2
#define MALLOC_CAP_8BIT 4
#define tskNO_AFFINITY -1
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS() ((void)0)
#define BROOKESIA_CHECK_ESP_ERR_EXIT(result,...) assert((result)==0)
struct esp_pthread_cfg_t {
    size_t stack_size;
    size_t prio;
    bool inherit_cfg;
    const char *thread_name;
    int pin_to_core;
    uint32_t stack_alloc_caps;
};
esp_pthread_cfg_t observed{};
esp_pthread_cfg_t esp_pthread_get_default_config() {
    return {3072,5,false,"pthread",-1,MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT};
}
int esp_pthread_set_cfg(const esp_pthread_cfg_t *cfg) {
    // Inspect representation: reading an uninitialised bool would itself be UB.
    unsigned char inherited;
    std::memcpy(&inherited, &cfg->inherit_cfg, sizeof(inherited));
    assert(inherited==0 && "ThreadConfig must initialise inheritance from platform defaults");
    observed=*cfg;
    return 0;
}
struct ThreadConfig {
    std::string name;
    int core_id;
    size_t priority;
    size_t stack_size;
    bool stack_in_ext;
    void apply() const;
};
''' + text[start:end] + r'''
int main() {
    ThreadConfig a{"NES",1,7,8192,true}; a.apply();
    assert(std::string(observed.thread_name)=="NES" && observed.pin_to_core==1);
    assert(observed.prio==7 && observed.stack_size==8192);
    assert(observed.stack_alloc_caps==(MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT));
    ThreadConfig b{"",-1,5,4096,false}; b.apply();
    assert(std::string(observed.thread_name)=="pthread" && observed.pin_to_core==-1);
    assert(observed.stack_alloc_caps==(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT));
}
'''
    with tempfile.TemporaryDirectory(prefix='espocket-pthread-defaults-') as temp:
        path = Path(temp)
        (path / 'probe.cpp').write_text(code)
        subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-O1',
                        '-ftrivial-auto-var-init=pattern', str(path / 'probe.cpp'),
                        '-o', str(path / 'probe')], check=True, capture_output=True, text=True)
        subprocess.run([str(path / 'probe')], check=True, capture_output=True, text=True)


class ThreadConfigDefaultsTest(unittest.TestCase):
    def test_original_leaves_inheritance_indeterminate(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            exercise(ROOT / 'firmware/managed_components' / COMPONENT)
        self.assertIn('initialise inheritance', failure.exception.stderr)

    def test_patched_initialises_defaults_and_preserves_explicit_fields(self):
        with tempfile.TemporaryDirectory(prefix='espocket-pthread-patched-') as temp:
            exercise(prepare(ROOT / 'firmware/managed_components' / COMPONENT,
                             ROOT / 'firmware/patches' / COMPONENT / '0.8.2/manifest.json',
                             Path(temp) / 'utils'))


if __name__ == '__main__':
    unittest.main()
