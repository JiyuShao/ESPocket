#include "espocket/mouse_endpoint.hpp"
#include "sdkconfig.h"
#if CONFIG_BROOKESIA_HAL_ADAPTOR_ENABLE_BLE_DEVICE
#include <algorithm>
#include <stdexcept>
#include <chrono>
#include <condition_variable>
#include <deque>
#include <mutex>
#include <thread>
#include "brookesia/hal_adaptor/bluetooth/ble/mouse.hpp"
#include "esp_pthread.h"
#include "esp_heap_caps.h"

namespace espocket::hid {
namespace {
namespace hal = esp_brookesia::hal;
using Mouse = hal::bluetooth::ble::MouseIface;
class BoardEndpoint final : public Endpoint {
public:
    ~BoardEndpoint() override { stop(); if (thread_.joinable()) thread_.join(); }
    std::expected<void,Error> start(const std::string &preferred_peer = {}) override
    {
        std::lock_guard lock(mutex_);
        if (thread_.joinable()) {
            if (!finished_) return {};
            // finished_ is published under this mutex as the worker's final action.
            // Reap that completed worker so failed open can actually be retried.
            thread_.join();
        }
        stopping_ = paused_ = opened_ = false; target_transition_failed_ = false;
        selected_ = preferred_peer; finished_ = false; commands_.clear(); snapshot_ = {};
        snapshot_.phase = Phase::starting;
        auto previous = esp_pthread_get_default_config(); esp_pthread_get_cfg(&previous);
        auto config = esp_pthread_get_default_config();
        config.stack_size = 6144; config.prio = 3; config.thread_name = "hid-owner";
        // BLE initialization and bond management can write NVS with caches off.
        // This Owner must keep its call stack in internal, cache-safe RAM.
        config.stack_alloc_caps = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
        if (esp_pthread_set_cfg(&config) != ESP_OK) {
            snapshot_.phase = Phase::failed; snapshot_.error = Error::io; finished_ = true;
            return std::unexpected(Error::io);
        }
        try { thread_ = std::thread([this] { run(); }); }
        catch (const std::exception &) { esp_pthread_set_cfg(&previous); snapshot_.phase = Phase::failed; return std::unexpected(Error::io); }
        esp_pthread_set_cfg(&previous);
        return {};
    }
    std::expected<void,Error> stop() override
    {
        std::unique_lock lock(mutex_);
        paused_ = stopping_ = true; snapshot_.ready = false; commands_.clear(); wake_.notify_all();
        if (!thread_.joinable()) {
            if (handle_) {
                if (!handle_->close()) return std::unexpected(Error::io);
                handle_.reset();
            }
            return {};
        }
        if (!settled_.wait_for(lock,std::chrono::milliseconds(1500),[this]{return finished_;})) return std::unexpected(Error::busy);
        const bool ok = !handle_;
        lock.unlock(); thread_.join();
        return ok ? std::expected<void,Error>{} : std::unexpected(Error::io);
    }
    std::expected<void,Error> pause(PausePolicy policy) override
    {
        clear_buttons();
        std::lock_guard lock(mutex_);
        paused_ = true; snapshot_.ready = false;
        if (policy == PausePolicy::disconnect) { commands_.clear(); return enqueue_locked({Operation::disconnect,{}}); }
        return {};
    }
    std::expected<void,Error> resume() override
    {
        std::lock_guard lock(mutex_);
        if (stopping_ || !thread_.joinable()) return std::unexpected(Error::not_started);
        paused_ = false;
        return enqueue_locked({Operation::reconnect,selected_});
    }
    Snapshot snapshot() const override
    {
        std::lock_guard lock(mutex_);
        auto value = snapshot_;
        if (stopping_ && !finished_) value.phase = Phase::stopping;
        if (paused_ && !stopping_) { value.phase = Phase::paused; value.ready = false; }
        return value;
    }
    std::expected<void,Error> send(const MouseReport &report,uint64_t session) override
    {
        std::lock_guard lock(mutex_);
        if (stopping_ || !opened_ || !handle_) return std::unexpected(Error::not_started);
        if (paused_) return std::unexpected(Error::paused);
        if (!snapshot_.ready) return std::unexpected(Error::not_ready);
        const auto status = handle_->status();
        if (!session || session != status.session) return std::unexpected(Error::stale_session);
        if (!status.ready()) return std::unexpected(Error::not_ready);
        if (!handle_->send(session,encode_mouse_report(report))) { handle_->release(); return std::unexpected(Error::io); }
        return {};
    }
    ReleaseResult clear_buttons() override
    {
        std::lock_guard lock(mutex_);
        if (stopping_) return ReleaseResult::not_ready;
        if (!opened_ || !handle_) return ReleaseResult::disconnected;
        auto status = handle_->status();
        const bool sent = handle_->release();
        if (!status.connected) return ReleaseResult::disconnected;
        if (!status.ready()) return ReleaseResult::not_ready;
        return sent ? ReleaseResult::queued : ReleaseResult::failed;
    }
    std::expected<void,Error> pair() override { clear_buttons(); return enqueue({Operation::pair,{}}); }
    std::expected<void,Error> select_peer(const std::string &identity) override
    {
        clear_buttons();
        std::lock_guard lock(mutex_);
        const auto found = std::find_if(snapshot_.peers.begin(),snapshot_.peers.end(),[&](const auto &p){return p.identity==identity;});
        if (found == snapshot_.peers.end()) return std::unexpected(Error::unavailable);
        auto result = enqueue_locked({Operation::select,identity});
        if (result) { selected_ = identity; target_transition_failed_ = false; }
        return result;
    }
    std::expected<void,Error> forget(const std::string &identity) override { clear_buttons(); return enqueue({Operation::forget,identity}); }
private:
    enum class Operation { pair, select, forget, disconnect, reconnect };
    struct Command { Operation operation; std::string identity; };
    std::expected<void,Error> enqueue(Command command) { std::lock_guard lock(mutex_); return enqueue_locked(std::move(command)); }
    std::expected<void,Error> enqueue_locked(Command command)
    {
        if (stopping_ || !thread_.joinable()) return std::unexpected(Error::not_started);
        if (commands_.size() >= 4) return std::unexpected(Error::busy);
        if (command.operation == Operation::reconnect) target_transition_failed_ = false;
        snapshot_.ready = false; commands_.push_back(std::move(command)); wake_.notify_all(); return {};
    }
    bool wait_disconnected()
    {
        for (int i=0; i<50; ++i) {
            if (!handle_->status().connected) return true;
            std::unique_lock lock(mutex_);
            if (stopping_) return false;
            wake_.wait_for(lock,std::chrono::milliseconds(10));
        }
        return false;
    }
    void publish()
    {
        const auto state = handle_->status();
        const auto peers = handle_->peers();
        std::lock_guard lock(mutex_);
        if (stopping_) return;
        snapshot_.session = state.session; snapshot_.connected = state.connected;
        snapshot_.ready = state.ready() && !paused_ && commands_.empty() && !target_transition_failed_;
        snapshot_.peer = state.peer_identity.empty() ? std::nullopt : std::optional<Peer>{{state.peer_identity}};
        snapshot_.peers.clear(); for (const auto &p : peers) snapshot_.peers.push_back({p.identity});
        snapshot_.phase = snapshot_.ready ? Phase::ready : state.connected ? Phase::connected :
                          state.pairing ? Phase::pairing : state.advertising ? Phase::advertising : Phase::idle;
    }
    void run() noexcept
    {
        bool ok = false;
        try {
            // A prior failed close retains its owning handle until this retry.
            if (handle_ && !handle_->close()) throw std::runtime_error("HID close retry failed");
            handle_.reset(); handle_ = hal::acquire_first_interface<Mouse>();
            ok = handle_ && handle_->open();
            { std::lock_guard lock(mutex_); opened_ = ok; if (!ok) snapshot_.error = Error::unavailable; }
            if (ok) {
                const auto peers = handle_->peers();
                bool should_advertise;
                { std::lock_guard lock(mutex_); should_advertise = !stopping_; }
                if (should_advertise && !peers.empty()) handle_->advertise(false,selected_);
                for (;;) {
                    std::unique_lock lock(mutex_);
                    wake_.wait_for(lock,std::chrono::milliseconds(30),[this]{return stopping_ || !commands_.empty();});
                    if (stopping_) break;
                    std::optional<Command> command;
                    if (!commands_.empty()) { command = std::move(commands_.front()); commands_.pop_front(); }
                    lock.unlock();
                    if (command) {
                        bool accepted = true;
                        if (command->operation == Operation::reconnect && handle_->status().connected) {
                            accepted = true;
                        } else {
                            handle_->release();
                            accepted = handle_->disconnect() && wait_disconnected();
                            if (accepted) {
                                switch (command->operation) {
                                case Operation::pair: accepted = handle_->advertise(true,{}); break;
                                case Operation::select: accepted = handle_->advertise(false,command->identity); break;
                                case Operation::forget:
                                    accepted = handle_->forget(command->identity);
                                    if (accepted) { std::lock_guard selection_lock(mutex_); if (selected_ == command->identity) selected_.clear(); }
                                    break;
                                case Operation::reconnect: if (!handle_->peers().empty()) accepted = handle_->advertise(false,command->identity); break;
                                case Operation::disconnect: break;
                                }
                            }
                        }
                        std::lock_guard result_lock(mutex_);
                        if (command->operation == Operation::select || command->operation == Operation::reconnect)
                            target_transition_failed_ = !accepted;
                        snapshot_.error = accepted ? std::optional<Error>{} : Error::io;
                    }
                    publish();
                }
                handle_->release();
                ok = handle_->close();
                if (ok) handle_.reset();
            } else if (handle_) {
                // open() rolls back its own partially initialized resources.
                handle_.reset();
            }
        } catch (const std::exception &) {
            ok = false;
            if (handle_) { handle_->release(); if (handle_->close()) handle_.reset(); }
        }
        std::lock_guard lock(mutex_);
        opened_ = false; snapshot_.ready = snapshot_.connected = false;
        snapshot_.phase = ok ? Phase::idle : Phase::failed;
        snapshot_.error = ok ? std::optional<Error>{} : Error::io;
        finished_ = true; settled_.notify_all();
    }
    mutable std::mutex mutex_;
    std::condition_variable wake_, settled_;
    std::thread thread_;
    hal::InterfaceHandle<Mouse> handle_;
    Snapshot snapshot_;
    bool target_transition_failed_ = false;
    std::deque<Command> commands_;
    std::string selected_;
    bool stopping_ = false, paused_ = false, opened_ = false, finished_ = true;
};
}
std::shared_ptr<Endpoint> create_board_endpoint() { return std::make_shared<BoardEndpoint>(); }
}
#else
namespace espocket::hid {
std::shared_ptr<Endpoint> create_board_endpoint() { return std::make_shared<UnavailableEndpoint>(); }
}
#endif
