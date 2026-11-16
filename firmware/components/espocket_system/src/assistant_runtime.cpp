#include "assistant_runtime.hpp"
#include "espocket/brightness_invocation.hpp"
#include "espocket/brightness_tool.hpp"
#include "espocket/assistant_transcript.hpp"
#include "brookesia/service_helper/agent/manager.hpp"
#include "brookesia/service_helper/system/storage.hpp"
#include "brookesia/service_manager/service/manager.hpp"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "freertos/idf_additions.h"
#include "esp_heap_caps.h"
#include <boost/json.hpp>
#include <algorithm>
#include <atomic>
#include <mutex>
#include <optional>
#include <deque>
#include <map>
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#include <exception>
#endif

namespace espocket {
namespace {
using Manager = esp_brookesia::service::helper::AgentManager;
using Storage = esp_brookesia::service::helper::Storage;
using ServiceTimeout = esp_brookesia::service::helper::Timeout;
using namespace esp_brookesia::system::core;
uint64_t now_ms() { return static_cast<uint64_t>(esp_timer_get_time()/1000); }
constexpr char HISTORY_PATH[] = "/littlefs/.espocket-assistant/history-v1.json";
constexpr char HISTORY_TEMP[] = "/littlefs/.espocket-assistant/history-v1.tmp";
}
struct AssistantRuntime::Impl {
    enum class Command : uint8_t { Pause, Resume, End, Execute, ExecuteTool, Save, Quit };
    struct Work { Command command; uint64_t id = 0; uint64_t generation = 0; };
    struct Shared {
        std::mutex mutex;
        AssistantTranscript transcript;
        bool history_loaded = false, history_dirty = false, history_saved = true, history_omitted = false;
        bool started = false, suspended = true, speaking = false, listening = false;
        bool observed = false, pause_verified = false, voice_requested = false;
        uint64_t delivery_session = 0, delivery_epoch = 0;
        uint64_t last_user_text_ms = 0;
        std::string failure;
    };
    struct OwnerJob {
        enum class State { Queued, Running, Finished, Cancelled } state = State::Queued;
        uint64_t id, session, deadline;
        AssistantOwnerWork work;
        std::shared_ptr<AssistantDeliveryLease> lease;
        std::optional<AssistantOwnerWork::Result> result;
    };
    std::mutex jobs_mutex;
    std::map<uint64_t, std::shared_ptr<OwnerJob>> jobs;
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    unsigned resource_owner_publications = 0;
    bool resource_owner_publication_failed = false;
#endif
    struct ToolInvocation {
        uint64_t id, session, deadline;
        CapabilityRequest request;
        AssistantOwnerWork work;
        enum class State { WaitingConfirmation, Ready, Running, Complete } state = State::WaitingConfirmation;
        std::optional<AssistantOwnerResult> outcome{};
        std::string brightness_result{};
        uint64_t brightness_id = 0, dialog_id = 0;
        std::shared_ptr<AssistantDeliveryLease> lease{};
    };
    std::deque<ToolInvocation> tool_calls;
    uint64_t next_tool = 0, next_session = 0;
    std::atomic<uint64_t> session_identity = 0;
    Host host;
    BrightnessInvocation calls;
    BrightnessInvocation::Scope scope;
    std::shared_ptr<Shared> shared = std::make_shared<Shared>();
    QueueHandle_t queue = nullptr;
    std::atomic<TaskHandle_t> task = nullptr;
    std::atomic_bool stopping = false, pause_pending = false, end_pending = false;
    std::atomic<uint64_t> generation = 0;
    esp_brookesia::service::ServiceBinding manager_binding;
    std::vector<esp_brookesia::service::EventRegistry::SignalConnection> connections;
    bool active = false, control_requested = false;
    uint64_t dialog = 0, request = 0, rendered_request = 0, next_local_call = 0;
    uint64_t last_save = 0, listening_since = 0;
    std::string last_status;
    explicit Impl(semantic::Brightness &owner, Host value)
        : host(std::move(value)), calls(owner, now_ms) {}
    bool post(Command command, uint64_t id = 0) {
        if (!queue || stopping.load()) return false;
        Work work{command,id,generation.load()};
        return xQueueSend(queue,&work,0) == pdTRUE;
    }
    void ensure_session() {
        if (active) return;
        scope = calls.open_interaction();
        active = true;
        session_identity.store(++next_session);
        std::lock_guard lock(shared->mutex);
        shared->transcript.begin(); shared->history_dirty = true;
    }
    void finish_session() {
        if (active) calls.revoke(scope); // Before any asynchronous Provider cleanup.
        active = false; control_requested = false;
        {
            // End and worker submission claim share one linearization point.
            std::lock_guard lock(jobs_mutex);
            session_identity.store(0);
            for (auto &[id, job] : jobs) if (job->state == OwnerJob::State::Queued)
                job->state = OwnerJob::State::Cancelled;
        }
        if (host.retire_provider) host.retire_provider();
        tool_calls.clear();
        // Keep submitted work in the invocation Owner, but retire this view's
        // delivery association. Its eventual result must not enter a new session.
        request = 0; rendered_request = 0;
        ++generation;
        if (dialog) { const auto previous = dialog; dialog = 0; host.hide(previous); }
        { std::lock_guard lock(shared->mutex); shared->delivery_session = 0;
          shared->transcript.end(); shared->history_dirty = true; }
        pause_pending=true;end_pending=true;
    }
    void execute_tool(uint64_t id) {
        std::shared_ptr<OwnerJob> job;
        {
            std::lock_guard lock(jobs_mutex);
            const auto found = jobs.find(id);
            if (found == jobs.end()) return;
            job = found->second;
            if (job->state != OwnerJob::State::Queued) return;
            if (!job->session || job->session != session_identity.load() || now_ms() >= job->deadline) {
                job->state = OwnerJob::State::Cancelled; return;
            }
            if (job->lease && !job->lease->claim([&]{job->state=OwnerJob::State::Running;})) {
                job->state=OwnerJob::State::Cancelled; return;
            }
            job->state = OwnerJob::State::Running;
        }
        // Only the existing Assistant worker enters blocking Service seams.
        auto result = job->work.submit();
        { std::lock_guard lock(jobs_mutex); job->result = std::move(result); job->state = OwnerJob::State::Finished; }
    }
    void complete_jobs() {
        std::vector<std::shared_ptr<OwnerJob>> ready;
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
        struct PublicationObservation {
            Impl &owner;
            unsigned count = 0;
            int exceptions = std::uncaught_exceptions();
            bool completed = false;
            ~PublicationObservation() {
                std::lock_guard lock(owner.jobs_mutex);
                owner.resource_owner_publications -= count;
                // Cleanup of the diagnostic counter must not turn an aborted
                // collection/publication into evidence of applied Owner results.
                if (count && (!completed || std::uncaught_exceptions() > exceptions))
                    owner.resource_owner_publication_failed = true;
            }
        } publication{*this};
#endif
        {
            std::lock_guard lock(jobs_mutex);
            for (auto it = jobs.begin(); it != jobs.end();) {
                if (it->second->state == OwnerJob::State::Finished || it->second->state == OwnerJob::State::Cancelled) {
                    ready.push_back(it->second);
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
                    // Count immediately after successful collection and before
                    // erasure; even a later allocation failure retains evidence.
                    ++resource_owner_publications;
                    ++publication.count;
#endif
                    it = jobs.erase(it);
                } else ++it;
            }
        }
        for (auto &job : ready) {
            AssistantOwnerWork::Result result = std::unexpected("cancelled_before_submission");
            if (job->state == OwnerJob::State::Finished) {
                result = std::move(*job->result);
                // Publish real Owner state even after this Session ended. Result
                // delivery remains fenced to its original local Invocation.
                if (job->work.complete) result = job->work.complete(std::move(result));
            }
            for (auto &call : tool_calls) if (call.id == job->id && call.session == job->session) {
                call.outcome = result ? std::move(*result) : AssistantOwnerResult{
                    job->state == OwnerJob::State::Cancelled ? AssistantOutcome::Cancelled : AssistantOutcome::Failed, NoArguments{}, result.error()};
                call.state = call.outcome->status == AssistantOutcome::Accepted ? ToolInvocation::State::Running : ToolInvocation::State::Complete;
            }
        }
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
        ready.clear(); // Release collected work before certifying local publication cleanup.
        publication.completed = true;
#endif
    }
    void show_notice(std::string text, std::string detail = {}) {
        if (dialog) return;
        auto shown = host.show(Dialog{.text=std::move(text),.informative_text=std::move(detail),
            .buttons={{"OK",MessageDialogButtonRole::Accept}}}, [this](const auto &result) {
                if (result.request_id == dialog) dialog = 0;
            });
        if (shown) dialog = *shown;
    }
    void show_history() {
        std::string text;
        {
            std::lock_guard lock(shared->mutex);
            const auto &sessions = shared->transcript.sessions();
            size_t index = sessions.size();
            for (auto it=sessions.rbegin();it!=sessions.rend();++it) {
                if (it->empty()) { --index; continue; }
                text += "Session " + std::to_string(index--) + "\n";
                for (const auto &message : *it) {
                    if (text.size() + message.text.size() > 3500) break;
                    text += message.speaker + ": " + message.text + "\n";
                }
                if (text.size() > 3000) break;
            }
            if (!shared->history_saved) text = "History save failed.\n" + text;
            if (shared->history_omitted) text = "Some messages exceeded the history limit.\n" + text;
        }
        show_notice("Recent conversations", text.empty() ? "No history yet" : text);
    }
    void local_brightness() {
        auto shown = host.show(Dialog{.text="Set brightness",.informative_text="Choose a target. You will confirm the exact change.",
            .buttons={{"40%",MessageDialogButtonRole::Action},{"70%",MessageDialogButtonRole::Action},
                      {"Cancel",MessageDialogButtonRole::Reject}}}, [this](const auto &result) {
                if (result.request_id != dialog) return;
                dialog = 0;
                if (result.reason != MessageDialogCloseReason::Button || result.button_index > 1 || result.button_index < 0) return;
                auto pending = calls.prepare(scope,"local-" + std::to_string(++next_local_call),result.button_index == 0 ? 40 : 70);
                if (!pending) { show_notice("Action not accepted",pending.error()); return; }
                request = pending->id; show_confirmation(*pending);
            });
        if (shown) dialog = *shown;
    }
    void show_confirmation(const BrightnessInvocation::Snapshot &pending) {
        if (dialog || pending.progress != BrightnessInvocation::Progress::WaitingConfirmation) return;
        const auto text = "Set brightness to " + boost::json::serialize(pending.requested_percent) + "%?";
        // Actual display target is fixed by this System's selected Brightness Owner.
        auto shown = host.show(Dialog{.text=text,.informative_text="Selected built-in display. This changes the current brightness.",
            .icon=MessageDialogIcon::Question,
            .buttons={{"Apply",MessageDialogButtonRole::Accept},{"Cancel",MessageDialogButtonRole::Reject}},
            .auto_close_ms=static_cast<int32_t>(BrightnessInvocation::CONFIRMATION_MS)},
            [this,id=pending.id](const auto &result) {
                if (result.request_id != dialog) return;
                dialog = 0;
                const bool accepted = result.reason == MessageDialogCloseReason::Button &&
                    result.button_index == 0 && result.button_role == MessageDialogButtonRole::Accept;
                if (calls.confirm(id,result.request_id,accepted) && !post(Command::Execute,id)) calls.cancel(id);
            });
        if (shown && calls.bind_dialog(pending.id,*shown)) dialog = *shown;
        else { calls.cancel(pending.id); if (shown) host.hide(*shown); }
    }
    void show_control() {
        bool started, paused, voice_requested;
        { std::lock_guard lock(shared->mutex); started=shared->started; paused=shared->pause_verified; voice_requested=shared->voice_requested; }
        if (voice_requested && !paused) { show_notice("Assistant", "Waiting for the Agent to report voice paused. Try again shortly."); return; }
        auto shown = host.show(Dialog{.text="Assistant", .informative_text=voice_requested ? "Voice is paused. Closing this panel does not open the microphone." :
                "This Session has not started Voice. Local tools do not open the microphone.",
            .buttons={{started ? "Continue speaking" : "Voice / tools",MessageDialogButtonRole::Action},
                      {"History",MessageDialogButtonRole::Action},{"End",MessageDialogButtonRole::Reject}}},
            [this,started](const auto &result) {
                if (result.request_id != dialog) return;
                dialog=0;
                if (result.reason != MessageDialogCloseReason::Button) return;
                if (result.button_index == 2) finish_session();
                else if (result.button_index == 1) show_history();
                else if (result.button_index == 0 && started) {
                    if (!post(Command::Resume)) show_notice("Assistant busy");
                } else if (result.button_index == 0) show_tools();
            });
        if (shown) dialog=*shown;
    }
    void show_tools() {
        auto shown=host.show(Dialog{.text="Assistant",.informative_text="Voice uses the configured Agent. Local brightness works offline.",
            .buttons={{"Speak",MessageDialogButtonRole::Action},{"Brightness",MessageDialogButtonRole::Action},
                      {"Close",MessageDialogButtonRole::Reject}}},[this](const auto &result){
                if(result.request_id!=dialog)return;
                dialog=0;
                if(result.reason!=MessageDialogCloseReason::Button)return;
                if(result.button_index==0) { if(!post(Command::Resume))show_notice("Assistant busy"); }
                if(result.button_index==1)local_brightness();
            });
        if(shown)dialog=*shown;
    }
    void retire_events() {
        { std::lock_guard lock(shared->mutex); shared->delivery_session = 0; ++shared->delivery_epoch; }
        for (auto &connection : connections) connection.disconnect();
        connections.clear();
    }
    void subscribe(uint64_t session) {
        uint64_t epoch; { std::lock_guard lock(shared->mutex); epoch = shared->delivery_epoch; }
        auto listen = [state=shared,session,epoch](const std::string &event,const esp_brookesia::service::EventItemMap &items) {
            std::lock_guard lock(state->mutex);
            if (!session || state->delivery_session != session || state->delivery_epoch != epoch) return;
            if (event == "GeneralEventHappened" || event == "GeneralActionTriggered") {
                const auto item = items.find(event == "GeneralEventHappened" ? "Event" : "Action");
                if (item != items.end() && std::holds_alternative<std::string>(item->second)) {
                    const auto &value = std::get<std::string>(item->second);
                    if (value == "Stop" || value == "Stopped") { state->delivery_session = 0; ++state->delivery_epoch; }
                }
                return;
            }
            auto boolean=[&](const char *key) { auto found=items.find(key);return found!=items.end() &&
                std::holds_alternative<bool>(found->second) && std::get<bool>(found->second); };
            if(event=="SpeakingStatusChanged") state->speaking=boolean("IsSpeaking");
            if(event=="ListeningStatusChanged") state->listening=boolean("IsListening");
            if(event=="SuspendStatusChanged") state->suspended=boolean("IsSuspended");
            // Text is a passive projection, never User Intent or authority.
            if(event=="AgentSpeakingTextGot" || event=="UserSpeakingTextGot") {
                const auto text=items.find("Text");
                if(text!=items.end() && std::holds_alternative<std::string>(text->second)) {
                    if(event=="UserSpeakingTextGot")state->last_user_text_ms=now_ms();
                    if(state->transcript.append(event=="UserSpeakingTextGot"?"User":"Agent",std::get<std::string>(text->second)))
                        state->history_dirty=true;
                    else if(state->transcript.active())state->history_omitted=true;
                }
            }
        };
        for(auto event:{Manager::EventId::SpeakingStatusChanged,Manager::EventId::ListeningStatusChanged,
            Manager::EventId::SuspendStatusChanged,Manager::EventId::AgentSpeakingTextGot,Manager::EventId::UserSpeakingTextGot,
            Manager::EventId::GeneralEventHappened,Manager::EventId::GeneralActionTriggered})
            connections.push_back(Manager::subscribe_event(event,listen));
    }
    void observe() {
        if(!manager_binding.is_valid())return;
        auto state=Manager::call_function_sync<std::string>(Manager::FunctionId::GetGeneralState,ServiceTimeout(500));
        auto speaking=Manager::call_function_sync<bool>(Manager::FunctionId::GetSpeakingStatus,ServiceTimeout(500));
        auto listening=Manager::call_function_sync<bool>(Manager::FunctionId::GetListeningStatus,ServiceTimeout(500));
        auto suspended=Manager::call_function_sync<bool>(Manager::FunctionId::GetSuspendStatus,ServiceTimeout(500));
        std::lock_guard lock(shared->mutex);
        // The locked Manager reports this explicit absence for all four getters
        // before the first activation. Absence is distinct from a failed query.
        if(!state && !speaking && !listening && !suspended &&
            state.error()=="No active agent" && speaking.error()=="No active agent" &&
            listening.error()=="No active agent" && suspended.error()=="No active agent") {
            shared->observed=true;shared->started=false;shared->speaking=false;
            shared->listening=false;shared->suspended=true;shared->pause_verified=true;return;
        }
        shared->observed=state.has_value() && speaking.has_value() && listening.has_value() && suspended.has_value();
        if(!shared->observed){shared->pause_verified=false;return;}
        shared->started=*state=="Started" || *state=="Slept" || *state=="Sleeping" || *state=="WakingUp";
        shared->speaking=*speaking;shared->listening=*listening;shared->suspended=*suspended;
        shared->pause_verified=!*speaking && !*listening && (*suspended || !shared->started);
    }
    void pause() {
        if(manager_binding.is_valid()) {
            (void)Manager::call_function_sync(Manager::FunctionId::InterruptSpeaking,ServiceTimeout(1000));
            (void)Manager::call_function_sync(Manager::FunctionId::ManualStopListening,ServiceTimeout(1000));
            (void)Manager::call_function_sync(Manager::FunctionId::Suspend,ServiceTimeout(1000));
            observe();
        }
    }
    bool prepare_voice_session(uint64_t &subscribed_session) {
        {
            std::lock_guard lock(shared->mutex);
            shared->voice_requested = true;
        }
        if (!manager_binding.is_valid())
            manager_binding = esp_brookesia::service::ServiceManager::get_instance().bind("AgentManager");
        if (!manager_binding.is_valid()) {
            std::lock_guard lock(shared->mutex);
            shared->failure = "Voice Agent unavailable";
            return false;
        }
        const auto session = session_identity.load();
        bool delivery_retired;
        { std::lock_guard lock(shared->mutex); delivery_retired = shared->delivery_session != session; }
        if (!session) return false;
        if (session == subscribed_session && !delivery_retired) return true;
        // A lease is not evidence of quiet. Require the real Owner's stopped
        // boundary before associating new Session text or activating Voice.
        auto state = Manager::call_function_sync<std::string>(Manager::FunctionId::GetGeneralState, ServiceTimeout(500));
        const bool stopped = (state && (*state == "Stopped" || *state == "Initialized" || *state == "Activated")) ||
            (!state && state.error() == "No active agent");
        if (!stopped) {
            std::lock_guard lock(shared->mutex);
            shared->failure = "Previous voice Session is still stopping";
            return false;
        }
        retire_events();
        { std::lock_guard lock(shared->mutex);
          if (session_identity.load() != session) return false;
          shared->delivery_session = session;
          // The actual Owner just reported a non-running boundary. This does
          // not assert pause/listening/speaking facts that were not queried.
          shared->started = false; shared->observed = false; shared->pause_verified = false; }
        subscribe(session); subscribed_session = session;
        return true;
    }
    void resume(uint64_t expected_generation) {
        if(!manager_binding.is_valid())return;
        bool started;
        { std::lock_guard lock(shared->mutex); started=shared->started; shared->pause_verified=false; shared->failure.clear(); }
        // Agent requests non-preemptive DataFlow admission at the real Audio
        // Owner. A busy URL/Decoder keeps its output and makes activation fail;
        // no System snapshot race, Stop, or invented resume token is involved.
        if(expected_generation!=generation.load()) { pause_pending=true;return; }
        if(!started) {
            auto activated=Manager::call_function_sync(Manager::FunctionId::TriggerGeneralAction,std::string("Activate"),ServiceTimeout(1000));
            if(expected_generation!=generation.load()) { pause_pending=true;return; }
            if (activated && host.register_provider) {
                auto tools = host.register_provider(session_identity.load());
                if (!tools) {
                    std::lock_guard lock(shared->mutex);
                    shared->failure = tools.error(); pause_pending = true; return;
                }
            }
            auto begin=activated ? Manager::call_function_sync(Manager::FunctionId::TriggerGeneralAction,std::string("Start"),ServiceTimeout(1000)) : activated;
            if(!begin){std::lock_guard lock(shared->mutex);shared->failure="Voice start not accepted; audio may be busy or the Agent needs configuration";}
        } else {
            if (expected_generation != generation.load()) { pause_pending = true; return; }
            (void)Manager::call_function_sync(Manager::FunctionId::Resume,ServiceTimeout(1000));
            if(expected_generation==generation.load())
                (void)Manager::call_function_sync(Manager::FunctionId::TriggerGeneralAction,std::string("WakeUp"),ServiceTimeout(1000));
        }
        if(expected_generation!=generation.load())pause_pending=true;
        observe();
    }
    void save() {
        std::string json;
        { std::lock_guard lock(shared->mutex);if(!shared->history_loaded || !shared->history_dirty)return;
          json=shared->transcript.encode();shared->history_dirty=false; }
        // NVS strings cannot hold the bounded 32 KiB archive. Use the existing
        // Storage file Owner and replace the previous file only after a write.
        auto result=Storage::fs_write_text(HISTORY_TEMP,json,5000);
        if(result)result=Storage::fs_rename(HISTORY_TEMP,HISTORY_PATH,1000);
        std::lock_guard lock(shared->mutex);shared->history_saved=result.has_value();
        if(!result)shared->history_dirty=true;
    }
    void run() {
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
        unsigned resource_samples = 0, resource_end_observations = 0;
        bool resource_local_end_pending = false;
#endif
        const auto sample_stack = [&](const char *phase, bool terminal = false) {
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
            // Reserve one terminal sample slot; IDF returns bytes, not words.
            if (resource_samples >= (terminal ? 32u : 31u)) return;
            const auto minimum_free = uxTaskGetStackHighWaterMark(nullptr);
            ESP_LOGI("ESPocket.ResourceTest",
                     "STACK worker=AssistantOwner sample=%u phase=%s budget_bytes=8192 minimum_free_bytes=%u",
                     ++resource_samples, phase, static_cast<unsigned>(minimum_free));
#else
            (void)phase; (void)terminal;
#endif
        };
        const auto sample_local_end = [&] {
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
            if (!resource_local_end_pending || resource_end_observations >= 8) return;
            // This is a worker observation after actual End processing. Hold the
            // existing state locks so a queued/running/unpublished Owner job or
            // failed history write cannot be mistaken for completed cleanup.
            std::scoped_lock lock(shared->mutex, jobs_mutex);
            if (session_identity.load() || shared->voice_requested || !shared->history_saved ||
                    shared->history_dirty || !jobs.empty() || resource_owner_publications || resource_owner_publication_failed || pause_pending.load() || end_pending.load() ||
                    uxQueueMessagesWaiting(queue) != 0) return;
            resource_local_end_pending = false;
            ESP_LOGI("ESPocket.ResourceTest",
                     "LOCAL_END_DRAINED observation=%u session=0 queued=0 owner_jobs=0 owner_publications=0 history_saved=1 history_dirty=0 voice_requested=0",
                     ++resource_end_observations);
            // Only the observation instant is certified; future input can
            // legitimately create a new Session or enqueue new work.
#endif
        };
        // Local Session/history/capabilities do not acquire a Voice Service lease.
        auto info=Storage::fs_stat(HISTORY_PATH,1000);
        std::expected<std::string,std::string> loaded=std::string{};
        if(!info)loaded=std::unexpected(info.error());
        else if(info->exists) {
            if(info->type!=Storage::FileType::File || info->size>AssistantTranscript::MAX_STORAGE_BYTES)
                loaded=std::unexpected("invalid_history_file");
            else loaded=Storage::fs_read_text(HISTORY_PATH,5000);
        }
        {
            std::lock_guard lock(shared->mutex);
            if(loaded) {
                // A missing archive is a valid first boot. Restored text never
                // activates a Provider, microphone, tool or authorization.
                if(!loaded->empty() && !shared->transcript.active())
                    shared->history_saved=shared->transcript.restore(*loaded).has_value();
            } else shared->history_saved=false;
            shared->history_loaded=true;
        }
        sample_stack("initialized");
        uint64_t subscribed_session = 0;
        while(!stopping.load()) {
            if(pause_pending.exchange(false))pause();
            if(end_pending.exchange(false)) {
                retire_events(); subscribed_session = 0;
                pause();
                if(manager_binding.is_valid())(void)Manager::call_function_sync(
                    Manager::FunctionId::TriggerGeneralAction,std::string("Stop"),ServiceTimeout(1000));
                observe();save();
                sample_stack("session_end", true);
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
                resource_local_end_pending = true;
#endif
                sample_local_end();
            }
            // Once Voice was requested, retain observation and recovery even
            // across End; an uncertain Stop must not be hidden by lease release.
            if (manager_binding.is_valid() && session_identity.load())
                (void)prepare_voice_session(subscribed_session);
            Work work;
            if(xQueueReceive(queue,&work,pdMS_TO_TICKS(250))!=pdTRUE){observe();sample_local_end();continue;}
            if(work.command==Command::Quit)break;
            if(work.command==Command::Execute)calls.execute(work.id);
            else if(work.command==Command::ExecuteTool)execute_tool(work.id);
            else if(work.command==Command::Save)save();
            else if(work.command==Command::Pause)pause();
            else if(work.command==Command::End) {
                pause();
                if(manager_binding.is_valid())(void)Manager::call_function_sync(
                    Manager::FunctionId::TriggerGeneralAction,std::string("Stop"),ServiceTimeout(1000));
                observe();save();
                sample_stack("session_end", true);
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
                resource_local_end_pending = true;
#endif
                sample_local_end();
            } else if(work.command==Command::Resume && work.generation==generation.load()) {
                if (prepare_voice_session(subscribed_session) && work.generation==generation.load()) resume(work.generation);
            }
            sample_stack("work_completed");
            sample_local_end();
        }
        retire_events();pause();save();
        sample_stack("worker_exit", true);
        manager_binding.release();
        task.store(nullptr);vTaskDeleteWithCaps(nullptr);
    }
};
AssistantRuntime::AssistantRuntime(semantic::Brightness &owner,Host host):impl_(std::make_unique<Impl>(owner,std::move(host))){}
AssistantRuntime::~AssistantRuntime(){stop();}
std::expected<void,std::string> AssistantRuntime::start(){
    if(impl_->queue)return {};
    impl_->stopping=false;impl_->queue=xQueueCreate(4,sizeof(Impl::Work));
    if(!impl_->queue)return std::unexpected("assistant_queue_allocation_failed");
    TaskHandle_t task=nullptr;
    if(xTaskCreateWithCaps([](void *arg){static_cast<Impl*>(arg)->run();},"AssistantOwner",8192,impl_.get(),4,&task,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)!=pdPASS){
        vQueueDelete(impl_->queue);impl_->queue=nullptr;return std::unexpected("assistant_worker_allocation_failed");}
    impl_->task.store(task);return {};
}
void AssistantRuntime::stop(){
    if(!impl_->queue)return;
    impl_->finish_session();impl_->stopping=true;
    const Impl::Work quit{Impl::Command::Quit};(void)xQueueSend(impl_->queue,&quit,0);
    while(impl_->task.load()!=nullptr)vTaskDelay(pdMS_TO_TICKS(10));
    impl_->complete_jobs();
    vQueueDelete(impl_->queue);impl_->queue=nullptr;
}
void AssistantRuntime::open(){
    if(!impl_->queue || !impl_->host.input_available())return;
    {std::lock_guard lock(impl_->shared->mutex);
     if(!impl_->shared->history_loaded)return;}
    impl_->ensure_session();
    ++impl_->generation; // Supersede any queued microphone request.
    {std::lock_guard lock(impl_->shared->mutex);impl_->shared->pause_verified=false;}
    impl_->control_requested=true;
    impl_->pause_pending=true;
}
void AssistantRuntime::screen_off(){
    ++impl_->generation;impl_->control_requested=false;
    impl_->pause_pending=true;
    // Neither session scope nor absolute confirmation deadline is extended.
}
bool AssistantRuntime::holds_display() const{
    std::lock_guard lock(impl_->shared->mutex);
    return impl_->active && impl_->shared->observed && !impl_->shared->suspended &&
        (impl_->shared->speaking || impl_->shared->listening);
}
void AssistantRuntime::tick(){
    impl_->calls.expire();
    impl_->complete_jobs();
    for (auto &call : impl_->tool_calls) {
        if (call.state == Impl::ToolInvocation::State::Complete) continue;
        if (call.state == Impl::ToolInvocation::State::Running) {
            if (call.outcome && call.outcome->status == AssistantOutcome::Accepted && call.work.observe) {
                auto observed = call.work.observe();
                if (observed) call.outcome = std::move(*observed);
                else call.outcome = AssistantOwnerResult{AssistantOutcome::Uncertain, NoArguments{}, observed.error()};
                if (call.outcome->status == AssistantOutcome::Accepted && now_ms() >= call.deadline)
                    call.outcome = AssistantOwnerResult{AssistantOutcome::Uncertain, NoArguments{}, "arrival_not_observed"};
                if (call.outcome->status != AssistantOutcome::Accepted) call.state = Impl::ToolInvocation::State::Complete;
            }
            continue;
        }
        if (call.brightness_id) {
            const auto value = impl_->calls.snapshot(call.brightness_id);
            if (value && value->result) {
                call.brightness_result = brightness_tool_result(*value);
                call.state = Impl::ToolInvocation::State::Complete;
            }
            continue;
        }
        if (!impl_->active || call.session != impl_->session_identity.load() || now_ms() >= call.deadline || (call.lease && !call.lease->valid())) {
            if (call.dialog_id && call.dialog_id == impl_->dialog) { impl_->dialog=0; impl_->host.hide(call.dialog_id); }
            call.outcome = AssistantOwnerResult{AssistantOutcome::Cancelled, NoArguments{}, "confirmation_expired_or_provider_retired"};
            call.state = Impl::ToolInvocation::State::Complete;
        } else if (call.state == Impl::ToolInvocation::State::Ready) {
            if (call.work.submit) {
                auto job = std::make_shared<Impl::OwnerJob>();
                job->id = call.id; job->session = call.session; job->deadline = call.deadline; job->work = call.work; job->lease=call.lease;
                { std::lock_guard lock(impl_->jobs_mutex); impl_->jobs.emplace(call.id, job); }
                if (impl_->post(Impl::Command::ExecuteTool, call.id)) call.state = Impl::ToolInvocation::State::Running;
                else { std::lock_guard lock(impl_->jobs_mutex); impl_->jobs.erase(call.id); call.work = std::move(job->work); }
            } else {
                // Navigation and GUI publication are bounded Core operations.
                AssistantOwnerWork::Result result=std::unexpected("provider_retired");
                if (!call.lease) result=call.work.complete(AssistantOwnerResult{});
                else call.lease->claim([&]{result=call.work.complete(AssistantOwnerResult{});});
                call.outcome = result ? std::move(*result) : AssistantOwnerResult{AssistantOutcome::Failed, NoArguments{}, result.error()};
                call.state = call.outcome->status == AssistantOutcome::Accepted ? Impl::ToolInvocation::State::Running : Impl::ToolInvocation::State::Complete;
            }
        }
    }
    std::optional<BrightnessInvocation::Progress> brightness_progress;
    if(impl_->request){
        auto value=impl_->calls.snapshot(impl_->request);
        if(value) brightness_progress=value->progress;
        if(value && value->result && impl_->rendered_request!=value->id){
            impl_->rendered_request=value->id;
            if(impl_->dialog){const auto previous=impl_->dialog;impl_->dialog=0;impl_->host.hide(previous);}
            const auto text=brightness_tool_result(*value);
            {std::lock_guard lock(impl_->shared->mutex);if(impl_->active && impl_->shared->transcript.append("System",text))impl_->shared->history_dirty=true;}
            if(impl_->active && impl_->host.input_available())impl_->show_notice("Brightness result",text);
        }
    }
    bool paused,dirty,listening,speaking;uint64_t last_user_text;std::string failure;
    {std::lock_guard lock(impl_->shared->mutex);paused=!impl_->shared->voice_requested || impl_->shared->pause_verified;
     dirty=impl_->shared->history_dirty;listening=impl_->shared->listening && !impl_->shared->suspended;
     speaking=impl_->shared->speaking && !impl_->shared->suspended;
     last_user_text=impl_->shared->last_user_text_ms;failure=impl_->shared->failure;}
    if(impl_->control_requested && !impl_->host.input_available())impl_->control_requested=false;
    if(impl_->control_requested && paused && !impl_->dialog && impl_->host.input_available()){
        impl_->control_requested=false;impl_->show_control();}
    if(listening && !impl_->listening_since)impl_->listening_since=now_ms();
    if(!listening)impl_->listening_since=0;
    if(impl_->listening_since && now_ms()-std::max(impl_->listening_since,last_user_text)>=30'000){
        ++impl_->generation;impl_->pause_pending=true;impl_->listening_since=0;}
    if(dirty && now_ms()-impl_->last_save>=5000){if(impl_->post(Impl::Command::Save))impl_->last_save=now_ms();}
    std::string status;
    {std::lock_guard lock(impl_->shared->mutex);
     if(impl_->active){
        if(!failure.empty()) status=failure;
        else if(brightness_progress && *brightness_progress==BrightnessInvocation::Progress::WaitingConfirmation)
            status="Confirm brightness change";
        else if(brightness_progress && *brightness_progress==BrightnessInvocation::Progress::Running)
            status="Adjusting brightness";
        else if(speaking || listening){
            // Keep the status surface visually alive without introducing a
            // second animation service or taking an LVGL lock on the worker.
            static constexpr std::string_view phases[] = {"", ".", "..", "..."};
            status = speaking ? "Assistant speaking" : "Assistant listening";
            status += phases[(now_ms()/450)%4];
        } else status=impl_->shared->started?"Assistant paused":"Assistant ready";
     }
    }
    impl_->host.status(status);
}
uint64_t AssistantRuntime::session_id() const { return impl_->session_identity.load(); }
std::expected<std::string,std::string> AssistantRuntime::invoke_tool(std::string_view operation, std::string_view arguments) {
    auto parsed = parse_capability_arguments(operation, arguments);
    if (!parsed) return std::unexpected(parsed.error());
    return invoke_tool(*parsed);
}
std::expected<std::string,std::string> AssistantRuntime::invoke_tool(const CapabilityRequest &request, std::shared_ptr<AssistantDeliveryLease> lease) {
    if (!impl_->active) return std::unexpected("session_inactive");
    if (lease && !lease->valid()) return std::unexpected("provider_retired");
    const auto operation = request.operation;
    if (operation == AssistantOperation::InvocationResult) {
        const auto id = std::get<InvocationId>(request.arguments).value;
        for (auto &call : impl_->tool_calls) {
            if (call.id != id || call.session != session_id()) continue;
            if (!call.brightness_result.empty()) return call.brightness_result;
            if (call.outcome) return encode_assistant_result(call.request.operation, *call.outcome);
            return capability_result(call.request.operation,
                call.state == Impl::ToolInvocation::State::WaitingConfirmation ? "WaitingConfirmation" : "Running", {{"id", id}});
        }
        return std::unexpected("invocation_not_found");
    }
    if (!impl_->host.prepare_capability) return std::unexpected("capability_unavailable");
    const auto descriptors = assistant_capabilities();
    const auto descriptor = std::ranges::find(descriptors, operation, &AssistantCapability::operation);
    if (descriptor == descriptors.end()) return std::unexpected("unsupported_operation");
    if (descriptor->confirmation && (impl_->dialog || !impl_->host.input_available())) return std::unexpected("confirmation_unavailable");
    auto prepared = impl_->host.prepare_capability(request);
    if (!prepared) return std::unexpected(prepared.error());
    if (impl_->tool_calls.size() == 8) {
        if (impl_->tool_calls.front().state != Impl::ToolInvocation::State::Complete) return std::unexpected("busy");
        impl_->tool_calls.pop_front();
    }
    const auto id = ++impl_->next_tool;
    impl_->tool_calls.push_back({id, session_id(), now_ms() + BrightnessInvocation::CONFIRMATION_MS,
        request, std::move(*prepared), descriptor->confirmation ? Impl::ToolInvocation::State::WaitingConfirmation : Impl::ToolInvocation::State::Ready});
    impl_->tool_calls.back().lease=std::move(lease);
    const auto session = session_id();
    if (!descriptor->confirmation) return capability_result(operation, "Queued", {{"id", id}});
    if (operation == AssistantOperation::BrightnessSet) {
        auto pending = impl_->calls.prepare(impl_->scope, "provider-" + std::to_string(id), std::get<Percent>(request.arguments).value, impl_->tool_calls.back().lease);
        if (!pending) { impl_->tool_calls.pop_back(); return std::unexpected(pending.error()); }
        impl_->tool_calls.back().brightness_id = pending->id;
        impl_->request = pending->id;
        impl_->show_confirmation(*pending);
        return capability_result(operation, "WaitingConfirmation", {{"id", id}});
    }
    const auto detail = std::visit([](const auto &value) -> std::string {
        using T = std::decay_t<decltype(value)>;
        if constexpr (std::is_same_v<T, NoArguments>) return "Confirm this action on this device.";
        else if constexpr (std::is_same_v<T, Percent>) return std::to_string(value.value) + "%";
        else if constexpr (std::is_same_v<T, Mute>) return value.value ? "Muted" : "Unmuted";
        else if constexpr (std::is_same_v<T, espocket::Timeout>) return std::to_string(value.seconds) + " seconds";
        else if constexpr (std::is_same_v<T, AppTarget>) return value.manifest_id;
        else if constexpr (std::is_same_v<T, SettingsPage>) return value.page_id;
        else if constexpr (std::is_same_v<T, CardConfiguration>) {
            std::string text = "Left:"; for (const auto &key : value.left) text += " " + key.app_id + "/" + key.card_id;
            text += "\nRight:"; for (const auto &key : value.right) text += " " + key.app_id + "/" + key.card_id;
            return text;
        } else if constexpr (std::is_same_v<T, InvocationId>) return std::to_string(value.value);
        else return value.value;
    }, request.arguments);
    auto shown = impl_->host.show(Dialog{.text = std::string(capability_name(operation)), .informative_text = detail,
        .icon = MessageDialogIcon::Question,
        .buttons = {{"Apply", MessageDialogButtonRole::Accept}, {"Cancel", MessageDialogButtonRole::Reject}},
        .auto_close_ms = static_cast<int32_t>(BrightnessInvocation::CONFIRMATION_MS)},
        [this, id, session](const auto &result) {
            if (result.request_id != impl_->dialog || session_id() != session) return;
            impl_->dialog = 0;
            for (auto &call : impl_->tool_calls) {
                if (call.id != id || call.state != Impl::ToolInvocation::State::WaitingConfirmation) continue;
                if (now_ms() >= call.deadline || (call.lease && !call.lease->valid()) || result.reason != MessageDialogCloseReason::Button ||
                    result.button_index != 0 || result.button_role != MessageDialogButtonRole::Accept) {
                    call.outcome = AssistantOwnerResult{AssistantOutcome::Cancelled, NoArguments{}, "not_confirmed"};
                    call.state = Impl::ToolInvocation::State::Complete;
                } else call.state = Impl::ToolInvocation::State::Ready;
            }
        });
    if (!shown) { impl_->tool_calls.pop_back(); return std::unexpected("confirmation_unavailable"); }
    impl_->dialog = *shown; impl_->tool_calls.back().dialog_id=*shown;
    return capability_result(operation, "WaitingConfirmation", {{"id", id}});
}
std::expected<std::string,std::string> AssistantRuntime::dispatch(std::string_view request){
    if(request.size()>512)return std::unexpected("bad_request");
    boost::system::error_code error;auto parsed=boost::json::parse(request,error);
    if(error || !parsed.is_object())return std::unexpected("bad_request");
    const auto &object=parsed.as_object();const auto *op=object.if_contains("operation");
    if(!op || !op->is_string() || object.size()!=1)return std::unexpected("bad_request");
    if(op->as_string()=="attach") {
        {std::lock_guard lock(impl_->shared->mutex);
         if(!impl_->shared->history_loaded)
             return std::unexpected("assistant_initializing");}
        impl_->ensure_session();
    }
    else if(op->as_string()=="detach")return std::string("{}"); // View detachment never ends a session.
    else if(op->as_string()=="end")impl_->finish_session();
    else if((op->as_string()=="start" || op->as_string()=="resume")) {
        if(!impl_->active || !impl_->host.input_available())return std::unexpected("input_unavailable");
        if(!impl_->post(Impl::Command::Resume))return std::unexpected("busy");
    } else if(op->as_string()=="pause") {
        ++impl_->generation;impl_->pause_pending=true;
    }
    else if(op->as_string()!="snapshot")return std::unexpected("unsupported_operation");
    std::lock_guard lock(impl_->shared->mutex);
    boost::json::array messages;
    const auto &sessions=impl_->shared->transcript.sessions();
    if(impl_->active && !sessions.empty())for(const auto &message:sessions.back())
        messages.emplace_back(boost::json::object{{"speaker",message.speaker},{"text",message.text}});
    return boost::json::serialize(boost::json::object{{"active",impl_->active},{"agent_started",impl_->shared->started},
        {"suspended",impl_->shared->suspended},{"history",std::move(messages)}});
}
} // namespace espocket
