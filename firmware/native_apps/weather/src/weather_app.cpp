#include "espocket/weather_app.hpp"
#include <algorithm>
#include <charconv>
#include <sstream>
#include <iomanip>
#include <array>
#include <cmath>

namespace espocket {
namespace core = esp_brookesia::system::core;
extern const char weather_gui_json_start[] asm("_binary_weather_gui_json_start");
namespace {
core::StorageFileLocation state_file(std::string suffix = {})
{ return {.kind=core::StoragePathKind::AppData,.volume_id={},.relative_path="state_v1.json"+suffix}; }
std::optional<size_t> action_index(std::string_view action,std::string_view prefix)
{
    if (!action.starts_with(prefix)) return std::nullopt;
    action.remove_prefix(prefix.size()); size_t value=0;
    const auto result=std::from_chars(action.data(),action.data()+action.size(),value);
    if (result.ec!=std::errc{} || result.ptr!=action.data()+action.size() || action.empty()) return std::nullopt;
    return value;
}
}
WeatherApp::WeatherApp(std::shared_ptr<weather::Source> source,weather::Clock clock)
    : source_(std::move(source)),clock_(std::move(clock)),worker_(std::make_unique<weather::Worker>(source_,clock_)) {}
WeatherApp::~WeatherApp() = default;
PageDeclaration WeatherApp::get_page_declaration() const
{ return {.app_id="espocket.app.weather",.root_page_id="root",.page_ids={"root","details","forecast","picker"}}; }
bool WeatherApp::present_page(std::string_view from,std::string_view to)
{
    static const std::array<std::string_view,3> pages={"root","details","forecast"};
    if(to=="picker") {
        if(!context_ || !running_ || picker_open_ || from!=pages[page_]) return false;
        if(!bind(*context_,"/root/city_picker","commonProps.hidden","false")) return false;
        picker_open_=true;return true;
    }
    const auto it=std::find(pages.begin(),pages.end(),to);
    if(it==pages.end()) return false;
    const size_t index=static_cast<size_t>(it-pages.begin());
    if(!context_ || (!running_ && !from.empty())) return false;
    std::vector<esp_brookesia::gui::BindingValueUpdate> values;
    for(const auto *id:{"icon","temperature","range","humidity","status","hourly_title","hourly"})
        values.push_back({std::string("/root/")+id,"commonProps.hidden",index==0?"false":"true"});
    values.push_back({"/root/details","commonProps.hidden",index==1?"false":"true"});
    values.push_back({"/root/forecast","commonProps.hidden",index==2?"false":"true"});
    if(from=="picker") values.push_back({"/root/city_picker","commonProps.hidden","true"});
    if(!bind_many(*context_,values)) return false;
    if(from=="picker") {
        picker_open_=searching_=false;worker_->cancel_search();close_keyboard(*context_);
        if(pointer_) {std::lock_guard lock(pointer_->mutex);pointer_->gesture={};}
    }
    page_=index;return true;
}
std::expected<void,std::string> WeatherApp::connect_pointer(Context &context)
{
    disconnect_pointer();pointer_=std::make_shared<PointerMailbox>();
    const auto weak=std::weak_ptr<PointerMailbox>(pointer_);
    for(const auto *action:{"weather.pointer.root","weather.pointer.city","weather.pointer.details","weather.pointer.forecast"}) {
    auto connection=context.gui().subscribe_action(action,[weak](const esp_brookesia::gui::Event &event) {
        auto mailbox=weak.lock();if(!mailbox) return;
        std::lock_guard lock(mailbox->mutex);
        using Phase=weather::PagingGesture::Phase;using Type=esp_brookesia::gui::EventType;
        if(event.type==Type::PressLost) {mailbox->gesture.input(Phase::Cancel,0,0);return;}
        const auto x=event.get_int64("x"),y=event.get_int64("y");
        if(!x || !y || *x<0 || *x>466 || *y<0 || *y>466) {mailbox->gesture.input(Phase::Cancel,0,0);return;}
        const auto phase=event.type==Type::Pressed?Phase::Press:event.type==Type::Pressing?Phase::Move:event.type==Type::Released?Phase::Release:Phase::Cancel;
        mailbox->gesture.input(phase,static_cast<int>(*x),static_cast<int>(*y));
    });
    if(!connection.connected()) {disconnect_pointer();return std::unexpected("weather_pointer_subscription_failed");}
    pointer_connections_.push_back(std::move(connection));
    }
    return {};
}
void WeatherApp::disconnect_pointer() {pointer_connections_.clear();pointer_.reset();}
std::expected<void,std::string> WeatherApp::turn_page(int direction)
{
    if(picker_open_ || !direction || (direction<0 && page_==0) || (direction>0 && page_==2)) return {};
    auto navigator=navigator_.lock();if(!navigator) return std::unexpected("weather_navigation_unavailable");
    const auto target=direction>0?page_+1:page_-1;
    const auto result=target==0?navigator->pop():page_==0?navigator->push("details"):navigator->replace(target==1?"details":"forecast");
    if(!result) return std::unexpected("weather_page_presentation_failed");
    return {};
}
core::AppManifest WeatherApp::get_manifest() const
{
    core::AppManifest m; m.id="espocket.app.weather"; m.icon_id="launcher_icon"; m.icon_path="images/index.json";
    m.resource_dir=m.id+"/res"; m.name="天气"; m.localized_names={{"zh_CN","天气"},{"en","Weather"}};
    m.version="0.1.0"; m.kind=core::AppKind::Native; m.visible=true; m.supported_systems={"espocket"}; return m;
}
core::AppGuiDescriptor WeatherApp::get_gui_descriptor() const
{ return {.root_kind=core::GuiRootKind::JsonString,.root=std::string(weather_gui_json_start),.resources={},.screen_flows={{.screen_flow="main",.layer=core::GuiAppLayer::AppDefault}}}; }
bool WeatherApp::valid_instance(Context &context) const
{
    const auto state=context.system_service().execution_state();
    return running_ && state && state->instance==instance_ && !state->suspended();
}
std::expected<void,std::string> WeatherApp::bind(Context &context,std::string_view path,std::string_view key,std::string value)
{
    const std::string id=std::string(path)+"|"+std::string(key);
    if (const auto old=bindings_.find(id); old!=bindings_.end() && old->second==value) return {};
    auto result=context.gui().set_binding_value(path,key,value);
    if (result) bindings_[id]=std::move(value);
    return result;
}
std::expected<void,std::string> WeatherApp::bind_many(Context &context,const std::vector<esp_brookesia::gui::BindingValueUpdate> &values)
{
    std::vector<esp_brookesia::gui::BindingValueUpdate> changed;
    for (const auto &value:values) {
        const auto it=bindings_.find(value.absolute_path+"|"+value.key);
        if (it==bindings_.end() || it->second!=value.value) changed.push_back(value);
    }
    if (changed.empty()) return {};
    auto result=context.gui().set_binding_values(changed);
    if (result) for (const auto &value:changed) bindings_[value.absolute_path+"|"+value.key]=value.value;
    return result;
}
void WeatherApp::append_hourly(std::vector<esp_brookesia::gui::BindingValueUpdate> &values,const weather::Snapshot *snapshot) const
{
    const auto first=snapshot?std::find_if(snapshot->hourly.begin(),snapshot->hourly.end(),[](const auto &s){return s.local_time.size()==16;}):weather::HourlyForecast::const_iterator{};
    const bool available=snapshot && first!=snapshot->hourly.end();
    std::string title=snapshot?"暂无小时预报":"小时预报加载中";
    if(available) title=first->local_time.substr(11,5)+(snapshot->stale?" 已过期":" 更新")+" · 当地时间 · °C/%";
    values.push_back({"/root/hourly_title","labelProps.text",title});
    for(size_t i=0;i<weather::hourly_slot_count;++i) {
        const auto base="/root/hourly/slot_"+std::to_string(i);
        std::string time="--",temperature="--",rain="--",icon;
        if(available) {
            const auto &hour=snapshot->hourly[i];
            if(hour.local_time.size()==16) {
                time=hour.observation?hour.local_time.substr(11,5):
                    (hour.local_time.substr(0,10)==first->local_time.substr(0,10)?"":"明")+hour.local_time.substr(11,2)+"时";
                if(hour.temperature_c && *hour.temperature_c>=-100 && *hour.temperature_c<=100)temperature=std::to_string(*hour.temperature_c)+"°";
                if(hour.precipitation_percent && *hour.precipitation_percent>=0 && *hour.precipitation_percent<=100)rain=std::to_string(*hour.precipitation_percent)+"%";
                for(const auto *allowed:{"icon_clear","icon_partly_cloudy","icon_overcast","icon_rain","icon_snow","icon_thunder"})
                    if(hour.icon==allowed)icon=hour.icon;
            }
        }
        values.push_back({base+"/time","labelProps.text",time});
        values.push_back({base+"/temperature","labelProps.text",temperature});
        values.push_back({base+"/precipitation","labelProps.text",rain});
        values.push_back({base+"/icon","imageProps.src",icon});
    }
}
void WeatherApp::append_details(std::vector<esp_brookesia::gui::BindingValueUpdate> &values,const weather::Snapshot *snapshot) const
{
    const auto number=[](std::optional<double> value,int precision=1) {
        if(!value) return std::string("--");
        std::ostringstream text;text.imbue(std::locale::classic());text<<std::fixed<<std::setprecision(precision)<<*value;return text.str();
    };
    const auto integer=[](std::optional<int> value) {return value?std::to_string(*value):std::string("--");};
    const weather::Details empty;const auto &data=snapshot?snapshot->details:empty;
    const auto time=[](const std::string &iso) {return iso.size()==16?iso.substr(11,5):std::string("--:--");};
    const auto label=[&](std::string path,std::string value) {values.push_back({std::move(path),"labelProps.text",std::move(value)});};
    const auto observed=data.observed_local.empty()?"更新时间 --":data.observed_local.substr(5,5)+" "+time(data.observed_local)+" "+data.timezone;
    label("/root/details/time",observed);label("/root/forecast/time",observed);
    label("/root/details/feels","体感 "+number(data.apparent_c)+" °C");
    std::string direction="--";
    if(data.wind_degrees) {static const std::array<const char*,8> names={"北","东北","东","东南","南","西南","西","西北"};direction=names[static_cast<size_t>((*data.wind_degrees+22.5)/45)%8];}
    label("/root/details/wind","风 "+direction+" "+number(data.wind_kmh)+" km/h");
    label("/root/details/uv_visibility","UV "+number(data.uv_index)+" · 能见度 "+number(data.visibility_m?std::optional<double>(*data.visibility_m/1000):std::nullopt)+" km");
    label("/root/details/pressure","地面气压 "+number(data.pressure_hpa)+" hPa");
    label("/root/details/sun","日出 "+time(data.sunrise_local)+" · 日落 "+time(data.sunset_local));
    std::string air="空气质量暂不可用";
    if(data.air_status=="live") {
        std::string category;
        if(data.us_aqi) {const auto aqi=std::lround(*data.us_aqi);category=aqi<=50?"优":aqi<=100?"中等":aqi<=150?"敏感人群":aqi<=200?"不健康":aqi<=300?"很不健康":"危险";}
        air="US AQI "+number(data.us_aqi,0)+(category.empty()?"":" "+category)+" · "+time(data.air_observed_local);
    }
    label("/root/details/air",std::move(air));
    label("/root/details/pm25","PM2.5 "+number(data.pm25)+" µg/m³");
    for(size_t i=0;i<data.daily.size();++i) {
        const auto &day=data.daily[i];const auto base="/root/forecast/day_"+std::to_string(i);
        label(base+"/text",(day.local_date.empty()?std::string("--/--"):day.local_date.substr(5,5))+"  "+integer(day.low_c)+" / "+integer(day.high_c)+" °C  "+integer(day.precipitation_percent)+"%");
        values.push_back({base+"/icon","imageProps.src",day.icon});
    }
}
std::expected<void,std::string> WeatherApp::clear_weather(Context &context)
{
    // Publish one city-consistent snapshot, including the loading state. A failed
    // GUI admission cannot leave the new city paired with the old city's numbers.
    std::vector<esp_brookesia::gui::BindingValueUpdate> values={{"/root/city","labelProps.text",cities_.current().name},
        {"/root/temperature","labelProps.text","--"},{"/root/range","labelProps.text","--"},
        {"/root/humidity","labelProps.text","--"},{"/root/icon","imageProps.src",""},
        {"/root/status","labelProps.text",std::string("正在获取天气…")+(save_error_.empty()?"":" · "+save_error_)}};
    append_hourly(values,nullptr);
    append_details(values,nullptr);
    return bind_many(context,values);
}
std::expected<void,std::string> WeatherApp::on_start(Context &context)
{
    const auto state=context.system_service().execution_state();
    if (!state) return std::unexpected("Running instance unavailable");
    context_=&context;page_=0;
    instance_=state->instance; cities_={}; bindings_.clear(); search_results_.clear(); query_.clear();
    save_error_.clear(); dirty_=false; searching_=picker_open_=presented_=false;
    search_status_="输入英文名或拼音搜索中国城市";
    keyboard_=std::make_shared<KeyboardMailbox>(); keyboard_request_=0;
    // Read only this Native App's AppData. Old Store KV migration belongs to07.
    const auto stat=context.system_service().storage_stat(state_file());
    if (stat && stat->exists) {
        if (stat->size>8192) save_error_="城市设置无效，已恢复默认";
        else {
            const auto saved=context.system_service().storage_read(state_file());
            if (!saved || !cities_.restore(*saved)) save_error_="城市设置无效，已恢复默认";
        }
    } else if (!stat) save_error_="无法读取城市设置";
    std::vector<std::string> actions={"weather.city.open_picker","weather.city.cancel","weather.city.search.open"};
    for (size_t i=0;i<weather::max_favorites;++i) {
        actions.push_back("weather.city.favorite.select."+std::to_string(i));
        actions.push_back("weather.city.favorite.delete."+std::to_string(i));
    }
    for (size_t i=0;i<weather::max_search_results;++i) actions.push_back("weather.city.search.select."+std::to_string(i));
    if (auto result=context.gui().subscribe_actions(actions); !result) return result;
    if (auto result=bind(context,"/root/city_picker","commonProps.hidden","true"); !result) return result;
    if(!present_page({},"root")) return std::unexpected("weather_root_presentation_failed");
    if (auto result=clear_weather(context); !result) return result;
    if (auto result=show_status(context,"正在获取天气…"); !result) return result;
    auto timer=context.timer().start_periodic("weather.tick",100);
    if (!timer) return std::unexpected(timer.error());
    timer_=*timer;
    auto started=worker_->start(instance_,cities_.current());
    if (!started) { context.timer().stop(timer_); timer_=0; return started; }
    running_=true; last_ui_refresh_=clock_(); cache_revision_=worker_->cache_revision();
    if(auto input=connect_pointer(context);!input) {
        running_=false;worker_->stop();context.timer().stop(timer_);timer_=0;
        context_=nullptr;return input;
    }
    return {};
}
void WeatherApp::close_keyboard(Context &context)
{
    if (keyboard_request_) context.system_service().hide_keyboard(keyboard_request_);
    keyboard_request_=0;
    // Revoke callbacks even when the same Running Instance is resumed later.
    keyboard_=std::make_shared<KeyboardMailbox>();
}
std::expected<void,std::string> WeatherApp::on_pause(Context &context)
{
    // A paused search is cancelled by the worker, so its pending UI must also
    // become terminal. Keep the query for an explicit retry after resume.
    if (searching_) search_status_="搜索已取消，请重试";
    disconnect_pointer();
    running_=false; searching_=false; close_keyboard(context); return worker_->pause();
}
std::expected<void,std::string> WeatherApp::on_resume(Context &context)
{
    const auto state=context.system_service().execution_state();
    if (!state) return std::unexpected("Running instance unavailable");
    instance_=state->instance; presented_=false;
    auto result=worker_->resume(instance_); running_=result.has_value(); last_ui_refresh_=clock_();
    if (!result) return result;
    const auto fail=[&](std::string error)->std::expected<void,std::string> {
        disconnect_pointer();running_=false;worker_->pause();return std::unexpected(std::move(error));
    };
    if(auto input=connect_pointer(context);!input) return fail(input.error());
    if (auto cleared=clear_weather(context); !cleared) return fail(cleared.error());
    if (picker_open_) worker_->warm(cities_.favorites());
    auto shown=picker_open_?show_picker(context):show_status(context,"正在获取天气…");
    return shown?shown:fail(shown.error());
}
std::expected<void,std::string> WeatherApp::on_stop(Context &context)
{
    disconnect_pointer();
    context_=nullptr;
    running_=false; instance_=0; presented_=false; searching_=false;
    close_keyboard(context); keyboard_.reset();
    if (timer_) context.timer().stop(timer_);
    timer_=0;
    if (dirty_) save_state(context);
    bindings_.clear(); return worker_->stop();
}
void WeatherApp::save_state(Context &context)
{
    auto written=context.system_service().storage_write(state_file(".tmp"),cities_.save());
    if (!written || !context.system_service().storage_rename(state_file(".tmp"),state_file())) {
        save_error_="城市设置保存失败，停止时将重试"; dirty_=true;
    } else { save_error_.clear(); dirty_=false; }
}
std::expected<void,std::string> WeatherApp::close_picker(Context &context)
{
    if(auto navigator=navigator_.lock();picker_open_ && navigator && navigator->snapshot().page_id=="picker") {
        if(!navigator->pop()) return std::unexpected("weather_picker_presentation_failed");
        return {};
    }
    auto result=bind(context,"/root/city_picker","commonProps.hidden","true");
    if (!result) return result;
    picker_open_=searching_=false; worker_->cancel_search(); close_keyboard(context);
    if(pointer_) {std::lock_guard lock(pointer_->mutex);pointer_->gesture={};}
    return {};
}
std::expected<void,std::string> WeatherApp::select_city(Context &context,weather::Cities next)
{
    // Failed presentation leaves the previous city and persisted state unchanged.
    if (auto result=close_picker(context); !result) return result;
    cities_=std::move(next); dirty_=true; save_state(context);
    worker_->select(instance_,cities_.current()); presented_=false; last_ui_refresh_=clock_();
    if (auto result=clear_weather(context); !result) return result;
    return show_status(context,"正在获取天气…");
}
std::expected<void,std::string> WeatherApp::on_action(Context &context,std::string_view action)
{
    if (!valid_instance(context)) return {};
    if(pointer_) {std::lock_guard lock(pointer_->mutex);if(pointer_->gesture.suppress_click()) return {};}
    if (action=="weather.city.open_picker") {
        if(picker_open_) return {};
        if (auto result=show_picker(context); !result) return result;
        if(auto navigator=navigator_.lock()) {
            if(!navigator->push("picker")) return std::unexpected("weather_picker_presentation_failed");
        } else {
            // Existing standalone city fixtures have no installation navigator.
            // Production injection is owned by the System installation.
            if(auto result=bind(context,"/root/city_picker","commonProps.hidden","false");!result) return result;
            picker_open_=true;
        }
        if(pointer_) {std::lock_guard lock(pointer_->mutex);pointer_->gesture={};}
        worker_->warm(cities_.favorites());return {};
    }
    if (!picker_open_) return {};
    if (action=="weather.city.cancel") return close_picker(context);
    if (action=="weather.city.search.open") {
        if (keyboard_request_) return {};
        const auto weak=std::weak_ptr<KeyboardMailbox>(keyboard_);
        auto result=context.system_service().show_keyboard(
            core::KeyboardRequestOptions{.title="搜索中国城市",.placeholder="例如 Beijing 或 Guangzhou",.initial_text=query_,
                .max_length=32,.password=false,.mode="text",.allowed_modes={"text","upper","special"}},
            [weak](const core::KeyboardResult &value) {
                if (auto mailbox=weak.lock()) { std::lock_guard lock(mailbox->mutex); mailbox->result=value; }
            });
        if (result) keyboard_request_=*result;
        else { search_status_="键盘不可用，请重试"; return show_picker(context); }
        return {};
    }
    if (const auto index=action_index(action,"weather.city.favorite.select.")) {
        auto next=cities_; auto result=next.select(*index);
        return result ? select_city(context,std::move(next)) : std::expected<void,std::string>{};
    }
    if (const auto index=action_index(action,"weather.city.search.select.")) {
        if (*index>=search_results_.size() || searching_) return {};
        auto next=cities_; auto result=next.add_and_select(search_results_[*index]);
        if (!result) { search_status_=result.error()=="weather_favorites_full"?"最多收藏6个城市，请先删除其他城市":"城市不可用"; return show_picker(context); }
        return select_city(context,std::move(next));
    }
    if (const auto index=action_index(action,"weather.city.favorite.delete.")) {
        if (*index>=cities_.favorites().size()) return {};
        const auto id=cities_.favorites()[*index].id;
        auto result=cities_.erase(*index);
        if (!result) search_status_="不能删除当前城市或最后一个收藏";
        else { worker_->forget(id); dirty_=true; save_state(context); search_status_="已删除收藏"; }
        return show_picker(context);
    }
    return {};
}
std::expected<void,std::string> WeatherApp::on_timer(Context &context,core::TimerId id,std::string_view)
{
    if (id!=timer_ || !valid_instance(context)) return {};
    if(pointer_) {
        std::optional<int> direction;
        {std::lock_guard lock(pointer_->mutex);direction=pointer_->gesture.take();}
        if(direction && !picker_open_) if(auto result=turn_page(*direction);!result) return result;
    }
    if (keyboard_) {
        std::optional<core::KeyboardResult> keyboard;
        { std::lock_guard lock(keyboard_->mutex); keyboard.swap(keyboard_->result); }
        if (keyboard && keyboard->request_id==keyboard_request_ && keyboard_request_ && picker_open_) {
            keyboard_request_=0;
            if (keyboard->confirmed) {
                query_=keyboard->text;
                const auto first=query_.find_first_not_of(" \t\r\n");
                query_=first==std::string::npos?std::string{}:query_.substr(first,query_.find_last_not_of(" \t\r\n")-first+1);
                search_results_.clear(); worker_->cancel_search();
                if (!weather::normalize_search_query(query_)) { searching_=false; search_status_="请输入2至32个字符"; }
                else { searching_=true; search_status_="正在搜索…"; worker_->search(instance_,query_); }
                if (auto shown=show_picker(context); !shown) return shown;
            }
        }
    }
    if (searching_) {
        auto result=worker_->take_search_result(instance_);
        if (result || result.error()!="weather_search_pending") {
            searching_=false; search_results_=result?std::move(*result):std::vector<weather::City>{};
            search_status_=result?(search_results_.empty()?"未找到中国城市":"选择城市并加入收藏"):"搜索失败，请重试";
            if (picker_open_) if (auto shown=show_picker(context); !shown) return shown;
        }
    }
    const auto now=clock_();
    if (now<last_ui_refresh_ || now-last_ui_refresh_>=weather::ui_refresh_ms) {
        last_ui_refresh_=now; worker_->refresh(instance_); presented_=false;
        if (worker_->status()==weather::Worker::Status::Loading) {
            if (auto result=clear_weather(context); !result) return result;
            if (auto result=show_status(context,"正在更新天气…"); !result) return result;
        }
    }
    if (picker_open_ && cache_revision_!=worker_->cache_revision()) {
        if (auto shown=show_picker(context); !shown) return shown;
        cache_revision_=worker_->cache_revision();
    }
    if (presented_) return {};
    auto result=worker_->take_result(instance_);
    if (!result && result.error()=="weather_result_pending") return {};
    auto shown=result?show_snapshot(context,*result):show_status(context,"天气不可用："+result.error());
    if (shown) presented_=true;
    return shown;
}
std::expected<void,std::string> WeatherApp::show_status(Context &context,std::string_view text)
{
    std::vector<esp_brookesia::gui::BindingValueUpdate> values={{"/root/status","labelProps.text",std::string(text)+(save_error_.empty()?"":" · "+save_error_)}};
    const auto status=std::string(text)+(save_error_.empty()?"":" · "+save_error_);
    values.push_back({"/root/details/status","labelProps.text",status});
    values.push_back({"/root/forecast/status","labelProps.text",status});
    if(text.starts_with("天气不可用")) {
        weather::Snapshot empty;append_hourly(values,&empty);append_details(values,&empty);
    }
    return bind_many(context,values);
}
std::expected<void,std::string> WeatherApp::show_snapshot(Context &context,const weather::Snapshot &snapshot)
{
    if (snapshot.city_id!=cities_.current().id || snapshot.city!=cities_.current().name) return show_status(context,"天气不可用：城市不匹配");
    const auto status=(snapshot.stale?std::string("数据已过期"):snapshot.condition)+(save_error_.empty()?"":" · "+save_error_);
    std::vector<esp_brookesia::gui::BindingValueUpdate> values={{"/root/city","labelProps.text",snapshot.city},
        {"/root/temperature","labelProps.text",std::to_string(snapshot.temperature_c)+"°"},
        {"/root/range","labelProps.text","最高 "+std::to_string(snapshot.high_c)+"°  最低 "+std::to_string(snapshot.low_c)+"°"},
        {"/root/humidity","labelProps.text","湿度 "+std::to_string(snapshot.humidity_percent)+"%"},
        {"/root/status","labelProps.text",status},{"/root/icon","imageProps.src",snapshot.icon}};
    values.push_back({"/root/details/status","labelProps.text",status});
    values.push_back({"/root/forecast/status","labelProps.text",status});
    append_hourly(values,&snapshot);
    append_details(values,&snapshot);
    return bind_many(context,values);

}
std::expected<void,std::string> WeatherApp::show_picker(Context &context)
{
    const std::string base="/root/city_picker/scroll/";
    const auto label=[&](std::string path,std::string text){return bind(context,base+path,"labelProps.text",std::move(text));};
    if (auto result=label("count",std::to_string(cities_.favorites().size())+"/6 个收藏"); !result) return result;
    if (auto result=label("status",search_status_+(save_error_.empty()?"":" · "+save_error_)); !result) return result;
    if (auto result=label("search/label",query_.empty()?"搜索中国城市":query_); !result) return result;
    for (size_t i=0;i<weather::max_favorites;++i) {
        const auto path="favorite_"+std::to_string(i); const bool exists=i<cities_.favorites().size();
        if (auto result=bind(context,base+path,"commonProps.hidden",exists?"false":"true"); !result) return result;
        if (!exists) continue;
        const auto &city=cities_.favorites()[i]; const auto snapshot=worker_->cached(city);
        const auto summary=snapshot?"  "+std::to_string(snapshot->temperature_c)+"°"+(snapshot->stale?" 已过期":""):"  --";
        if (auto result=label(path+"/select/label",city.name+(city.id==cities_.current().id?" · 当前":"")+summary); !result) return result;
        if (auto result=bind(context,base+path+"/delete","commonProps.hidden",city.id==cities_.current().id?"true":"false"); !result) return result;
    }
    for (size_t i=0;i<weather::max_search_results;++i) {
        const auto path="result_"+std::to_string(i); const bool exists=i<search_results_.size();
        if (auto result=bind(context,base+path,"commonProps.hidden",exists?"false":"true"); !result) return result;
        if (exists) if (auto result=label(path+"/label",search_results_[i].name+" · "+search_results_[i].admin1); !result) return result;
    }
    return {};
}
}
