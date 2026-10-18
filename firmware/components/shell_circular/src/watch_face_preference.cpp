#include "espocket/watch_face_preference.hpp"
#include <map>
#include <mutex>

namespace espocket {
struct WatchFacePreference::Impl : std::enable_shared_from_this<Impl> {
    Save save;
    mutable std::mutex mutex;
    uint64_t next = 0, in_flight = 0, desired = 0;
    std::map<uint64_t, Snapshot> requests;
    explicit Impl(Save port) : save(std::move(port)) {}
    void pump() {
        Snapshot job;
        {
            std::lock_guard lock(mutex);
            if (in_flight || !desired) return;
            auto &latest = requests.at(desired);
            if (latest.state != State::Pending) return;
            job = latest; in_flight = job.version;
        }
        const auto self = shared_from_this();
        auto done = [self, version = job.version](Result result) {
            {
                std::lock_guard lock(self->mutex);
                if (self->in_flight != version) return;
                self->in_flight = 0;
                auto &entry = self->requests.at(version);
                entry.state = version != self->desired ? State::Uncertain : result ? State::Succeeded : State::Uncertain;
                entry.detail = version != self->desired ? "superseded_by_newer_selection" : result ? "" : result.error();
            }
            // Owner sequence survives Session End and Shell destruction. A
            // newer UI selection always persists after an older in-flight save.
            self->pump();
        };
        if (!save || !save(job.id, done)) done(std::unexpected("storage_submission_failed"));
    }
};
WatchFacePreference::WatchFacePreference(Save save) {
    // There is one physical preference key. Reopening the Shell attaches to
    // its still-running Owner sequence; it must not create a competing writer.
    static std::mutex lifetime_mutex;
    static std::weak_ptr<Impl> live_owner;
    std::lock_guard lock(lifetime_mutex);
    impl_=live_owner.lock();
    if (!impl_) { impl_=std::make_shared<Impl>(std::move(save)); live_owner=impl_; }
}
std::expected<uint64_t, std::string> WatchFacePreference::request(std::string id) {
    uint64_t version;
    {
        std::lock_guard lock(impl_->mutex);
        if (impl_->requests.size() == 8) {
            auto removable = impl_->requests.begin();
            while (removable != impl_->requests.end() && (removable->first == impl_->in_flight || removable->first == impl_->desired)) ++removable;
            if (removable == impl_->requests.end()) return std::unexpected("busy");
            impl_->requests.erase(removable);
        }
        if (impl_->desired && impl_->desired != impl_->in_flight) {
            auto &previous = impl_->requests.at(impl_->desired);
            if (previous.state == State::Pending) { previous.state = State::Uncertain; previous.detail = "superseded_before_save"; }
        }
        version = ++impl_->next; impl_->desired = version;
        impl_->requests.emplace(version, Snapshot{version, std::move(id), State::Pending, {}});
    }
    impl_->pump(); return version;
}
std::optional<WatchFacePreference::Snapshot> WatchFacePreference::observe(uint64_t version) const {
    std::lock_guard lock(impl_->mutex);
    const auto entry = impl_->requests.find(version);
    return entry == impl_->requests.end() ? std::nullopt : std::optional(entry->second);
}
std::optional<WatchFacePreference::Snapshot> WatchFacePreference::latest() const {
    std::lock_guard lock(impl_->mutex);
    if (!impl_->desired) return {};
    return impl_->requests.at(impl_->desired);
}
}
