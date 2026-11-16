#include "system_internal.hpp"

#if CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#include "esp_heap_caps.h"
namespace espocket {
struct AssistantAcceptanceState {
    struct Step { std::string operation, arguments; bool restore=false; };
    std::vector<Step> steps;
    boost::json::object original;
    size_t index=0,restore_at=0;
    uint64_t invocation=0,deadline=0,next_touch=0;
    bool running=true,failed=false,prepared=false,waking=false;
};
namespace {
constexpr char ACCEPTANCE_TAG[]="ESPocket.AssistantTest";
void sample_acceptance_heap(const char *phase)
{
    constexpr uint32_t caps[] = {
        MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT,
        MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT | MALLOC_CAP_DMA,
        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT,
    };
    for (const auto capability : caps) {
        multi_heap_info_t info{};
        heap_caps_get_info(&info, capability);
        // Capability pools overlap; historical minima are not concurrent peaks.
        ESP_LOGI(ACCEPTANCE_TAG,
                 "RESOURCE_HEAP phase=%s caps=0x%x free_bytes=%zu minimum_free_bytes=%zu largest_free_block_bytes=%zu",
                 phase, static_cast<unsigned>(capability), info.total_free_bytes,
                 info.minimum_free_bytes, info.largest_free_block);
    }
}
constexpr std::string_view READS[]={"device.snapshot","display.brightness.get","audio.snapshot","time.zone.get",
    "preferences.get","apps.list","navigation.snapshot","watchfaces.list","cards.get"};
}
std::expected<void,std::string> System::request_assistant_acceptance()
{
    if (stopping_.load() || !developer_mode_ || !developer_mode_->enabled() || !assistant_ || assistant_->session_id()!=0)
        return std::unexpected("invalid_state");
    if (assistant_acceptance_requested_.exchange(true)) return std::unexpected("busy");
    return {};
}
void System::tick_assistant_acceptance()
{
    const auto now=static_cast<uint64_t>(esp_timer_get_time()/1000);
    if (assistant_acceptance_requested_.exchange(false)) {
        if (assistant_acceptance_ && assistant_acceptance_->running) return;
        assistant_acceptance_=std::make_shared<AssistantAcceptanceState>();
        sample_acceptance_heap("begin");
        // Enter through the existing Home owner, so Quick Settings or a live
        // App cannot retain the input layer while this fixed suite confirms.
        if (auto home=request_home(); !home) {
            assistant_acceptance_->running=false;assistant_acceptance_->failed=true;
            sample_acceptance_heap("failed");
            ESP_LOGE(ACCEPTANCE_TAG,"FAIL initial_home_not_accepted");return;
        }
        for (auto operation:READS) assistant_acceptance_->steps.push_back({std::string(operation),"{}"});
        assistant_acceptance_->deadline=now+20'000;
        ESP_LOGI(ACCEPTANCE_TAG,"BEGIN finite silent Owner suite; no microphone/cloud start");
    }
    auto state=assistant_acceptance_;
    if (!state || !state->running) return;
    const auto fail=[&](std::string_view reason,bool terminal=false) {
        ESP_LOGE(ACCEPTANCE_TAG,"FAIL step=%zu reason=%.*s",state->index,static_cast<int>(reason.size()),reason.data());
        state->failed=true;
        (void)assistant_->dispatch(R"({"operation":"end"})");
        // Only a verified terminal result permits ordered restoration. A timed
        // out Owner may still complete later; do not race it with new writes.
        if (terminal && state->prepared && state->index<state->restore_at) { state->index=state->restore_at;state->invocation=0;state->deadline=now+40'000; }
        else { state->running=false;(void)assistant_->dispatch(R"({"operation":"end"})");sample_acceptance_heap("failed"); }
    };
    if (stopping_.load() || !developer_mode_->enabled()) { fail("developer_mode_or_system_ended");return; }
    if (!assistant_->session_id()) {
        if (!assistant_->dispatch(R"({"operation":"attach"})")) {if(now>=state->deadline)fail("assistant_initializing_timeout");return;}
    }
    if (state->waking) {
        if (!display_on_.load()) {
            if (test_power_input_ && !test_power_input_->busy())
                (void)test_power_input_->enqueue(now,foreground_token_->load());
            if(now>=state->deadline)fail("synthetic_wake_timeout");
            return;
        }
        state->waking=false;
    }
    if (state->index==std::size(READS) && !state->prepared) {
        const auto add=[&](std::string operation,boost::json::object arguments={},bool restore=false) {
            state->steps.push_back({std::move(operation),boost::json::serialize(arguments),restore});
        };
        const auto &brightness=state->original.at("display.brightness.get");
        const auto percent=brightness.at("percent").to_number<double>();
        const auto &audio=state->original.at("audio.snapshot");
        const auto &device=state->original.at("device.snapshot");
        const auto &preferences=state->original.at("preferences.get");
        const auto &faces=state->original.at("watchfaces.list");
        const auto theme=preferences.at("stored_theme").is_string()?preferences.at("stored_theme"):preferences.at("active_theme");
        const auto language=preferences.at("stored_language").is_string()?preferences.at("stored_language"):preferences.at("active_language");
        const auto &cards=state->original.at("cards.get");
        // Existing value writes still exercise admission/confirmation/persistence.
        // Brightness, volume and Watch Face also receive reversible real changes.
        add("audio.mute.set",{{"muted",true}});
        add("display.brightness.set",{{"percent",percent<95?std::max(10.0,percent+5):percent-5}});
        const auto volume=audio.at("volume_percent").to_number<double>();
        add("audio.volume.set",{{"percent",volume<95?volume+1:volume-1}});
        add("audio.stop");
        add("display.timeout.set",{{"seconds",device.at("screen_timeout_seconds")}});
        add("device.name.set",{{"name",device.at("device_name")}});
        add("time.zone.set",{{"timezone",state->original.at("time.zone.get").at("timezone")}});
        add("preferences.theme.set",{{"id",theme}});
        add("preferences.language.set",{{"id",language}});
        add("navigation.home");
        add("app.launch",{{"manifest_id",settings_adapter_->get_manifest().id}});
        add("settings.open_page",{{"page_id","settings.display"}});
        add("navigation.back");add("navigation.home");
        const auto &catalog=faces.at("faces").as_array();
        for(const auto &face:catalog)if(face.at("id")!=faces.at("current_id")){add("watchface.select",{{"id",face.at("id")}});break;}
        add("cards.set",{{"left",cards.at("left")},{"right",cards.at("right")}});
        add("display.sleep"); // The existing synthetic PWR path wakes before the next tool.
        add("display.wake");
        state->restore_at=state->steps.size();
        add("display.brightness.set",{{"percent",percent}},true);
        add("audio.volume.set",{{"percent",volume}},true);
        add("watchface.select",{{"id",faces.at("current_id")}},true);
        add("audio.mute.set",{{"muted",audio.at("muted")}},true);
        add("navigation.home",{},true);
        state->prepared=true;
        ESP_LOGI(ACCEPTANCE_TAG,"PLAN fixed quiet cases; effective values restored; raw absent-key metadata is not preserved");
    }
    if (state->index>=state->steps.size()) {
        state->running=false;(void)assistant_->dispatch(R"({"operation":"end"})");
        sample_acceptance_heap(state->failed?"failed_restored":"restored");
        ESP_LOGI(ACCEPTANCE_TAG,"%s finite silent Owner suite; restart/cloud transport/voice/physical controls excluded",state->failed?"FAILED":"PASS");return;
    }
    if (now>=state->deadline) {fail("step_deadline");return;}
    const auto &step=state->steps[state->index];
    std::expected<std::string,std::string> response=state->invocation ?
        assistant_->invoke_tool("invocation.result",boost::json::serialize(boost::json::object{{"id",state->invocation}})) :
        assistant_->invoke_tool(step.operation,step.arguments);
    if (!response) {
        // Brightness's real result notice is dismissed through the same physical
        // input adapter, never by calling its result handler directly.
        if (response.error()=="confirmation_unavailable") {
            // Dialog teardown and input admission can span multiple ticks.
            // Cooldown limits synthetic clicks, not the bounded retry itself.
            if (now>=state->next_touch) if (auto target=shell_->message_dialog_acceptance_target()) {
                const auto [x,y]=*target;
                (void)start_test_touch({{x,y,0,true},{x,y,80,false}});state->next_touch=now+800;
            }
            return;
        }
        fail(response.error(),state->invocation==0);return;
    }
    boost::system::error_code error;auto value=boost::json::parse(*response,error);
    if(error || !value.is_object()){fail("invalid_tool_result");return;}
    const auto &result=value.as_object();
    const auto status=result.at("status").as_string();
    if (status=="Queued" || status=="WaitingConfirmation" || status=="Running" || status=="Ready" || status=="Accepted") {
        if (const auto id=result.at("facts").as_object().if_contains("id"))state->invocation=id->to_number<uint64_t>();
        if (status=="WaitingConfirmation" && now>=state->next_touch) if(auto target=shell_->message_dialog_acceptance_target()) {
            const auto [x,y]=*target;
            if(auto accepted=start_test_touch({{x,y,0,true},{x,y,80,false}});accepted)state->next_touch=now+800;
        }
        return;
    }
    if(status!="Succeeded"){fail(std::string_view(status.data(),status.size()),true);return;}
    if(state->index<std::size(READS))state->original[step.operation]=result.at("facts");
    ESP_LOGI(ACCEPTANCE_TAG,"PASS step=%zu operation=%s%s",state->index,step.operation.c_str(),step.restore?" restore":"");
    state->waking=step.operation=="display.sleep";
    ++state->index;state->invocation=0;state->deadline=now+40'000;state->next_touch=now+400;
}
}
#else
namespace espocket {
std::expected<void,std::string> System::request_assistant_acceptance(){return std::unexpected("unsupported");}
void System::tick_assistant_acceptance(){}
}
#endif
