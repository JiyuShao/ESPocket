#include "espocket/card_configuration_store.hpp"
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
#include <source_location>
#include <cstdio>
#ifdef ESPOCKET_CARD_TEST_TASK_FAILURE
#include "freertos/task.h"
#endif

using namespace espocket;
using namespace std::chrono_literals;
namespace {
struct Disk {
    std::mutex mutex;
    std::condition_variable changed;
    std::optional<std::string> bytes;
    bool blocked = false, entered = false, fail = false, fail_after_write = false;
    unsigned writes = 0;
    std::expected<std::optional<std::string>, std::string> load() {
        std::lock_guard lock(mutex); return bytes;
    }
    std::expected<void, std::string> save(std::string_view json) {
        std::unique_lock lock(mutex);
        entered = true; changed.notify_all();
        changed.wait(lock, [&] { return !blocked; });
        ++writes;
        if (!fail || fail_after_write) bytes = std::string(json);
        changed.notify_all();
        if (fail) return std::unexpected("write_uncertain");
        return {};
    }
    void wait_entered() {
        std::unique_lock lock(mutex);
        assert(changed.wait_for(lock, 2s, [&] { return entered; }));
    }
    void release(bool failure = false) {
        std::lock_guard lock(mutex); blocked = false; fail = failure; changed.notify_all();
    }
    CardConfiguration configuration() {
        std::lock_guard lock(mutex); assert(bytes); return *decode_card_configuration(*bytes);
    }
};
PageDeclaration declaration() { return {"app", "root", {"root", "detail"}, {{"summary", "detail"}, {"control", "root"}}}; }
const CardConfiguration initial{{{"app", "summary"}}, {}};
const CardConfiguration moved{{}, {{"app", "summary"}}};
std::unique_ptr<CardConfigurationStore> owner(CardRegistry &registry, const std::shared_ptr<Disk> &disk, CardStoreDrain previous = {}) {
    return std::make_unique<CardConfigurationStore>(registry,
        [disk] { return disk->load(); }, [disk](std::string_view json) { return disk->save(json); }, previous);
}
template<class F> void eventually(F check, std::source_location location = std::source_location::current()) {
    const auto deadline = std::chrono::steady_clock::now() + 3s;
    while (!check()) {
        if (std::chrono::steady_clock::now() >= deadline) {
            std::fprintf(stderr, "Owner deadline at %s:%u\n", location.file_name(), location.line());
            std::abort();
        }
        std::this_thread::sleep_for(1ms);
    }
}
CardPersistenceResult finish(CardConfigurationStore &store, uint64_t id) {
    CardPersistenceResult result;
    eventually([&] { store.tick(); result = *store.poll(id); return result.state != CardPersistenceState::Running; });
    return result;
}
void wait_drain(const CardStoreDrain &drain) { eventually([&] { return drain.complete(); }); assert(drain.result().state == CardPersistenceState::Succeeded); }
}
int main()
{
#ifdef ESPOCKET_CARD_TEST_TASK_FAILURE
    // Exercise the production ESP task-allocation failure branch. No save was
    // accepted when allocation failed; committed declaration repair is retained
    // and can be retried after both Store and Registry are gone.
    {
        auto disk = std::make_shared<Disk>();
        CardStoreDrain drain;
        {
            CardRegistry registry; assert(registry.register_app(declaration()));
            auto store = owner(registry, disk);
            card_test_fail_next_task = true;
            assert(store->request_apply(initial).error() == "card_worker_unavailable");
            assert(registry.replace_configuration(initial));
            card_test_fail_next_task = true;
            assert(store->save_current().error() == "card_worker_unavailable");
            assert(store->pending());
            card_test_fail_next_task = true;
            drain = store->close(); store.reset();
            assert(!drain.complete() && drain.result().state == CardPersistenceState::Uncertain);
        }
        assert(drain.retry()); wait_drain(drain);
        assert(disk->configuration() == initial);
    }
#endif
    // Successful persistence is published by the regular Owner tick, without
    // an Assistant Session or Invocation poll driving completion.
    {
        CardRegistry registry; assert(registry.register_app(declaration()));
        auto disk = std::make_shared<Disk>();
        auto store = owner(registry, disk);
        assert(store->restore());
        auto request = store->request_apply(initial); assert(request);
        disk->wait_entered();
        eventually([&] { std::lock_guard lock(disk->mutex); return disk->writes == 1; });
        assert(registry.configuration() == CardConfiguration{});
        assert(store->poll(*request)->state == CardPersistenceState::Running);
        eventually([&] { store->tick(); return registry.configuration() == initial; });
        assert(store->poll(*request)->state == CardPersistenceState::Succeeded);
        assert(!store->request_apply({{{"app", "missing"}}, {}}));
        assert(!store->request_apply({initial.left, initial.left}));
        auto drain = store->close(); wait_drain(drain);
        assert(disk->configuration() == initial && disk->writes == 1); // No final repair overwrites success.
    }
    // Update revokes an in-flight request even when its Card had not yet been
    // published, so CardRegistry emits no removal event for that request.
    {
        CardRegistry registry; assert(registry.register_app(declaration()));
        auto disk = std::make_shared<Disk>(); disk->blocked = true;
        auto store = owner(registry, disk);
        auto request = store->request_apply(initial); assert(request); disk->wait_entered();
        assert(store->request_apply(moved).error() == "card_storage_busy");
        auto reduced = declaration(); reduced.cards = {{"control", "root"}};
        assert(registry.update_app(reduced)); assert(store->save_current());
        assert(store->poll(*request)->state == CardPersistenceState::Uncertain);
        disk->release(); store->tick();
        auto drain = store->close(); wait_drain(drain);
        assert(disk->configuration() == CardConfiguration{} && registry.configuration() == CardConfiguration{});
    }
    // Deinit returns while a real Save is blocked. Its independently-owned
    // repair survives Store/Registry destruction and serializes a later reload.
    {
        auto disk = std::make_shared<Disk>(); disk->blocked = true;
        CardStoreDrain drain;
        {
            CardRegistry registry; assert(registry.register_app(declaration()));
            auto store = owner(registry, disk);
            auto request = store->request_apply(initial); assert(request); disk->wait_entered();
            assert(registry.uninstall_app("app")); assert(store->save_current());
            drain = store->close(); store.reset();
            assert(!drain.complete()); // Return does not wait for the blocked Save.
        }
        CardRegistry reloaded;
        auto replacement = owner(reloaded, disk, drain);
        assert(replacement->restore().error() == "card_storage_draining");
        disk->release(); wait_drain(drain);
        assert(replacement->restore() && reloaded.configuration() == CardConfiguration{});
        assert(disk->configuration() == CardConfiguration{});
    }
    // A new Registry may commit an uninstall while its predecessor is still
    // draining. Its repair must follow the old final snapshot even if the new
    // Store is immediately destroyed and no Core/Assistant tick runs again.
    {
        auto disk = std::make_shared<Disk>();
        CardRegistry first_registry; assert(first_registry.register_app(declaration()));
        auto first = owner(first_registry, disk);
        auto published = first->request_apply(initial); assert(published);
        assert(finish(*first, *published).state == CardPersistenceState::Succeeded);
        { std::lock_guard lock(disk->mutex); disk->blocked = true; disk->entered = false; }
        assert(first->request_apply(moved)); disk->wait_entered();
        auto first_drain = first->close(); first.reset();
        CardStoreDrain last_drain;
        {
            CardRegistry next_registry; assert(next_registry.register_app(declaration()));
            assert(next_registry.replace_configuration(initial));
            auto next = owner(next_registry, disk, first_drain);
            assert(next_registry.uninstall_app("app"));
            assert(next->save_current());
            last_drain = next->close(); next.reset();
        }
        assert(!last_drain.complete());
        disk->release(); wait_drain(last_drain);
        assert(disk->configuration() == CardConfiguration{});
        CardRegistry reloaded;
        auto replacement = owner(reloaded, disk, last_drain);
        assert(replacement->restore() && reloaded.configuration() == CardConfiguration{});
    }
    // Save may commit and lose its reply. Never publish success from that
    // uncertainty; restore the last real published snapshot autonomously.
    {
        CardRegistry registry; assert(registry.register_app(declaration()));
        auto disk = std::make_shared<Disk>(); auto store = owner(registry, disk);
        auto first = store->request_apply(initial); assert(first);
        assert(finish(*store, *first).state == CardPersistenceState::Succeeded);
        { std::lock_guard lock(disk->mutex); disk->fail = true; disk->fail_after_write = true; }
        auto next = store->request_apply(moved); assert(next);
        assert(finish(*store, *next).state == CardPersistenceState::Uncertain);
        assert(registry.configuration() == initial);
        auto drain = store->close(); store.reset();
        eventually([&] { return drain.result().state == CardPersistenceState::Uncertain; });
        assert(!drain.complete()); // Failed repairs are retained, not reported complete.
        disk->release(); wait_drain(drain);
        assert(disk->configuration() == initial);
        CardRegistry reloaded; assert(reloaded.register_app(declaration()));
        auto replacement = owner(reloaded, disk, drain);
        assert(replacement->restore() && reloaded.configuration() == initial);
    }
    // A retained Drain is lightweight after completion: storage dependencies
    // are released on the worker instead of staying alive through old Sessions.
    {
        CardRegistry registry; assert(registry.register_app(declaration()));
        auto disk = std::make_shared<Disk>(); disk->blocked = true;
        std::weak_ptr<Disk> lifetime = disk;
        auto store = owner(registry, disk);
        assert(store->request_apply(initial)); disk->wait_entered();
        auto drain = store->close(); store.reset();
        disk->release(); disk.reset();
        wait_drain(drain);
        eventually([&] { return lifetime.expired(); });
    }
    // Several declaration repairs coalesce to the latest real Owner snapshot.
    {
        CardRegistry registry; assert(registry.register_app(declaration()));
        auto disk = std::make_shared<Disk>(); auto store = owner(registry, disk);
        auto first = store->request_apply(initial); assert(first);
        assert(finish(*store, *first).state == CardPersistenceState::Succeeded);
        { std::lock_guard lock(disk->mutex); disk->blocked = true; disk->entered = false; }
        auto next = store->request_apply(moved); assert(next); disk->wait_entered();
        auto reduced = declaration(); reduced.cards = {{"control", "root"}};
        assert(registry.update_app(reduced)); assert(store->save_current());
        assert(registry.uninstall_app("app")); assert(store->save_current());
        disk->release(); store->tick();
        auto drain = store->close(); wait_drain(drain);
        assert(disk->configuration() == CardConfiguration{});
    }
    {
        CardRegistry registry; assert(registry.register_app(declaration()));
        auto disk = std::make_shared<Disk>(); auto store = owner(registry, disk);
        disk->bytes = "{}"; assert(!store->restore());
        disk->bytes = encode_card_configuration({{{"unknown", "summary"}}, {}});
        assert(store->restore().error() == "declaration_unavailable");
        assert(decode_card_configuration(encode_card_configuration({initial.left, initial.left})).error() == "duplicate_card");
    }
}
