#include "espocket/weather_app.hpp"

namespace espocket {
namespace core = esp_brookesia::system::core;
extern const char weather_gui_json_start[] asm("_binary_weather_gui_json_start");

WeatherApp::WeatherApp(std::shared_ptr<weather::Source> source)
    : source_(std::move(source)), worker_(std::make_unique<weather::Worker>(source_)) {}
WeatherApp::~WeatherApp() = default;
PageDeclaration WeatherApp::get_page_declaration() const
{
    return {.app_id="espocket.app.weather", .root_page_id="root", .page_ids={"root"}};
}

bool WeatherApp::present_page(std::string_view from, std::string_view to) const
{
    return from.empty() && to == "root";
}

core::AppManifest WeatherApp::get_manifest() const
{
    core::AppManifest m; m.id="espocket.app.weather"; m.icon_id="launcher_icon"; m.icon_path="images/index.json";
    m.resource_dir=m.id+"/res"; m.name="天气"; m.localized_names={{"zh_CN","天气"},{"en","Weather"}};
    m.version="0.1.0"; m.kind=core::AppKind::Native; m.visible=true; m.supported_systems={"espocket"}; return m;
}
core::AppGuiDescriptor WeatherApp::get_gui_descriptor() const
{ return {.root_kind=core::GuiRootKind::JsonString,.root=std::string(weather_gui_json_start),.resources={},.screen_flows={{.screen_flow="main",.layer=core::GuiAppLayer::AppDefault}}}; }

std::expected<void, std::string> WeatherApp::on_start(core::AppContext &context)
{
    const auto state = context.system_service().execution_state();
    if (!state) return std::unexpected("Running instance unavailable");
    instance_ = state->instance;
    presented_ = false;
    for (const auto *id : {"city", "temperature", "range", "humidity"}) {
        auto cleared = context.gui().set_binding_value(std::string("/root/") + id, "labelProps.text", "--");
        if (!cleared) return cleared;
    }
    if (auto cleared = context.gui().set_binding_value("/root/icon", "imageProps.src", ""); !cleared) return cleared;
    if (auto status = show_status(context, "正在获取天气…"); !status) return status;
    auto timer = context.timer().start_periodic("weather.tick", 100);
    if (!timer) return std::unexpected(timer.error());
    timer_ = *timer;
    auto started = worker_->start(instance_);
    if (!started) {
        context.timer().stop(timer_);
        timer_ = 0;
        return started;
    }
    running_ = true;
    return {};
}
std::expected<void, std::string> WeatherApp::on_pause(core::AppContext &)
{
    running_ = false;
    return worker_->pause();
}

std::expected<void, std::string> WeatherApp::on_resume(core::AppContext &context)
{
    const auto state = context.system_service().execution_state();
    if (!state) return std::unexpected("Running instance unavailable");
    instance_ = state->instance;
    presented_ = false;
    if (auto status = show_status(context, "正在获取天气…"); !status) return status;
    auto resumed = worker_->resume(instance_);
    running_ = resumed.has_value();
    return resumed;
}

std::expected<void, std::string> WeatherApp::on_stop(core::AppContext &context)
{
    running_ = false;
    instance_ = 0;
    presented_ = false;
    if (timer_) context.timer().stop(timer_);
    timer_ = 0;
    return worker_->stop();
}

std::expected<void, std::string> WeatherApp::on_timer(core::AppContext &context, core::TimerId id, std::string_view)
{
    const auto state = context.system_service().execution_state();
    if (!running_ || presented_ || id != timer_ || !state || state->instance != instance_ || state->suspended()) return {};
    auto result = worker_->take_result(instance_);
    if (!result && result.error() == "weather_result_pending") return {};
    auto shown = result ? show_snapshot(context, *result) :
        show_status(context, "天气不可用：" + result.error());
    if (shown) presented_ = true;
    return shown;
}

std::expected<void, std::string> WeatherApp::show_status(core::AppContext &context, std::string_view text)
{
    return context.gui().set_binding_value("/root/status", "labelProps.text", std::string(text));
}

std::expected<void, std::string> WeatherApp::show_snapshot(core::AppContext &context, const weather::Snapshot &snapshot)
{
    const std::pair<const char *, std::string> fields[] = {
        {"city", snapshot.city},
        {"temperature", std::to_string(snapshot.temperature_c) + "°"},
        {"range", "最高 " + std::to_string(snapshot.high_c) + "°  最低 " + std::to_string(snapshot.low_c) + "°"},
        {"humidity", "湿度 " + std::to_string(snapshot.humidity_percent) + "%"},
        {"status", snapshot.stale ? "数据已过期" : snapshot.condition},
    };
    for (const auto &[id, text] : fields) {
        auto result = context.gui().set_binding_value(std::string("/root/") + id, "labelProps.text", text);
        if (!result) return result;
    }
    return context.gui().set_binding_value("/root/icon", "imageProps.src", snapshot.icon);
}
}
