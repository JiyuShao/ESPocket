
#include "assistant_runtime.hpp"
#include "fakes.hpp"
#include <iostream>
using namespace espocket;
template<class P>void wait_for(P p){auto end=std::chrono::steady_clock::now()+std::chrono::seconds(2);while(!p()){assert(std::chrono::steady_clock::now()<end);std::this_thread::sleep_for(std::chrono::milliseconds(1));}}
int main(){
semantic::Brightness brightness("display",[]()->std::expected<double,std::string>{return 40;},[](double)->std::expected<void,std::string>{return {};},[](const semantic::Access&){return semantic::Permission{true,true,true};});
std::string status;std::atomic<int>registered=0,owner_publications=0;
std::atomic_bool provider_live=false;
std::binary_semaphore owner_entered(0),release_owner(0),publication_entered(0),release_publication(0);
std::atomic_bool block_publication=false;
esp_brookesia::system::core::MessageDialogResultHandler choose;
AssistantRuntime runtime(brightness,{.show=[&](auto,auto handler)->std::expected<uint64_t,std::string>{choose=std::move(handler);return 1;},.hide=[](auto){},.input_available=[]{return true;},.status=[&](auto s){status=s;},.register_provider=[&](auto session)->std::expected<void,std::string>{assert(fake::active && session!=0);provider_live=true;++registered;return {};},.retire_provider=[&]{provider_live=false;},.prepare_capability=[&](const CapabilityRequest&)->std::expected<AssistantOwnerWork,std::string>{
return AssistantOwnerWork{.submit=[&]()->AssistantOwnerWork::Result{owner_entered.release();release_owner.acquire();return AssistantOwnerResult{};},.complete=[&](auto result){if(block_publication){publication_entered.release();release_publication.acquire();}++owner_publications;return result;}};}});
assert(runtime.start());auto dispatch=[&](const char*op){return runtime.dispatch(boost::json::serialize(boost::json::object{{"operation",op}}));};
wait_for([&]{return dispatch("attach").has_value();});
// Local pause, screen-off and End must not acquire Voice or claim a
// global audio fact. End still persists the actual local history.
runtime.screen_off();assert(dispatch("pause"));assert(dispatch("end"));
wait_for([&]{std::lock_guard lock(fake::mutex);return fake::storage_renames>0;});
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
wait_for([&]{return resource_end_observations>0;});
#endif
assert(dispatch("attach"));std::this_thread::sleep_for(std::chrono::milliseconds(10));
assert(fake::binds==0 && fake::queries==0 && fake::controls==0 && !runtime.holds_display() && !provider_live);
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
// Successful local End is observed after history storage, not its request.
wait_for([&]{return resource_end_observations>0;});
auto drained=resource_end_observations.load();
// A real history failure stays dirty and cannot certify cleanup.
{std::lock_guard lock(fake::mutex);fake::storage_write_failure=true;}
assert(dispatch("end"));wait_for([&]{std::lock_guard lock(fake::mutex);return fake::storage_failures>0;});
std::this_thread::sleep_for(std::chrono::milliseconds(10));assert(resource_end_observations==drained);
{std::lock_guard lock(fake::mutex);fake::storage_write_failure=false;}
assert(dispatch("attach"));
// The actual worker is inside Owner.submit when End is requested. Its late
// result must be published on Core before the jobs map becomes drained.
assert(runtime.invoke_tool("audio.volume.set",R"({"percent":30})"));
auto confirm=std::move(choose);confirm({1,esp_brookesia::system::core::MessageDialogCloseReason::Button,0,esp_brookesia::system::core::MessageDialogButtonRole::Accept});
runtime.tick();owner_entered.acquire();assert(dispatch("end"));
std::this_thread::sleep_for(std::chrono::milliseconds(10));assert(resource_end_observations==drained);
int saved_before;{std::lock_guard lock(fake::mutex);saved_before=fake::storage_renames;}
release_owner.release();
wait_for([&]{std::lock_guard lock(fake::mutex);return fake::storage_renames>saved_before;});
assert(resource_end_observations==drained && owner_publications==0);
block_publication=true;
std::thread core_publish([&]{runtime.tick();});publication_entered.acquire();
std::this_thread::sleep_for(std::chrono::milliseconds(10));
assert(owner_publications==0 && resource_end_observations==drained);
release_publication.release();core_publish.join();block_publication=false;
assert(owner_publications==1);wait_for([&]{return resource_end_observations>drained;});
assert(dispatch("attach"));
// Force more terminal opportunities than the bounded sampler retains. Each
// End waits for the actual history worker, rather than coalescing signals.
for (int i=0;i<40;++i){
 int before;{std::lock_guard lock(fake::mutex);before=fake::storage_renames;}
 const auto observed=resource_end_observations.load();
 assert(dispatch("end"));wait_for([&]{std::lock_guard lock(fake::mutex);return fake::storage_renames>before;});
 if(observed<8)wait_for([&]{return resource_end_observations>observed;});
 assert(dispatch("attach"));
}
#endif
// A failed first bind does not claim quiet and can be retried.
fake::bind_failure=true;assert(dispatch("start"));wait_for([&]{runtime.tick();return status=="Voice Agent unavailable";});
assert(fake::queries==0 && fake::controls==0 && !runtime.holds_display());
fake::bind_failure=false;
// An externally running Agent cannot be stolen by the new lease.
{std::lock_guard lock(fake::mutex);fake::active=true;fake::started=true;fake::suspended=false;}
assert(dispatch("resume"));wait_for([&]{return fake::queries>0;});
std::this_thread::sleep_for(std::chrono::milliseconds(15));assert(fake::controls==0 && registered==0);
// Query timeout is not translated to No active agent or stopped.
fake::query_failure=true;{std::lock_guard lock(fake::mutex);fake::active=false;fake::started=false;}
assert(dispatch("resume"));wait_for([&]{return fake::failed_queries>0;});assert(fake::controls==0 && registered==0);
fake::query_failure=false;
assert(dispatch("resume"));wait_for([&]{std::lock_guard lock(fake::mutex);return fake::starts==1;});
assert(registered==1 && provider_live); // real stop boundary precedes activate/provider/start
wait_for([&]{return runtime.holds_display();});
assert(dispatch("end"));wait_for([&]{std::lock_guard lock(fake::mutex);return fake::stops==1;});
assert(!provider_live);
assert(dispatch("attach"));assert(dispatch("resume"));wait_for([&]{std::lock_guard lock(fake::mutex);return fake::starts==2;});
assert(registered==2 && provider_live);
assert(dispatch("end"));wait_for([&]{std::lock_guard lock(fake::mutex);return fake::stops>=2;});runtime.stop();fake::join();assert(fake::binds==2);
assert(!provider_live);
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
assert(resource_stack_samples==32 && resource_end_observations==8);
#endif
std::cout<<"lazy lease failure/foreign-owner/query-timeout/restart PASS"<<std::endl;
}
