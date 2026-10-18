#include "espocket/ble_remote_app.hpp"
#include "ble_remote_content.hpp"
#include "esp_timer.h"
#include <algorithm>

namespace espocket {
namespace core = esp_brookesia::system::core;
extern const char ble_remote_gui_json_start[] asm("_binary_ble_remote_gui_json_start");

BleRemoteApp::BleRemoteApp(std::shared_ptr<hid::Endpoint> endpoint, std::shared_ptr<imu::Source> imu_source)
    : endpoint_(std::move(endpoint)), imu_(std::move(imu_source)) {}
BleRemoteApp::~BleRemoteApp() = default;
PageDeclaration BleRemoteApp::get_page_declaration() const { return {.app_id = "espocket.app.ble_remote", .root_page_id = "root", .page_ids = {"root"}}; }
bool BleRemoteApp::present_page(std::string_view from, std::string_view to) const { return from.empty() && to == "root"; }
core::AppManifest BleRemoteApp::get_manifest() const
{
    core::AppManifest m; m.id = "espocket.app.ble_remote";
    m.icon_id = "launcher_icon";
    m.icon_path = "images/index.json";
    m.resource_dir = m.id + "/res"; m.name = "蓝牙遥控";
    m.localized_names = {{"zh_CN", "蓝牙遥控"}, {"en", "BLE Remote"}}; m.version = "0.1.0";
    m.kind = core::AppKind::Native; m.visible = true; m.supported_systems = {"espocket"}; return m;
}
core::AppGuiDescriptor BleRemoteApp::get_gui_descriptor() const
{
    return {.root_kind = core::GuiRootKind::JsonString, .root = std::string(ble_remote_gui_json_start), .resources = {},
            .screen_flows = {{.screen_flow = "main", .layer = core::GuiAppLayer::AppDefault}}};
}
namespace {
core::StorageFileLocation settings_file(std::string suffix = {})
{
    return {.kind=core::StoragePathKind::AppData,.volume_id={},.relative_path="mouse-settings.txt"+suffix};
}
}
std::expected<void,std::string> BleRemoteApp::on_start(core::AppContext &context)
{
    auto execution=context.system_service().execution_state();
    if(!execution) return std::unexpected("Running instance unavailable");
    instance_=execution->instance; model_.reset(); controls_.reset(); settings_={};
    pending_pair_=false; report_session_=0; active_peer_.clear();
    forget_target_.clear(); pending_forget_.clear(); message_.clear();
    if(auto stat=context.system_service().storage_stat(settings_file()); stat && stat->exists && stat->size<=2048) {
        if(auto bytes=context.system_service().storage_read(settings_file())) settings_.load(*bytes);
    }
    content_=std::make_shared<BleRemoteContent>();
    auto mounted=context.gui().mount_native_content("/root/content",content_);
    if(!mounted) { content_.reset(); return std::unexpected(mounted.error()); }
    mount_=*mounted;
    auto timer=context.timer().start_periodic("ble_remote.tick",15);
    if(!timer) { context.gui().unmount_native_content(mount_); content_.reset(); return std::unexpected(timer.error()); }
    timer_=*timer; running_=true; last_sequence_=0; last_tick_us_=esp_timer_get_time();
    endpoint_started_=endpoint_ && endpoint_->start(settings_.selected).has_value();
    return {};
}
std::expected<void,std::string> BleRemoteApp::on_pause(core::AppContext &context)
{
    running_=false; model_.cancel_input(); controls_.cancel();
    auto stopped=imu_.stop();
    if(endpoint_) {
        endpoint_->clear_buttons();
        const auto state=context.system_service().execution_state();
        auto paused=endpoint_->pause(state && (state->screen_off || state->manual_pause)
            ? hid::PausePolicy::disconnect : hid::PausePolicy::keep_connection);
        if(!paused) message_="蓝牙暂停失败";
    }
    if(!stopped) return std::unexpected(imu::error_name(stopped.error()));
    return {};
}
std::expected<void,std::string> BleRemoteApp::on_pause_reasons_changed(core::AppContext &,
    const core::AppPauseReasons &reasons)
{
    if(endpoint_ && (reasons.screen_off || reasons.manual_pause)) {
        auto paused=endpoint_->pause(hid::PausePolicy::disconnect);
        if(!paused) return std::unexpected(hid::error_name(paused.error()));
    }
    return {};
}
std::expected<void,std::string> BleRemoteApp::on_resume(core::AppContext &)
{
    model_.cancel_input(); controls_.cancel(); report_session_=0; last_tick_us_=esp_timer_get_time();
    if(endpoint_) {
        auto result=endpoint_started_?endpoint_->resume():endpoint_->start(settings_.selected);
        endpoint_started_=result.has_value(); if(!result) message_="蓝牙恢复失败，请重试";
    }
    if(model_.state().mode==hid::Mode::air) imu_.start();
    running_=true; return {};
}
std::expected<void,std::string> BleRemoteApp::on_stop(core::AppContext &context)
{
    running_=false; instance_=0; model_.cancel_input(); controls_.cancel();
    if(timer_) context.timer().stop(timer_);
    timer_=0;
    auto imu_stopped=imu_.stop();
    std::expected<void,hid::Error> endpoint_stopped;
    if(endpoint_) { endpoint_->clear_buttons(); endpoint_stopped=endpoint_->stop(); }
    endpoint_started_=false;
    context.gui().unmount_native_content(mount_); content_.reset();
    if(!endpoint_stopped) return std::unexpected(hid::error_name(endpoint_stopped.error()));
    if(!imu_stopped) return std::unexpected(imu::error_name(imu_stopped.error()));
    return {};
}
std::string BleRemoteApp::selected_host(const hid::Snapshot &status) const
{
    if(!settings_.selected.empty()) return settings_.selected;
    return status.peer ? status.peer->identity : std::string{};
}
void BleRemoteApp::save_settings(core::AppContext &context)
{
    auto written=context.system_service().storage_write(settings_file(".tmp"),settings_.save());
    if(!written || !context.system_service().storage_rename(settings_file(".tmp"),settings_file()))
        message_="设置保存失败，可重试";
}
void BleRemoteApp::perform(remote::Action action,core::AppContext &context)
{
    model_.cancel_input(); if(endpoint_) endpoint_->clear_buttons(); message_.clear();
    const auto status=endpoint_?endpoint_->snapshot():hid::Snapshot{};
    const auto host=selected_host(status);
    switch(action) {
    case remote::Action::mode:
        model_.toggle_mode();
        if(model_.state().mode==hid::Mode::air) imu_.start(); else imu_.stop();
        break;
    case remote::Action::settings: controls_.menu=true; imu_.stop(); break;
    case remote::Action::back:
        if(controls_.confirming) { controls_.confirming=false; forget_target_.clear(); }
        else { controls_.menu=false; if(model_.state().mode==hid::Mode::air) imu_.start(); }
        break;
    case remote::Action::host:
        if(!endpoint_ || status.peers.empty()) { message_="还没有已配对电脑"; break; }
        {
            auto it=std::find_if(status.peers.begin(),status.peers.end(),[&](const auto&p){return p.identity==host;});
            if(it==status.peers.end() || ++it==status.peers.end()) it=status.peers.begin();
            auto selected=endpoint_->select_peer(it->identity);
            if(selected) { settings_.selected=it->identity; model_.set_sensitivity(settings_.sensitivity(it->identity)); save_settings(context); }
            else message_="切换失败，请重试";
        }
        break;
    case remote::Action::sensitivity:
        if(host.empty()) { message_="请先选择已配对电脑"; break; }
        model_.cycle_sensitivity(); settings_.set(host,model_.state().sensitivity); save_settings(context); break;
    case remote::Action::pair:
        if(!endpoint_) { message_="BLE HID 不可用"; break; }
        if(status.phase==hid::Phase::failed || status.phase==hid::Phase::unavailable) {
            auto stopped=endpoint_->stop();
            if(!stopped) { message_="蓝牙仍在清理，请重试"; break; }
            endpoint_started_=endpoint_->start(settings_.selected).has_value(); pending_pair_=endpoint_started_;
        } else if(!endpoint_->pair()) message_="配对请求失败，请重试";
        break;
    case remote::Action::forget:
        if(host.empty()) { message_="请先选择电脑"; break; }
        forget_target_=host; controls_.confirming=true; break;
    case remote::Action::confirm_forget:
        if(endpoint_ && !forget_target_.empty() && endpoint_->forget(forget_target_)) {
            pending_forget_=forget_target_; controls_.confirming=false; message_="正在移除配对";
        } else message_="无法移除配对，请重试";
        break;
    }
    controls_.cancel();
}
std::expected<void,std::string> BleRemoteApp::on_timer(core::AppContext &context,core::TimerId id,std::string_view)
{
    const auto state=context.system_service().execution_state();
    if(!running_ || !content_ || id!=timer_ || !state || state->instance!=instance_ || state->suspended()) return {};
    const uint64_t now=esp_timer_get_time();
    const auto elapsed=static_cast<uint32_t>(std::clamp<int64_t>((static_cast<int64_t>(now)-last_tick_us_)/1000,0,50)); last_tick_us_=now;
    auto status=endpoint_?endpoint_->snapshot():hid::Snapshot{};
    if(pending_pair_ && status.phase==hid::Phase::idle && endpoint_) {
        pending_pair_=false; if(!endpoint_->pair()) message_="配对失败，请重试";
    }
    if(!pending_forget_.empty() && !status.connected &&
       std::none_of(status.peers.begin(),status.peers.end(),[&](const auto&p){return p.identity==pending_forget_;})) {
        settings_.forget(pending_forget_); pending_forget_.clear(); message_="已忘记电脑"; save_settings(context);
    }
    if(status.peer && status.ready && status.peer->identity!=active_peer_) {
        active_peer_=status.peer->identity; settings_.selected=active_peer_;
        model_.set_sensitivity(settings_.sensitivity(active_peer_)); save_settings(context);
    }
    if(status.session!=report_session_) { model_.cancel_input(); report_session_=status.session; }
    model_.set_connected(status.ready);
    auto frame=context.gui().read_native_pointer_frame(mount_);
    if(!frame) { model_.cancel_input(); controls_.cancel(); if(endpoint_) endpoint_->clear_buttons(); return std::unexpected(frame.error()); }
    std::vector<hid::Point> points; for(const auto &p:frame->points) points.push_back({p.x,p.y,p.track_id});
    const bool captured=controls_.captured();
    auto action=controls_.advance(frame->valid,frame->cancelled,frame->sequence,points);
    if(action) perform(*action,context);
    const bool control_input=captured || controls_.captured() || action.has_value();
    bool sent_motion=false;
    if(control_input) {
        if(model_.state().button_down && endpoint_) endpoint_->clear_buttons();
        model_.cancel_input();
    }
    else {
        auto sample=imu_.read(now); model_.set_imu_available(imu_.available());
        const auto reports=model_.advance(elapsed,frame->valid,frame->cancelled,frame->sequence,points,sample);
        for(const auto &report:reports) {
            if(!endpoint_) break;
            auto sent=endpoint_->send(report,report_session_);
            if(!sent) { endpoint_->clear_buttons(); model_.cancel_input(); message_="输入发送失败，已清除本地按键"; break; }
            sent_motion=sent_motion || report.dx || report.dy || report.wheel || report.buttons;
        }
    }
    if(state->activity_epoch && frame->valid && !frame->cancelled &&
       (sent_motion || (!points.empty() && frame->sequence!=last_sequence_)))
        context.system_service().report_user_activity(instance_,*state->activity_epoch);
    last_sequence_=frame->sequence;
    if(status.error && message_.empty()) message_="蓝牙操作失败，请重试";
    const auto host=controls_.confirming?forget_target_:selected_host(status);
    return context.gui().invoke_native_content(mount_,[&](auto &content) {
        static_cast<BleRemoteContent&>(content).paint(model_,status,controls_,host,message_);
    });
}
}
