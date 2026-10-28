"""Execute the production MCP adapter with only its SDK/service boundary doubled."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[4]
FAKES=r'''
#pragma once
#include <boost/json.hpp>
#include <expected>
#include <functional>
#include <map>
#include <mutex>
#include <optional>
#include <string>
#include <variant>
#include <vector>
namespace esp_brookesia::service {
using EventItemMap=std::map<std::string,std::variant<std::string,bool>>;
struct EventRegistry{struct SignalConnection{void disconnect(){}};};
struct RawBuffer {const uint8_t *data_ptr=nullptr;explicit RawBuffer(const uint8_t *p=nullptr):data_ptr(p){}};
using FunctionValue=std::variant<bool,double,std::string,boost::json::object,boost::json::array,RawBuffer>;
using FunctionParameterMap=std::map<std::string,FunctionValue>;
struct FunctionResult {bool success;std::string error_message;std::optional<FunctionValue> data;};
enum class FunctionValueType {String};
struct FunctionParameterSchema {std::string name,description;FunctionValueType type;};
struct FunctionReturnSchema {FunctionValueType type;std::string description;};
struct FunctionSchema {std::string name,description;std::vector<FunctionParameterSchema> parameters;bool require_scheduler;std::optional<unsigned> default_timeout_ms;std::optional<FunctionReturnSchema> return_value;};
}
namespace esp_brookesia::mcp_utils {
struct CustomTool {service::FunctionSchema schema;service::FunctionResult(*callback)(service::FunctionParameterMap&&);service::RawBuffer context;};
inline std::vector<CustomTool> described;
inline boost::json::object describe(const CustomTool &tool){described.push_back(tool);return {{"index",described.size()-1}};}
}
#define BROOKESIA_DESCRIBE_TO_JSON(tool) esp_brookesia::mcp_utils::describe(tool)
namespace esp_brookesia::service::helper {
struct Timeout {explicit Timeout(int){}};
struct AgentManager {
 enum class FunctionId{GetActiveAgent};
 enum class EventId{GeneralActionTriggered,GeneralEventHappened};
 using Listener=std::function<void(const std::string&,const EventItemMap&)>;
 static inline std::map<EventId,Listener> listeners;
 static EventRegistry::SignalConnection subscribe_event(EventId event,Listener callback){listeners[event]=std::move(callback);return {};}
 static inline std::string active="XiaoZhi";
 template<class T>static std::expected<T,std::string>call_function_sync(FunctionId,Timeout){return active;}
};
struct XiaoZhi {
 enum class FunctionId{RemoveMCP_Tools,AddMCP_ToolsWithCustomFunction};
 static inline int registrations=0,removals=0;
 template<class T=void,class A>static std::expected<T,std::string>call_function_sync(FunctionId id,const A &array,Timeout){
  if constexpr(std::is_void_v<T>){++removals;return {};}
  else {++registrations;boost::json::array names;for(const auto &item:array)names.emplace_back("Custom."+mcp_utils::described.at(item.at("index").template to_number<size_t>()).schema.name);return names;}
 }
};
}
'''
class ProviderQueueTest(unittest.TestCase):
    def test_real_callback_lifetime_and_session(self):
        component=ROOT/'firmware/components/espocket_system'
        with tempfile.TemporaryDirectory(prefix='espocket-provider-') as directory:
            temp=Path(directory);(temp/'fakes.hpp').write_text(FAKES)
            for name in ['brookesia/mcp_utils/mcp_utils.hpp','brookesia/service_helper/agent/xiaozhi.hpp','brookesia/service_helper/agent/manager.hpp']:
                path=temp/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('#include "fakes.hpp"\n')
            (temp/'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            (temp/'test.cpp').write_text(r'''
#include "assistant_provider.hpp"
#include "fakes.hpp"
#include <cassert>
#include <chrono>
#include <future>
#include <thread>
using namespace espocket;
using namespace esp_brookesia;
auto invoke(const mcp_utils::CustomTool &tool,std::string arguments="{}"){
 return tool.callback({{"Context",tool.context},{"arguments",std::move(arguments)}});
}
int main(){
 AssistantProvider provider;
 assert(provider.register_tools(1));
 assert(mcp_utils::described.size()==28);
 auto old=mcp_utils::described.front();
 std::atomic<int> executions=0;
 auto execute=[&](const auto &,auto)->AssistantProvider::Result{++executions;return std::string("observed");};
 auto request=std::async(std::launch::async,[&]{return invoke(old);});
 auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(1);
 while(request.wait_for(std::chrono::milliseconds(0))!=std::future_status::ready){
  provider.drain(1,execute);assert(std::chrono::steady_clock::now()<deadline);std::this_thread::yield();
 }
 assert(request.get().success && executions==1);
 assert(!invoke(old,"{\"confirmed\":true}").success);
 provider.invalidate();
 assert(provider.register_tools(2));
 assert(!invoke(old).success); // Copied callback cannot borrow the new Session.
 auto current=mcp_utils::described.at(28);
 request=std::async(std::launch::async,[&]{return invoke(current);});
 deadline=std::chrono::steady_clock::now()+std::chrono::seconds(1);
 while(request.wait_for(std::chrono::milliseconds(0))!=std::future_status::ready){
  provider.drain(1,execute);assert(std::chrono::steady_clock::now()<deadline);std::this_thread::yield();
 }
 assert(!request.get().success && executions==1); // Wrong consumer Session never executes.
 std::vector<std::future<service::FunctionResult>> pending;
 for(int i=0;i<12;++i)pending.push_back(std::async(std::launch::async,[&]{return invoke(current);}));
 std::this_thread::sleep_for(std::chrono::milliseconds(30));provider.invalidate();
 for(auto &future:pending)assert(!future.get().success);
 assert(executions==1);
 assert(provider.register_tools(2));
 auto same_session=mcp_utils::described.back();
 std::shared_ptr<AssistantDeliveryLease> delivered;
 request=std::async(std::launch::async,[&]{return invoke(same_session,"{\"id\":1}");});
 deadline=std::chrono::steady_clock::now()+std::chrono::seconds(1);
 while(request.wait_for(std::chrono::milliseconds(0))!=std::future_status::ready){
  provider.drain(2,[&](const auto &,auto lease)->AssistantProvider::Result{delivered=lease;return std::string("queued");});
  assert(std::chrono::steady_clock::now()<deadline);std::this_thread::yield();
 }
 assert(request.get().success && delivered && delivered->valid());
 service::helper::AgentManager::listeners.at(service::helper::AgentManager::EventId::GeneralEventHappened)("GeneralEventHappened",{{"Event",std::string("Stopped")}});
 assert(!delivered->valid() && !invoke(same_session,"{\"id\":1}").success);
 assert(provider.register_tools(3));
 auto latest=mcp_utils::described.at(mcp_utils::described.size()-28);
 service::helper::AgentManager::active="Coze";
 assert(!invoke(latest).success && executions==1);
 service::helper::AgentManager::active="XiaoZhi";
 auto late=std::make_unique<AssistantProvider>();assert(late->register_tools(4));
 auto destroyed=mcp_utils::described.at(mcp_utils::described.size()-28);late.reset();assert(!invoke(destroyed).success);
}
''')
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-pthread','-DBOOST_NO_USER_CONFIG','-I',str(temp),'-I',str(component/'src'),'-I',str(component/'include'),'-I',str(ROOT/'firmware/components/espocket_navigation/include'),'-I',str(ROOT/'firmware/managed_components/espressif__esp-boost/src'),str(component/'src/assistant_provider.cpp'),str(component/'src/assistant_capability.cpp'),str(temp/'boost.cpp'),str(temp/'test.cpp'),'-o',str(temp/'test')],check=True)
            subprocess.run([str(temp/'test')],check=True,timeout=15)
if __name__=='__main__':unittest.main()
