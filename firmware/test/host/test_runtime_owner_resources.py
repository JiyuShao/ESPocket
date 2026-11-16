"""Exercise Runtime-owned context tokens with whole production translation units.

The shipped public FakeBackend supplies the script boundary. Runtime,
RuntimeHostBridge and RuntimeFunctionBridge own app records and token resources.
Successful/failed stop, restart, unload/reload and deinit are covered. This does
not execute real JS/on_start or prove Core Running Instance/GUI epochs or device
acceptance. Dependencies must already be prepared from the repository lock.
"""
import tempfile
import unittest
from pathlib import Path
import os

from firmware.test.host import test_service_call_context_queue as native


PRELUDE = r'''#include <algorithm>
#include <cassert>
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
#include <iostream>
#include "brookesia/runtime_manager.hpp"
#define TEST_ASSERT_NOT_NULL(p) assert(p)
using namespace esp_brookesia::runtime;
'''

MAIN = r'''
int main(){
 auto backend=register_fake_backend();auto host=make_host_bridge_with_math();auto bridge=host->get_function_bridge();Runtime runtime(host);assert(runtime.init());
 auto loaded=runtime.load_app(make_app_config());assert(loaded);auto id=*loaded;assert(runtime.start_app(id));
 auto token=[&]{auto r=runtime.call_function(id,"brookesia","current_app_context");assert(r);return std::get<int64_t>(*r);};
 auto first=token();assert(bridge->attach_context(first));assert(bridge->get_current_app_id()==id);bridge->detach_context();
 assert(runtime.stop_app(id));assert(!bridge->attach_context(first));assert(runtime.get_app(id)->state==AppState::Stopped);
 assert(runtime.start_app(id));auto second=token();assert(second!=first);assert(!bridge->attach_context(first));
 backend->fail_next_stop();assert(!runtime.stop_app(id));assert(runtime.get_app(id)->state==AppState::Error);assert(!bridge->attach_context(second));
 assert(runtime.start_app(id));auto third=token();assert(third!=second);assert(runtime.unload_app(id));assert(!runtime.get_app(id));assert(!bridge->attach_context(third));
 auto reopened=runtime.load_app(make_app_config());assert(reopened&&*reopened!=id);assert(runtime.start_app(*reopened));
 auto next=runtime.call_function(*reopened,"brookesia","current_app_context");assert(next);auto final=std::get<int64_t>(*next);assert(final!=third);assert(!bridge->attach_context(first));assert(!bridge->attach_context(second));assert(!bridge->attach_context(third));
 runtime.deinit();assert(!bridge->attach_context(final));assert(runtime.list_apps().empty());
 RuntimeBackendRegistry::remove_all_plugins();
 std::cout<<"PASS actual Runtime/HostBridge/FunctionBridge: stop and failed stop revoke context token; restart has fresh token; unload removes record; reload uses fresh app identity; deinit revokes last token\n";
}
'''


class RuntimeOwnerResourcesTest(unittest.TestCase):
    def test_runtime_owner_resource_revocation(self):
        with tempfile.TemporaryDirectory(prefix='espocket-runtime-owner-') as temporary:
            folder = Path(temporary)
            utils = native.prepare_component(folder, 'espressif__brookesia_lib_utils', '0.8.2')
            boost = native.prepare_component(folder, 'espressif__esp-boost', '0.6.0')
            runtime = native.ROOT / 'firmware/managed_components/espressif__brookesia_runtime_manager'
            source = (runtime / 'test_apps/main/test_runtime_manager.cpp').read_text()
            # Reuse the shipped public backend fixture unchanged, before its test cases.
            fixture = source[source.index('namespace {'):source.index('\nBROOKESIA_TEST_CASE(')]
            harness = folder / 'runtime_owner.cpp'
            harness.write_text(PRELUDE + fixture + MAIN)
            binary = folder / 'runtime_owner'
            command = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                       '-DBOOST_NO_USER_CONFIG',
                       '-DBROOKESIA_RUNTIME_MANAGER_VER_MAJOR=0',
                       '-DBROOKESIA_RUNTIME_MANAGER_VER_MINOR=8',
                       '-DBROOKESIA_RUNTIME_MANAGER_VER_PATCH=2',
                       '-I' + str(runtime / 'include'), '-I' + str(runtime / 'src'),
                       '-I' + str(utils / 'include'), '-I' + str(boost / 'src'), str(harness)]
            command += [str(runtime / 'src' / name) for name in (
                'runtime.cpp', 'host_bridge.cpp', 'function_bridge.cpp')]
            command += [str(utils / 'src/log.cpp'), '-o', str(binary)]
            native.run_native(self, command, 120)
            result = native.run_native(self, [str(binary)], 10)
            self.assertIn('PASS actual Runtime/HostBridge/FunctionBridge', result.stdout)


if __name__ == '__main__':
    unittest.main()
