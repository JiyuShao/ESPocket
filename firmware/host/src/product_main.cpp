// JSONL replaces the wire, not InteractionTestAdapter or its Owner callbacks.
#include "espocket/system.hpp"
#include "brookesia/runtime_js.hpp"
#include "brookesia/service_display/service_display.hpp"
#include "brookesia/service_storage/service_storage.hpp"
#include "brookesia/service_device/service_device.hpp"
#include "driver/usb_serial_jtag.h"
#include "usb_frame.hpp"
#include "esp_log.h"
#include <boost/json.hpp>
#include <algorithm>
#include <atomic>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <mutex>
#include <string_view>
#include <thread>
#include <utility>
#include <unistd.h>

namespace host_hardware {
void register_display_device();
void register_storage_device(std::string);
void join_tasks();
extern std::atomic<unsigned> tasks_live, queues_live, semaphores_live;
extern unsigned fonts_acquired, fonts_released;
extern std::mutex log_mutex;
extern std::string logs;
}

namespace {
using namespace std::chrono_literals;
namespace json = boost::json;
namespace service = esp_brookesia::service;
constexpr auto prefix = espocket::detail::TEST_FRAME_PREFIX;
std::mutex mutex;
std::condition_variable changed;
std::string inbound, outbound;
std::atomic<int64_t> input_ms{0};
int64_t sampled_ms = 0;

// One outstanding exchange. The product worker still handles partial reads,
// trace ticks, version checks, mode checks, and response serialization.
std::string exchange(std::string line)
{
    std::unique_lock lock(mutex);
    inbound = std::string(prefix) + line + '\n';
    changed.notify_one();
    if (!changed.wait_for(lock, 4s, [] { return !outbound.empty(); }))
        throw std::runtime_error("product adapter timeout");
    return std::exchange(outbound, {});
}

bool serve(FILE *wire, uint64_t &stop_id)
{
    std::string line;
    bool stop_requested = false;
    bool finish_after_reply = false;
    while (std::getline(std::cin, line)) {
        boost::system::error_code error;
        auto value = json::parse(line, error);
        auto *request = value.if_object();
        auto *id = request ? request->if_contains("request_id") : nullptr;
        auto *op = request ? request->if_contains("op") : nullptr;
        const bool valid_id = id && (id->is_uint64() || (id->is_int64() && id->as_int64() >= 0));
        json::object reply{{"version", 1}, {"request_id", valid_id ? *id : 0}, {"ok", false}};
        if (!valid_id || !op || !op->is_string() || !request->if_contains("version") ||
            request->at("version") != 1 || line.size() + prefix.size() > 1024) {
            reply["error_code"] = "bad_request";
        } else if (*op == "stop") {
            if (stop_requested) {
                stop_id = id->to_number<uint64_t>();
                finish_after_reply = true;
                reply["ok"] = true;
                reply["alreadyStopped"] = true;
            } else {
                stop_requested = true;
                stop_id = id->to_number<uint64_t>();
                reply["ok"] = true;
                reply["stopping"] = true;
            }
        } else if (*op == "input_tick") {
            auto *delta = request->if_contains("advance_ms");
            if (!delta) delta = request->if_contains("elapsedMs");
            if (!delta || !delta->is_int64() || delta->as_int64() < 0 || delta->as_int64() > 60000) {
                reply["error_code"] = "bad_request";
            } else {
                // The production LVGL display worker samples on wall time.
                std::this_thread::sleep_for(std::chrono::milliseconds(std::min<int64_t>(40, delta->as_int64())));
                std::unique_lock lock(mutex);
                input_ms += delta->as_int64();
                // Acknowledge only after the adapter has gone around its tick/read loop.
                changed.notify_one();
                if (!changed.wait_for(lock, 2s, [] { return sampled_ms == input_ms; }))
                    throw std::runtime_error("input tick timeout");
                reply["nowMs"] = sampled_ms;
                reply["ok"] = true;
            }
        } else {
            reply = json::parse(exchange(line)).as_object();
            if (*op == "release" && std::getenv("ESPOCKET_HOST_FAIL_RELEASE")) {
                reply["ok"] = false;
                reply["error_code"] = "cleanup_failed";
            }
        }
        // The first stop is only an acknowledgement.  Do not emit the second
        // stop's early idempotency reply: main() emits its final verdict after
        // System and all Owners have torn down.
        if (!finish_after_reply) {
            std::fprintf(wire, "%s\n", json::serialize(reply).c_str());
            std::fflush(wire);
        }
        if (finish_after_reply) return true;
    }
    // A one-shot protocol client may close stdin after its stop request.  It
    // still needs the post-teardown verdict, keyed by that request.
    return stop_requested;
}
} // namespace

int64_t host_input_time_us() { return 1000 * input_ms.load(); }
bool usb_serial_jtag_is_connected() { return true; }
esp_err_t usb_serial_jtag_driver_install(const usb_serial_jtag_driver_config_t *) { return ESP_OK; }
esp_err_t usb_serial_jtag_driver_uninstall() { return ESP_OK; }
int usb_serial_jtag_read_bytes(void *data, size_t size, TickType_t ticks)
{
    std::unique_lock lock(mutex);
    sampled_ms = input_ms.load();
    changed.notify_one();
    changed.wait_for(lock, std::chrono::milliseconds(ticks), [] { return !inbound.empty() || sampled_ms != input_ms; });
    auto count = inbound.copy(static_cast<char *>(data), size);
    inbound.erase(0, count);
    return static_cast<int>(count);
}
int usb_serial_jtag_write_bytes(const void *data, size_t size, TickType_t)
{
    std::string_view frame(static_cast<const char *>(data), size);
    if (!frame.starts_with('\n') || !frame.substr(1).starts_with(prefix) || !frame.ends_with('\n')) return -1;
    std::lock_guard lock(mutex);
    outbound = frame.substr(1 + prefix.size(), size - prefix.size() - 2);
    changed.notify_one();
    return static_cast<int>(size);
}

int main(int argc, char **argv)
{
    // Reserve stdout exclusively for JSONL, including during product startup.
    auto *wire = fdopen(dup(STDOUT_FILENO), "w");
    if (!wire || dup2(STDERR_FILENO, STDOUT_FILENO) < 0 || argc != 2 ||
        !std::filesystem::is_regular_file(std::filesystem::path(argv[1]) / "staged-inputs.json")) return 2;
    using namespace host_hardware;
    register_display_device();
    register_storage_device(std::filesystem::canonical(argv[1]).string());
    (void)esp_brookesia::runtime::js::Backend::get_instance();
    auto &services = service::ServiceManager::get_instance();
    if (!services.init()) return 2;
    auto add = [&](auto &owner) {
        return services.add_service(std::shared_ptr<service::ServiceBase>(&owner, [](auto *) {}));
    };
    uint64_t stop_id = 0;
    bool stopped = false;
    bool product_runtime_stop_failed = false;
    {
        espocket::System product;
        try {
            if (!add(service::Storage::get_instance()) || !add(service::Display::get_instance()) ||
                !add(service::Device::get_instance())) throw std::runtime_error("service registration failed");
            if (auto result = product.init(); !result) throw std::runtime_error(result.error());
            if (auto result = product.start(); !result) throw std::runtime_error(result.error());
            stopped = serve(wire, stop_id);
            if (stopped) {
                // serve() returns after the explicit stop acknowledgement; the
                // second stop is accepted before owner teardown for idempotence.
            }
        } catch (const std::exception &error) {
            std::cerr << "espocket_sim: " << error.what() << '\n';
        }
        product.stop();
        product_runtime_stop_failed = product.runtime_stop_failed();
        // Replay only the System diagnostic, without forcing the stop verdict or leaking resources.
        if (const char *fault = std::getenv("ESPOCKET_HOST_OWNER_STOP_LOG")) {
            if (std::string_view(fault) == "app")
                ESP_LOGE("ESPocket.System", "Managed App stop failed: espocket.app.hello: injected");
            if (std::string_view(fault) == "shell")
                ESP_LOGE("ESPocket.System", "Circular Shell stop failed: injected");
        }
        if (std::getenv("ESPOCKET_HOST_RUNTIME_STOP_FAILED")) {
            product_runtime_stop_failed = true;
            ESP_LOGE("ESPocket.System", "App stop failed: manifest=espocket.app.hello_runtime reason=injected Runtime stop failure");
        }
        product.deinit();
    }
    services.deinit();
    join_tasks();
    esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
    const bool resources_clean = !tasks_live && !queues_live && !semaphores_live && fonts_acquired == fonts_released;
    // System::stop() returns void. An owner can fail before deinit reclaims its resources.
    const bool owners_clean = [] {
        std::lock_guard lock(log_mutex);
        return logs.find("E ESPocket.System: Managed App stop failed:") == std::string::npos &&
               logs.find("E ESPocket.System: Circular Shell stop failed:") == std::string::npos;
    }();
    const bool clean = resources_clean && owners_clean && !std::getenv("ESPOCKET_HOST_FAIL_STOP") &&
                        !product_runtime_stop_failed;
    if (stopped) {
        json::object reply{{"version", 1}, {"request_id", stop_id}, {"ok", clean}, {"resourcesClean", resources_clean}};
        if (!clean) reply["error_code"] = "stop_failed";
        std::fprintf(wire, "%s\n", json::serialize(reply).c_str());
    }
    std::fclose(wire);
    return stopped && clean ? 0 : 1;
}
