#include "assistant_owner_work.hpp"
namespace espocket {
std::string encode_assistant_result(AssistantOperation operation, const AssistantOwnerResult &result) {
    // Owner facts are bounded again at the only JSON output seam. This guards
    // future Owners as well as today's catalog-specific admission limits.
    size_t bytes=result.reason.size(),entries=0;
    const auto text=[&](const auto &value){bytes+=value.size();};
    std::visit([&](const auto &value){
        using T=std::decay_t<decltype(value)>;
        if constexpr(std::is_same_v<T,DeviceFacts>){text(value.name);text(value.firmware_version);}
        else if constexpr(std::is_same_v<T,NameFacts>)text(value.name);
        else if constexpr(std::is_same_v<T,TimeZoneFacts>)text(value.timezone);
        else if constexpr(std::is_same_v<T,PreferencesFacts>){text(value.active_theme);text(value.active_language);if(value.stored_theme)text(*value.stored_theme);if(value.stored_language)text(*value.stored_language);entries=value.languages.size();for(const auto &id:value.languages)text(id);}
        else if constexpr(std::is_same_v<T,AppsFacts>){entries=value.apps.size();for(const auto &app:value.apps){text(app.manifest_id);text(app.name);}}
        else if constexpr(std::is_same_v<T,NavigationFacts>){text(value.surface);text(value.foreground_app_id);text(value.page_id);}
        else if constexpr(std::is_same_v<T,ArrivalFacts>)text(value.target);
        else if constexpr(std::is_same_v<T,WatchFaceFacts>){text(value.current_id);entries=value.faces.size();for(const auto &[id,name]:value.faces){text(id);text(name);}}
        else if constexpr(std::is_same_v<T,CardsFacts>)for(const auto *side:{&value.configuration.left,&value.configuration.right,&value.available}){entries+=side->size();for(const auto &key:*side){text(key.app_id);text(key.card_id);}}
    },result.facts);
    const auto oversized=[&]{return capability_result(operation,"Uncertain",{{"reason","capability_result_too_large"}});};
    if(bytes>8192 || entries>128)return oversized();
    boost::json::object facts;
    std::visit([&](const auto &value) {
        using T = std::decay_t<decltype(value)>;
        if constexpr (std::is_same_v<T, DeviceFacts>) {
            facts = {{"sampled_at_ms", value.sampled_at_ms}, {"display_on", value.display_on},
                {"screen_timeout_seconds", value.timeout_seconds}, {"device_name", value.name}, {"firmware_version", value.firmware_version}};
            boost::json::object battery;
            if (value.battery_present) battery["is_present"] = *value.battery_present;
            if (value.battery_percent) battery["percentage"] = *value.battery_percent;
            if (value.battery_low) battery["is_low"] = *value.battery_low;
            if (value.battery_critical) battery["is_critical"] = *value.battery_critical;
            facts["battery"] = battery.empty() ? boost::json::value(nullptr) : boost::json::value(std::move(battery));
            facts["network_ready"] = value.network_ready ? boost::json::value(*value.network_ready) : boost::json::value(nullptr);
            facts["internet_ready"] = value.internet_ready ? boost::json::value(*value.internet_ready) : boost::json::value(nullptr);
        } else if constexpr (std::is_same_v<T, BrightnessFacts>) facts["percent"] = value.percent;
        else if constexpr (std::is_same_v<T, AudioFacts>) facts = {{"volume_percent", value.volume_percent}, {"muted", value.muted}, {"scope", "playback"}};
        else if constexpr (std::is_same_v<T, PlaybackStopFacts>) facts = {{"scope","url_file_playback"},{"request_acknowledged",true},{"decoder_affected",false}};
        else if constexpr (std::is_same_v<T, DisplayFacts>) facts["display_on"] = value.display_on;
        else if constexpr (std::is_same_v<T, TimeoutFacts>) facts = {{"seconds", value.seconds}, {"saved", true}};
        else if constexpr (std::is_same_v<T, NameFacts>) facts = {{"name", value.name}, {"scope", "local"}, {"saved", true}};
        else if constexpr (std::is_same_v<T, TimeZoneFacts>) facts["timezone"] = value.timezone;
        else if constexpr (std::is_same_v<T, PreferencesFacts>) {
            facts = {{"active_theme", value.active_theme}, {"active_language", value.active_language},
                {"stored_theme", value.stored_theme ? boost::json::value(*value.stored_theme) : boost::json::value(nullptr)},
                {"stored_language", value.stored_language ? boost::json::value(*value.stored_language) : boost::json::value(nullptr)},
                {"restart_required", (value.stored_theme && *value.stored_theme != value.active_theme) || (value.stored_language && *value.stored_language != value.active_language)},
                {"themes", boost::json::array{"dark", "light"}}};
            boost::json::array languages; for (const auto &id : value.languages) languages.emplace_back(id); facts["languages"] = std::move(languages);
        } else if constexpr (std::is_same_v<T, AppsFacts>) {
            boost::json::array apps; for (const auto &app : value.apps) apps.emplace_back(boost::json::object{{"manifest_id", app.manifest_id}, {"name", app.name}, {"runtime", app.runtime}});
            facts["apps"] = std::move(apps);
        } else if constexpr (std::is_same_v<T, NavigationFacts>) facts = {{"surface", value.surface}, {"foreground_app_id", value.foreground_app_id}, {"page_id", value.page_id}, {"can_back", value.can_back}};
        else if constexpr (std::is_same_v<T, ArrivalFacts>) {
            facts["arrived"] = value.arrived;
            if (!value.target.empty()) facts[operation == AssistantOperation::SettingsOpenPage ? "page_id" : "manifest_id"] = value.target;
        } else if constexpr (std::is_same_v<T, WatchFaceFacts>) {
            boost::json::array faces; for (const auto &[id,name] : value.faces) faces.emplace_back(boost::json::object{{"id",id},{"name",name}});
            facts = {{"current_id", value.current_id}, {"faces", std::move(faces)}};
        } else if constexpr (std::is_same_v<T, CardsFacts>) {
            for (const auto &[name,side] : {std::pair{"left", &value.configuration.left}, std::pair{"right", &value.configuration.right}}) {
                boost::json::array entries; for (const auto &key : *side) entries.emplace_back(boost::json::object{{"app_id",key.app_id},{"card_id",key.card_id}}); facts[name] = std::move(entries);
            }
            boost::json::array available; for (const auto &key : value.available) available.emplace_back(boost::json::object{{"app_id",key.app_id},{"card_id",key.card_id}}); facts["available"] = std::move(available);
        }
    }, result.facts);
    if (!result.reason.empty()) facts["reason"] = result.reason;
    const char *status = "Uncertain";
    switch (result.status) {
    case AssistantOutcome::Accepted: status = "Accepted"; break;
    case AssistantOutcome::Succeeded: status = "Succeeded"; break;
    case AssistantOutcome::Failed: status = "Failed"; break;
    case AssistantOutcome::Cancelled: status = "Cancelled"; break;
    case AssistantOutcome::Uncertain: break;
    }
    auto encoded=capability_result(operation, status, std::move(facts));
    return encoded.size()>16384 ? oversized() : encoded;
}
}
