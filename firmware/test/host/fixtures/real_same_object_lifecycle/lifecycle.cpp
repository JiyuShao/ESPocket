// One actual Product object, complete production TUs, controlled host hardware.
#include "system_internal.hpp"
#include "shell_internal.hpp"
#include "private/system/impl.hpp"
#include "brookesia/runtime_js.hpp"
#include "brookesia/service_manager.hpp"
#include "brookesia/service_display/service_display.hpp"
#include "brookesia/service_storage/service_storage.hpp"
#include "brookesia/service_device/service_device.hpp"
#include <cassert>
#include <chrono>
#include <filesystem>
#include <iostream>
#include <set>
#include <thread>

namespace core = esp_brookesia::system::core;
namespace service = esp_brookesia::service;
namespace host_hardware {
void register_display_device();
void register_storage_device(std::string);
void join_tasks();
extern std::string fault;
extern unsigned fonts_acquired, fonts_released;
extern std::atomic<unsigned> tasks_live, queues_live, semaphores_live;
}
namespace {
std::atomic<unsigned> late_results{0};
unsigned background_starts = 0, background_stops = 0;
class BackgroundApp final : public core::IApp {
    core::TimerId timer_ = core::INVALID_TIMER_ID;
public:
    core::AppManifest get_manifest() const override {
        core::AppManifest manifest;
        manifest.id = "espocket.test.lifecycle_background";
        manifest.name = "Lifecycle background probe";
        manifest.kind = core::AppKind::Native;
        manifest.visible = false;
        return manifest;
    }
    std::expected<void, std::string> on_start(core::AppContext &context) override {
        auto timer = context.timer().start_periodic("background", 1000);
        if (!timer) return std::unexpected(timer.error());
        timer_ = *timer;
        ++background_starts;
        return {};
    }
    std::expected<void, std::string> on_stop(core::AppContext &context) override {
        context.timer().stop(timer_);
        timer_ = core::INVALID_TIMER_ID;
        ++background_stops;
        return {};
    }
};
struct Instance { core::AppId app; uint64_t instance; std::optional<uint64_t> activity_epoch; };
struct Retired {
    std::vector<Instance> instances;
    core::AppId app;
    core::KeyboardRequestId keyboard;
    core::MessageDialogRequestId active, queued;
    std::shared_ptr<espocket::CircularShell::CallbackState> shell_callback;
    std::shared_ptr<espocket::NavigationRequestQueue> navigation;
    uint64_t foreground_token;
};
std::set<core::KeyboardRequestId> keyboards;
std::set<core::MessageDialogRequestId> dialogs;
core::AppId find(espocket::System &product, std::string_view name) {
    for (const auto &app : product.list_apps()) if (app.manifest.id == name) return app.app_id;
    std::cerr << "FAIL missing App " << name << '\n';
    std::abort();
}
Instance start(espocket::System &product, core::AppId id) {
    auto result = product.start_app(id);
    if (!result) std::cerr << "FAIL App start " << id << ": " << result.error() << '\n';
    assert(result);
    // Runtime startup can complete on the actual App owner after admission.
    for (unsigned i = 0; i != 500; ++i) {
        const auto app = product.get_app(id);
        if (app && app->state == core::AppState::Running) {
            auto execution = product.app_execution_state(id);
            assert(execution && execution->instance);
            return {id, execution->instance, execution->activity_epoch};
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    std::cerr << "FAIL App did not become Running " << id << '\n';
    std::abort();
}
Retired exercise(espocket::System &product, core::AppId background) {
    Retired retired{};
    retired.instances.push_back(start(product, background));
    retired.instances.push_back(start(product, find(product, "espocket.app.hello")));
    retired.instances.push_back(start(product, find(product, "espocket.app.hello_runtime")));
    retired.app = retired.instances.back().app;
    auto keyboard = product.show_app_keyboard(retired.app, {}, [](const auto &result) {
        if (result.confirmed) ++late_results;
    });
    core::MessageDialogOptions options;
    options.text = "Same object lifecycle";
    options.buttons = {{"Close", core::MessageDialogButtonRole::Action}};
    auto active = product.show_system_message_dialog(options, [](const auto &) { ++late_results; });
    auto queued = product.show_system_message_dialog(options, [](const auto &) { ++late_results; });
    assert(keyboard && active && queued);
    retired.keyboard = *keyboard; retired.active = *active; retired.queued = *queued;
    assert(keyboards.insert(*keyboard).second);
    assert(dialogs.insert(*active).second && dialogs.insert(*queued).second);
    retired.shell_callback = product.shell_->callback_state_;
    retired.navigation = product.runtime_requests_;
    retired.foreground_token = product.foreground_token_->load();
    assert(retired.shell_callback && retired.navigation && retired.foreground_token);
    // Actual queue ingress; no Product hook or execution state is replaced.
    assert(product.test_power_input_->enqueue(0, retired.foreground_token));
    std::cout << "IDENTITY keyboard=" << retired.keyboard << " dialogs=" << retired.active << ',' << retired.queued
        << " shell_callback=" << retired.shell_callback.get() << " navigation=" << retired.navigation.get()
        << " foreground_token=" << retired.foreground_token;
    for (const auto &instance : retired.instances)
        std::cout << " app=" << instance.app << ":instance=" << instance.instance;
    std::cout << '\n';
    return retired;
}
void revoked(espocket::System &product, const Retired &retired) {
    assert(!product.complete_app_keyboard(retired.app, retired.keyboard, true, "late"));
    assert(!product.hide_system_message_dialog(retired.active));
    assert(!product.hide_system_message_dialog(retired.queued));
    for (const auto &old : retired.instances) {
        assert(!product.set_app_suspension(old.app, old.instance, true, false));
        if (old.activity_epoch)
            assert(!product.report_app_user_activity(old.app, old.instance, *old.activity_epoch));
    }
    {
        std::lock_guard lock(retired.shell_callback->mutex);
        assert(!retired.shell_callback->owner);
    }
    unsigned rejected = 0;
    retired.navigation->enqueue(retired.app, retired.foreground_token, 0, "{}", [&](auto result) {
        assert(!result && result.error() == "system_unavailable"); ++rejected;
    });
    assert(rejected == 1 && !late_results);
}
void stopped(espocket::System &product) {
    for (const auto &app : product.list_apps())
        assert(app.state == core::AppState::Installed || app.state == core::AppState::Stopped);
    assert(!product.test_power_input_->busy());
    assert(background_starts == background_stops);
}
void sample(espocket::System &product, const char *phase, unsigned round) {
    std::cout << "SAMPLE " << phase << ' ' << round << " system=" << &product
        << " apps=" << product.list_apps().size() << " tasks=" << host_hardware::tasks_live
        << " queues=" << host_hardware::queues_live << " semaphores=" << host_hardware::semaphores_live
        << " fonts=" << host_hardware::fonts_acquired << '/' << host_hardware::fonts_released
        << " background=" << background_starts << '/' << background_stops << '\n';
}
void require(std::expected<void, std::string> result, const char *phase) {
    if (!result) std::cerr << "FAIL " << phase << ": " << result.error() << '\n';
    assert(result);
}
}
int main(int argc, char **argv) {
    std::cout << std::unitbuf;
    assert(argc == 2);
    host_hardware::fault = "normal";
    host_hardware::register_display_device();
    host_hardware::register_storage_device(std::filesystem::canonical(argv[1]).string());
    assert(esp_brookesia::runtime::js::Backend::get_instance().get_type() ==
        esp_brookesia::runtime::BackendType::JavaScript);
    auto &services = service::ServiceManager::get_instance();
    assert(services.init());
    auto add = [&](auto &owner) {
        assert(services.add_service(std::shared_ptr<service::ServiceBase>(&owner, [](auto *) {})));
    };
    add(service::Storage::get_instance()); add(service::Display::get_instance());
    add(service::Device::get_instance());
    {
        espocket::System product; // The only System construction in the sequence.
        const auto *identity = &product;
        std::vector<Retired> retired;
        auto initialize = [&] {
            require(product.init(), "init"); require(product.start(), "start");
            auto installed = product.install_app(std::make_shared<BackgroundApp>());
            assert(installed); return *installed;
        };
        auto background = initialize();
        sample(product, "baseline", 0);
        for (unsigned phase = 0; phase != 2; ++phase) {
            for (unsigned round = 1; round <= 3; ++round) {
                auto current = exercise(product, background);
                for (const auto &old : retired) revoked(product, old);
                retired.push_back(std::move(current));
                if (phase == 0) { product.stop(); stopped(product); }
                else {
                    product.deinit();
                    assert(product.list_apps().empty() && !product.impl_->task_scheduler_);
                    assert(!product.shell_ && !product.product_fonts_ && !product.display_started_);
                    assert(background_starts == background_stops);
                    assert(host_hardware::fonts_acquired == host_hardware::fonts_released);
                }
                for (const auto &old : retired) revoked(product, old);
                sample(product, phase ? "deinitialized" : "stopped", round);
                if (phase == 0) require(product.start(), "restart");
                else background = initialize();
                assert(&product == identity);
                for (const auto &old : retired) {
                    revoked(product, old);
                    assert(product.shell_->callback_state_ != old.shell_callback);
                    assert(product.runtime_requests_ != old.navigation);
                }
                std::cout << (phase ? "DEINIT_INIT_COMPLETE " : "STOP_START_COMPLETE ") << round << '\n';
            }
        }
        product.deinit();
        sample(product, "final", 3);
    }
    services.deinit(); host_hardware::join_tasks();
    assert(!host_hardware::tasks_live && !host_hardware::queues_live && !host_hardware::semaphores_live);
    assert(host_hardware::fonts_acquired == host_hardware::fonts_released);
    esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
    std::cout << "PASS same_object_lifecycle stop_start=3 deinit_init=3 native=1 runtime=1 background=1 stale_input=1\n";
}
