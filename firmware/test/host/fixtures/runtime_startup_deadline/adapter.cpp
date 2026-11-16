// Whole maintained production TU; private access is fixture observation only.
#include "backend.cpp"
#include <atomic>
#include <thread>
#include <fstream>
namespace deadline_fixture {
using namespace esp_brookesia::runtime;
using namespace esp_brookesia::runtime::js;
static bool observed_timeout=false;
static int observe_interrupt(JSRuntime *runtime,void *opaque) {
    const int result=startup_interrupt(runtime,opaque);
    observed_timeout=observed_timeout||static_cast<StartupDeadline *>(opaque)->timed_out;
    return result;
}
void observe(AppId id) {
    auto&b=Backend::get_instance();std::lock_guard lock(b.impl_->mutex_);
    if(b.impl_->apps_.contains(id)) {auto&app=b.impl_->apps_.at(id);
        JS_SetInterruptHandler(app.runtime,observe_interrupt,&app.startup);}
}
NativeResult nested_start(AppId id) {return Backend::get_instance().call_function(id,"brookesia_app","on_start",{});}
bool timed_out(AppId id) {auto&b=Backend::get_instance();std::lock_guard lock(b.impl_->mutex_);return observed_timeout||(b.impl_->apps_.contains(id)&&b.impl_->apps_.at(id).startup.timed_out);}
bool armed(AppId id) {auto&b=Backend::get_instance();std::lock_guard lock(b.impl_->mutex_);return b.impl_->apps_.contains(id)&&b.impl_->apps_.at(id).startup.armed;}
size_t pending(AppId id) {auto&b=Backend::get_instance();std::lock_guard lock(b.impl_->mutex_);return b.impl_->apps_.at(id).pending_promises.size();}
NativeResult nested(AppId id) {return Backend::get_instance().call_function(id,"nested","run",{});}
bool same_id_epoch(const std::string &path) {
    Backend backend;
    std::vector<NativeAsyncCallback> completions;
    std::atomic_int commits=0;
    backend.set_native_modules({NativeModule{.name="epoch",.functions={
        {.name="defer",.async_function=[&](const NativeArgs&,NativeAsyncCallback cb){completions.push_back(std::move(cb));}},
        {.name="commit",.function=[&](const NativeArgs&)->NativeResult{++commits;return NativeValue(true);}}
    }}});
    if(!backend.init())return false;
    AppConfig config{.type=BackendType::JavaScript,.app_path=path,.entry="epoch.js"};
    std::ofstream(path+"/epoch.js")<<"globalThis.brookesia_app={on_start(){return epoch.defer().then(()=>epoch.commit());}};";
    auto start=[&]{return backend.load_app(999,config)&&backend.start_app(999)&&backend.call_function(999,"brookesia_app","on_start",{});};
    if(!start()||completions.size()!=1)return false;
    const auto first_epoch=backend.impl_->apps_.at(999).epoch;
    if(!backend.unload_app(999)||!start()||completions.size()!=2)return false;
    const bool changed=backend.impl_->apps_.at(999).epoch!=first_epoch;
    completions[0](NativeValue(true));
    std::this_thread::sleep_for(std::chrono::milliseconds(15));
    const bool old_dropped=commits==0&&backend.impl_->apps_.at(999).pending_promises.size()==1;
    completions[1](NativeValue(true));
    for(int i=0;i<500&&commits==0;++i)std::this_thread::sleep_for(std::chrono::milliseconds(1));
    const bool new_committed=commits==1;
    // A normal stop retains this backend record. Its next execution must arm
    // a fresh D, reject old callbacks, and permit new callbacks on the new epoch.
    const auto before_restart=backend.impl_->apps_.at(999).epoch;
    const bool stopped=backend.stop_app(999).has_value();
    std::this_thread::sleep_for(std::chrono::milliseconds(230));
    const bool restarted=backend.start_app(999).has_value();
    const bool fresh_deadline=backend.impl_->apps_.at(999).startup.armed==
        (CONFIG_BROOKESIA_RUNTIME_JS_STARTUP_TIMEOUT_MS>0);
    const bool fresh_epoch=backend.impl_->apps_.at(999).epoch!=before_restart;
    const bool called=backend.call_function(999,"brookesia_app","on_start",{}).has_value();
    completions[1](NativeValue(true));
    std::this_thread::sleep_for(std::chrono::milliseconds(15));
    const bool stale_stopped=commits==1&&backend.impl_->apps_.at(999).pending_promises.size()==1;
    if(completions.size()!=3)return false;
    completions[2](NativeValue(true));
    for(int i=0;i<500&&commits==1;++i)std::this_thread::sleep_for(std::chrono::milliseconds(1));
    const bool new_usable=commits==2;
    backend.deinit();
    return changed&&old_dropped&&new_committed&&stopped&&restarted&&fresh_deadline&&fresh_epoch&&called&&stale_stopped&&new_usable;
}

}
