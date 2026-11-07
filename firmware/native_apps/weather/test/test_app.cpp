#include "espocket/weather_app.hpp"
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>

namespace espocket { extern const char weather_gui_json_start[] asm("_binary_weather_gui_json_start") = "{}"; }

struct ControlledSource final : espocket::weather::Source {
    std::mutex mutex;
    std::condition_variable changed;
    int calls = 0, released = 0;
    bool failed = false;
    std::expected<espocket::weather::Snapshot,std::string> fetch(const espocket::weather::City &city, const espocket::weather::Cancellation &) override {
        std::unique_lock lock(mutex);
        const auto call = ++calls;
        changed.notify_all();
        changed.wait(lock, [&] {return released >= call;});
        if(failed)return std::unexpected("weather_http_status_503");
        return espocket::weather::Snapshot{.city=city.name, .condition="雨", .icon="icon_rain",
            .temperature_c=13,.high_c=19,.low_c=4,.humidity_percent=81,.stale=false,.city_id=city.id};
    }
    void wait(int count) {
        std::unique_lock lock(mutex);
        assert(changed.wait_for(lock, std::chrono::seconds(2), [&] {return calls >= count;}));
    }
    void release(int count) {
        std::lock_guard lock(mutex); released=count; changed.notify_all();
    }
};

int main()
{
    auto source=std::make_shared<ControlledSource>();
    espocket::WeatherApp app(source);
    esp_brookesia::system::core::AppContext context;
    assert(app.get_manifest().id == "espocket.app.weather");
    assert(app.on_start(context)); source->wait(1); // start returns while fetch is blocked.
    assert(context.gui_.labels.at("/root/status") == "正在获取天气…");
    assert(app.on_pause(context));
    assert(app.on_resume(context)); // same Running Instance, but a new fetch request.
    source->release(1); source->wait(2);
    assert(app.on_timer(context,99,"weather.tick"));
    assert(context.gui_.labels.at("/root/temperature") == "--"); // old in-flight response was discarded.
    source->release(2);
    for(int i=0;i<1000 && context.gui_.labels.at("/root/temperature") == "--";++i) {
        assert(app.on_timer(context,99,"weather.tick"));
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    assert(context.gui_.labels.at("/root/city") == "上海");
    assert(context.gui_.labels.at("/root/range") == "最高 19°  最低 4°");
    assert(context.gui_.labels.at("/root/temperature") == "13°");
    assert(context.gui_.labels.at("/root/humidity") == "湿度 81%");
    assert(context.gui_.labels.at("/root/icon") == "icon_rain");
    const auto updates=context.gui_.updates;
    for(int i=0;i<20;++i) assert(app.on_timer(context,99,"weather.tick"));
    assert(context.gui_.updates == updates); // no repeated redraw of one completed result.
    assert(app.on_stop(context)); assert(!context.timer_.active);
    assert(app.on_timer(context,99,"weather.tick")); assert(context.gui_.updates == updates);

    context.system_.state->instance=8;
    source->failed=true;
    assert(app.on_start(context)); source->wait(3); source->release(3);
    for(int i=0;i<1000 && context.gui_.labels.at("/root/status").find("503") == std::string::npos;++i) {
        assert(app.on_timer(context,99,"weather.tick"));
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    assert(context.gui_.labels.at("/root/status") == "天气不可用：weather_http_status_503");
    assert(app.on_stop(context));
    context.timer_.fail=true;
    assert(!app.on_start(context)); assert(!context.timer_.active);
    assert(app.on_stop(context));
}
