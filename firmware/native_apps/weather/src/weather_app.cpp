#include "espocket/weather_app.hpp"
#include "weather_content.hpp"

namespace espocket {
namespace core = esp_brookesia::system::core;
extern const char weather_gui_json_start[] asm("_binary_weather_gui_json_start");

WeatherApp::WeatherApp(std::shared_ptr<weather::Source> source)
    : source_(std::move(source)), worker_(std::make_unique<weather::Worker>(source_)) {}
WeatherApp::~WeatherApp() = default;
PageDeclaration WeatherApp::get_page_declaration() const { return {.app_id="espocket.app.weather", .root_page_id="root", .page_ids={"root"}}; }
bool WeatherApp::present_page(std::string_view from, std::string_view to) const { return from.empty() && to == "root"; }
core::AppManifest WeatherApp::get_manifest() const
{
    core::AppManifest m; m.id="espocket.app.weather"; m.icon_id="launcher_icon"; m.icon_path="images/index.json";
    m.resource_dir=m.id+"/res"; m.name="天气"; m.localized_names={{"zh_CN","天气"},{"en","Weather"}};
    m.version="0.1.0"; m.kind=core::AppKind::Native; m.visible=true; m.supported_systems={"espocket"}; return m;
}
core::AppGuiDescriptor WeatherApp::get_gui_descriptor() const
{ return {.root_kind=core::GuiRootKind::JsonString,.root=std::string(weather_gui_json_start),.resources={},.screen_flows={{.screen_flow="main",.layer=core::GuiAppLayer::AppDefault}}}; }

std::expected<void,std::string> WeatherApp::on_start(core::AppContext &context)
{
    const auto state=context.system_service().execution_state(); if(!state) return std::unexpected("Running instance unavailable");
    instance_=state->instance; content_=std::make_shared<WeatherContent>(); content_->show_loading();
    auto mounted=context.gui().mount_native_content("/root/content",content_); if(!mounted){content_.reset();return std::unexpected(mounted.error());}
    mount_=*mounted; auto timer=context.timer().start_periodic("weather.tick",100); if(!timer){context.gui().unmount_native_content(mount_);content_.reset();return std::unexpected(timer.error());}
    timer_=*timer; running_=true;
    auto started = worker_->start(instance_);
    if (!started) {
        running_ = false; context.timer().stop(timer_); timer_ = 0;
        context.gui().unmount_native_content(mount_); content_.reset();
    }
    return started;
}
std::expected<void,std::string> WeatherApp::on_pause(core::AppContext &)
{ running_=false; return worker_->pause(); }
std::expected<void,std::string> WeatherApp::on_resume(core::AppContext &context)
{ const auto state=context.system_service().execution_state(); if(!state)return std::unexpected("Running instance unavailable"); instance_=state->instance; running_=true; return worker_->resume(instance_); }
std::expected<void,std::string> WeatherApp::on_stop(core::AppContext &context)
{
    running_=false; instance_=0; if(timer_)context.timer().stop(timer_); timer_=0; auto stopped=worker_->stop();
    if(!stopped)return stopped; context.gui().unmount_native_content(mount_); content_.reset(); return {};
}
std::expected<void,std::string> WeatherApp::on_timer(core::AppContext &context,core::TimerId id,std::string_view)
{
    const auto state=context.system_service().execution_state(); if(!running_||!content_||id!=timer_||!state||state->instance!=instance_||state->suspended())return {};
    if(auto result=worker_->take_result(instance_)) return context.gui().invoke_native_content(mount_,[&](auto &content){static_cast<WeatherContent&>(content).show_snapshot(*result);});
    if(worker_->status()==weather::Worker::Status::Failed) return context.gui().invoke_native_content(mount_,[&](auto &content){static_cast<WeatherContent&>(content).show_failure("网络请求失败，请重试");});
    return {};
}
}
