#include "system_internal.hpp"
#include "assistant_runtime.hpp"
#include "runtime_navigation_provider.hpp"
#include "espocket/navigation_request_queue.hpp"
namespace espocket {
std::expected<void,std::string> System::init_assistant()
{
    if(!brightness_ || !shell_)return std::unexpected("brightness_unavailable");
    stop_assistant();
    assistant_provider_=std::make_unique<AssistantProvider>();
    assistant_=std::make_unique<AssistantRuntime>(*brightness_,AssistantRuntime::Host{
        .show=[this](auto options,auto handler)->std::expected<uint64_t,std::string>{
            return show_system_message_dialog(std::move(options),std::move(handler));},
        .hide=[this](uint64_t id){(void)hide_system_message_dialog(id);},
        .input_available=[this]{return !stopping_.load() && display_on_.load() && shell_ && shell_->assistant_input_available();},
        .status=[this](std::string_view text){if(shell_)shell_->set_assistant_status(text);},
        .register_provider=[this](uint64_t session){return assistant_provider_->register_tools(session);},
        .retire_provider=[this]{if(assistant_provider_)assistant_provider_->invalidate();pending_assistant_settings_page_.reset();},
        .prepare_capability=[this](const auto &request){return prepare_assistant_capability(request);}});
    if(auto started=assistant_->start();!started){assistant_.reset();return started;}
    assistant_requests_=std::make_shared<NavigationRequestQueue>();
    RuntimeNavigationProvider::instance().bind_assistant([this,queue=assistant_requests_](
        const esp_brookesia::runtime::NativeArgs &args,esp_brookesia::runtime::NativeAsyncCallback reply){
        const auto owner=get_current_runtime_app_owner();
        const auto app=owner?get_app(*owner):std::nullopt;
        // Real Runtime association, not an identity accepted from JSON. This
        // bridge exposes only session presentation, never capability execution.
        if(!app || app->manifest.id!="espocket.app.ai_chatbot" ||
            !esp_brookesia::system::core::is_runtime_package_validation_current(app->manifest.app_path,runtime_package_policy()) ||
            *owner!=foreground_app_id_.load() || args.size()!=1 || !std::holds_alternative<std::string>(args.front())){
            reply(std::unexpected("denied"));return;}
        // A valid package with the same manifest ID (including a developer
        // replacement) is not the trusted built-in view. Require its exact
        // maintained member set as well as Core's current admission receipt.
        const auto &policy=runtime_package_policy();
        const auto builtin=policy.built_in_members.find("espocket.app.ai_chatbot");
        const auto receipt=esp_brookesia::system::core::validate_installed_runtime_package(
            app->manifest.app_path,get_system_type(),policy);
        if(!receipt || builtin==policy.built_in_members.end() ||
            receipt->requires_developer() || receipt->members!=builtin->second){
            reply(std::unexpected("denied"));return;}
        queue->enqueue(*owner,foreground_token_->load(),static_cast<uint64_t>(esp_timer_get_time()/1000),
            std::get<std::string>(args.front()),[reply=std::move(reply)](auto result)mutable{
                if(result)reply(esp_brookesia::runtime::NativeValue(std::move(*result)));
                else reply(std::unexpected(std::move(result.error())));});
    });
    return {};
}
void System::stop_assistant(){
    assistant_acceptance_requested_=false;assistant_acceptance_.reset();
    RuntimeNavigationProvider::instance().bind_assistant({});
    if(assistant_requests_)assistant_requests_->close();
    assistant_requests_.reset();
    if(assistant_)assistant_->stop();
    assistant_.reset();
    assistant_provider_.reset();
    if(shell_)shell_->set_assistant_status({});
}
void System::tick_assistant(){
    if(!assistant_)return;
    if(assistant_requests_)assistant_requests_->drain(foreground_app_id_.load(),foreground_token_->load(),
        static_cast<uint64_t>(esp_timer_get_time()/1000),[this](uint32_t,std::string_view request){return assistant_->dispatch(request);});
    if(assistant_provider_)assistant_provider_->drain(assistant_->session_id(),
        [this](const CapabilityRequest &request,auto lease){return assistant_->invoke_tool(request,std::move(lease));});
    assistant_->tick();
    tick_assistant_acceptance();
}
void System::open_assistant(){if(assistant_)assistant_->open();}
void System::assistant_screen_off(){if(assistant_)assistant_->screen_off();}
bool System::assistant_holds_display()const{return assistant_ && assistant_->holds_display();}
} // namespace espocket
