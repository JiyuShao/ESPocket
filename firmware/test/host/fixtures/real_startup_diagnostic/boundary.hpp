// Test-only controlled Display service/LVGL transport; production method bodies are generated verbatim.
#include <algorithm>
#include <cinttypes>
#include <cstdarg>
#include <cstdio>
#include <optional>
#include <vector>
#include "brookesia/lib_utils/function_guard.hpp"
static std::string mode, log_text, label_text;
static unsigned binds=0,releases=0,source_starts=0,source_stops=0,locks=0,unlocks=0;
static bool source_live=false,binding_live=false;
static void capture_log(const char*, const char* format, ...){char b[2048];va_list a;va_start(a,format);vsnprintf(b,sizeof(b),format,a);va_end(a);log_text+=std::string(b)+"\n";std::cerr<<b<<'\n';}
#define ESP_LOGE capture_log
#define ESP_LOGI capture_log
constexpr int ESP_OK=0,LV_TEXT_ALIGN_CENTER=0,DISPLAY_TIMEOUT_MS=1000;
static constexpr char TAG[]="ESPocket.System";
static int esp_lv_adapter_lock(int timeout){assert(timeout==1000);++locks;return mode=="gui_lock"?1:0;}
static void esp_lv_adapter_unlock(){++unlocks;}
static int* lv_screen_active(){static int s;return mode=="screen"?nullptr:&s;}
static void lv_obj_clean(int*){}
static int lv_color_hex(int v){return v;}
static void lv_obj_set_style_bg_color(auto...){}
static int* lv_label_create(int*){static int l;return mode=="label"?nullptr:&l;}
static void lv_obj_set_width(int*,int32_t w){assert(w==349);}
static void lv_obj_set_style_text_align(auto...){}
static void lv_obj_set_style_text_color(auto...){}
static void lv_label_set_text(int*,const char* t){label_text=t;}
static void lv_obj_center(int*){}
namespace esp_brookesia::service {
// The macro selects only this test transport in extracted product start_display.
struct DiagnosticBinding {
 bool owned=false;
 DiagnosticBinding()=default;explicit DiagnosticBinding(bool value):owned(value){if(value){assert(!binding_live);binding_live=true;++binds;}}
 DiagnosticBinding(DiagnosticBinding&& o):owned(std::exchange(o.owned,false)){}
 DiagnosticBinding& operator=(DiagnosticBinding&& o){release();owned=std::exchange(o.owned,false);return *this;}
 bool is_valid()const{return owned;}
 void release(){if(owned){assert(binding_live);binding_live=false;owned=false;++releases;}}
 ~DiagnosticBinding(){release();}
};
struct DiagnosticServiceManager {static DiagnosticServiceManager& get_instance(){static DiagnosticServiceManager s;return s;} DiagnosticBinding bind(const char*){return DiagnosticBinding(mode!="binding");}};
}
namespace esp_brookesia::gui::lvgl {
static constexpr char DISPLAY_SOURCE_ROLE[]="gui";
struct DisplaySourceConfig{std::string output_name;uint32_t buffer_height=0;};
}
struct DisplaySource {
 static DisplaySource& get_instance(){static DisplaySource s;return s;}
 bool start(const esp_brookesia::gui::lvgl::DisplaySourceConfig& c){assert(c.output_name=="panel" && c.buffer_height==8);++source_starts;if(mode=="source")return false;assert(!source_live);source_live=true;return true;}
 void stop(){assert(source_live);source_live=false;++source_stops;}
};
struct DisplayHelper {
 enum class FunctionId{GetOutputs,SetBacklightOnOff,SetActiveSourceRole,GetBacklightBrightness,SetBacklightBrightness};
 struct OutputInfo{std::string name="panel";uint32_t width=466,height=466,id=7;std::optional<int> touch=1,backlight=1;};
 static bool is_available(){return mode!="service";}
 static std::string_view get_name(){return "Display";}
 template<class T=void,class... A>static std::expected<T,std::string> call_function_sync(FunctionId f,A&&...){
  if((f==FunctionId::GetOutputs && mode=="outputs") || (f==FunctionId::SetBacklightOnOff && mode=="backlight") || (f==FunctionId::SetActiveSourceRole && mode=="role"))return std::unexpected("controlled-"+mode);
  if constexpr(std::is_void_v<T>)return {};else return T{};
 }
};
static bool decode_outputs(const boost::json::value&,std::vector<DisplayHelper::OutputInfo>& outputs){if(mode=="parse")return false;if(mode!="output_absent"){outputs.push_back({});if(mode=="no_backlight")outputs.back().backlight.reset();}return true;}
#define BROOKESIA_DESCRIBE_FROM_JSON decode_outputs
namespace espocket::semantic {
 enum class CallerKind{ProductUi,Assistant};enum class Operation{ReadContext};
 struct Access{struct{CallerKind kind;std::string id;unsigned running_instance;}caller;Operation operation;};
 struct Permission{bool allowed,available,writable;};
 struct Brightness{template<class... A>Brightness(A&&...){}};
}
