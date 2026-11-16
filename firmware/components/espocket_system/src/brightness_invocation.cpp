#include "espocket/brightness_invocation.hpp"
#include <cmath>
#include <limits>

namespace espocket {
using semantic::ResultStatus;
BrightnessInvocation::BrightnessInvocation(semantic::Brightness &owner, Clock clock)
    : owner_(owner), owner_handle_(owner.handle()), clock_(std::move(clock)) {}
BrightnessInvocation::Scope BrightnessInvocation::open_interaction()
{
    std::lock_guard lock(mutex_);
    if (current_) current_->active = false;
    for (auto &entry : entries_) {
        if (!entry) continue;
        if (entry->value.progress == Progress::Running || entry->executing) {
            if (entry->value.progress != Progress::Running)
                finish(*entry, ResultStatus::Cancelled, "interaction_invalidated");
        } else entry.reset();
    }
    current_ = std::make_shared<ScopeState>();
    return Scope(current_);
}
void BrightnessInvocation::revoke(const Scope &scope)
{
    std::lock_guard lock(mutex_);
    if (!scope.state_) return;
    scope.state_->active = false;
    for (auto &entry : entries_) {
        if (entry && entry->scope == scope.state_ &&
            entry->value.progress != Progress::Complete && entry->value.progress != Progress::Running)
            finish(*entry, ResultStatus::Cancelled, "interaction_invalidated");
    }
}
BrightnessInvocation::Entry *BrightnessInvocation::find(uint64_t id)
{
    for (auto &entry : entries_) if (entry && entry->value.id == id) return &*entry;
    return nullptr;
}
const BrightnessInvocation::Entry *BrightnessInvocation::find(uint64_t id) const
{
    for (const auto &entry : entries_) if (entry && entry->value.id == id) return &*entry;
    return nullptr;
}
bool BrightnessInvocation::valid(const Entry &entry) const
{
    return entry.scope && entry.scope->active && owner_handle_.valid() &&
        clock_() < entry.value.deadline_ms && (!entry.lease || entry.lease->valid());
}
void BrightnessInvocation::finish(Entry &entry, ResultStatus status, const char *reason)
{
    entry.value.progress = Progress::Complete;
    entry.value.result = semantic::BrightnessResult{status, {}, {}, reason};
}
std::expected<BrightnessInvocation::Snapshot, std::string> BrightnessInvocation::prepare(
    const Scope &scope, std::string_view call_id, double percent, std::shared_ptr<AssistantDeliveryLease> lease)
{
    std::lock_guard lock(mutex_);
    if (!scope.state_ || scope.state_ != current_ || !scope.state_->active)
        return std::unexpected("invalid_interaction");
    if (call_id.empty() || call_id.size() > MAX_CALL_ID_BYTES || call_id.find('\0') != call_id.npos)
        return std::unexpected("invalid_call_id");
    if (!std::isfinite(percent) || percent < 0 || percent > 100)
        return std::unexpected("invalid_arguments");
    for (const auto &entry : entries_) {
        if (entry && entry->scope == scope.state_ && entry->call_id == call_id) {
            if (entry->value.requested_percent != percent) return std::unexpected("request_conflict");
            return entry->value; // Even an expired/completed duplicate is never a new action.
        }
    }
    if (!owner_handle_.valid()) return std::unexpected("owner_invalidated");
    // First product slice uses the existing QS safety floor. Values below it
    // remain manual-only until a separate dark-screen recovery policy exists.
    if (percent < 10) return std::unexpected("manual_only_range");
    auto slot = entries_.end();
    for (auto it = entries_.begin(); it != entries_.end(); ++it) if (!*it) { slot = it; break; }
    if (slot == entries_.end() || next_id_ == std::numeric_limits<uint64_t>::max())
        return std::unexpected("busy");
    const auto now = clock_();
    if (now > std::numeric_limits<uint64_t>::max() - CONFIRMATION_MS)
        return std::unexpected("unavailable");
    Snapshot value{++next_id_, Progress::WaitingConfirmation, percent, now + CONFIRMATION_MS, {}};
    *slot = Entry{value, scope.state_, std::string(call_id), 0, false, std::move(lease)};
    return value;
}
bool BrightnessInvocation::bind_dialog(uint64_t id, uint64_t dialog_id)
{
    std::lock_guard lock(mutex_);
    auto *entry = find(id);
    if (!entry || !valid(*entry) || dialog_id == 0 || entry->dialog_id != 0 ||
        entry->value.progress != Progress::WaitingConfirmation) return false;
    entry->dialog_id = dialog_id;
    return true;
}
bool BrightnessInvocation::confirm(uint64_t id, uint64_t dialog_id, bool accepted)
{
    std::lock_guard lock(mutex_);
    auto *entry = find(id);
    if (!entry || !dialog_id || entry->dialog_id != dialog_id ||
        entry->value.progress != Progress::WaitingConfirmation) return false;
    if (!valid(*entry)) { finish(*entry, ResultStatus::NotExecuted, "confirmation_expired"); return false; }
    if (!accepted) { finish(*entry, ResultStatus::NotExecuted, "confirmation_rejected"); return false; }
    entry->value.progress = Progress::Ready;
    return true;
}
bool BrightnessInvocation::cancel(uint64_t id)
{
    std::lock_guard lock(mutex_);
    auto *entry = find(id);
    if (!entry || entry->value.progress == Progress::Running || entry->value.progress == Progress::Complete)
        return false;
    finish(*entry, ResultStatus::Cancelled, "cancelled_before_submission");
    return true;
}
void BrightnessInvocation::expire()
{
    std::lock_guard lock(mutex_);
    for (auto &entry : entries_) {
        if (entry && entry->value.progress != Progress::Running && entry->value.progress != Progress::Complete &&
            !valid(*entry)) finish(*entry, ResultStatus::NotExecuted,
                owner_handle_.valid() ? "expired" : "owner_invalidated");
    }
}
std::optional<BrightnessInvocation::Snapshot> BrightnessInvocation::snapshot(uint64_t id) const
{
    std::lock_guard lock(mutex_);
    const auto *entry = find(id);
    if (!entry) return {};
    return entry->value;
}
bool BrightnessInvocation::verify(uint64_t id)
{
    std::lock_guard lock(mutex_);
    const auto *entry = find(id);
    return entry && entry->executing && valid(*entry) && (entry->value.progress == Progress::Ready || entry->value.progress == Progress::Running);
}
bool BrightnessInvocation::claim(uint64_t id)
{
    std::lock_guard lock(mutex_);
    auto *entry = find(id);
    if (!entry || !entry->executing || entry->value.progress != Progress::Ready) return false;
    if (!valid(*entry)) { finish(*entry, ResultStatus::NotExecuted, "expired_or_invalidated"); return false; }
    // Irreversible transfer to the selected Owner adapter. Revoke/cancel and
    // this transition share this mutex. No consent wait or service IO holds it.
    if (entry->lease && !entry->lease->claim([&]{entry->value.progress=Progress::Running;})) {
        finish(*entry, ResultStatus::Cancelled, "provider_retired"); return false;
    }
    entry->value.progress = Progress::Running;
    return true;
}
bool BrightnessInvocation::execute(uint64_t id)
{
    double percent;
    {
        std::lock_guard lock(mutex_);
        auto *entry = find(id);
        if (!entry || entry->executing || entry->value.progress != Progress::Ready) return false;
        if (!valid(*entry)) { finish(*entry, ResultStatus::NotExecuted, "expired_or_invalidated"); return false; }
        entry->executing = true;
        percent = entry->value.requested_percent;
    }
    auto result = owner_.set_assistant(percent, [this, id] { return verify(id); },
        [this, id] { return claim(id); });
    std::lock_guard lock(mutex_);
    auto *entry = find(id); // Executing entries cannot be reclaimed by a new interaction.
    if (!entry) return false;
    entry->executing = false;
    if (entry->value.progress==Progress::Ready && entry->lease && !entry->lease->valid()) {
        finish(*entry,ResultStatus::Cancelled,"provider_retired");
    }
    if (entry->value.progress != Progress::Complete) {
        entry->value.result = std::move(result);
        entry->value.progress = Progress::Complete;
    }
    return true;
}
} // namespace espocket
