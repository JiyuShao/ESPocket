#pragma once
#include <deque>
#include <expected>
#include <string>
#include <string_view>
#include <vector>
namespace espocket {
// Bounded text projection of the existing Provider conversation. It stores no
// tool handles, grant, confirmation, connection token or live Provider session.
class AssistantTranscript {
public:
    struct Message { std::string speaker; std::string text; };
    using Session = std::deque<Message>;
    static constexpr size_t MAX_SESSIONS = 10, MAX_MESSAGES = 24,
        MAX_TEXT_BYTES = 512, MAX_SESSION_BYTES = 2048, MAX_STORAGE_BYTES = 32 * 1024;
    void begin();
    void end() { active_ = false; }
    bool active() const { return active_; }
    bool append(std::string_view speaker, std::string_view text);
    const std::deque<Session> &sessions() const { return sessions_; }
    std::string encode() const;
    std::expected<void, std::string> restore(std::string_view json);
private:
    bool active_ = false;
    std::deque<Session> sessions_;
};
}
