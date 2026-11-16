#include "espocket/weather_app.hpp"
#include <cassert>
#include <boost/json.hpp>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>

using namespace espocket::weather;
namespace core=esp_brookesia::system::core;
namespace espocket { extern const char weather_gui_json_start[] asm("_binary_weather_gui_json_start")="{}"; }
City hangzhou() {return {"geo_1808926",1808926,"杭州",30.2741,120.1551,"Asia/Shanghai","中国","浙江"};}
struct Transport final : Source {
    struct Call {std::string kind; City city; std::string query;};
    std::mutex mutex; std::condition_variable changed; std::vector<Call> calls;
    bool automatic=true,ignore_cancel=false,failed=false,wrong=false; size_t released=0;
    std::vector<City> search_values={hangzhou()};
    std::expected<Snapshot,std::string> fetch(const City &city,const Cancellation &cancelled) override {
        std::unique_lock lock(mutex); const auto fail=failed, mismatch=wrong;
        const auto ignore=ignore_cancel; calls.push_back({"weather",city,{}}); const auto n=calls.size(); changed.notify_all();
        changed.wait(lock,[&]{return automatic || released>=n || (!ignore && cancelled->load());});
        if (fail) return std::unexpected("weather_network_unavailable");
        return Snapshot{.city=city.name,.condition="晴",.icon="icon_clear",.temperature_c=city.id=="beijing"?30:20,
                        .high_c=32,.low_c=15,.humidity_percent=60,.stale=false,.city_id=mismatch?"wrong_city":city.id};
    }
    std::expected<std::vector<City>,std::string> search(std::string_view query,const Cancellation &cancelled) override {
        std::unique_lock lock(mutex); const auto ignore=ignore_cancel;
        calls.push_back({"search",{},std::string(query)}); const auto n=calls.size(); changed.notify_all();
        changed.wait(lock,[&]{return automatic || released>=n || (!ignore && cancelled->load());});
        return search_values;
    }
    void cancel() noexcept override {changed.notify_all();}
    void wait(size_t n) {std::unique_lock lock(mutex); assert(changed.wait_for(lock,std::chrono::seconds(2),[&]{return calls.size()>=n;}));}
    void release(size_t n) {std::lock_guard lock(mutex);released=n;changed.notify_all();}
    void set_search(City city) {std::lock_guard lock(mutex);search_values={std::move(city)};}
    void mode(bool fail,bool mismatch=false) {std::lock_guard lock(mutex);failed=fail;wrong=mismatch;}
    size_t count() {std::lock_guard lock(mutex);return calls.size();}
};
auto result(Worker &worker,uint64_t generation)
{
    auto r=worker.take_result(generation);
    for (int i=0;i<2000 && !r && r.error()=="weather_result_pending";++i) {
        std::this_thread::sleep_for(std::chrono::milliseconds(1)); r=worker.take_result(generation);
    }
    assert(r || r.error()!="weather_result_pending");return r;
}
void model_contract()
{
    Cities cities; assert(cities.current().id=="shanghai" && cities.favorites().size()==3);
    assert(!cities.erase(1));assert(cities.erase(0));assert(cities.favorites().size()==2);
    assert(cities.add_and_select(hangzhou()));const auto saved=cities.save();
    Cities restored;assert(restored.restore(saved));assert(restored.current()==hangzhou());assert(restored.save()==saved);
    auto city=hangzhou();
    for (int i=1;i<=3;++i) {city.geonames_id+=1;city.id="geo_"+std::to_string(city.geonames_id);assert(cities.add_and_select(city));}
    assert(cities.favorites().size()==6);assert(cities.add_and_select(hangzhou()));
    city.id="geo_10";city.geonames_id=10;assert(!cities.add_and_select(city));
    assert(!cities.select(100));assert(!cities.erase(100));
    for (const std::string invalid:{"{}","not json",R"({"version":2,"currentCityId":"shanghai","favoriteCityIds":["shanghai"],"customCities":[]})",
         R"({"version":1,"currentCityId":"shanghai","favoriteCityIds":["shanghai","shanghai"],"customCities":[]})",
         R"({"version":1,"currentCityId":"shanghai","favoriteCityIds":["beijing"],"customCities":[]})",
         R"({"version":1,"currentCityId":"shanghai","favoriteCityIds":[],"customCities":[]})"}) {
        assert(!restored.restore(invalid));assert(restored.save()==saved); // invalid restore is atomic.
    }
    auto orphan=boost::json::parse(saved).as_object();
    orphan["favoriteCityIds"]=boost::json::array{"shanghai"};orphan["currentCityId"]="shanghai";
    assert(!restored.restore(boost::json::serialize(orphan)));assert(restored.save()==saved);
    // Coordinate and country validation also apply to restored custom cities.
    for (bool coordinates:{false,true}) {
        auto bad=boost::json::parse(saved).as_object();auto &custom=bad["customCities"].as_array()[0].as_object();
        if (coordinates) custom["latitude"]=130.2741; else custom["countryCode"]="US";
        assert(!restored.restore(boost::json::serialize(bad)));assert(restored.save()==saved);
    }
    assert(!normalize_search_query("杭"));assert(normalize_search_query("  杭州  ")=="杭州");
    assert(!normalize_search_query(std::string(33,'a')));
    assert(geocoding_url("A &中").find("A%20%26%E4%B8%AD")!=std::string::npos);
    const auto parsed=parse_geocoding(R"({"results":[
      {"id":1816670,"name":"Beijing","latitude":1,"longitude":1,"country_code":"CN"},
      {"id":1816670,"name":"Beijing","latitude":1,"longitude":1,"country_code":"CN"},
      {"id":5,"name":"Foreign","latitude":1,"longitude":1,"country_code":"US"},
      {"id":6,"name":"Invalid","latitude":100,"longitude":1,"country_code":"CN"},
      {"id":1808926,"name":"杭州","latitude":30.2741,"longitude":120.1551,"country_code":"CN","admin1":"浙江"}]})");
    assert(parsed && parsed->size()==2 && parsed->front()==builtin_cities()[0] && parsed->back()==hangzhou());
    assert(!parse_geocoding(R"({"results":{}})"));assert(parse_geocoding("{}")->empty());
    std::puts("city defaults/CN normalization/state_v1/max6/delete/cancel/atomic invalid restore PASS");
}
void worker_contract()
{
    auto source=std::make_shared<Transport>();source->automatic=false;source->ignore_cancel=true;
    std::atomic<uint64_t> now=1000; Worker worker(source,[&]{return now.load();});
    assert(worker.start(7));source->wait(1);
    worker.select(7,builtin_cities()[0]);worker.refresh(7);worker.select(7,builtin_cities()[0]);
    source->release(1);source->wait(2);assert(!worker.take_result(7));source->release(2);
    assert(result(worker,7)->city_id=="beijing");assert(!worker.cached("shanghai"));assert(source->count()==2);
    source->mode(false,true);worker.select(7,default_city());source->wait(3);source->release(3);
    assert(result(worker,7).error()=="weather_city_mismatch");assert(!worker.cached("shanghai"));
    source->mode(false);worker.refresh(7);source->wait(4);source->release(4);assert(result(worker,7));
    now+=network_refresh_ms-1;worker.refresh(7);assert(result(worker,7));assert(source->count()==4);
    ++now;assert(worker.take_result(7)->stale);worker.refresh(7);source->wait(5);worker.refresh(7);source->release(5);
    assert(result(worker,7) && source->count()==5);
    worker.search(7,"Beijing");source->wait(6);worker.search(7,"Hangzhou");source->release(6);source->wait(7);
    assert(!worker.take_search_result(7));source->release(7);
    for(int i=0;i<2000 && !worker.take_search_result(7);++i)std::this_thread::sleep_for(std::chrono::milliseconds(1));
    assert(worker.take_search_result(7)->front()==hangzhou());worker.cancel_search();assert(!worker.take_search_result(7));
    worker.warm(builtin_cities());source->wait(8);worker.select(7,builtin_cities()[0]);source->release(8);
    assert(result(worker,7)->city_id=="beijing");source->wait(9);worker.forget("shenzhen");source->release(9);
    assert(worker.pause());assert(worker.resume(7));assert(result(worker,7)->city_id=="beijing");assert(!worker.cached("shenzhen"));
    assert(worker.stop());assert(!worker.take_result(7));assert(!worker.cached("beijing"));
    source->ignore_cancel=false;assert(worker.start(8));source->wait(10);
    const auto start=std::chrono::steady_clock::now();assert(worker.stop());
    assert(std::chrono::steady_clock::now()-start<std::chrono::seconds(1));
    std::puts("real Worker old-city/old-search/duplicate/TTL/warm coalescing/pause/stop cancellation PASS");
}
void tick(espocket::WeatherApp &app,core::AppContext &context,const std::function<bool()> &done)
{
    for(int i=0;i<2000 && !done();++i) {
        assert(app.on_timer(context,99,"weather.tick"));std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    assert(done());
}
void app_contract()
{
    auto transport=std::make_shared<Transport>();std::atomic<uint64_t> now=1000;
    espocket::WeatherApp app(transport,[&]{return now.load();});core::AppContext context;
    context.system_.files["old-store-sentinel"]="do not migrate or remove";
    assert(app.on_start(context));tick(app,context,[&]{return context.gui_.labels["/root/temperature"]=="20°";});
    assert(context.gui_.labels["/root/city"]=="上海");
    assert(transport->count()==1);
    now+=ui_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));assert(transport->count()==1);
    now+=ui_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));assert(transport->count()==1);
    now+=ui_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));
    tick(app,context,[&]{return context.gui_.labels["/root/temperature"]=="20°";});assert(transport->count()==2);
    assert(app.on_action(context,"weather.city.open_picker"));assert(app.on_action(context,"weather.city.cancel"));
    assert(context.gui_.labels["/root/city_picker"]=="true");assert(!context.system_.files.contains("state_v1.json"));
    assert(app.on_action(context,"weather.city.open_picker"));assert(app.on_action(context,"weather.city.favorite.select.0"));
    tick(app,context,[&]{return context.gui_.labels["/root/temperature"]=="30°";});assert(context.gui_.labels["/root/city"]=="北京");
    assert(context.system_.files.at("state_v1.json").find("\"currentCityId\":\"beijing\"")!=std::string::npos);
    assert(app.on_action(context,"weather.city.open_picker"));const auto saved=context.system_.files.at("state_v1.json");
    assert(app.on_action(context,"weather.city.favorite.delete.0"));assert(context.system_.files.at("state_v1.json")==saved);
    assert(app.on_action(context,"weather.city.favorite.delete.1"));
    assert(app.on_action(context,"weather.city.search.open"));auto cancelled=context.system_.keyboard_handler;
    cancelled({context.system_.last_keyboard,1,false,"Hangzhou"});assert(app.on_timer(context,99,"weather.tick"));
    assert(app.on_action(context,"weather.city.search.open"));auto old_callback=context.system_.keyboard_handler;
    old_callback({context.system_.last_keyboard,1,true,"Hangzhou"});
    tick(app,context,[&]{return context.gui_.labels["/root/city_picker/scroll/result_0/label"].find("杭州")!=std::string::npos;});
    assert(app.on_action(context,"weather.city.search.select.0"));
    tick(app,context,[&]{return context.gui_.labels["/root/city"]=="杭州" && context.gui_.labels["/root/temperature"]=="20°";});
    const auto hangzhou_state=context.system_.files.at("state_v1.json");assert(hangzhou_state.find("geo_1808926")!=std::string::npos);
    assert(app.on_stop(context));const auto updates=context.gui_.updates;
    old_callback({999,1,true,"Beijing"});assert(app.on_timer(context,99,"weather.tick"));assert(context.gui_.updates==updates);
    context.system_.state->instance=8;assert(app.on_start(context));
    tick(app,context,[&]{return context.gui_.labels["/root/city"]=="杭州" && context.gui_.labels["/root/temperature"]=="20°";});
    // Failed rename retains the complete prior city state and displays a retryable warning.
    context.system_.fail_rename=true;assert(app.on_action(context,"weather.city.open_picker"));
    assert(app.on_action(context,"weather.city.favorite.select.1"));
    tick(app,context,[&]{return context.gui_.labels["/root/city"]=="深圳" && context.gui_.labels["/root/status"].find("保存失败")!=std::string::npos;});
    assert(context.system_.files.at("state_v1.json")==hangzhou_state);
    context.system_.fail_rename=false;assert(app.on_stop(context));
    context.system_.state->instance=9;assert(app.on_start(context));
    tick(app,context,[&]{return context.gui_.labels["/root/city"]=="深圳" && context.gui_.labels["/root/temperature"]=="20°";});
    transport->mode(true);now+=network_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));
    tick(app,context,[&]{return context.gui_.labels["/root/status"].find("天气不可用")!=std::string::npos;});
    assert(context.gui_.labels["/root/temperature"]=="--" && context.gui_.labels["/root/icon"].empty());
    assert(app.on_action(context,"weather.city.open_picker"));assert(app.on_action(context,"weather.city.cancel"));
    transport->mode(false);now+=ui_refresh_ms;assert(app.on_timer(context,99,"weather.tick"));
    tick(app,context,[&]{return context.gui_.labels["/root/temperature"]=="20°";});
    assert(app.on_pause(context));const auto paused=context.gui_.updates;
    assert(app.on_action(context,"weather.city.open_picker"));assert(app.on_timer(context,99,"weather.tick"));assert(context.gui_.updates==paused);
    assert(app.on_resume(context));assert(app.on_stop(context));
    assert(context.system_.files.at("old-store-sentinel")=="do not migrate or remove");
    context.system_.files["state_v1.json"]="invalid";context.system_.state->instance=10;assert(app.on_start(context));
    tick(app,context,[&]{return context.gui_.labels["/root/temperature"]=="20°";});assert(context.gui_.labels["/root/city"]=="上海");assert(app.on_stop(context));
    context.gui_.fail=true;assert(!app.on_start(context));assert(!context.timer_.active);assert(app.on_stop(context));
    std::puts("actual WeatherApp picker/search/cancel/delete/persist/restore/atomic save failure/offline retry/lifecycle PASS");
}
void full_favorites_flow()
{
    auto source=std::make_shared<Transport>();espocket::WeatherApp app(source);core::AppContext context;
    assert(app.on_start(context));tick(app,context,[&]{return context.gui_.labels["/root/temperature"]=="20°";});
    std::string current="上海";
    for(int i=1;i<=4;++i) {
        auto city=hangzhou();city.id="geo_"+std::to_string(city.geonames_id+i);city.geonames_id+=i;city.name="城市"+std::to_string(i);source->set_search(city);
        assert(app.on_action(context,"weather.city.open_picker"));assert(app.on_action(context,"weather.city.search.open"));
        context.system_.keyboard_handler({context.system_.last_keyboard,1,true,"Query"+std::to_string(i)});
        tick(app,context,[&]{return context.gui_.labels["/root/city_picker/scroll/result_0/label"].find(city.name)!=std::string::npos;});
        const auto before=context.system_.files.contains("state_v1.json")?context.system_.files.at("state_v1.json"):std::string{};
        assert(app.on_action(context,"weather.city.search.select.0"));
        if(i<4) {
            current=city.name;tick(app,context,[&]{return context.gui_.labels["/root/city"]==current && context.gui_.labels["/root/temperature"]=="20°";});
        } else {
            assert(context.gui_.labels["/root/city_picker/scroll/status"].find("最多收藏6个")!=std::string::npos);
            assert(context.gui_.labels["/root/city_picker"]=="false" && context.gui_.labels["/root/city"]==current);
            assert(context.system_.files.at("state_v1.json")==before);
            assert(app.on_action(context,"weather.city.favorite.delete.0"));
            assert(app.on_action(context,"weather.city.search.select.0"));
            tick(app,context,[&]{return context.gui_.labels["/root/city"]==city.name && context.gui_.labels["/root/temperature"]=="20°";});
        }
    }
    assert(app.on_stop(context));std::puts("actual picker max6/rejected selection retains saved/current city/delete-and-retry PASS");
}

// An old transport may finish after cancellation. The App must show an honest
// terminal state on resume, then only restart when the user explicitly retries.
struct PausedSearchSource final : Source {
    std::mutex mutex; std::condition_variable changed;
    size_t searches=0; bool release_old=false, old_returning=false;
    Cancellation old_cancellation;
    std::expected<Snapshot,std::string> fetch(const City &city,const Cancellation &) override {
        return Snapshot{.city=city.name,.condition="晴",.icon="icon_clear",.temperature_c=20,
                        .high_c=25,.low_c=15,.humidity_percent=50,.stale=false,.city_id=city.id};
    }
    std::expected<std::vector<City>,std::string> search(std::string_view,const Cancellation &cancelled) override {
        std::unique_lock lock(mutex);const auto request=++searches;
        if(request==1) old_cancellation=cancelled;
        changed.notify_all();
        if(request==1) {
            changed.wait(lock,[&]{return release_old;});old_returning=true;changed.notify_all();
            return std::vector<City>{builtin_cities()[0]}; // Deliberately late Beijing result.
        }
        return std::vector<City>{hangzhou()};
    }
    void cancel() noexcept override {changed.notify_all();}
    void wait_for_search(size_t count) {
        std::unique_lock lock(mutex);assert(changed.wait_for(lock,std::chrono::seconds(2),[&]{return searches>=count;}));
    }
    size_t count() {std::lock_guard lock(mutex);return searches;}
    bool old_cancelled() {std::lock_guard lock(mutex);return old_cancellation && old_cancellation->load();}
    void finish_old() {
        std::unique_lock lock(mutex);release_old=true;changed.notify_all();
        assert(changed.wait_for(lock,std::chrono::seconds(2),[&]{return old_returning;}));
    }
};
void paused_search_flow()
{
    auto source=std::make_shared<PausedSearchSource>();espocket::WeatherApp app(source);core::AppContext context;
    assert(app.on_start(context));tick(app,context,[&]{return context.gui_.labels["/root/temperature"]=="20°";});
    assert(app.on_action(context,"weather.city.open_picker"));assert(app.on_action(context,"weather.city.search.open"));
    auto old_keyboard=context.system_.keyboard_handler;
    old_keyboard({context.system_.last_keyboard,1,true,"Hangzhou"});
    assert(app.on_timer(context,99,"weather.tick"));source->wait_for_search(1);
    assert(context.gui_.labels["/root/city_picker/scroll/status"]=="正在搜索…");
    assert(app.on_pause(context));assert(source->old_cancelled());assert(app.on_resume(context));
    const std::string status="/root/city_picker/scroll/status";
    assert(context.gui_.labels[status]=="搜索已取消，请重试");
    assert(context.gui_.labels["/root/city_picker"]=="false" && source->count()==1);
    source->finish_old();
    // Neither the late old result nor a revoked old keyboard callback can turn
    // the terminal status back into a phantom pending search or visible result.
    old_keyboard({999,1,true,"Beijing"});
    for(int i=0;i<50;++i) {assert(app.on_timer(context,99,"weather.tick"));std::this_thread::sleep_for(std::chrono::milliseconds(1));}
    assert(context.gui_.labels[status]=="搜索已取消，请重试" && source->count()==1);
    assert(context.gui_.labels["/root/city_picker/scroll/result_0"]=="true");
    assert(context.gui_.labels["/root/city"]=="上海" && !context.system_.files.contains("state_v1.json"));
    assert(app.on_action(context,"weather.city.search.open"));
    context.system_.keyboard_handler({context.system_.last_keyboard,1,true,"Hangzhou"});
    tick(app,context,[&]{return context.gui_.labels["/root/city_picker/scroll/result_0/label"].find("杭州")!=std::string::npos;});
    assert(source->count()==2 && context.gui_.labels[status]=="选择城市并加入收藏");
    assert(app.on_pause(context));assert(app.on_resume(context));
    assert(source->count()==2 && context.gui_.labels[status]=="选择城市并加入收藏");
    assert(app.on_action(context,"weather.city.search.select.0"));
    tick(app,context,[&]{return context.gui_.labels["/root/city"]=="杭州" && context.gui_.labels["/root/temperature"]=="20°";});
    assert(context.system_.files.at("state_v1.json").find("geo_1808926")!=std::string::npos);
    assert(app.on_stop(context));
    std::puts("actual App/Worker pending search pause cancellation/resume terminal/no implicit retry/late drop/explicit retry PASS");
}

int main() {model_contract();worker_contract();app_contract();full_favorites_flow();paused_search_flow();}
