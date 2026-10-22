#pragma once
#include <algorithm>
#include <atomic>
#include <cassert>
#include <expected>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>
#include <variant>
#include <boost/json/src.hpp>
#include <brookesia/hal_interface/interfaces/power/battery.hpp>
#define ESP_LOGW(...) ((void)0)
namespace test {
inline boost::json::value wifi="Idle", battery=boost::json::object{}, synced=false;
inline bool failed=false;
inline int reads=0, gui_writes=0;
inline std::function<void()> wifi_event, battery_event, time_event, timezone_event;
template<class T> std::expected<T,std::string> read(const boost::json::value& value) {
 ++reads;
 if(failed) return std::unexpected("read failed");
 if constexpr(std::is_same_v<T,std::string>) {if(value.is_string())return std::string(value.as_string());}
 if constexpr(std::is_same_v<T,bool>) {if(value.is_bool())return value.as_bool();}
 if constexpr(std::is_same_v<T,boost::json::object>) {if(value.is_object())return value.as_object();}
 return std::unexpected("wrong result type");
}
struct Connection {void disconnect(){}}; // Preserve copied callbacks to inject late delivery.
struct Binding {bool valid=true;bool is_valid()const{return valid;}void release(){valid=false;}};
}
namespace esp_brookesia {
namespace system::core {constexpr int INVALID_TIMER_ID=-1;}
namespace service {
using EventItemMap=std::map<std::string,std::variant<boost::json::object,std::string>>;
struct ServiceManager {static ServiceManager& get_instance(){static ServiceManager value;return value;} test::Binding bind(const char*){return {};}};
}}
namespace espocket {
struct WifiHelper {
 enum class EventId{GeneralEventHappened}; enum class FunctionId{GetGeneralState,TriggerGeneralAction}; enum class GeneralAction{Init,Start,Stop};
 static bool is_available(){return true;}static std::string_view get_name(){return "Wifi";}
 static test::Connection subscribe_event(EventId,auto cb){test::wifi_event=[cb]{cb("Wifi","changed",false);};return {};}
 template<class T>static std::expected<T,std::string> call_function_sync(FunctionId,auto...){if constexpr(std::is_void_v<T>)return {};else return test::read<T>(test::wifi);}
};
struct DeviceHelper {
 using PowerBatteryState=esp_brookesia::hal::power::BatteryIface::State;
 enum class EventId{PowerBatteryStateChanged};enum class FunctionId{GetPowerBatteryState};
 static bool is_available(){return true;}static std::string_view get_name(){return "Device";}
 static test::Connection subscribe_event(EventId,auto cb){test::battery_event=[cb]{cb("Device",esp_brookesia::service::EventItemMap{});};return {};}
 template<class T>static std::expected<T,std::string> call_function_sync(FunctionId){return test::read<T>(test::battery);}
};
struct SNTPHelper {
 enum class EventId{StateChanged,TimezoneChanged};enum class FunctionId{GetState,Start,IsTimeSynced};
 static bool is_available(){return true;}static std::string_view get_name(){return "SNTP";}
 static test::Connection subscribe_event(EventId id,auto cb){auto event=[cb]{cb("SNTP","changed");};if(id==EventId::StateChanged)test::time_event=event;else test::timezone_event=event;return {};}
 template<class T>static std::expected<T,std::string> call_function_sync(FunctionId){if constexpr(std::is_void_v<T>)return {};else if constexpr(std::is_same_v<T,std::string>)return "Running";else return test::read<T>(test::synced);}
};
constexpr auto BATTERY_CARD_PATH="battery", QUICK_BATTERY_PATH="quick_battery", BRIGHTNESS_CARD_PATH="brightness", QUICK_BRIGHTNESS_PATH="quick_brightness";
constexpr auto STATUS_TIMER="status";constexpr int STATUS_INTERVAL_MS=5000;
struct Gui {std::map<std::string,std::string> text;std::expected<void,std::string> set_text(std::string_view path,std::string value){++test::gui_writes;text[std::string(path)]=value;return {};}
 void set_binding_value(auto...){}};
struct Timer {std::expected<int,std::string> start_periodic(auto...){return 1;}bool stop(int){return true;}};
struct Context {Gui g;Timer t;Gui& gui(){return g;}Timer& timer(){return t;}};
struct CircularShell {
 struct CallbackState{std::mutex mutex;CircularShell* owner=nullptr;};
 std::shared_ptr<CallbackState> callback_state_=std::make_shared<CallbackState>();
 Context context;Context* context_=&context;
 struct Host {std::function<bool()> app_visible;std::function<std::expected<double,std::string>()> brightness_read;std::function<std::expected<double,std::string>(double)> brightness_set;}host_;
 test::Binding wifi_binding_,device_binding_,sntp_binding_;
 test::Connection wifi_connection_,battery_connection_,sntp_state_connection_,sntp_timezone_connection_;
 std::atomic_bool quick_status_dirty_=false,watch_face_time_synced_=false;
 std::atomic_int watch_face_battery_=-1;
 bool status_refresh_deferred_=false,quick=true;int status_timer_id_=-1,watch_face_second_=0;
 std::string wifi_text;std::optional<bool> wifi_active;
 CircularShell(){callback_state_->owner=this;}
 bool quick_settings_open()const{return quick;}
 void set_quick_toggle(std::string_view,std::optional<bool> active,std::string_view text){++test::gui_writes;wifi_active=active;wifi_text=text;}
 void refresh_quick_controls(){}void close_quick_controls(){}
 void start_status();void stop_status();void refresh_status();void refresh_clock();void refresh_wifi();void refresh_battery();void refresh_brightness();
 std::expected<void,std::string> step_brightness();std::expected<void,std::string> toggle_wifi();
 void set_status_text(std::string_view,std::string);
};
}
