#include "espocket/assistant_transcript.hpp"
#include <boost/json.hpp>
namespace espocket {
namespace {
bool speaker_allowed(std::string_view value) { return value == "User" || value == "Agent" || value == "System"; }
boost::json::array encode_session(const AssistantTranscript::Session &session) {
    boost::json::array messages;
    for (const auto &message : session)
        messages.emplace_back(boost::json::object{{"speaker",message.speaker},{"text",message.text}});
    return messages;
}
size_t bytes(const AssistantTranscript::Session &session) {
    size_t value = 0;
    for (const auto &message : session) value += message.text.size();
    return value;
}
}
void AssistantTranscript::begin()
{
    // An empty abandoned interaction need not consume an archive slot.
    if (!sessions_.empty() && sessions_.back().empty()) sessions_.pop_back();
    sessions_.emplace_back();
    while (sessions_.size() > MAX_SESSIONS) sessions_.pop_front();
    active_ = true;
}
bool AssistantTranscript::append(std::string_view speaker, std::string_view text)
{
    if (!active_ || !speaker_allowed(speaker) || text.empty() || text.size() > MAX_TEXT_BYTES ||
        text.find('\0') != text.npos) return false;
    auto &session = sessions_.back();
    while (!session.empty() && (session.size() >= MAX_MESSAGES || bytes(session) + text.size() > MAX_SESSION_BYTES))
        session.pop_front();
    session.push_back({std::string(speaker), std::string(text)});
    constexpr auto per_session_storage = (MAX_STORAGE_BYTES - 512) / MAX_SESSIONS;
    while (!session.empty() && boost::json::serialize(encode_session(session)).size() > per_session_storage)
        session.pop_front();
    return !session.empty();
}
std::string AssistantTranscript::encode() const
{
    boost::json::array sessions;
    for (const auto &session : sessions_) sessions.emplace_back(encode_session(session));
    return boost::json::serialize(boost::json::object{{"version",1},{"sessions",std::move(sessions)}});
}
std::expected<void, std::string> AssistantTranscript::restore(std::string_view json)
{
    if (json.size() > MAX_STORAGE_BYTES) return std::unexpected("history_too_large");
    boost::system::error_code error;
    auto value = boost::json::parse(json, error);
    if (error || !value.is_object()) return std::unexpected("invalid_history");
    const auto &object = value.as_object();
    const auto *version = object.if_contains("version"), *sessions = object.if_contains("sessions");
    if (object.size() != 2 || !version || !version->is_int64() || version->as_int64() != 1 ||
        !sessions || !sessions->is_array() || sessions->as_array().size() > MAX_SESSIONS)
        return std::unexpected("invalid_history");
    std::deque<Session> decoded;
    for (const auto &session : sessions->as_array()) {
        if (!session.is_array() || session.as_array().size() > MAX_MESSAGES) return std::unexpected("invalid_history");
        Session messages;
        for (const auto &message : session.as_array()) {
            if (!message.is_object() || message.as_object().size() != 2) return std::unexpected("invalid_history");
            const auto *speaker = message.as_object().if_contains("speaker"), *text = message.as_object().if_contains("text");
            if (!speaker || !speaker->is_string() || !speaker_allowed(speaker->as_string()) || !text || !text->is_string() ||
                text->as_string().size() > MAX_TEXT_BYTES || text->as_string().find('\0') != boost::json::string::npos)
                return std::unexpected("invalid_history");
            messages.push_back({std::string(speaker->as_string()),std::string(text->as_string())});
        }
        if (bytes(messages) > MAX_SESSION_BYTES) return std::unexpected("invalid_history");
        decoded.push_back(std::move(messages));
    }
    sessions_ = std::move(decoded);
    active_ = false; // Restoring text cannot restore any active interaction.
    return {};
}
}
