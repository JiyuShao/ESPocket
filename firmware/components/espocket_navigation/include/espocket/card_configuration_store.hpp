#pragma once
#include "espocket/card_registry.hpp"
#include <memory>
#include <optional>

namespace espocket {
std::expected<CardConfiguration, std::string> decode_card_configuration(std::string_view json);
std::string encode_card_configuration(const CardConfiguration &configuration);

enum class CardPersistenceState { Running, Succeeded, Failed, Uncertain };
struct CardPersistenceResult {
    CardPersistenceState state = CardPersistenceState::Running;
    std::string error;
};
struct CardStoreState;
// Explicit asynchronous teardown boundary. An incomplete drain retains both the
// latest repair snapshot and the storage lifetime, even after Store destruction.
class CardStoreDrain {
public:
    bool complete() const;
    CardPersistenceResult result() const;
    std::expected<void, std::string> retry() const;
private:
    friend class CardConfigurationStore;
    std::shared_ptr<CardStoreState> state_;
};

// Requests, publication, and declaration changes run on the serialized App
// Owner. Only persistent I/O runs in the Store's single worker. Storage ports
// must own their dependencies: the worker can outlive this Store and Registry.
class CardConfigurationStore {
public:
    using Load = std::function<std::expected<std::optional<std::string>, std::string>()>;
    using Save = std::function<std::expected<void, std::string>(std::string_view)>;
    CardConfigurationStore(CardRegistry &registry, Load load, Save save, CardStoreDrain previous = {});
    ~CardConfigurationStore();
    std::expected<void, std::string> restore();
    std::expected<uint64_t, std::string> request_apply(CardConfiguration configuration);
    std::expected<CardPersistenceResult, std::string> poll(uint64_t request);
    // Publish completed saves on the Core lane, independent of any Assistant Session.
    bool tick();
    bool pending() const;
    // Enqueue the already-committed declaration/configuration repair. This also
    // invalidates older unpublished apply requests; acceptance is not persistence.
    std::expected<void, std::string> save_current();
    CardStoreDrain close();
private:
    bool start_worker();
    CardRegistry &registry_;
    Load load_;
    CardStoreDrain previous_;
    std::shared_ptr<CardStoreState> state_;
    bool closed_ = false;
};
}
