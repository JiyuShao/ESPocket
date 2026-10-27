#include "assistant_runtime.hpp"
#include "fakes.hpp"
#include <cassert>
using namespace espocket;
using namespace esp_brookesia::system::core;
template<class Predicate>void wait_for(Predicate predicate){
    auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while(!predicate()){assert(std::chrono::steady_clock::now()<deadline);std::this_thread::sleep_for(std::chrono::milliseconds(1));}
}
int main(){
    std::atomic<double> actual=40;std::atomic<int> writes=0;
    std::atomic_bool block_write=false;std::binary_semaphore write_entered(0),release_write(0);
    semantic::Brightness brightness("selected",[&]()->std::expected<double,std::string>{return actual.load();},
        [&](double value)->std::expected<void,std::string>{actual=value;++writes;if(block_write.exchange(false)){write_entered.release();release_write.acquire();}return {};},
        [](const semantic::Access&){return semantic::Permission{false,true,true};});
    bool input=true;std::string status;uint64_t dialog=0;MessageDialogOptions shown;MessageDialogResultHandler choose;
    AssistantRuntime runtime(brightness,{
        .show=[&](auto options,auto handler)->std::expected<uint64_t,std::string>{shown=std::move(options);choose=std::move(handler);return ++dialog;},
        .hide=[&](uint64_t){choose={};},.input_available=[&]{return input;},.status=[&](auto text){status=text;},
        .register_provider={},.retire_provider={},.prepare_capability={}});
    assert(runtime.start());
    auto dispatch=[&](const char *op){return runtime.dispatch(boost::json::serialize(boost::json::object{{"operation",op}}));};
    auto snapshot=[&]{return boost::json::parse(dispatch("snapshot").value()).as_object();};
    wait_for([&]{return dispatch("attach").has_value();});
    assert(snapshot().at("active").as_bool());
    assert(dispatch("detach") && snapshot().at("active").as_bool());
    using Manager=esp_brookesia::service::helper::AgentManager;
    assert(fake::starts==0); // Attaching or leaving a page does not open the mic.
    {std::lock_guard lock(fake::mutex);fake::playback_failure=true;}
    assert(dispatch("start"));
    wait_for([&]{runtime.tick();return status=="Voice start not accepted; audio may be busy or the Agent needs configuration";});
    {std::lock_guard lock(fake::mutex);assert(fake::starts==0);fake::playback_failure=false;}
    wait_for([&]{return Manager::listeners.contains(Manager::EventId::UserSpeakingTextGot);});
    Manager::listeners.at(Manager::EventId::UserSpeakingTextGot)("UserSpeakingTextGot",{{"Text",std::string("remembered user text")}});
    assert(dispatch("resume"));
    wait_for([&]{std::lock_guard lock(fake::mutex);return fake::starts==1 && fake::playback_stops==0;});
    wait_for([&]{return runtime.holds_display();});
    runtime.tick();
    const auto listening_status = status;
    assert(listening_status.rfind("Assistant listening", 0) == 0);
    fake::clock_ms.fetch_add(900);
    runtime.tick();
    assert(status != listening_status); // The bottom status has a loading-like pulse.
    input=false;runtime.screen_off();
    assert(!dispatch("start"));
    wait_for([&]{return snapshot().at("suspended").as_bool();});
    assert(snapshot().at("active").as_bool() && !runtime.holds_display());
    input=true;runtime.open();
    wait_for([&]{runtime.tick();return static_cast<bool>(choose);});
    assert(shown.text=="Assistant" && fake::starts==1); // Opening controls stays paused.
    assert(dispatch("end"));
    wait_for([&]{std::lock_guard lock(fake::mutex);return fake::stops>0;});
    assert(!snapshot().at("active").as_bool());
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    assert(resource_end_observations==0); // Actual Voice use is excluded from local drain certification.
#endif
    const std::string archive="/littlefs/.espocket-assistant/history-v1.json";
    wait_for([&]{std::lock_guard lock(fake::mutex);return fake::files.contains(archive);});
    {std::lock_guard lock(fake::mutex);assert(fake::files[archive].find("remembered user text")!=std::string::npos);fake::storage_write_failure=true;}
    // The offline path uses real System dialog IDs before the real adapter.
    actual=60;runtime.open();wait_for([&]{runtime.tick();return static_cast<bool>(choose);});
    auto click=[&](int index,MessageDialogButtonRole role){auto handler=std::move(choose);const auto id=dialog;handler({id,MessageDialogCloseReason::Button,index,role});};
    click(0,MessageDialogButtonRole::Action); // Voice / tools
    click(1,MessageDialogButtonRole::Action); // Brightness
    click(0,MessageDialogButtonRole::Action); // 40%
    assert(shown.text.find("Set brightness to ")==0 && shown.text.ends_with("%?"));
    assert(shown.auto_close_ms==30'000 && writes==0);
    runtime.tick();assert(status=="Confirm brightness change");
    block_write=true;click(0,MessageDialogButtonRole::Accept);
    write_entered.acquire();assert(writes==1 && actual==40);
    runtime.tick();assert(status=="Adjusting brightness");
    assert(dispatch("end"));assert(dispatch("attach")); // New session while the old write completes.
    release_write.release();wait_for([&]{std::lock_guard lock(fake::mutex);return fake::stops>=2;});
    runtime.tick();assert(snapshot().at("history").as_array().empty());
    wait_for([&]{std::lock_guard lock(fake::mutex);return fake::storage_failures>0;});
    {std::lock_guard lock(fake::mutex);assert(fake::storage_renames==1 && fake::files[archive].find("remembered user text")!=std::string::npos);fake::storage_write_failure=false;}
    // A Start blocked in Activate cannot reopen recording after screen-off/end,
    // even when repeated input filled the ordinary command queue.
    assert(dispatch("attach"));fake::block_activation=true;assert(dispatch("start"));
    fake::activation_entered.acquire();
    int accepted=0;for(int i=0;i<8;++i)if(dispatch("start"))++accepted;
    assert(accepted==4);
    input=false;runtime.screen_off();assert(dispatch("end"));fake::release_activation.release();
    wait_for([&]{std::lock_guard lock(fake::mutex);return fake::stops>=3;});
    {std::lock_guard lock(fake::mutex);assert(fake::starts==1);}
    auto obsolete_text=Manager::listeners.at(Manager::EventId::UserSpeakingTextGot);
    runtime.stop();fake::join();assert(writes==1);

    // Production typed invocation path: local Confirmation, one shared worker,
    // bounded pending results, End/late Owner publication and callback fencing.
    input=true; std::atomic<int> owner_submissions=0; int owner_publications=0;
    std::binary_semaphore tool_entered(0), release_tool(0); bool arrived=false;
    AssistantRuntime tools(brightness,{
        .show=[&](auto options,auto handler)->std::expected<uint64_t,std::string>{shown=std::move(options);choose=std::move(handler);return ++dialog;},
        .hide=[&](uint64_t){choose={};},.input_available=[&]{return input;},.status=[&](auto text){status=text;},
        .register_provider={},.retire_provider={},
        .prepare_capability=[&](const CapabilityRequest &request)->std::expected<AssistantOwnerWork,std::string>{
            if(request.operation==AssistantOperation::VolumeSet) return AssistantOwnerWork{
                .submit=[&]()->AssistantOwnerWork::Result{++owner_submissions;tool_entered.release();release_tool.acquire();return AssistantOwnerResult{AssistantOutcome::Succeeded,AudioFacts{30,true},{}};},
                .complete=[&](AssistantOwnerWork::Result result){++owner_publications;return result;}};
            if(request.operation==AssistantOperation::NavigationBack) return AssistantOwnerWork{
                .complete=[](auto)->AssistantOwnerWork::Result{return AssistantOwnerResult{AssistantOutcome::Accepted,NoArguments{},{}};},
                .observe=[&]()->AssistantOwnerWork::Result{return AssistantOwnerResult{arrived?AssistantOutcome::Succeeded:AssistantOutcome::Accepted,NoArguments{},{}};}};
            return AssistantOwnerWork{.complete=[](auto)->AssistantOwnerWork::Result{return AssistantOwnerResult{};}};
        }});
    assert(tools.start());
    auto dispatch2=[&](const char *op){return tools.dispatch(boost::json::serialize(boost::json::object{{"operation",op}}));};
    wait_for([&]{return dispatch2("attach").has_value();});
    obsolete_text("UserSpeakingTextGot",{{"Text",std::string("must not enter new Session")}});
    assert(boost::json::parse(dispatch2("snapshot").value()).at("history").as_array().empty());
    auto invoke=[&](const char *op,const char *args="{}"){auto result=tools.invoke_tool(op,args);assert(result);return boost::json::parse(*result).as_object();};
    auto poll=[&](uint64_t id){return invoke("invocation.result",boost::json::serialize(boost::json::object{{"id",id}}).c_str());};
    auto confirm=[&]{auto handler=std::move(choose);handler({dialog,MessageDialogCloseReason::Button,0,MessageDialogButtonRole::Accept});};
    auto pending=invoke("audio.volume.set","{\"percent\":30}");auto first=pending.at("facts").at("id").to_number<uint64_t>();
    assert(pending.at("status")=="WaitingConfirmation" && owner_submissions==0);
    confirm();
    auto began=std::chrono::steady_clock::now();tools.tick();
    assert(std::chrono::steady_clock::now()-began<std::chrono::milliseconds(40));
    tool_entered.acquire();assert(owner_submissions==1);
    auto second=invoke("audio.volume.set","{\"percent\":40}");confirm();tools.tick();
    assert(dispatch2("end") && dispatch2("attach")); // queued second call is revoked, running first must publish.
    release_tool.release();wait_for([&]{tools.tick();return owner_publications==1;});
    assert(owner_submissions==1 && !tools.invoke_tool("invocation.result",boost::json::serialize(boost::json::object{{"id",first}})));
    for(int i=0;i<8;++i){invoke("navigation.back");confirm();tools.tick();}
    assert(!tools.invoke_tool("navigation.back","{}")); // Accepted is pending, never evicted as terminal.
    arrived=true;tools.tick();auto last=invoke("navigation.back");confirm();tools.tick();
    auto timeout=invoke("audio.volume.set","{\"percent\":20}");auto timed=timeout.at("facts").at("id").to_number<uint64_t>();
    fake::clock_ms.fetch_add(30'001);tools.tick();
    assert(poll(timed).at("status")=="Cancelled");
    if(choose){confirm();}
    tools.tick();assert(owner_submissions==1);
    auto request=parse_capability_arguments("audio.volume.set","{\"percent\":30}").value();
    auto retired=std::make_shared<AssistantDeliveryLease>();
    auto waiting=tools.invoke_tool(request,retired);assert(waiting);retired->revoke();
    confirm();tools.tick();assert(owner_submissions==1); // Old local Apply never submits.
    auto running_lease=std::make_shared<AssistantDeliveryLease>();
    assert(tools.invoke_tool(request,running_lease));confirm();tools.tick();tool_entered.acquire();
    auto queued_lease=std::make_shared<AssistantDeliveryLease>();
    assert(tools.invoke_tool(request,queued_lease));confirm();tools.tick();
    queued_lease->revoke();running_lease->revoke();release_tool.release();
    wait_for([&]{tools.tick();return owner_publications==2;});
    assert(owner_submissions==2); // Queued retired call never claims; running call publishes truth.
    tools.stop();fake::join();

}
