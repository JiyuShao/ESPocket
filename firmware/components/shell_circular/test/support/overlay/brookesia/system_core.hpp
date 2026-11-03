#pragma once
#include <cstdint>
#include <expected>
#include <string>
#include <string_view>
#include <vector>
#include <map>
#include <set>
#include <optional>
#include <functional>
namespace esp_brookesia {
namespace gui {
struct Event {std::string path;std::optional<double> value;std::optional<double> get_double(std::string_view)const{return value;}};
struct ScopedConnection {bool active=true;void disconnect(){active=false;}bool connected()const{return active;}}; struct BindingValueUpdate {std::string absolute_path,key,value;};
using SubscriptionId=uint64_t;
enum class AnimationProperty {X,Y,Width,Height};
enum class AnimationValueMode {Absolute,Current};
struct Animation {AnimationProperty property=AnimationProperty::X;AnimationValueMode from_mode=AnimationValueMode::Absolute;int32_t to=0,duration=0;};
struct ViewFrame {int32_t x=0,y=0,width=466,height=466;};
}
namespace system::core {
using AppId=uint32_t;using TimerId=uint32_t;using MessageDialogRequestId=uint64_t;using KeyboardRequestId=uint64_t;
constexpr AppId INVALID_APP_ID=0;constexpr TimerId INVALID_TIMER_ID=0;
constexpr KeyboardRequestId INVALID_KEYBOARD_REQUEST_ID=0;constexpr MessageDialogRequestId INVALID_MESSAGE_DIALOG_REQUEST_ID=0;
enum class MessageDialogCloseReason {Button,Timeout,Closed};
enum class MessageDialogIcon {None,Information,Question,Warning,Critical};
enum class MessageDialogButtonRole {Invalid,Accept,Reject,Destructive,Action,Help,Yes,No};
struct MessageDialogButton {std::string text;MessageDialogButtonRole role=MessageDialogButtonRole::Action;};
struct MessageDialogOptions {std::string text,informative_text;MessageDialogIcon icon=MessageDialogIcon::None;std::vector<MessageDialogButton> buttons;int32_t auto_close_ms=0;};
struct KeyboardRequestOptions {std::string mode="text",title,initial_text,placeholder;std::vector<std::string> allowed_modes;int32_t max_length=0;bool password=false;};
struct AppManifest {};struct AppGuiDescriptor {};
struct RuntimeImageResource {std::string id,primary_src;uintptr_t native_src=0;int32_t width=0,height=0;bool preload=false;};
struct AppGuiResources {std::vector<RuntimeImageResource> images;std::vector<int> fonts;};
struct AppContext {struct Timer {std::expected<TimerId,std::string> start_periodic(std::string_view,int){return 1;}void stop(TimerId){}} t;Timer& timer(){return t;}struct Gui {
std::map<std::string,std::function<void(const gui::Event&)>> callbacks;
std::expected<void,std::string> subscribe_action(std::string_view){return {};}
gui::ScopedConnection subscribe_action(std::string_view name,std::function<void(const gui::Event&)> callback){callbacks[std::string(name)]=callback;return {};}
std::set<std::string> views;
std::map<std::string,std::string> sources,bindings,texts;
int source_writes=0;
int frame_writes=0;
bool fail_bindings=false;
int source_slots=-1;
bool fail_destroy=false;
bool fail_preload=false,fail_animation=false,fail_release=false;
int next_animation=1,animation_starts=0;
std::map<std::string,int> image_leases;
std::map<int,std::string> animations;
std::map<std::string,gui::ViewFrame> frames{{"/overlay",{0,0,466,466}}};
std::string get_language(){return "en";}
std::optional<gui::ViewFrame> get_view_frame(std::string_view path){auto i=frames.find(std::string(path));return i==frames.end()?std::nullopt:std::optional(i->second);}
std::expected<void,std::string> preload_image(std::string_view id){if(fail_preload)return std::unexpected("missing image");++image_leases[std::string(id)];return {};}
std::expected<void,std::string> release_preloaded_image(std::string_view id){if(fail_release)return std::unexpected("release failed");--image_leases[std::string(id)];return {};}
std::expected<gui::SubscriptionId,std::string> start_view_animation_with_id(std::string_view path,const gui::Animation&){++animation_starts;if(fail_animation)return std::unexpected("animation unavailable");auto id=next_animation++;animations[id]=path;return id;}
bool stop_animation(gui::SubscriptionId id){return animations.erase(id);}
std::expected<int,std::string> create_view(std::string_view,std::string_view parent,std::string_view id){
 if(fail)return std::unexpected("create failed");std::string p=std::string(parent)+"/"+std::string(id);
 if(!views.insert(p).second)return std::unexpected("duplicate");return 1;
}
bool destroy_view(std::string_view path){return !fail_destroy && views.erase(std::string(path));}
std::expected<void,std::string> set_view_src(std::string_view path,std::string_view src){if(source_slots==0)return std::unexpected("GUI image source queue is full");if(source_slots>0)--source_slots;++source_writes;sources[std::string(path)]=src;return {};}
std::expected<void,std::string> set_binding_value(std::string_view path,std::string_view key,std::string value){bindings[std::string(path)+":"+std::string(key)]=value;return {};}
std::expected<void,std::string> set_binding_values(const std::vector<gui::BindingValueUpdate>& updates){if(fail_bindings)return std::unexpected("binding task unavailable");for(const auto& u:updates){bindings[u.absolute_path+":"+u.key]=u.value;if(u.key=="frame")++frame_writes;}return {};}
std::expected<void,std::string> set_text(std::string_view path,std::string_view text){texts[std::string(path)]=text;return {};}
bool fail=false;int base_transitions=0;bool quick=false;std::expected<void,std::string> trigger_screen_flow(std::string_view flow,std::string_view action){if(fail)return std::unexpected("gui failure");if(flow=="shell_pages")++base_transitions;else quick=action=="open_quick_settings";return {};}} g;Gui& gui(){return g;}};
struct IApp {virtual ~IApp()=default;virtual AppManifest get_manifest()const=0;virtual AppGuiDescriptor get_gui_descriptor()const=0;virtual std::expected<void,std::string> on_start(AppContext&)=0;virtual std::expected<void,std::string> on_stop(AppContext&)=0;virtual std::expected<void,std::string> on_action(AppContext&,std::string_view)=0;virtual std::expected<void,std::string> on_timer(AppContext&,TimerId,std::string_view)=0;};
}}
