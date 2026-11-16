#include "system_internal.hpp"
#include "assistant_owner_work.hpp"
#include "espocket/card_configuration_store.hpp"
#include "brookesia/service_helper/media/audio.hpp"
#include "brookesia/service_display/service_display.hpp"
#include "brookesia/service_helper/system/device.hpp"
#include "brookesia/service_helper/network/sntp.hpp"
#include "brookesia/service_manager/service/manager.hpp"
#include "brookesia/hal_interface.hpp"
#include "brookesia/hal_interface/interfaces/system/general.hpp"
#include <cmath>

namespace espocket {
namespace {
using Playback = esp_brookesia::service::helper::AudioPlayback;
using Device = esp_brookesia::service::helper::Device;
using SNTP = esp_brookesia::service::helper::SNTP;
using ServiceTimeout = esp_brookesia::service::helper::Timeout;
using Op = AssistantOperation;
using Result = AssistantOwnerWork::Result;
constexpr std::string_view TIMEZONES[] = {"UTC0", "CST-8", "JST-9", "EST5EDT,M3.2.0/2,M11.1.0/2",
    "PST8PDT,M3.2.0/2,M11.1.0/2", "CET-1CEST,M3.5.0/2,M10.5.0/3"};
AssistantOwnerResult succeeded(AssistantFacts facts = NoArguments{}) { return {AssistantOutcome::Succeeded, std::move(facts), {}}; }
AssistantOwnerResult accepted(AssistantFacts facts = NoArguments{}) { return {AssistantOutcome::Accepted, std::move(facts), {}}; }
AssistantOwnerResult uncertain(std::string reason) { return {AssistantOutcome::Uncertain, NoArguments{}, std::move(reason)}; }
std::string surface_name(ShellSurface surface) {
    switch (surface) {
    case ShellSurface::WatchFace: return "watch_face";
    case ShellSurface::Launcher: return "launcher";
    case ShellSurface::QuickSettings: return "quick_settings";
    case ShellSurface::BatteryCard: return "shell.battery";
    case ShellSurface::BrightnessCard: return "shell.brightness";
    case ShellSurface::LeftAppCard: return "app_card.left";
    case ShellSurface::RightAppCard: return "app_card.right";
    }
    return "unavailable";
}
}
std::expected<AssistantOwnerWork,std::string> System::prepare_assistant_capability(const CapabilityRequest &request)
{
    if (stopping_.load() || !shell_) return std::unexpected("system_unavailable");
    const auto operation = request.operation;
    // Read-side Core projections are captured here; only the actual blocking
    // Service/Storage seam may run on the existing Assistant worker.
    switch (operation) {
    case Op::DeviceSnapshot: {
        DeviceFacts facts{static_cast<uint64_t>(esp_timer_get_time()/1000), display_on_.load(), read_screen_timeout_seconds(), {}, esp_app_get_description()->version};
        return AssistantOwnerWork{.submit=[this,facts=std::move(facts)]() mutable -> Result {
            auto binding=esp_brookesia::service::ServiceManager::get_instance().bind(Device::get_name().data());
            if (!binding.is_valid()) return std::unexpected("device_unavailable");
            facts.name = read_device_name();
            auto battery = Device::call_function_sync<boost::json::object>(Device::FunctionId::GetPowerBatteryState, ServiceTimeout(500));
            Device::PowerBatteryState state;
            if (battery && BROOKESIA_DESCRIBE_FROM_JSON(*battery, state)) {
                facts.battery_present = state.is_present; facts.battery_percent = state.percentage;
                facts.battery_low = state.is_low; facts.battery_critical = state.is_critical;
            }
            auto connectivity = Device::call_function_sync<boost::json::array>(Device::FunctionId::GetNetworkConnectivityInfo, ServiceTimeout(500));
            Device::NetworkConnectivityInfos networks;
            if (connectivity && BROOKESIA_DESCRIBE_FROM_JSON(*connectivity, networks)) {
                bool network=false,internet=false;
                for (const auto &item : networks) { network |= item.network_ready; internet |= item.internet_ready; }
                facts.network_ready=network;facts.internet_ready=internet;
            }
            return succeeded(std::move(facts));
        }};
    }
    case Op::BrightnessGet:
        if (!brightness_) return std::unexpected("display_unavailable");
        return AssistantOwnerWork{.submit=[this]() -> Result {
            auto value=brightness_->read({semantic::CallerKind::Assistant,"espocket.assistant",0});
            if (!value) return std::unexpected(value.error());
            return succeeded(BrightnessFacts{value->percent});
        }};
    case Op::BrightnessSet:
        // Confirmed invocation owns admission, claim/cancel and exactly-once write.
        if (!brightness_) return std::unexpected("display_unavailable");
        return AssistantOwnerWork{};
    case Op::AudioSnapshot: case Op::VolumeSet: case Op::MuteSet: case Op::AudioStop: {
        if (!Playback::is_available()) return std::unexpected("audio_unavailable");
        return AssistantOwnerWork{.submit=[request]() -> Result {
            auto binding=esp_brookesia::service::ServiceManager::get_instance().bind(Playback::get_name().data());
            if (!binding.is_valid()) return std::unexpected("audio_unavailable");
            const auto op=request.operation;
            if (op==Op::AudioStop) {
                auto stopped=Playback::call_function_sync(Playback::FunctionId::Stop,ServiceTimeout(1000));
                // AudioPlayback Stop acknowledges its own URL/file HAL path;
                // Decoder streams (Apps/Agent) remain owned by their caller.
                return stopped ? Result(succeeded(PlaybackStopFacts{})) : Result(uncertain("playback_stop_unacknowledged"));
            }
            if (op==Op::VolumeSet && !Playback::call_function_sync(Playback::FunctionId::SetVolume,std::get<Percent>(request.arguments).value,ServiceTimeout(1000)))
                return uncertain("audio_volume_write_unacknowledged");
            if (op==Op::MuteSet && !Playback::call_function_sync(Playback::FunctionId::SetMute,std::get<Mute>(request.arguments).value,ServiceTimeout(1000)))
                return uncertain("audio_mute_write_unacknowledged");
            auto volume=Playback::call_function_sync<double>(Playback::FunctionId::GetVolume,ServiceTimeout(500));
            auto mute=Playback::call_function_sync<bool>(Playback::FunctionId::GetMute,ServiceTimeout(500));
            if (!volume || !mute || !std::isfinite(*volume)) return uncertain("audio_observation_failed");
            if (op==Op::VolumeSet && std::abs(*volume-std::get<Percent>(request.arguments).value)>1.0) return uncertain("volume_not_observed");
            if (op==Op::MuteSet && *mute!=std::get<Mute>(request.arguments).value) return uncertain("mute_not_observed");
            return succeeded(AudioFacts{*volume,*mute});
        }};
    }
    case Op::DisplayWake: case Op::DisplaySleep: {
        const bool on=operation==Op::DisplayWake;
        const auto revision=display_transition_generation_.load();
        const auto output=display_output_id_;
        auto submitted=std::make_shared<std::atomic_bool>(false);
        return AssistantOwnerWork{
            .submit=[this,on,revision,output,submitted]() -> Result {
                if (display_transition_generation_.load()!=revision) return std::unexpected("display_transition_superseded");
                submitted->store(true); ++display_power_jobs_pending_;
                auto applied=esp_brookesia::service::Display::get_instance().set_backlight_on_off_if_current(
                    static_cast<double>(output),on,[this,revision]{return display_transition_generation_.load()==revision;});
                if (!applied) return uncertain("display_write_unacknowledged");
                return succeeded(DisplayFacts{on});
            },
            .complete=[this,on,revision,submitted](Result result) -> Result {
                if (submitted->exchange(false)) --display_power_jobs_pending_;
                if (!result || result->status!=AssistantOutcome::Succeeded) return result;
                if (display_transition_generation_.load()!=revision) return uncertain("display_transition_superseded");
                auto published=publish_display_on(on);
                if (!published) return uncertain("display_publication_failed");
                ++display_transition_generation_;
                return succeeded(DisplayFacts{display_on_.load()});
            }};
    }
    case Op::TimeoutSet: {
        const auto seconds=std::get<espocket::Timeout>(request.arguments).seconds;
        return AssistantOwnerWork{.submit=[this,seconds]() -> Result {
            auto saved=set_screen_timeout_seconds(seconds);
            return saved ? Result(succeeded(TimeoutFacts{read_screen_timeout_seconds()})) : Result(uncertain("timeout_save_unacknowledged"));
        }};
    }
    case Op::DeviceNameSet: {
        const auto name=std::get<DeviceName>(request.arguments).value;
        return AssistantOwnerWork{.submit=[this,name]() -> Result {
            auto saved=set_device_name(name);
            return saved ? Result(succeeded(NameFacts{read_device_name()})) : Result(uncertain("device_name_save_unacknowledged"));
        }};
    }
    case Op::TimeZoneGet: case Op::TimeZoneSet: {
        if (!SNTP::is_available()) return std::unexpected("time_service_unavailable");
        const auto timezone=operation==Op::TimeZoneSet ? std::get<TimeZone>(request.arguments).value : std::string{};
        if (operation==Op::TimeZoneSet && std::ranges::find(TIMEZONES,timezone)==std::end(TIMEZONES)) return std::unexpected("unsupported_timezone");
        return AssistantOwnerWork{.submit=[operation,timezone]() -> Result {
            auto binding=esp_brookesia::service::ServiceManager::get_instance().bind(SNTP::get_name().data());
            if (!binding.is_valid()) return std::unexpected("time_service_unavailable");
            if (operation==Op::TimeZoneSet && !SNTP::call_function_sync(SNTP::FunctionId::SetTimezone,timezone,ServiceTimeout(1000)))
                return uncertain("timezone_write_unacknowledged");
            auto value=SNTP::call_function_sync<std::string>(SNTP::FunctionId::GetTimezone,ServiceTimeout(500));
            if (!value || (operation==Op::TimeZoneSet && *value!=timezone)) return uncertain("timezone_not_observed");
            return succeeded(TimeZoneFacts{*value});
        }};
    }
    case Op::PreferencesGet: case Op::ThemeSet: case Op::LanguageSet: {
        auto &gui=system_gui();
        auto languages=gui.list_supported_languages();
        const auto id=operation==Op::PreferencesGet ? std::string{} : std::get<PreferenceId>(request.arguments).value;
        if (operation==Op::ThemeSet && id!="dark" && id!="light") return std::unexpected("unsupported_preference");
        if (operation==Op::LanguageSet && std::ranges::find(languages,id)==languages.end()) return std::unexpected("unsupported_preference");
        PreferencesFacts facts{gui.get_theme(),gui.get_language(),{},{},std::move(languages)};
        return AssistantOwnerWork{.submit=[this,operation,id,facts=std::move(facts)]() mutable -> Result {
            // These existing preference methods own thread-safe Storage/cache;
            // they do not change or access GUI view state.
            auto &preferences=system_gui();
            if (operation!=Op::PreferencesGet) {
                auto saved=operation==Op::ThemeSet ? preferences.save_theme_preference(id) : preferences.save_language_preference(id);
                if (!saved) return uncertain("preference_save_unacknowledged");
            }
            facts.stored_theme=preferences.get_stored_theme_preference();
            facts.stored_language=preferences.get_stored_language_preference();
            return succeeded(std::move(facts));
        }};
    }
    case Op::AppsList: case Op::AppLaunch: {
        auto apps=launcher_apps(system_gui().get_language());
        if (!apps) return std::unexpected("app_catalog_unavailable");
        if (apps->size()>64) return std::unexpected("capability_result_too_large");
        if (operation==Op::AppsList) {
            AppsFacts facts; size_t bytes=0;
            for (const auto &app:*apps) if (app.visible && app.admitted) {
                bytes+=app.manifest_id.size()+app.name.size();
                if (bytes>4096 || app.manifest_id.size()>128 || app.name.size()>128) return std::unexpected("capability_result_too_large");
                facts.apps.push_back({app.manifest_id,app.name,app.runtime});
            }
            return AssistantOwnerWork{.complete=[facts=std::move(facts)](Result) -> Result {return succeeded(facts);}};
        }
        const auto id=std::get<AppTarget>(request.arguments).manifest_id;
        if (std::ranges::none_of(*apps,[&](const auto &app){return app.manifest_id==id && app.visible && app.admitted;})) return std::unexpected("app_not_available");
        auto observe=[this,id]() -> Result {
            const auto page=foreground_page_snapshot();
            if (page && page->app_id==id) return succeeded(ArrivalFacts{id,true});
            return accepted(ArrivalFacts{id,false});
        };
        return AssistantOwnerWork{.complete=[this,id,observe](Result) -> Result {
            auto state=observe(); if (state->status==AssistantOutcome::Succeeded) return state;
            if (!launch_app(id,shell_->current_surface())) return std::unexpected("launch_not_accepted");
            return observe();
        },.observe=observe};
    }
    case Op::NavigationSnapshot: {
        NavigationFacts facts{surface_name(shell_->current_surface()),{},{},false};
        if (auto page=foreground_page_snapshot()) {facts.foreground_app_id=page->app_id;facts.page_id=page->page_id;facts.can_back=page->can_back;}
        return AssistantOwnerWork{.complete=[facts=std::move(facts)](Result) -> Result {return succeeded(facts);}};
    }
    case Op::NavigationHome: {
        auto observe=[this]() -> Result {
            return shell_->is_watch_face() && foreground_token_->load()==0 ? Result(succeeded(ArrivalFacts{{},true})) : Result(accepted());
        };
        return AssistantOwnerWork{.complete=[this,observe](Result) -> Result {auto home=request_home();if (!home)return std::unexpected(home.error());return observe();},.observe=observe};
    }
    case Op::NavigationBack: {
        const auto before=foreground_page_snapshot(); const auto instance=current_foreground_instance();
        if (!before || !instance || !before->can_back || before->back_pending) return std::unexpected("back_unavailable");
        const auto owner=navigator_for(instance->app_id);
        auto receipt=std::make_shared<std::optional<NavigationBackReceipt>>();
        auto observe=[this,instance=*instance,owner,receipt]() -> Result {
            const auto current=current_foreground_instance(); const auto page=foreground_page_snapshot();
            if (current!=instance) return uncertain("back_instance_ended");
            if (!page) return uncertain("back_page_unavailable");
            if (!*receipt) return accepted();
            if (!(*receipt)->navigator) return succeeded(ArrivalFacts{{},true});
            if (navigator_for(instance.app_id)!=owner) return uncertain("back_owner_changed");
            const auto result=(*receipt)->navigator->outcome();
            if (!result) return accepted();
            if (*result) return succeeded(ArrivalFacts{{},true});
            switch (result->error()) {
            case NavigationError::BackCancelled:
                return AssistantOwnerResult{AssistantOutcome::Cancelled,NoArguments{},"back_cancelled"};
            case NavigationError::BackTimeout: return uncertain("back_timeout");
            case NavigationError::StaleRequest: return uncertain("back_target_changed");
            case NavigationError::PresentationFailed:
                return AssistantOwnerResult{AssistantOutcome::Failed,NoArguments{},"back_presentation_failed"};
            default: return AssistantOwnerResult{AssistantOutcome::Failed,NoArguments{},"back_failed"};
            }
        };
        return AssistantOwnerWork{.complete=[this,instance=*instance,before=*before,owner,receipt,observe](Result) -> Result {
            if (*receipt) return observe();
            auto submitted=request_navigation_back(instance,before,owner);
            if (!submitted) return std::unexpected(submitted.error());
            *receipt=std::move(*submitted);
            return observe();
        },.observe=observe};
    }
    case Op::SettingsOpenPage: {
        const auto page_id=std::get<SettingsPage>(request.arguments).page_id;
        if (!settings_adapter_ || !SettingsNavigationAdapter::supports_page(page_id)) return std::unexpected("unsupported_settings_page");
        const auto session=assistant_ ? assistant_->session_id() : 0;
        auto observe=[this,page_id,session]() -> Result {
            if (!assistant_ || assistant_->session_id()!=session) return uncertain("session_ended");
            const auto page=foreground_page_snapshot();
            return page && page->app_id==settings_adapter_->get_manifest().id && page->page_id==page_id ?
                Result(succeeded(ArrivalFacts{page_id,true})) : Result(accepted(ArrivalFacts{page_id,false}));
        };
        return AssistantOwnerWork{.complete=[this,page_id,session,observe](Result) -> Result {
            if (foreground_app_id_.load()==settings_id_) {
                if (!settings_adapter_->open_page(page_id)) return std::unexpected("settings_navigation_failed");
            } else {
                pending_assistant_settings_page_=PendingAssistantSettingsPage{session,settings_id_,page_id};
                if (!launch_app(settings_adapter_->get_manifest().id,shell_->current_surface())) {
                    pending_assistant_settings_page_.reset(); return std::unexpected("settings_launch_not_accepted");
                }
            }
            return observe();
        },.observe=observe};
    }
    case Op::WatchFacesList: case Op::WatchFaceSelect: {
        const auto catalog=shell_->watch_faces();
        if (catalog.empty()) return std::unexpected("watch_faces_unavailable");
        if (catalog.size()>32) return std::unexpected("capability_result_too_large");
        size_t catalog_bytes=0;
        for (const auto &face:catalog) {
            catalog_bytes+=face.id.size()+face.name.size();
            if (face.id.size()>128 || face.name.size()>128 || catalog_bytes>4096)
                return std::unexpected("capability_result_too_large");
        }
        if (operation==Op::WatchFacesList) {
            WatchFaceFacts facts{shell_->current_watch_face_id(),{}}; for (const auto &face:catalog) facts.faces.emplace_back(face.id,face.name);
            return AssistantOwnerWork{.complete=[facts=std::move(facts)](Result) -> Result {return succeeded(facts);}};
        }
        const auto id=std::get<WatchFaceId>(request.arguments).value;
        if (std::ranges::none_of(catalog,[&](const auto &face){return face.id==id;})) return std::unexpected("unknown_watch_face");
        auto version=std::make_shared<uint64_t>(0);
        auto observe=[this,version,id]() -> Result {
            const auto state=shell_->observe_watch_face_selection(*version);
            if (!state) return uncertain("watch_face_request_retired");
            switch (state->state) {
            case WatchFacePreference::State::Pending: return accepted();
            case WatchFacePreference::State::Failed: return AssistantOwnerResult{AssistantOutcome::Failed,NoArguments{},"watch_face_save_failed"};
            case WatchFacePreference::State::Uncertain: return uncertain("watch_face_save_not_verified");
            case WatchFacePreference::State::Succeeded:
                return shell_->current_watch_face_id()==id ? Result(succeeded(WatchFaceFacts{id,{}})) : Result(accepted());
            }
            return uncertain("watch_face_not_observed");
        };
        return AssistantOwnerWork{.complete=[this,id,version,observe](Result) -> Result {
            auto submitted=shell_->request_watch_face_id(id); if (!submitted) return std::unexpected(submitted.error());
            *version=*submitted; return observe();
        },.observe=observe};
    }
    case Op::CardsGet: case Op::CardsSet: {
        if (!cards_) return std::unexpected("cards_unavailable");
        if (operation==Op::CardsGet) return AssistantOwnerWork{.complete=[this](Result) -> Result {
            auto configuration=card_configuration();auto available=cards_->available_cards();
            if (available.size()>64 || configuration.left.size()+configuration.right.size()>64) return std::unexpected("capability_result_too_large");
            size_t bytes=0;for(const auto &key:available)bytes+=key.app_id.size()+key.card_id.size();
            if (bytes>4096) return std::unexpected("capability_result_too_large");
            return succeeded(CardsFacts{std::move(configuration),std::move(available)});
        }};
        const auto configuration=std::get<CardConfiguration>(request.arguments);
        if (!cards_->validate_configuration(configuration)) return std::unexpected("invalid_card_configuration");
        auto id=std::make_shared<uint64_t>(0);
        auto observe=[this,id]() -> Result {
            auto state=observe_cards_configuration(*id);
            if (!state) return uncertain("card_request_retired");
            switch (state->state) {
            case CardPersistenceState::Running: return accepted();
            case CardPersistenceState::Succeeded: return succeeded();
            case CardPersistenceState::Failed: return AssistantOwnerResult{AssistantOutcome::Failed,NoArguments{},"card_save_failed"};
            case CardPersistenceState::Uncertain: return uncertain("card_save_not_verified");
            }
            return uncertain("card_state_unavailable");
        };
        return AssistantOwnerWork{.complete=[this,configuration,id,observe](Result) -> Result {
            auto submitted=request_cards_configuration(configuration);if (!submitted)return std::unexpected(submitted.error());
            *id=*submitted;return observe();
        },.observe=observe};
    }
    case Op::SystemRestart: {
        if (!esp_brookesia::hal::acquire_first_interface<esp_brookesia::hal::system::GeneralIface>()) return std::unexpected("restart_unavailable");
        return AssistantOwnerWork{.submit=[]() -> Result {
            auto owner=esp_brookesia::hal::acquire_first_interface<esp_brookesia::hal::system::GeneralIface>();
            if (!owner || !owner->restart()) return uncertain("restart_not_acknowledged");
            return {AssistantOwnerResult{AssistantOutcome::Uncertain,NoArguments{},"restart_requested_completion_requires_new_boot"}};
        }};
    }
    case Op::InvocationResult: break;
    }
    return std::unexpected("unsupported_operation");
}
}
