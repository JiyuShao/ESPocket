// Controlled host hardware boundary. Product/Core/Shell/App hooks stay real.
#include "freertos/task.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/idf_additions.h"
#include "driver/gpio.h"
#include "driver/usb_serial_jtag.h"
#include "esp_app_desc.h"
#include "esp_system.h"
#include "esp_lv_adapter.h"
#include "brookesia/gui_lvgl/backend.hpp"
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <deque>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
#include <string>
#include <execinfo.h>
#include <dlfcn.h>
namespace host_hardware {bool refuse_gui_lock();
std::atomic<int> gpio_level{0};std::atomic<int64_t> recognized_us{0};
std::atomic<unsigned> storage_gate_ms{0},storage_gate_hits{0};
std::atomic<bool> storage_gate_entered{false};
std::atomic<bool> storage_fail{false};
std::atomic<unsigned> settings_reads{0},settings_lists{0},settings_writes{0};
}
struct HostTask {std::thread thread;std::mutex mutex;std::condition_variable changed;unsigned notifications=0;};
struct HostQueue {size_t capacity,width;std::mutex mutex;std::condition_variable changed;std::deque<std::vector<unsigned char>> entries;};
struct HostSemaphore {std::mutex mutex;std::condition_variable changed;bool available=false;};
namespace host_hardware {
std::atomic<unsigned> tasks_live{0},queues_live{0},semaphores_live{0};
std::mutex tasks_mutex,log_mutex;
std::vector<std::unique_ptr<HostTask>> tasks;
std::string logs;
thread_local HostTask *current_task=nullptr;
const auto epoch=std::chrono::steady_clock::now();
void join_tasks(){std::lock_guard lock(tasks_mutex);for(auto &task:tasks)if(task->thread.joinable())task->thread.join();tasks.clear();}
template<class P> bool wait(std::condition_variable &cv,std::unique_lock<std::mutex> &lock,TickType_t ticks,P predicate){
 if(ticks==portMAX_DELAY){cv.wait(lock,predicate);return true;}
 return cv.wait_for(lock,std::chrono::milliseconds(ticks),predicate);
}
}
int64_t esp_timer_get_time();
void host_log(const char *level,const char *tag,const char *format,...){
 char message[4096];va_list args;va_start(args,format);std::vsnprintf(message,sizeof(message),format,args);va_end(args);
 if(std::string(tag)=="ESPocket.PowerKey" && std::strstr(message,"PWR short press duration="))
 host_hardware::recognized_us.store(esp_timer_get_time());
 std::lock_guard lock(host_hardware::log_mutex);host_hardware::logs+=std::string(level)+" "+tag+": "+message+"\n";
 std::fprintf(stderr,"%s %s: %s\n",level,tag,message);
}
int64_t esp_timer_get_time(){return std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-host_hardware::epoch).count();}
void vTaskDelay(TickType_t ticks){std::this_thread::sleep_for(std::chrono::milliseconds(ticks));}
BaseType_t xTaskCreate(void(*entry)(void*),const char*,uint32_t,void *arg,UBaseType_t,TaskHandle_t *out){
 auto task=std::make_unique<HostTask>();auto *handle=task.get();if(out)*out=handle;++host_hardware::tasks_live;
 handle->thread=std::thread([handle,entry,arg]{host_hardware::current_task=handle;entry(arg);--host_hardware::tasks_live;});
 std::lock_guard lock(host_hardware::tasks_mutex);host_hardware::tasks.push_back(std::move(task));return pdPASS;
}
BaseType_t xTaskCreateWithCaps(void(*entry)(void*),const char *name,uint32_t size,void *arg,UBaseType_t priority,TaskHandle_t *out,unsigned){return xTaskCreate(entry,name,size,arg,priority,out);}
// All real callers self-delete at entry end. Threads return and are joined by the fixture.
void vTaskDelete(TaskHandle_t task){assert(!task);}
void vTaskDeleteWithCaps(TaskHandle_t task){vTaskDelete(task);}
void xTaskNotifyGive(TaskHandle_t task){std::lock_guard lock(task->mutex);++task->notifications;task->changed.notify_all();}
uint32_t ulTaskNotifyTake(BaseType_t clear,TickType_t ticks){
 auto *task=host_hardware::current_task;assert(task);std::unique_lock lock(task->mutex);
 if(!host_hardware::wait(task->changed,lock,ticks,[&]{return task->notifications!=0;}))return 0;
 auto result=task->notifications;if(clear)task->notifications=0;else --task->notifications;return result;
}
TickType_t xTaskGetTickCount(){return esp_timer_get_time()/1000;}
UBaseType_t uxTaskGetStackHighWaterMark(TaskHandle_t){return 4096;}
UBaseType_t uxTaskPriorityGet(TaskHandle_t){return 5;}
void vTaskPrioritySet(TaskHandle_t,UBaseType_t){}
QueueHandle_t xQueueCreate(UBaseType_t capacity,UBaseType_t width){auto *q=new HostQueue;q->capacity=capacity;q->width=width;++host_hardware::queues_live;return q;}
BaseType_t xQueueSend(QueueHandle_t q,const void *data,TickType_t ticks){
 std::unique_lock lock(q->mutex);if(!host_hardware::wait(q->changed,lock,ticks,[&]{return q->entries.size()<q->capacity;}))return pdFALSE;
 const auto *bytes=static_cast<const unsigned char*>(data);q->entries.emplace_back(bytes,bytes+q->width);q->changed.notify_all();return pdTRUE;
}
BaseType_t xQueueReceive(QueueHandle_t q,void *data,TickType_t ticks){
 std::unique_lock lock(q->mutex);if(!host_hardware::wait(q->changed,lock,ticks,[&]{return !q->entries.empty();}))return pdFALSE;
 std::memcpy(data,q->entries.front().data(),q->width);q->entries.pop_front();q->changed.notify_all();return pdTRUE;
}
BaseType_t xQueueOverwrite(QueueHandle_t q,const void *data){std::lock_guard lock(q->mutex);assert(q->capacity==1);q->entries.clear();const auto *bytes=static_cast<const unsigned char*>(data);q->entries.emplace_back(bytes,bytes+q->width);q->changed.notify_all();return pdTRUE;}
UBaseType_t uxQueueMessagesWaiting(QueueHandle_t q){std::lock_guard lock(q->mutex);return q->entries.size();}
void vQueueDelete(QueueHandle_t q){assert(q);delete q;--host_hardware::queues_live;}
SemaphoreHandle_t xSemaphoreCreateBinary(){++host_hardware::semaphores_live;return new HostSemaphore;}
BaseType_t xSemaphoreTake(SemaphoreHandle_t s,TickType_t ticks){std::unique_lock lock(s->mutex);if(!host_hardware::wait(s->changed,lock,ticks,[&]{return s->available;}))return pdFALSE;s->available=false;return pdTRUE;}
BaseType_t xSemaphoreGive(SemaphoreHandle_t s){std::lock_guard lock(s->mutex);s->available=true;s->changed.notify_all();return pdTRUE;}
void vSemaphoreDelete(SemaphoreHandle_t s){assert(s);delete s;--host_hardware::semaphores_live;}
esp_err_t gpio_config(const gpio_config_t*){return ESP_OK;}
int gpio_get_level(gpio_num_t){return host_hardware::gpio_level.load();}
bool usb_serial_jtag_is_driver_installed(){return false;}
esp_err_t usb_serial_jtag_driver_install(const usb_serial_jtag_driver_config_t*){return ESP_ERR_NOT_SUPPORTED;}
esp_err_t usb_serial_jtag_driver_uninstall(){return ESP_OK;}
int usb_serial_jtag_read_bytes(void*,size_t,TickType_t ticks){vTaskDelay(ticks);return 0;}
int usb_serial_jtag_write_bytes(const void*,size_t bytes,TickType_t){return bytes;}
void usb_serial_jtag_vfs_use_driver(){}
void usb_serial_jtag_vfs_use_nonblocking(){}
const esp_app_desc_t *esp_app_get_description(){static const esp_app_desc_t d{"host-assembly-proof"};return &d;}
int esp_app_get_elf_sha256(char *out,size_t bytes){if(bytes)out[0]=0;return 0;}
esp_reset_reason_t esp_reset_reason(){return ESP_RST_POWERON;}
void esp_restart(){std::abort();}
esp_err_t esp_lv_adapter_lock(int){if(host_hardware::refuse_gui_lock())return ESP_FAIL;esp_brookesia::gui::lvgl::lock_thread();return ESP_OK;}
void esp_lv_adapter_unlock(){esp_brookesia::gui::lvgl::unlock_thread();}

#include "product_fonts.hpp"
#include "brookesia/hal_adaptor/audio/device.hpp"
#include "brookesia/hal_adaptor/wifi/device.hpp"
#include "brookesia/hal_interface/interfaces/display/panel.hpp"
#include "brookesia/hal_interface/interfaces/display/touch.hpp"
#include "brookesia/hal_interface/interfaces/display/backlight.hpp"
namespace host_hardware {
std::string fault;
unsigned fonts_acquired=0,fonts_released=0,device_inits=0,device_deinits=0;
unsigned shell_lock_refusals=0;
void (*observe_shell_acquired)()=nullptr;
bool refuse_gui_lock(){
 if(fault!="shell_lock" || shell_lock_refusals)return false;
 void *frames[40];const int count=backtrace(frames,40);
 for(int index=0;index<count;++index){Dl_info info{};
  if(dladdr(frames[index],&info)&&info.dli_sname&&std::strstr(info.dli_sname,"configure_home_gesture")){
   ++shell_lock_refusals;assert(observe_shell_acquired);observe_shell_acquired();
   std::fprintf(stderr,"INJECT actual CircularShell::configure_home_gesture low-level GUI lock refusal\n");
   return true;
  }
 }
 return false;
}
class Panel final:public esp_brookesia::hal::display::PanelIface {
public:Panel():PanelIface({.h_res=466,.v_res=466,.pixel_format=PixelFormat::RGB565,.group_id="host-display"}){}
 bool draw_bitmap(uint32_t,uint32_t,uint32_t,uint32_t,const uint8_t*)override{return true;}
};
class Touch final:public esp_brookesia::hal::display::TouchIface {
public:Touch():TouchIface({.x_max=466,.y_max=466,.max_points=1,.operation_mode=OperationMode::Polling,.group_id="host-display"}){}
 bool read_points(std::vector<Point> &points)override{points.clear();return true;}
 bool register_interrupt_handler(InterruptHandler callback,void *ctx)override{interrupt_handler_=callback;interrupt_handler_ctx_=ctx;return true;}
};
class Backlight final:public esp_brookesia::hal::display::BacklightIface {
 uint8_t brightness_=50;bool on_=false;
public:Backlight():BacklightIface({.group_id="host-display"}){}
 bool set_brightness(uint8_t value)override{brightness_=value;return true;}
 bool get_brightness(uint8_t &value)override{value=brightness_;return true;}
 bool is_light_on_off_supported()override{return true;}
 bool set_light_on_off(bool value)override{on_=value;return true;}
 bool is_light_on()const override{return on_;}
};
class DisplayDevice final:public esp_brookesia::hal::Device {
 using Spec=esp_brookesia::hal::InterfaceSpec;
public:DisplayDevice():Device("HostDisplay"){}~DisplayDevice()=default;
 bool probe()override{return fault!="display_unavailable";}
 std::vector<Spec> get_interface_specs()const override{return {{Panel::NAME,"Host:Panel"},{Touch::NAME,"Host:Touch"},{Backlight::NAME,"Host:Backlight"}};}
 bool on_init()override{++device_inits;return publish_interface("Host:Panel",std::make_shared<Panel>())&&publish_interface("Host:Touch",std::make_shared<Touch>())&&publish_interface("Host:Backlight",std::make_shared<Backlight>());}
 void on_deinit()override{++device_deinits;}
};
void register_display_device(){esp_brookesia::lib_utils::PluginRegistry<esp_brookesia::hal::Device>::register_plugin<DisplayDevice>("HostDisplay",[]{return std::make_shared<DisplayDevice>();});}
}
// Real HAL class declarations and singleton layout, controlled absent ESP hardware.
namespace esp_brookesia::hal {
bool WifiDevice::set_low_latency(bool enabled){low_latency_=enabled;return true;}
bool WifiDevice::probe(){return false;}
std::vector<InterfaceSpec> WifiDevice::get_interface_specs()const{return {};}
bool WifiDevice::on_init(){return false;}
void WifiDevice::on_deinit(){}
bool AudioDevice::set_processor_config(AudioProcessorConfig config){processor_config_=std::move(config);return true;}
bool AudioDevice::probe(){return false;}
std::vector<InterfaceSpec> AudioDevice::get_interface_specs()const{return {};}
bool AudioDevice::on_init(){return false;}
void AudioDevice::on_deinit(){}
}
// Raster font substitution only: actual Backend font registration remains real.
namespace espocket {
std::expected<std::unique_ptr<ProductFonts>,std::string> ProductFonts::create(){
 if(host_hardware::fault=="fonts_before")return std::unexpected("host-font-before-acquisition");
 auto fonts=std::unique_ptr<ProductFonts>(new ProductFonts);++host_hardware::fonts_acquired;
 for(size_t i=0;i<sizes_.size();++i){fonts->fonts_[i]=new lv_font_t(lv_font_montserrat_14);fonts->default_fonts_[i]=*fonts->fonts_[i];}
 return fonts;
}
ProductFonts::~ProductFonts(){for(auto *font:fonts_)delete font;++host_hardware::fonts_released;}
std::expected<void,std::string> ProductFonts::register_with(esp_brookesia::gui::lvgl::Backend &backend)const{
 if(host_hardware::fault=="fonts_after")return std::unexpected("host-font-after-acquisition");
 for(const auto *id:{"zh_CN","default"}){
  esp_brookesia::gui::RuntimeFontResource resource;resource.id=id;resource.primary_src=id;resource.languages={"en","zh_CN"};
  for(size_t i=0;i<sizes_.size();++i)resource.native_fonts.push_back({reinterpret_cast<uintptr_t>(fonts_[i]),sizes_[i]});
  if(!backend.register_font_resource(resource))return std::unexpected("host-font-registration-failed");
 }
 return {};
}
}

#include "brookesia/hal_interface/interfaces/storage/file_system.hpp"
#include "brookesia/hal_interface/interfaces/storage/key_value.hpp"
#include <filesystem>
namespace host_hardware {
std::string storage_root;
class FileSystem final:public esp_brookesia::hal::storage::FileSystemIface {
public:FileSystem(){info_list_.push_back({.fs_type=FileSystemType::LittleFS,.medium_type=MediumType::Flash,.mount_point=storage_root.c_str(),.root_path=storage_root,.supports_directories=true});}
 bool get_capacity(const char*,Capacity &capacity)override{auto s=std::filesystem::space(storage_root);capacity={s.capacity,s.capacity-s.free,s.available};return true;}
};
class KeyValue final:public esp_brookesia::hal::storage::KeyValueIface {
 std::map<std::string,KeyValueMap> data_;std::mutex mutex_;
public:bool init()override{return true;}void deinit()override{}
 bool list(const std::string &ns,std::vector<EntryInfo>&entries)override{if(ns=="app.settings")++settings_lists;std::lock_guard lock(mutex_);entries.clear();for(auto &[key,value]:data_[ns])entries.push_back({ns,key,static_cast<ValueType>(value.index())});return true;}
 bool set(const std::string &ns,const KeyValueMap &values)override{if(ns=="app.settings")++settings_writes;std::lock_guard lock(mutex_);for(auto &[k,v]:values)data_[ns][k]=v;return true;}
 bool get(const std::string &ns,const std::vector<std::string>&keys,KeyValueMap &values)override{
 if(ns=="app.settings")++settings_reads;
 const auto delay=ns=="app.settings"?storage_gate_ms.exchange(0):0;
 if(delay){++storage_gate_hits;storage_gate_entered=true;std::fprintf(stderr,"HOST_BOUNDARY KV get namespace=%s injected_ms=%u\n",ns.c_str(),delay);std::this_thread::sleep_for(std::chrono::milliseconds(delay));}
 if(ns=="app.settings" && storage_fail.exchange(false)){std::fprintf(stderr,"HOST_BOUNDARY KV get injected failure namespace=%s\n",ns.c_str());return false;}
 std::lock_guard lock(mutex_);values.clear();for(auto &[k,v]:data_[ns])if(keys.empty()||std::find(keys.begin(),keys.end(),k)!=keys.end())values[k]=v;return true;}
 bool erase(const std::string &ns,const std::vector<std::string>&keys)override{std::lock_guard lock(mutex_);if(keys.empty())data_.erase(ns);else for(auto &key:keys)data_[ns].erase(key);return true;}
};
class StorageDevice final:public esp_brookesia::hal::Device {
public:StorageDevice():Device("HostStorage"){}~StorageDevice()=default;
 bool probe()override{return true;}
 std::vector<esp_brookesia::hal::InterfaceSpec> get_interface_specs()const override{return {{FileSystem::NAME,"Host:FileSystem"},{KeyValue::NAME,"Host:KeyValue"}};}
 bool on_init()override{return publish_interface("Host:FileSystem",std::make_shared<FileSystem>())&&publish_interface("Host:KeyValue",std::make_shared<KeyValue>());}
 void on_deinit()override{}
};
void register_storage_device(std::string root){storage_root=std::move(root);esp_brookesia::lib_utils::PluginRegistry<esp_brookesia::hal::Device>::register_plugin<StorageDevice>("HostStorage",[]{return std::make_shared<StorageDevice>();});}
}
