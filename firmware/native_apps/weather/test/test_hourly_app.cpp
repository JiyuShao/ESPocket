#include "espocket/weather_app.hpp"
#include <cassert>
#include <condition_variable>
#include <cstdio>
#include <thread>
using namespace espocket::weather;
namespace core=esp_brookesia::system::core;
namespace espocket { extern const char weather_gui_json_start[] asm("_binary_weather_gui_json_start")="{}"; }
struct Transport final:Source {
    std::mutex mutex;std::condition_variable changed;size_t calls=0,released=0;
    bool block=false,fail=false,empty=false,missing=false;
    std::expected<Snapshot,std::string> fetch(const City &city,const Cancellation &cancelled) override {
        std::unique_lock lock(mutex);const auto n=++calls;const auto e=empty,m=missing,f=fail;
        changed.notify_all();changed.wait(lock,[&]{return !block || released>=n || cancelled->load();});
        // Intentionally return a result even after cancellation: Worker must reject it.
        if(f)return std::unexpected("offline");
        Snapshot value{.city=city.name,.condition="晴",.icon="icon_clear",.temperature_c=20,
            .high_c=25,.low_c=15,.humidity_percent=50,.stale=false,.city_id=city.id};
        if(!e)for(size_t i=0;i<(m?2:8);++i)value.hourly[i]={
            .local_time=i==0?"2026-11-03T12:15":i<4?"2026-11-03T15:00":"2026-11-04T03:00",
            .temperature_c=m?std::nullopt:std::optional<int>{city.id=="beijing"?30:20},
            .precipitation_percent=m?std::nullopt:std::optional<int>{0},.icon=m?"":"icon_rain",.observation=i==0};
        return value;
    }
    void cancel() noexcept override {changed.notify_all();}
    void wait(size_t n){std::unique_lock lock(mutex);assert(changed.wait_for(lock,std::chrono::seconds(2),[&]{return calls>=n;}));}
    size_t count(){std::lock_guard lock(mutex);return calls;}
    void mode(bool e=false,bool m=false,bool f=false,bool b=false){std::lock_guard lock(mutex);empty=e;missing=m;fail=f;block=b;changed.notify_all();}
};
void tick(espocket::WeatherApp &app,core::AppContext &context,const std::function<bool()> &done){
    for(int i=0;i<2000&&!done();++i){assert(app.on_timer(context,99,"weather.tick"));std::this_thread::sleep_for(std::chrono::milliseconds(1));}if(!done()){std::fprintf(stderr,"tick timeout: city=%s title=%s status=%s slot0=%s slot7=%s\n",context.gui_.labels["/root/city"].c_str(),context.gui_.labels["/root/hourly_title"].c_str(),context.gui_.labels["/root/status"].c_str(),context.gui_.labels["/root/hourly/slot_0/temperature"].c_str(),context.gui_.labels["/root/hourly/slot_7/temperature"].c_str());}assert(done());
}
int main(){
    auto source=std::make_shared<Transport>();std::atomic<uint64_t> now=1000;
    espocket::WeatherApp app(source,[&]{return now.load();});core::AppContext context;
    auto label=[&](size_t i,std::string field){return context.gui_.labels["/root/hourly/slot_"+std::to_string(i)+"/"+field];};
    assert(app.on_start(context));assert(label(7,"temperature")=="--");
    tick(app,context,[&]{return label(7,"temperature")=="20°";});
    assert(label(0,"time")=="12:15" && label(4,"time")=="明03时");
    assert(label(0,"precipitation")=="0%" && label(7,"icon")=="icon_rain");
    assert(context.gui_.labels["/root/hourly_title"].find("当地时间 · °C/%")!=std::string::npos);
    // Actual TTL refresh replaces all eight slots, including missing/short tails.
    source->mode(false,true);now+=network_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));
    tick(app,context,[&]{return label(0,"temperature")=="--";});
    assert(label(0,"time")=="12:15" && label(0,"icon").empty() && label(0,"precipitation")=="--");
    assert(label(2,"time")=="--" && label(7,"temperature")=="--");
    source->mode(true);now+=network_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));
    tick(app,context,[&]{return context.gui_.labels["/root/hourly_title"]=="暂无小时预报";});
    for(size_t i=0;i<8;++i)assert(label(i,"time")=="--" && label(i,"icon").empty());
    source->mode(false,false,false,true);
    assert(app.on_action(context,"weather.city.open_picker"));assert(app.on_action(context,"weather.city.favorite.select.0"));
    assert(context.gui_.labels["/root/city"]=="北京" && label(0,"time")=="--");
    // A late cancelled city's fetch must never put its hourly data on Shanghai.
    source->wait(4);assert(app.on_action(context,"weather.city.open_picker"));assert(app.on_action(context,"weather.city.favorite.select.1"));
    assert(context.gui_.labels["/root/city"]=="上海" && label(0,"time")=="--");
    source->mode();now+=network_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));
    tick(app,context,[&]{return label(7,"temperature")=="20°";});
    assert(label(0,"temperature")!="30°");
    // Pause cancels in-flight work; no timer publication while paused. Resume uses
    // the matching cache, retaining real observation time rather than calling it now.
    const auto before_pause=source->count();source->mode(false,false,false,true);now+=network_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));
    source->wait(before_pause+1);assert(app.on_pause(context));const auto paused=context.gui_.updates;
    source->mode();assert(app.on_timer(context,99,"weather.tick"));assert(context.gui_.updates==paused);
    assert(app.on_resume(context));tick(app,context,[&]{return label(7,"temperature")=="20°";});assert(label(0,"time")=="12:15");
    source->mode(false,false,true);now+=network_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));
    tick(app,context,[&]{return context.gui_.labels["/root/status"].find("天气不可用")!=std::string::npos;});
    assert(label(0,"time")=="--" && label(7,"icon").empty());
    assert(app.on_stop(context));const auto stopped=context.gui_.updates;
    assert(app.on_timer(context,99,"weather.tick"));assert(context.gui_.updates==stopped);
    source->mode();context.system_.state->instance=8;assert(app.on_start(context));
    assert(label(7,"time")=="--");tick(app,context,[&]{return label(7,"temperature")=="20°";});
    const auto before_stop=source->count();source->mode(false,false,false,true);
    now+=network_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));source->wait(before_stop+1);
    // stop joins a cancelled fetch that still returns a valid hourly snapshot.
    assert(app.on_stop(context));const auto stopped_pending=context.gui_.updates;
    source->mode();assert(app.on_timer(context,99,"weather.tick"));assert(context.gui_.updates==stopped_pending);
    std::puts("actual App/Worker hourly short/missing/empty/TTL/city/late/pause/resume/failure/stop/reenter PASS");
}
