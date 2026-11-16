#pragma once
#include "espocket/brightness.hpp"
#include "espocket/assistant_delivery_lease.hpp"
#include <array>
#include <functional>
#include <memory>
#include <mutex>
#include <optional>
#include <string_view>

namespace espocket {
// Product execution policy for the first concrete capability. IDs are local
// associations, never credentials and never accepted from tool arguments.
class BrightnessInvocation {
    struct ScopeState;
public:
    class Scope {
        friend class BrightnessInvocation;
        explicit Scope(std::shared_ptr<ScopeState> state) : state_(std::move(state)) {}
        std::shared_ptr<ScopeState> state_;
    public:
        Scope() = default;
    };
    enum class Progress { WaitingConfirmation, Ready, Running, Complete };
    struct Snapshot {
        uint64_t id = 0;
        Progress progress = Progress::Complete;
        double requested_percent = 0;
        uint64_t deadline_ms = 0;
        std::optional<semantic::BrightnessResult> result;
    };
    using Clock = std::function<uint64_t()>;
    static constexpr size_t MAX_REQUESTS = 16;
    static constexpr size_t MAX_CALL_ID_BYTES = 96;
    static constexpr uint64_t CONFIRMATION_MS = 30'000;
    explicit BrightnessInvocation(semantic::Brightness &owner, Clock clock);
    // Only trusted System/Provider composition receives these opaque scopes.
    // Opening an interaction retires its predecessor, including pending consent.
    Scope open_interaction();
    void revoke(const Scope &scope);
    std::expected<Snapshot, std::string> prepare(const Scope &scope,
        std::string_view call_id, double percent, std::shared_ptr<AssistantDeliveryLease> lease = {});
    bool bind_dialog(uint64_t id, uint64_t dialog_id);
    bool confirm(uint64_t id, uint64_t dialog_id, bool accepted);
    bool cancel(uint64_t id);
    void expire();
    std::optional<Snapshot> snapshot(uint64_t id) const;
    // A worker invokes this; it never waits for a Dialog on the input task.
    // Duplicate work delivery is harmless. The same operation cannot run twice.
    bool execute(uint64_t id);
private:
    struct ScopeState { bool active = true; };
    struct Entry {
        Snapshot value;
        std::shared_ptr<ScopeState> scope;
        std::string call_id;
        uint64_t dialog_id = 0;
        bool executing = false;
        std::shared_ptr<AssistantDeliveryLease> lease;
    };
    Entry *find(uint64_t id);
    const Entry *find(uint64_t id) const;
    bool valid(const Entry &entry) const;
    void finish(Entry &entry, semantic::ResultStatus status, const char *reason);
    bool verify(uint64_t id);
    bool claim(uint64_t id);
    semantic::Brightness &owner_;
    semantic::LifetimeScope::Handle owner_handle_;
    Clock clock_;
    mutable std::mutex mutex_;
    std::array<std::optional<Entry>, MAX_REQUESTS> entries_;
    std::shared_ptr<ScopeState> current_;
    uint64_t next_id_ = 0;
};
} // namespace espocket
