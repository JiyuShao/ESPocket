#include "espocket/touch_input_sequence.hpp"

#include <atomic>
#include <cassert>
#include <chrono>
#include <future>
#include <latch>
#include <thread>

using namespace espocket;
const std::vector<TouchInputStep> tap{{20,20,0,true},{20,20,80,false}};

int main()
{
    // Admission reserves the common slot and publishes its complete context.
    // Cancellation before the worker consumes it must inject no points.
    TestInputQueue queue;
    int points = 0, cleanups = 0;
    bool fail_cleanup = true;
    TouchInputSequence pending(queue,
        [&](const auto &, bool) -> std::expected<void,std::string> { ++points; return {}; },
        [&](bool cancelled) -> std::expected<void,std::string> {
            assert(cancelled); ++cleanups;
            return fail_cleanup ? std::unexpected("cleanup_failed") : std::expected<void,std::string>{};
        });
    std::thread producer([&] { assert(pending.start(tap,466,466,100,{42,7})); });
    producer.join();
    assert(pending.active() && queue.busy() && points == 0);
    assert(pending.context().foreground_token == 42 && pending.context().cancellation_epoch == 7);
    assert(!pending.release_delivered());
    assert(!pending.cancel() && pending.active() && queue.busy());
    assert(!pending.start(tap,466,466,100));
    fail_cleanup = false;
    assert(pending.tick(110) && !pending.active() && !queue.busy());
    assert(points == 0 && cleanups == 2);
    assert(queue.enqueue(110));
    queue.cancel_pending();

    // A slow GUI sink cannot hold admission behind its wait. Another producer
    // must receive busy, rather than blocking on a worker-held GUI lock.
    std::latch entered{1}, release{1};
    std::thread::id worker_id;
    TouchInputSequence blocked(queue,
        [&](const auto &, bool) -> std::expected<void,std::string> {
            assert(std::this_thread::get_id() == worker_id);
            entered.count_down(); release.wait(); return {};
        }, [&](bool cancelled) -> std::expected<void,std::string> {
            assert(std::this_thread::get_id() == worker_id && cancelled); return {};
        });
    assert(blocked.start(tap,466,466,100,{43,8}));
    std::thread worker([&] {
        worker_id = std::this_thread::get_id();
        assert(blocked.tick(100));
        assert(blocked.cancel());
    });
    entered.wait();
    auto admission = std::async(std::launch::async, [&] {
        auto result = blocked.start(tap,466,466,100,{44,9});
        assert(!result && result.error() == "busy");
    });
    assert(admission.wait_for(std::chrono::seconds(1)) == std::future_status::ready);
    admission.get(); release.count_down(); worker.join();
    assert(!blocked.active() && !queue.busy());

    // Deadline still starts at admission, even if the worker was delayed.
    int expired_points = 0;
    TouchInputSequence expired(queue,
        [&](const auto &,bool) -> std::expected<void,std::string> { ++expired_points; return {}; },
        [](bool cancelled) -> std::expected<void,std::string> { assert(cancelled); return {}; });
    assert(expired.start(tap,466,466,100));
    auto timeout = expired.tick(681);
    assert(!timeout && timeout.error() == "timeout" && expired_points == 0 && !queue.busy());

    // Exercise actual concurrent producer admission and worker execution.
    // This same loop is also run under TSan when diagnosing a regression.
    std::atomic<uint64_t> clock{0};
    std::atomic_bool done{false};
    TouchInputSequence concurrent(queue,
        [](const auto &,bool) -> std::expected<void,std::string> { return {}; },
        [](bool) -> std::expected<void,std::string> { return {}; });
    std::thread consumer([&] {
        while (!done.load() || concurrent.active()) {
            if (concurrent.active()) {
                const auto context = concurrent.context();
                assert(context.cancellation_epoch == (context.foreground_token ^ 255));
            }
            (void)concurrent.tick(clock.fetch_add(1));
            std::this_thread::yield();
        }
    });
    for (uint64_t id = 1; id <= 200; ++id) {
        while (!concurrent.start(tap,466,466,clock.load(),{id,id ^ 255}))
            std::this_thread::yield();
    }
    done = true;
    consumer.join();
    assert(!concurrent.active() && !queue.busy());
}
