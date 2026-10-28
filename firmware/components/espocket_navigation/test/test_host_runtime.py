"""Run production Runtime navigation and Card storage JSON boundaries."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

COMPONENT = Path(__file__).resolve().parents[1]
BOOST = COMPONENT.parents[1] / 'managed_components/espressif__esp-boost/src'


class RuntimeAdapterTest(unittest.TestCase):
    def test_json_and_navigation_contract(self):
        self.run_contract("test_runtime_page_adapter.cpp")

    def test_card_configuration_storage(self):
        self.run_contract("test_card_configuration_store.cpp")

    def test_card_storage_task_allocation_recovery(self):
        self.run_contract("test_card_configuration_store.cpp", fake_freertos=True)

    def test_declarative_card_contract(self):
        self.run_contract("test_declarative_card.cpp")

    def test_resource_probe_fixture_on_and_off(self):
        for fixture in [0, 1]:
            with self.subTest(fixture=fixture):
                self.run_contract("test_card_configuration_store.cpp", fake_freertos=True, fixture=fixture)

    def run_contract(self, source, fake_freertos=False, fixture=None):
        with tempfile.TemporaryDirectory(prefix='espocket-runtime-pages-') as directory:
            temp = Path(directory)
            (temp / 'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            binary = temp / 'test'
            platform = []
            if fake_freertos:
                (temp / 'freertos').mkdir()
                (temp / 'freertos/FreeRTOS.h').write_text('#pragma once\n#define pdPASS 1\n')
                (temp / 'freertos/task.h').write_text('''#pragma once
#include "freertos/FreeRTOS.h"
#include <atomic>
#include <thread>
inline std::atomic_bool card_test_fail_next_task = false;
inline int xTaskCreate(void (*run)(void *), const char *, unsigned, void *argument, unsigned, void *) {
    if (card_test_fail_next_task.exchange(false)) return 0;
    std::thread([run,argument] { run(argument); }).detach(); return pdPASS;
}
inline void vTaskDelete(void *) {}
#include <cassert>
inline const auto resource_main_thread=std::this_thread::get_id();
inline std::atomic_uint resource_stack_samples=0;
inline unsigned uxTaskGetStackHighWaterMark(void *handle){
 assert(handle==nullptr && std::this_thread::get_id()!=resource_main_thread);
 ++resource_stack_samples;return 4096;
}
template<class... Args>inline void resource_log(Args&&...){}
struct ResourceProbeCheck{~ResourceProbeCheck(){
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
 assert(resource_stack_samples>0 && resource_stack_samples<512);
#else
 assert(resource_stack_samples==0);
#endif
}};
inline ResourceProbeCheck resource_probe_check;
''')
                (temp / 'esp_log.h').write_text('#pragma once\n#include "freertos/task.h"\n#define ESP_LOGI(...) resource_log(__VA_ARGS__)\n')
                platform = ['-DESP_PLATFORM', '-DESPOCKET_CARD_TEST_TASK_FAILURE', '-I', str(temp)]
            if fixture is not None:
                platform += [f'-DCONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST={fixture}']
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread', '-DBOOST_NO_USER_CONFIG',
                *platform,
                '-I', str(COMPONENT / 'include'), '-I', str(BOOST),
                str(COMPONENT / 'src/page_navigator.cpp'),
                str(COMPONENT / 'src/page_declaration_codec.cpp'),
                str(COMPONENT / 'src/runtime_page_adapter.cpp'),
                str(COMPONENT / 'src/navigation_request_queue.cpp'),
                str(COMPONENT / 'src/card_registry.cpp'),
                str(COMPONENT / 'src/card_session.cpp'),
                str(COMPONENT / 'src/declarative_card.cpp'),
                str(COMPONENT / 'src/card_configuration_store.cpp'),
                str(COMPONENT / 'test' / source), str(temp / 'boost.cpp'),
                '-o', str(binary),
            ], check=True)
            args = [str(binary)]
            if source == "test_declarative_card.cpp":
                sample = COMPONENT.parents[1] / "runtime_apps/hello/src/res"
                args += [str(sample / "navigation.json"), str(sample / "cards.json")]
            subprocess.run(args, check=True)


if __name__ == '__main__':
    unittest.main()
