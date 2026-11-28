#include "espocket/card_configuration_store.hpp"
#include "boost/json.hpp"
#include <set>
#include <algorithm>
#include <condition_variable>
#include <chrono>
#include <map>
#include <mutex>
#include <new>
#ifdef ESP_PLATFORM
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#include "esp_log.h"
#include <atomic>
#endif
#else
#include <thread>
#endif

namespace espocket {
std::expected<CardConfiguration, std::string> decode_card_configuration(std::string_view json)
{
    if (json.size() > 16'384) return std::unexpected("invalid_configuration");
    boost::system::error_code error;
    const auto value = boost::json::parse(json, error);
    if (error || !value.is_object()) return std::unexpected("invalid_configuration");
    const auto &object = value.as_object();
    const auto *version = object.if_contains("version");
    if (!version || !version->is_int64() || version->as_int64() != 1) return std::unexpected("unsupported_version");
    if (object.size() != 3) return std::unexpected("invalid_configuration");
    CardConfiguration result;
    std::set<std::pair<std::string, std::string>> seen;
    for (auto [name, side] : {std::pair{"left", &result.left}, std::pair{"right", &result.right}}) {
        const auto *entries = object.if_contains(name);
        if (!entries || !entries->is_array()) return std::unexpected("invalid_configuration");
        for (const auto &item : entries->as_array()) {
            if (!item.is_object() || item.as_object().size() != 2) return std::unexpected("invalid_configuration");
            const auto *app = item.as_object().if_contains("appId");
            const auto *card = item.as_object().if_contains("cardId");
            if (!app || !app->is_string() || app->as_string().empty() ||
                !card || !card->is_string() || card->as_string().empty()) return std::unexpected("invalid_configuration");
            CardKey key{std::string(app->as_string()), std::string(card->as_string())};
            if (!seen.emplace(key.app_id, key.card_id).second) return std::unexpected("duplicate_card");
            side->push_back(std::move(key));
        }
    }
    return result;
}

std::string encode_card_configuration(const CardConfiguration &configuration)
{
    boost::json::object value{{"version", 1}};
    for (auto [name, side] : {std::pair{"left", &configuration.left}, std::pair{"right", &configuration.right}}) {
        boost::json::array entries;
        for (const auto &key : *side) entries.emplace_back(boost::json::object{{"appId", key.app_id}, {"cardId", key.card_id}});
        value[name] = std::move(entries);
    }
    return boost::json::serialize(value);
}

// Worker state deliberately owns no Registry, System, GUI or Assistant pointer.
struct CardStoreState {
    struct Request {
        enum class Stage { Queued, Saving, Stored, Complete } stage = Stage::Queued;
        CardConfiguration configuration;
        uint64_t epoch;
        CardPersistenceResult result;
    };
    std::mutex mutex;
    std::condition_variable ready;
    CardConfigurationStore::Save save;
    std::shared_ptr<CardStoreState> previous;
    std::map<uint64_t, Request> requests;
    CardConfiguration authoritative;
    std::optional<CardConfiguration> repair;
    uint64_t repair_revision = 0, epoch = 0, next_id = 0, active = 0;
    bool worker_started = false, worker_finished = false, closing = false;
    std::string repair_error;
};
namespace {
constexpr size_t MAX_RETAINED_RESULTS = 16;
bool start_card_worker(const std::shared_ptr<CardStoreState> &state);
void require_repair(CardStoreState &state, CardConfiguration configuration)
{
    state.repair = std::move(configuration);
    ++state.repair_revision;
    state.ready.notify_one();
}
void run_card_storage(std::shared_ptr<CardStoreState> state)
{
#if defined(ESP_PLATFORM) && defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    static std::atomic<unsigned> next_resource_worker = 0;
    const auto resource_worker = next_resource_worker.fetch_add(1) + 1;
    unsigned resource_samples = 0;
#endif
    const auto sample_stack = [&](const char *phase, bool terminal = false) {
#if defined(ESP_PLATFORM) && defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
        // Self sampling remains valid even while a retired Store drains.
        if (resource_samples >= (terminal ? 32u : 31u)) return;
        const auto minimum_free = uxTaskGetStackHighWaterMark(nullptr);
        ESP_LOGI("ESPocket.ResourceTest",
                 "STACK worker=card-storage instance=%u sample=%u phase=%s budget_bytes=6144 minimum_free_bytes=%u",
                 resource_worker, ++resource_samples, phase, static_cast<unsigned>(minimum_free));
#else
        (void)phase; (void)terminal;
#endif
    };
    sample_stack("worker_entry");
    // Repairs already committed by a new Registry cannot be rejected merely
    // because an older Store is draining. Chain their actual storage writes.
    auto previous = std::move(state->previous);
    if (previous) {
        std::unique_lock prior_lock(previous->mutex);
        while (!previous->worker_finished) {
            if (!previous->worker_started) (void)start_card_worker(previous);
            previous->ready.wait_for(prior_lock, std::chrono::seconds(1));
        }
        prior_lock.unlock(); previous.reset();
    }
    std::unique_lock lock(state->mutex);
    unsigned repair_failures = 0;
    for (;;) {
        state->ready.wait(lock, [&] {
            return state->closing || state->repair ||
                (state->active && state->requests.at(state->active).stage == CardStoreState::Request::Stage::Queued);
        });
        // A declaration repair takes precedence over any not-yet-started apply.
        // save_current already revoked that apply before enqueueing this snapshot.
        if (state->repair) {
            const auto revision = state->repair_revision;
            const auto json = encode_card_configuration(*state->repair);
            lock.unlock();
            auto saved = state->save(json);
            sample_stack("save_completed");
            lock.lock();
            if (saved) {
                if (revision == state->repair_revision) state->repair.reset();
                state->repair_error.clear();
                repair_failures = 0;
            } else {
                state->repair_error = saved.error();
                // Retain repair debt and storage binding. A transient failure may
                // recover without a live Assistant, Registry, or even System.
                const auto backoff = std::chrono::milliseconds(250u << std::min(repair_failures++, 7u));
                state->ready.wait_for(lock, backoff, [&] {
                    return revision != state->repair_revision;
                });
            }
            continue;
        }
        if (state->active) {
            auto &request = state->requests.at(state->active);
            if (request.stage == CardStoreState::Request::Stage::Queued) {
                const auto id = state->active;
                const auto json = encode_card_configuration(request.configuration);
                request.stage = CardStoreState::Request::Stage::Saving;
                lock.unlock();
                auto saved = state->save(json);
                sample_stack("save_completed");
                lock.lock();
                auto &finished = state->requests.at(id);
                if (finished.stage == CardStoreState::Request::Stage::Complete) {
                    // Invalidated while Storage held the old bytes. Repair was
                    // already queued with the latest real Owner snapshot.
                } else if (saved) {
                    finished.stage = CardStoreState::Request::Stage::Stored;
                } else {
                    finished.stage = CardStoreState::Request::Stage::Complete;
                    finished.result = {CardPersistenceState::Uncertain, saved.error()};
                    require_repair(*state, state->authoritative);
                }
                continue;
            }
        }
        if (state->closing) {
            auto retired_save = std::move(state->save);
            // A moved-from std::function is valid but need not be empty (SBO
            // targets can be copied by the implementation).
            state->save = {};
            state->active = 0;
            state->requests.clear();
            state->authoritative = {};
            lock.unlock();
            // Service release may itself stop a Service. It belongs to this
            // worker, never the serialized Core teardown lane.
            retired_save = {};
            sample_stack("worker_exit", true);
            lock.lock();
            state->repair_error.clear();
            state->worker_finished = true;
            state->ready.notify_all();
            return;
        }
    }
}
bool start_card_worker(const std::shared_ptr<CardStoreState> &state)
{
    if (state->worker_started) return true;
#ifdef ESP_PLATFORM
    auto argument = new (std::nothrow) std::shared_ptr<CardStoreState>(state);
    if (!argument) return false;
    const auto started = xTaskCreate([](void *raw) {
        auto argument = std::unique_ptr<std::shared_ptr<CardStoreState>>(static_cast<std::shared_ptr<CardStoreState> *>(raw));
        auto state = std::move(*argument); argument.reset();
        run_card_storage(std::move(state));
        vTaskDelete(nullptr);
    }, "card-storage", 6144, argument, 2, nullptr);
    if (started != pdPASS) { delete argument; return false; }
#else
    std::thread(run_card_storage, state).detach();
#endif
    state->worker_started = true;
    return true;
}
}
CardConfigurationStore::CardConfigurationStore(CardRegistry &registry, Load load, Save save, CardStoreDrain previous)
    : registry_(registry), load_(std::move(load)), previous_(std::move(previous)), state_(std::make_shared<CardStoreState>())
{
    state_->save = std::move(save);
    state_->previous = previous_.state_;
    state_->authoritative = registry.configuration();
}
CardConfigurationStore::~CardConfigurationStore() { (void)close(); }

bool CardStoreDrain::complete() const
{
    if (!state_) return true;
    std::lock_guard lock(state_->mutex);
    return state_->worker_finished;
}
CardPersistenceResult CardStoreDrain::result() const
{
    if (!state_) return {CardPersistenceState::Succeeded, {}};
    std::lock_guard lock(state_->mutex);
    if (!state_->repair_error.empty()) return {CardPersistenceState::Uncertain, state_->repair_error};
    return {state_->worker_finished ? CardPersistenceState::Succeeded : CardPersistenceState::Running, {}};
}

std::expected<void, std::string> CardStoreDrain::retry() const
{
    if (!state_) return {};
    std::lock_guard lock(state_->mutex);
    if (!state_->worker_finished && !start_card_worker(state_)) return std::unexpected("card_worker_unavailable");
    return {};
}

bool CardConfigurationStore::start_worker()
{
    return start_card_worker(state_);
}

std::expected<void, std::string> CardConfigurationStore::restore()
{
    if (!previous_.complete()) { (void)previous_.retry(); return std::unexpected("card_storage_draining"); }
    if (closed_) return std::unexpected("store_closed");
    { std::lock_guard lock(state_->mutex);
      if (state_->active || state_->repair) return std::unexpected("card_storage_busy"); }
    if (!load_) return std::unexpected("storage_unavailable");
    auto stored = load_();
    if (!stored) return std::unexpected(stored.error());
    if (stored->has_value()) {
        auto configuration = decode_card_configuration(stored->value());
        if (!configuration) return std::unexpected(configuration.error());
        if (!registry_.validate_configuration(*configuration)) return std::unexpected("declaration_unavailable");
        if (!registry_.replace_configuration(std::move(*configuration))) return std::unexpected("configuration_changed");
    }
    std::lock_guard lock(state_->mutex);
    state_->authoritative = registry_.configuration();
    return {};
}

std::expected<uint64_t, std::string> CardConfigurationStore::request_apply(CardConfiguration configuration)
{
    if (closed_) return std::unexpected("store_closed");
    if (!previous_.complete()) { (void)previous_.retry(); return std::unexpected("card_storage_draining"); }
    if (!registry_.validate_configuration(configuration) || encode_card_configuration(configuration).size() > 16'384)
        return std::unexpected("invalid_configuration");
    std::lock_guard lock(state_->mutex);
    if (!state_->save) return std::unexpected("storage_unavailable");
    if (state_->active || state_->repair) return std::unexpected("card_storage_busy");
    if (!start_worker()) return std::unexpected("card_worker_unavailable");
    while (state_->requests.size() >= MAX_RETAINED_RESULTS) state_->requests.erase(state_->requests.begin());
    do { ++state_->next_id; } while (state_->next_id == 0);
    const auto id = state_->next_id;
    state_->requests.emplace(id, CardStoreState::Request{.configuration = std::move(configuration), .epoch = state_->epoch, .result = {}});
    state_->active = id;
    state_->ready.notify_one();
    return id;
}

bool CardConfigurationStore::tick()
{
    if (closed_) return false;
    uint64_t id = 0, epoch = 0;
    CardConfiguration configuration;
    {
        std::lock_guard lock(state_->mutex);
        if (state_->repair && !state_->worker_started && !start_worker()) state_->repair_error = "card_worker_unavailable";
        id = state_->active;
        if (!id) return false;
        auto &request = state_->requests.at(id);
        if (request.stage == CardStoreState::Request::Stage::Complete) { state_->active = 0; return false; }
        if (request.stage != CardStoreState::Request::Stage::Stored) return false;
        configuration = request.configuration;
        epoch = request.epoch;
    }
    // Serialized with declaration update/uninstall. Recheck real declarations
    // before publication, even if no Card was configured when they changed.
    const auto valid = registry_.validate_configuration(configuration);
    const auto published = valid && registry_.replace_configuration(configuration).has_value();
    std::lock_guard lock(state_->mutex);
    auto &request = state_->requests.at(id);
    if (epoch != state_->epoch || !published) {
        request.result = {CardPersistenceState::Uncertain, "configuration_changed"};
        require_repair(*state_, registry_.configuration());
    } else {
        request.result = {CardPersistenceState::Succeeded, {}};
        state_->authoritative = std::move(configuration);
    }
    request.stage = CardStoreState::Request::Stage::Complete;
    state_->active = 0;
    return published;
}

std::expected<CardPersistenceResult, std::string> CardConfigurationStore::poll(uint64_t request)
{
    std::lock_guard lock(state_->mutex);
    const auto found = state_->requests.find(request);
    if (found == state_->requests.end()) return std::unexpected("unknown_card_request");
    return found->second.result;
}

bool CardConfigurationStore::pending() const
{
    std::lock_guard lock(state_->mutex);
    return state_->active || state_->repair.has_value();
}

std::expected<void, std::string> CardConfigurationStore::save_current()
{
    if (closed_) return std::unexpected("store_closed");
    auto configuration = registry_.configuration();
    if (encode_card_configuration(configuration).size() > 16'384) return std::unexpected("invalid_configuration");
    std::lock_guard lock(state_->mutex);
    if (!state_->save) return std::unexpected("storage_unavailable");
    ++state_->epoch;
    state_->authoritative = configuration;
    if (state_->active) {
        auto &request = state_->requests.at(state_->active);
        if (request.stage != CardStoreState::Request::Stage::Complete) {
            const bool untouched = request.stage == CardStoreState::Request::Stage::Queued;
            request.result = {untouched ? CardPersistenceState::Failed : CardPersistenceState::Uncertain, "configuration_changed"};
            request.stage = CardStoreState::Request::Stage::Complete;
        }
    }
    require_repair(*state_, std::move(configuration));
    if (!start_worker()) {
        state_->repair_error = "card_worker_unavailable";
        return std::unexpected(state_->repair_error);
    }
    return {};
}

CardStoreDrain CardConfigurationStore::close()
{
    if (!closed_) {
        // Cancel unpublished writes and serialize a final repair only if there
        // is a pending writer/debt. A fully published later success is retained.
        bool pending;
        { std::lock_guard lock(state_->mutex); pending = state_->active || state_->repair.has_value(); }
        if (pending) (void)save_current();
        std::lock_guard lock(state_->mutex);
        state_->closing = true;
        if (!state_->worker_started && !previous_.complete() && !start_worker())
            state_->repair_error = "card_worker_unavailable";
        if (!state_->worker_started && !state_->repair && previous_.complete()) state_->worker_finished = true;
        state_->ready.notify_one();
        closed_ = true;
    }
    CardStoreDrain drain; drain.state_ = state_; return drain;
}
} // namespace espocket
