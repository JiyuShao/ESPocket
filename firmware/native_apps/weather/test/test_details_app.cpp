#include "espocket/weather_app.hpp"
#include <cassert>
#include <cstdio>
#include <thread>
using namespace espocket;
using namespace espocket::weather;
namespace core=esp_brookesia::system::core;
using Type=esp_brookesia::gui::EventType;
namespace espocket {extern const char weather_gui_json_start[] asm("_binary_weather_gui_json_start")="{}";}
struct Transport final:Source {
    std::atomic_bool failed=false,missing=false;
    std::expected<Snapshot,std::string> fetch(const City &city,const Cancellation &) override {
        if(failed)return std::unexpected("offline");
        Snapshot s{.city=city.name,.condition="晴",.icon="icon_clear",.temperature_c=20,.high_c=25,.low_c=15,.humidity_percent=50,.stale=false,.city_id=city.id};
        if(!missing) {
            auto &d=s.details;d.observed_local="2026-11-03T12:15";d.timezone=city.timezone;
            d.apparent_c=18.5;d.wind_kmh=12;d.wind_degrees=90;d.visibility_m=12500;d.pressure_hpa=1012.3;d.uv_index=4.2;
            d.sunrise_local="2026-11-03T06:12";d.sunset_local="2026-11-03T17:23";
            d.us_aqi=42;d.pm25=8.5;d.air_status="live";d.air_observed_local="2026-11-03T12:00";
            d.daily[0]={"2026-11-03",25,15,0,"icon_clear"};
        }
        return s;
    }
};
void tick(WeatherApp &app,core::AppContext &ctx,const std::function<bool()> &done) {
    for(int i=0;i<2000&&!done();++i) {assert(app.on_timer(ctx,99,"weather.tick"));std::this_thread::sleep_for(std::chrono::milliseconds(1));}assert(done());
}
int main()
{
    auto source=std::make_shared<Transport>();std::atomic<uint64_t> now=1000;WeatherApp app(source,[&]{return now.load();});core::AppContext ctx;
    auto created=PageNavigator::create(app.get_page_declaration(),[&](auto from,auto to){return app.present_page(from,to);});assert(created);
    auto nav=std::make_shared<PageNavigator>(std::move(*created));app.set_navigator(nav);
    assert(app.on_start(ctx));assert(nav->start());
    const auto page=[&]{return nav->snapshot().page_id;};
    const auto pointer=[&](Type type,int x,int y,std::string route="root"){ctx.gui_.pointer(type,x,y,"weather.pointer."+route);};
    const auto swipe=[&](int x,int end,std::string route="root") {
        pointer(Type::Pressed,x,220,route);pointer(Type::Pressing,end,220,route);assert(app.on_timer(ctx,99,"weather.tick"));
        pointer(Type::Released,end,220,route);assert(app.on_timer(ctx,99,"weather.tick"));
    };
    tick(app,ctx,[&]{return ctx.gui_.labels["/root/details/feels"]=="体感 18.5 °C";});
    assert(ctx.gui_.labels["/root/details/wind"]=="风 东 12.0 km/h");
    assert(ctx.gui_.labels["/root/details/uv_visibility"]=="UV 4.2 · 能见度 12.5 km");
    assert(ctx.gui_.labels["/root/details/sun"]=="日出 06:12 · 日落 17:23");
    assert(ctx.gui_.labels["/root/details/air"]=="US AQI 42 优 · 12:00");
    assert(ctx.gui_.labels["/root/forecast/day_0/text"]=="11-03  15 / 25 °C  0%");
    assert(ctx.gui_.labels["/root/forecast/day_6/text"]=="--/--  -- / -- °C  --%");
    pointer(Type::Pressed,330,220);pointer(Type::Pressing,120,220);assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="root");
    assert(app.on_action(ctx,"weather.city.open_picker"));assert(ctx.gui_.labels["/root/city_picker"]=="true"); // Drag cannot click.
    pointer(Type::Released,120,220);assert(page()=="root");assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="details");
    assert(ctx.gui_.labels["/root/details"]=="false" && ctx.gui_.labels["/root/temperature"]=="true");
    swipe(330,120,"details");assert(page()=="forecast");swipe(330,120,"forecast");assert(page()=="forecast"); // End boundary.
    // Replacing details/forecast preserves a two-entry stack. Framework Back reaches root once.
    for(int i=0;i<12;++i){swipe(120,330,"forecast");assert(page()=="details");swipe(330,120,"details");assert(page()=="forecast");}
    assert(nav->edge_back_enabled() && nav->show_default_back());assert(nav->request_back(100));assert(page()=="root");assert(!nav->snapshot().can_back);
    swipe(120,330);assert(page()=="root"); // First boundary.
    swipe(300,270);assert(page()=="root"); // Short release, no commit.
    pointer(Type::Pressed,330,220);pointer(Type::Pressing,120,220);pointer(Type::PressLost,120,220);pointer(Type::Released,120,220);
    assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="root");
    pointer(Type::Pressed,330,220);pointer(Type::Released,120,400);assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="root"); // Vertical/diagonal.
    pointer(Type::Pressed,20,220);pointer(Type::Released,220,220);assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="root"); // Shell edge.
    pointer(Type::Pressed,330,20);pointer(Type::Released,120,20);assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="root"); // System top.
    // A city-control drag uses its own real action subscription and cannot open picker.
    pointer(Type::Pressed,300,40,"city");pointer(Type::Released,140,40,"city");assert(app.on_action(ctx,"weather.city.open_picker"));
    assert(ctx.gui_.labels["/root/city_picker"]=="true");assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="root");
    swipe(330,120);assert(page()=="details");
    pointer(Type::Pressed,233,40,"city");pointer(Type::Released,233,40,"city");assert(app.on_action(ctx,"weather.city.open_picker"));
    assert(ctx.gui_.labels["/root/city_picker"]=="false");assert(page()=="picker");swipe(330,120,"details");assert(page()=="picker"); // Modal wins.
    assert(nav->request_back(200));assert(ctx.gui_.labels["/root/city_picker"]=="true" && page()=="details");
    assert(nav->request_back(201));assert(page()=="root");
    // Root, details and forecast overlays each add exactly one temporary entry.
    for(const std::string base:{"root","details","forecast"}) {
        if(base!="root")swipe(330,120);
        if(base=="forecast")swipe(330,120,"details");
        assert(page()==base);
        for(int i=0;i<8;++i) {
            pointer(Type::Pressed,233,40,"city");pointer(Type::Released,233,40,"city");
            assert(app.on_action(ctx,"weather.city.open_picker"));assert(page()=="picker" && nav->edge_back_enabled());
            assert(app.on_action(ctx,"weather.city.open_picker")); // Repeated open is idempotent.
            assert(nav->request_back(300+i));assert(page()==base);
            assert(ctx.gui_.labels["/root/city"]=="上海"); // Cancel does not select/save another city.
            assert(app.on_action(ctx,"weather.city.open_picker"));assert(page()=="picker");
            assert(app.on_action(ctx,"weather.city.cancel"));assert(page()==base);
        }
        assert(nav->snapshot().can_back==(base!="root"));
        if(base!="root"){assert(nav->request_back(400));assert(page()=="root" && !nav->snapshot().can_back);}
    }
    swipe(330,120);assert(page()=="details");
    pointer(Type::Pressed,233,40,"city");pointer(Type::Released,233,40,"city");
    assert(app.on_action(ctx,"weather.city.open_picker"));assert(page()=="picker");
    assert(app.on_action(ctx,"weather.city.favorite.select.0"));assert(page()=="details" && ctx.gui_.labels["/root/city"]=="北京");
    assert(app.on_action(ctx,"weather.city.open_picker"));assert(app.on_action(ctx,"weather.city.favorite.select.1"));
    assert(page()=="details" && ctx.gui_.labels["/root/city"]=="上海");
    const auto old_callback=ctx.gui_.handlers.at("weather.pointer.details");
    pointer(Type::Pressed,330,220,"details");assert(app.on_pause(ctx));assert(ctx.gui_.handlers.empty());
    esp_brookesia::gui::Event late;late.type=Type::Released;late.payload={{"x",120},{"y",220}};old_callback(late);
    assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="details");assert(app.on_resume(ctx));
    pointer(Type::Released,120,220,"details");assert(app.on_timer(ctx,99,"weather.tick"));assert(page()=="details"); // Fresh press required.
    tick(app,ctx,[&]{return ctx.gui_.labels["/root/details/feels"]=="体感 18.5 °C";});assert(page()=="details");
    source->missing=true;now+=network_refresh_ms;assert(app.on_timer(ctx,99,"weather.tick"));
    tick(app,ctx,[&]{return ctx.gui_.labels["/root/status"].find("晴")!=std::string::npos;});
    assert(ctx.gui_.labels["/root/details/feels"]=="体感 -- °C" && page()=="details");
    source->failed=true;now+=network_refresh_ms;assert(app.on_timer(ctx,99,"weather.tick"));
    tick(app,ctx,[&]{return ctx.gui_.labels["/root/details/status"].find("天气不可用")!=std::string::npos;});assert(page()=="details");
    assert(app.on_stop(ctx));assert(ctx.gui_.handlers.empty());old_callback(late);const auto updates=ctx.gui_.updates;
    assert(app.on_timer(ctx,99,"weather.tick"));assert(ctx.gui_.updates==updates);nav->stop();
    // Home/stop from an overlay clears its pending callbacks and the next launch starts at root.
    ctx.system_.state->instance=8;assert(app.on_start(ctx));assert(nav->start());assert(page()=="root");
    assert(app.on_action(ctx,"weather.city.open_picker"));assert(page()=="picker");
    assert(app.on_pause(ctx));assert(app.on_resume(ctx));assert(page()=="picker");
    assert(nav->request_back(500));assert(page()=="root" && ctx.gui_.labels["/root/city_picker"]=="true");
    assert(app.on_action(ctx,"weather.city.open_picker"));assert(app.on_stop(ctx));nav->stop();
    ctx.system_.state->instance=9;assert(app.on_start(ctx));assert(nav->start());
    assert(page()=="root" && ctx.gui_.labels["/root/city_picker"]=="true");assert(app.on_stop(ctx));nav->stop();
    // Missing System injection remains an explicit error; this fixture does not pretend installation wiring exists.
    WeatherApp unwired(source);core::AppContext other;assert(unwired.on_start(other));
    other.gui_.pointer(Type::Pressed,330,220);other.gui_.pointer(Type::Released,120,220);
    const auto result=unwired.on_timer(other,99,"weather.tick");assert(!result && result.error()=="weather_navigation_unavailable");assert(unwired.on_stop(other));
    std::puts("details App/Worker + real PageNavigator + actual GUI Event/ScopedConnection: release/bounds/cancel/click/finiteBack/picker/pause/refresh/missing/error/unwired PASS");
}
