#pragma once
#include <functional>
#include <mutex>
namespace espocket {
// Trusted Provider registration lifetime, never parsed from model arguments.
// The claim callback is bounded state transfer only; no Service I/O or GUI wait.
class AssistantDeliveryLease {
public:
    bool valid() const { std::lock_guard lock(mutex_); return active_; }
    bool claim(const std::function<void()> &transfer) {
        std::lock_guard lock(mutex_); if (!active_) return false; transfer(); return true;
    }
    void revoke() { std::lock_guard lock(mutex_); active_=false; }
private:
    mutable std::mutex mutex_;
    bool active_=true;
};
}
