"""Run the real custom-tool handler across removal/replacement/destruction."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare

class CustomContextTest(unittest.TestCase):
    def test_copied_handler_keeps_original_context(self):
        source = ROOT / 'firmware/managed_components/espressif__brookesia_mcp_utils'
        manifest = ROOT / 'firmware/patches/espressif__brookesia_mcp_utils/0.8.0/manifest.json'
        with tempfile.TemporaryDirectory(prefix='espocket-mcp-context-') as temporary:
            temp = Path(temporary)
            selected = source if os.environ.get('ESPOCKET_MCP_CONTEXT_RED') == '1' else prepare(source, manifest, temp / 'selected')
            text = (selected / 'src/mcp_utils.cpp').read_text()
            begin = text.index('    SlotHandler handler =', text.index('std::string ToolRegistry::add_custom_tool'))
            end = text.index('\n    size_t slot =', begin)
            handler = text[begin:end]
            program = r'''
#include <cassert>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <utility>
#define BROOKESIA_CHECK_FALSE_RETURN(condition, result, ...) if (!(condition)) return result
#define BROOKESIA_CHECK_EXCEPTION_RETURN(expression, result, ...) expression
using esp_mcp_property_list_t = int;
using SlotHandler = std::function<int(const int*)>;
int esp_mcp_value_create_bool(bool value) { return value ? 1 : 0; }
namespace service { struct FunctionValue { int value=0; FunctionValue()=default; explicit FunctionValue(int n):value(n){} }; using FunctionResult=int; }
struct Buffer { void *data_ptr; int value; operator int() const { return value; } };
struct Tool { int schema; std::function<int(std::map<std::string,service::FunctionValue>&&)> callback; Buffer context; };
constexpr auto CUSTOM_TOOL_PARAMETER_CONTEXT_NAME="Context";
std::map<std::string,service::FunctionValue> mcp_props_to_param_map(const int*,int){return {};}
int function_result_to_mcp_value(int value){return value;}
struct Registry {
 std::map<std::string,std::pair<int,Tool>> custom_tools_;
 SlotHandler add(Tool tool) {
  std::string tool_name="ESPocket.test";
  HANDLER
  custom_tools_.insert_or_assign(tool_name,std::pair{1,std::move(tool)});
  return handler;
 }
};
int main() {
 auto registry=std::make_unique<Registry>();
 auto callback=[](auto &&parameters){return parameters.at("Context").value;};
 auto old=registry->add({1,callback,{reinterpret_cast<void*>(1),41}});
 assert(old(nullptr)==41);
 registry->custom_tools_.clear();
 auto replacement=registry->add({1,callback,{reinterpret_cast<void*>(2),82}});
 assert(replacement(nullptr)==82);
 assert(old(nullptr)==41); // Must not relabel an old request with the new lease.
 registry.reset();
 assert(old(nullptr)==41); // No dereference of the retired ToolRegistry.
 assert(replacement(nullptr)==82);
}
'''.replace('HANDLER', handler)
            (temp / 'test.cpp').write_text(program)
            subprocess.run([os.environ.get('CXX','clang++'), '-std=c++23', '-fsanitize=address,undefined', '-g', str(temp/'test.cpp'), '-o', str(temp/'test')],check=True)
            subprocess.run([str(temp/'test')],check=True)
if __name__ == '__main__': unittest.main()
