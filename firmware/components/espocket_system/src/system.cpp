#include "system_internal.hpp"

#include <array>

#include "brookesia/hal_adaptor/audio/device.hpp"
#include "brookesia/hal_adaptor/wifi/device.hpp"
#include "runtime_render_probe.hpp"
#include "espocket_builtin_packages.hpp"
#include "product_fonts.hpp"
#include "product_settings_storage.hpp"
#include "round_presentation.hpp"
#include "espocket/reset_resume_checkpoint.hpp"
#include "brookesia/lib_utils/function_guard.hpp"
#include "brookesia/service_helper/system/storage.hpp"
#include "espocket/mouse_endpoint.hpp"

extern const char dark_theme_start[] asm("_binary_espocket_dark_theme_json_start");
extern const char dark_theme_end[] asm("_binary_espocket_dark_theme_json_end");
extern const char light_theme_start[] asm("_binary_espocket_light_theme_json_start");
extern const char light_theme_end[] asm("_binary_espocket_light_theme_json_end");

namespace espocket {

namespace {

uint32_t normalize_screen_timeout(uint32_t seconds)
{
    constexpr std::array<uint32_t, 6> options = {0, 15, 30, 60, 120, 300};
    return *std::min_element(options.begin(), options.end(), [seconds](uint32_t left, uint32_t right) {
        const auto left_distance = left > seconds ? left - seconds : seconds - left;
        const auto right_distance = right > seconds ? right - seconds : seconds - right;
        return left_distance < right_distance;
    });
}


} // namespace

System::System()
    : foreground_restoration_(ShellSurface::WatchFace)
{}

std::expected<std::vector<LauncherApp>, std::string> System::launcher_apps(std::string_view language) const
{
    // Called on the existing App Owner task, including dispatch. The
    // complete Core list is authoritative; cache-only artifacts do not appear.
    if (stopping_.load(std::memory_order_acquire)) return std::unexpected("system_stopping");
    std::vector<LauncherApp> result;
    for (const auto &app : list_apps()) {
        const auto admission = launcher_admissions_.find(app.app_id);
        const bool native = app.manifest.kind == esp_brookesia::system::core::AppKind::Native;
        // Native apps are part of the firmware's trusted install set. Runtime
        // apps still require the package admission receipt before exposure.
        const bool admitted = native || (admission != launcher_admissions_.end() &&
            admission->second.manifest_id == app.manifest.id && admission->second.version == app.manifest.version &&
            esp_brookesia::system::core::is_runtime_package_validation_current(app.manifest.app_path, runtime_package_policy()));
        result.push_back({app.app_id, app.manifest.id,
            esp_brookesia::system::core::resolve_app_display_name(app.manifest, language),
            esp_brookesia::system::core::has_app_icon_image(app.manifest) ? app.manifest.id : "",
            !native,
            app.manifest.visible, admitted, !native && admitted && admission->second.requires_developer});
    }
    return result;
}

System::~System()
{
    // Derived hooks and callback targets must still exist during Core teardown.
    esp_brookesia::system::core::System::deinit();
    ble_endpoint_.reset();
    stop_runtime_navigation();
    stop_display();
}

std::expected<void, std::string> System::init()
{
    if (startup_failed_) return std::unexpected("Critical startup failure requires explicit device restart");
    if (product_initialized_) {
        return {};
    }
    if (!esp_brookesia::hal::WifiDevice::get_instance().set_low_latency(true)) {
        return std::unexpected("Failed to configure low-latency WiFi");
    }
    esp_brookesia::hal::AudioProcessorConfig audio_config;
    audio_config.decoder.output_gain_percent = 350;
    audio_config.decoder.capture_suppression_ms = 250;
#if CONFIG_ESPOCKET_SOFTWARE_AEC_CANDIDATE
    audio_config.decoder.capture_suppression_ms = 0;
    audio_config.afe.software_aec = true;
    audio_config.afe.reference_delay_ms = CONFIG_ESPOCKET_SOFTWARE_AEC_REFERENCE_DELAY_MS;
#endif
    audio_config.afe.wakenet = esp_brookesia::hal::AudioProcessorAFE_WakeNetConfig{};
    audio_config.afe.fetcher_task.priority = 11;
    audio_config.decoder.output_peak_percent = 85;
    if (!esp_brookesia::hal::AudioDevice::get_instance().set_processor_config(audio_config)) {
        return std::unexpected("Failed to configure voice output gain");
    }
    auto &service_manager = esp_brookesia::service::ServiceManager::get_instance();
    if (!service_manager.init()) {
        return std::unexpected("Failed to initialize ServiceManager");
    }
    if (!service_manager.start()) {
        return std::unexpected("Failed to start ServiceManager");
    }

    auto display_result = start_display();
    if (!display_result) {
        return display_result;
    }

    esp_brookesia::lib_utils::FunctionGuard cleanup_guard([this]() {
        product_fonts_.reset();
        stop_display();
    });
    auto fonts = ProductFonts::create();
    if (!fonts) {
        return std::unexpected(fonts.error());
    }
    product_fonts_ = std::move(*fonts);
    auto backend = std::make_unique<esp_brookesia::gui::lvgl::Backend>();
    if (auto registered = product_fonts_->register_with(*backend); !registered) {
        return registered;
    }
    esp_brookesia::system::core::System::Config config;
    config.gui_backend = std::move(backend);
    config.environment = {
        .width_px = static_cast<int32_t>(display_width_),
        .height_px = static_cast<int32_t>(display_height_),
        .density = 1.0F,
        .font_scale = 1.0F,
        .language = "en",
        .theme_id = "dark",
    };
    config.system_type = "espocket";
    // Super has a separate startup document and Shell launch presentation;
    // disabling Core's optional App transition does not disable either path.
    config.startup_overlay.enabled = true;
    config.startup_overlay.root_path = "circular/startup.json";
    config.startup_overlay.screen_path = "/startup";
    config.startup_overlay.target = {.display_id = {}, .layer = esp_brookesia::gui::GuiLayer::System};
    config.startup_overlay.min_present_ms = 0;
    config.app_launch_transition.enabled = false;
    config.app_presentation = round_app_presentation;
    config.native_pointer_access = [this](esp_brookesia::system::core::AppId app_id) -> std::optional<uint64_t> {
        if (stopping_.load(std::memory_order_acquire) || !shell_ ||
            foreground_app_id_.load(std::memory_order_acquire) != app_id) return std::nullopt;
        return shell_->native_pointer_access();
    };
    config.user_activity = [this](esp_brookesia::system::core::AppId) {
        if (shell_) shell_->report_user_activity();
    };
    config.start_service_manager = true;
    config.install_registered_apps = false;
    config.install_package_apps = true;
    config.package_policy.enforce = true;
    config.package_policy.reuse_verified_installations = true;
    config.package_policy.developer_enabled = [this] { return developer_mode_ && developer_mode_->enabled(); };
    config.package_policy.platform_baseline = "core-0.8.4_js-0.8.3_package-policy-v1";
    // No release key is provisioned yet: signed external packages fail closed.
#if CONFIG_ESPOCKET_PACKAGE_ACCEPTANCE_TEST
    config.package_policy.public_key_pem_path = "/littlefs/.espocket-package-acceptance/public.pem";
#endif
    configure_builtin_packages(config.package_policy);

    auto result = esp_brookesia::system::core::System::init(std::move(config));
    if (!result) {
        stop_runtime_navigation();
        return result;
    }
    product_initialized_ = true;
    cleanup_guard.release();
    return {};
}

std::expected<void, std::string> System::init_product_theme()
{
    for (const auto theme : {
        std::string_view(dark_theme_start, dark_theme_end - dark_theme_start - 1),
        std::string_view(light_theme_start, light_theme_end - light_theme_start - 1),
    }) {
        if (auto loaded = system_gui().load_theme_json(theme); !loaded) {
            return std::unexpected("Failed to register product GUI theme: " + loaded.error());
        }
    }
    return restore_product_theme();
}

std::expected<void, std::string> System::restore_product_theme()
{
    const auto saved_theme = get_stored_gui_theme_id();
    const auto theme = saved_theme.value_or("dark");
    // Suppress preference writes through both the saved-theme attempt and fallback.
    begin_gui_preferences_restore();
    std::expected<void, std::string> result = std::unexpected("Unsupported saved product theme: " + theme);
    if (theme == "dark" || theme == "light") {
        result = system_gui().set_theme(theme, false);
    }
    if (!result && theme != "dark") {
        ESP_LOGW(TAG, "Saved product theme unavailable (%s): %s; using dark temporarily",
                 theme.c_str(), result.error().c_str());
        result = system_gui().set_theme("dark", false);
    }
    if (!result) {
        return std::unexpected("Failed to apply product GUI theme/default: " + result.error());
    }
    mark_gui_preferences_restored();
    ESP_LOGI(TAG, "Product GUI theme restored (saved preference retained)");
    return {};
}

esp_brookesia::system::core::SystemInfo System::on_get_system_info() const
{
    return {
        .name = "ESPocket",
        .version = esp_app_get_description()->version,
    };
}

std::expected<void, std::string> System::on_init()
{
    if (auto probe=initialize_runtime_render_probe();!probe) return probe;
    // Register and select the product theme before any App can load a document.
    if (auto theme = init_product_theme(); !theme) return theme;
    init_runtime_navigation();
    developer_mode_ = make_device_developer_mode();
    if (auto restored = developer_mode_->restore(); !restored) {
        ESP_LOGW(TAG, "Developer mode disabled after storage read failure: %s",
                 restored.error().c_str());
    }
    if (auto timeout = esp_brookesia::service::helper::Storage::get_key_value<uint32_t>(
            product_settings_storage::PRODUCT_NAMESPACE,
            product_settings_storage::SCREEN_TIMEOUT_KEY, 1000); timeout) {
        screen_timeout_seconds_.store(normalize_screen_timeout(*timeout), std::memory_order_release);
    }
    if (auto name = esp_brookesia::service::helper::Storage::get_key_value<std::string>(
            product_settings_storage::PRODUCT_NAMESPACE,
            product_settings_storage::DEVICE_NAME_KEY, 1000); name) {
        std::lock_guard lock(product_settings_mutex_);
        device_name_ = *name;
    }
    init_cards();
    init_reset_resume();
    test_power_input_ = std::make_unique<TestInputQueue>();
    test_touch_input_ = std::make_unique<TouchInputSequence>(*test_power_input_,
        [this](const TouchInputStep &step, bool first) -> std::expected<void, std::string> {
            if (!shell_) { return std::unexpected("invalid_state"); }
            return shell_->inject_synthetic_touch(step.x, step.y, step.pressed, first);
        }, [this](bool cancelled) -> std::expected<void, std::string> {
            return shell_ ? shell_->finish_synthetic_touch(cancelled) :
                            std::expected<void, std::string>{};
        }, [this](const TouchInputStep &step) -> std::expected<void, std::string> {
            if (!shell_) return std::unexpected("invalid_state");
            // Initialize Shell gesture metadata, but inject no pressed LVGL point.
            return shell_->inject_synthetic_touch(step.x, step.y, false, true);
        });
    test_adapter_ = std::make_unique<InteractionTestAdapter>(
        developer_mode_, [this]() -> std::expected<TestSnapshot, std::string> {
            auto sample = test_snapshots_->request();
            const auto deadline = esp_timer_get_time() + 2'000'000;
            while (esp_timer_get_time() < deadline) {
                if (auto result = sample->result()) { return std::move(*result); }
                // This callback runs on the USB input worker. Waiting for the
                // Owner must not starve an accepted press or its release.
                if (auto input = tick_test_touch(); !input) {
                    ESP_LOGW(TAG, "Synthetic input tick failed: %s", input.error().c_str());
                    return std::unexpected(input.error());
                }
                vTaskDelay(pdMS_TO_TICKS(10));
            }
            return std::unexpected("snapshot_owner_timeout");
        },
        [this]() -> std::expected<void, std::string> {
            if (stopping_.load(std::memory_order_acquire) || !test_power_input_ ||
                    !developer_mode_->enabled()) {
                return std::unexpected("invalid_state");
            }
            return test_power_input_->enqueue(static_cast<uint64_t>(esp_timer_get_time() / 1000),
                                               foreground_token_->load(std::memory_order_acquire));
        },
        [this]() -> std::expected<void, std::string> {
            return release_test_input();
        },
        [this](std::vector<TouchInputStep> steps) { return start_test_touch(std::move(steps)); },
        [this]() { return tick_test_touch(); },
        [this]() -> std::expected<TestScreenshot, std::string> {
            if (stopping_.load(std::memory_order_acquire) || !developer_mode_->enabled() ||
                    !display_on_.load(std::memory_order_acquire)) return std::unexpected("invalid_state");
            if (test_power_input_ && test_power_input_->busy()) return std::unexpected("busy");
            return capture_display_screenshot();
        }
#if CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
        , [this] { return request_assistant_acceptance(); }
#endif
    );

    auto hello = std::make_shared<HelloApp>();
    auto hello_result = install_navigated_app(
        hello, hello->get_page_declaration(),
        [weak_hello = std::weak_ptr<HelloApp>(hello)](std::string_view from, std::string_view to) {
            auto app = weak_hello.lock();
            return app && app->present_page(from, to);
        }, hello->get_card_factory()
    );
    if (!hello_result) {
        return std::unexpected("Failed to install Hello Native: " + hello_result.error());
    }
    hello_result->navigator->set_diagnostic_handler([](NavigationError error, std::string_view target) {
        if (error == NavigationError::TargetUnavailable) {
            ESP_LOGW(TAG, "App Card target unavailable: %.*s", static_cast<int>(target.size()),
                     target.data());
        }
    });
    hello->set_navigator(hello_result->navigator);
    ESP_LOGI(TAG, "Hello Native installed");

    auto bubble = std::make_shared<BubbleWrapApp>();
    auto bubble_result = install_navigated_app(bubble, bubble->get_page_declaration(),
        [weak = std::weak_ptr<BubbleWrapApp>(bubble)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!bubble_result) return std::unexpected("Failed to install Bubble Wrap: " + bubble_result.error());

    auto bricks = std::make_shared<BrickBreakerApp>();
    auto bricks_result = install_navigated_app(bricks, bricks->get_page_declaration(),
        [weak = std::weak_ptr<BrickBreakerApp>(bricks)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!bricks_result) return std::unexpected("Failed to install Brick Breaker: " + bricks_result.error());

    auto pinball = std::make_shared<PinballApp>();
    auto pinball_result = install_navigated_app(pinball, pinball->get_page_declaration(),
        [weak = std::weak_ptr<PinballApp>(pinball)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!pinball_result) return std::unexpected("Failed to install Pinball: " + pinball_result.error());

    auto nes_mario = std::make_shared<NesMarioApp>();
    auto nes_mario_result = install_navigated_app(nes_mario, nes_mario->get_page_declaration(),
        [weak = std::weak_ptr<NesMarioApp>(nes_mario)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!nes_mario_result) return std::unexpected("Failed to install Super Mario: " + nes_mario_result.error());

    auto water = std::make_shared<WaterApp>();
    auto water_result = install_navigated_app(water, water->get_page_declaration(),
        [weak = std::weak_ptr<WaterApp>(water)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!water_result) return std::unexpected("Failed to install Water: " + water_result.error());

    auto weather = std::make_shared<WeatherApp>();
    auto weather_result = install_navigated_app(weather, weather->get_page_declaration(),
        [weak = std::weak_ptr<WeatherApp>(weather)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!weather_result) return std::unexpected("Failed to install Weather: " + weather_result.error());
    weather->set_navigator(weather_result->navigator);

    auto solar = std::make_shared<SolarSystemApp>();
    auto solar_result = install_navigated_app(solar, solar->get_page_declaration(),
        [weak = std::weak_ptr<SolarSystemApp>(solar)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!solar_result) return std::unexpected("Failed to install Orbit: " + solar_result.error());
    solar->set_navigator(solar_result->navigator);

    auto maze = std::make_shared<GravityMazeApp>();
    auto maze_result = install_navigated_app(maze, maze->get_page_declaration(),
        [weak = std::weak_ptr<GravityMazeApp>(maze)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!maze_result) return std::unexpected("Failed to install Gravity Maze: " + maze_result.error());

    ble_endpoint_ = hid::create_board_endpoint();
    auto remote = std::make_shared<BleRemoteApp>(ble_endpoint_);
    auto remote_result = install_navigated_app(remote, remote->get_page_declaration(),
        [weak = std::weak_ptr<BleRemoteApp>(remote)](std::string_view from, std::string_view to) {
            auto app = weak.lock(); return app && app->present_page(from, to);
        });
    if (!remote_result) return std::unexpected("Failed to install BLE Remote: " + remote_result.error());

    settings_adapter_ = std::make_shared<SettingsNavigationAdapter>(
        std::make_shared<esp_brookesia::app::settings::SettingsApp>(make_settings_bridge())
    );
    auto settings_result = install_app(settings_adapter_);
    if (!settings_result) {
        return std::unexpected(
            "Failed to install Settings: " + settings_result.error()
        );
    }
    settings_id_ = *settings_result;
    ESP_LOGI(TAG, "Settings installed");

    auto store = std::make_shared<esp_brookesia::app::app_store::AppStoreApp>();
    const auto store_manifest = store->get_manifest();
    auto store_result = install_navigated_app(
        store, PageDeclaration{
            .app_id = store_manifest.id,
            .root_page_id = "store.root",
            .page_ids = {"store.root"},
            .cards = {},
            .back_presentation = BackPresentation::Framework,
            .uses_standard_back_control = false,
        },
        [](std::string_view, std::string_view) { return true; }
    );
    if (!store_result) {
        return std::unexpected("Failed to install App Store: " + store_result.error());
    }
    ESP_LOGI(TAG, "App Store installed");

    power_key_monitor_ = std::make_unique<PowerKeyMonitor>();
    shell_ = std::make_shared<CircularShell>(
        display_output_id_,
        ShellHost{
        .theme_resource = [](std::string_view theme) -> std::expected<std::string_view, std::string> {
            if (theme == "light") return std::string_view(light_theme_start, light_theme_end - light_theme_start - 1);
            if (theme == "dark") return std::string_view(dark_theme_start, dark_theme_end - dark_theme_start - 1);
            return std::unexpected("Unsupported product theme: " + std::string(theme));
        },
        .display_on = [this]() {
            return display_on_.load(std::memory_order_acquire);
        },
        .app_visible = [this]() {
            return foreground_app_id_.load(std::memory_order_acquire) !=
                   esp_brookesia::system::core::INVALID_APP_ID;
        },
        .quick_settings_display = [this](bool visible, bool restore) {
            return set_quick_settings_display(visible, restore);
        },
        .screen_timeout = [this]() {
            handle_screen_timeout();
        },
        .screen_timeout_seconds = [this]() {
            return read_screen_timeout_seconds();
        },
        .launch_app = [this](std::string_view manifest_id, ShellSurface source) {
            return launch_app(manifest_id, source);
        },
        .back = [this]() {
            handle_back();
        },
        .keyboard_result = [this](
            esp_brookesia::system::core::AppId app_id,
            esp_brookesia::system::core::KeyboardRequestId request_id,
            bool confirmed,
            std::string text
        ) {
            auto result = complete_app_keyboard(
                              app_id,
                              request_id,
                              confirmed,
                              std::move(text)
                          );
            if (!result) {
                ESP_LOGW(TAG, "Failed to complete keyboard request: %s", result.error().c_str());
            }
        },
        .message_dialog_result = [this](
            esp_brookesia::system::core::AppId app_id,
            esp_brookesia::system::core::MessageDialogRequestId request_id,
            int32_t index, esp_brookesia::system::core::MessageDialogCloseReason reason) {
            auto result = complete_app_message_dialog(app_id, request_id, index, reason);
            if (!result) ESP_LOGW(TAG, "Failed to complete message dialog: %s", result.error().c_str());
        },
        .back_ui = [this]() {
            const auto foreground = foreground_app_id_.load(std::memory_order_acquire);
            if (foreground == settings_id_ && settings_adapter_) {
                return CircularShell::BackUiState{
                    .default_visible = false,
                    .edge_enabled = settings_adapter_->edge_back_enabled(),
                };
            }
            const bool registered_foreground = navigator_for(foreground) != nullptr;
            return CircularShell::BackUiState{
                .default_visible = registered_foreground &&
                                   default_back_visible_.load(std::memory_order_acquire),
                .edge_enabled = registered_foreground &&
                                edge_back_enabled_.load(std::memory_order_acquire),
                .edge_reserved = registered_foreground &&
                                 edge_back_reserved_.load(std::memory_order_acquire),
            };
        },
        .expire_back = [this]() {
            handle_back_timeout();
        },
        .developer_mode = CircularShell::DeveloperModeControl{
            .enabled = [mode = developer_mode_]() { return mode->enabled(); },
            .set_enabled = [adapter = test_adapter_.get()](bool enabled) {
                return adapter->set_developer_mode(enabled);
            },
        },
        .tick = [this]() { poll_system_input(); },
        .card_step = [this](bool left, bool inward) { return step_card(left, inward); },
        .surface_changed = [this](ShellSurface surface) { card_surface_changed(surface); },
        .brightness_read = [this]() -> std::expected<double, std::string> {
            if (!brightness_) return std::unexpected("brightness_unavailable");
            auto value = brightness_->read({semantic::CallerKind::ProductUi, "espocket.shell", 0});
            if (!value) return std::unexpected(value.error());
            return value->percent;
        },
        .brightness_set = [this](double percent) -> std::expected<double, std::string> {
            if (!brightness_) return std::unexpected("brightness_unavailable");
            auto result = brightness_->set({semantic::CallerKind::ProductUi, "espocket.shell", 0}, percent);
            if (result.status != semantic::ResultStatus::Succeeded || !result.observed)
                return std::unexpected(result.detail);
            return result.observed->percent;
        },
        .launcher_apps = [this](std::string_view language) -> std::expected<std::vector<LauncherApp>, std::string> {
            return launcher_apps(language);
        },
        .launcher_generation = [this] { return launcher_generation_.load(std::memory_order_acquire); },
        .keyboard_valid = [this](auto app, auto request) { return has_app_keyboard_request(app, request); },
        .message_dialog_valid = [this](auto app, auto request) { return has_message_dialog_request(app, request); },
        .assistant_open = [this] { open_assistant(); },
        }
    );
    auto result = install_app(shell_);
    if (!result) {
        shell_.reset();
        return std::unexpected("Failed to install Circular Shell: " + result.error());
    }
    shell_id_ = *result;
    ESP_LOGI(TAG, "Circular Shell installed");
    return {};
}

std::expected<void, std::string> System::on_start()
{
    init_runtime_navigation();
    if (card_actions_) card_actions_->close();
    card_actions_ = std::make_shared<NavigationRequestQueue>();
    if (card_samples_active_ && cards_) (void)cards_->replace_configuration({});
    card_samples_active_ = false;
    bool cards_restored = true;
    if (card_store_) {
        (void)card_store_->tick();
        if (auto restored = card_store_->restore(); !restored) {
            // A previous Owner drain must finish before reading the same key.
            // Report pending so callers can retry start; never block Core here.
            if (restored.error() == "card_storage_draining" || restored.error() == "card_storage_busy")
                return std::unexpected(restored.error());
            cards_restored = false;
            ESP_LOGW(TAG, "Card configuration not restored: %s", restored.error().c_str());
        }
    }
    if (cards_restored) {
        if (auto samples = init_card_samples(); !samples) return samples;
    }
    stopping_.store(false, std::memory_order_release);
    if (auto acceptance = prepare_package_acceptance(); !acceptance) return acceptance;
    test_snapshots_ = std::make_unique<OwnerSnapshotQueue>([this]() { return read_test_snapshot(); });
    if (test_power_input_) { test_power_input_->cancel_pending(); }
    foreground_app_id_.store(
        esp_brookesia::system::core::INVALID_APP_ID,
        std::memory_order_release
    );
    foreground_token_->store(0, std::memory_order_release);
    if (shell_id_ == esp_brookesia::system::core::INVALID_APP_ID) {
        return std::unexpected("Circular Shell is not installed");
    }

#if CONFIG_ESPOCKET_M2_LIFECYCLE_STRESS
    auto apps = list_apps();
    auto hello = std::find_if(apps.begin(), apps.end(), [](const auto &app) {
        return app.manifest.id == "espocket.app.hello";
    });
    if (hello == apps.end()) {
        return std::unexpected("Hello Native is not installed for M2 lifecycle stress");
    }
    auto stress_result = run_m2_lifecycle_stress(*this, hello->app_id);
    if (!stress_result) {
        return stress_result;
    }
#endif

    auto result = start_app(shell_id_);
    if (!result) {
        return std::unexpected("Failed to start Circular Shell: " + result.error());
    }
    auto power_result = power_key_monitor_->start();
    if (!power_result) {
        (void)stop_app(shell_id_);
        return std::unexpected("Failed to start PWR input: " + power_result.error());
    }
    display_on_.store(true, std::memory_order_release);
    foreground_restoration_.reset();
    quick_settings_cover_ = false;
    if (auto assistant = init_assistant(); !assistant) {
        ESP_LOGW(TAG, "Assistant unavailable: %s", assistant.error().c_str());
    }
    if (test_adapter_) {
        auto started = test_adapter_->start();
        if (!started) {
            ESP_LOGW(TAG, "USB Test Adapter unavailable: %s", started.error().c_str());
        }
    }
    restore_after_hardware_reset();
    return {};
}

void System::on_stop()
{
    stopping_.store(true, std::memory_order_release);
    stop_assistant();
    if (test_snapshots_) { test_snapshots_->close(); }
    stop_runtime_navigation();
    pause_card();
    if (card_actions_) card_actions_->close();
    if (test_adapter_) {
        test_adapter_->stop();
    }
    foreground_token_->store(0, std::memory_order_release);
    if (power_key_monitor_) {
        power_key_monitor_->stop();
    }

    // stop() joined the USB input worker above; Core now owns any final cleanup retry.
    if (test_touch_input_) (void)test_touch_input_->cancel();
    if (test_power_input_) test_power_input_->cancel_pending();
    using namespace esp_brookesia::system::core;
    const auto apps = list_apps();
    for (const auto &app : apps) {
        if (app.app_id == shell_id_ || app.state == AppState::Installed || app.state == AppState::Stopped) continue;
        auto result = stop_app(app.app_id);
        if (!result) ESP_LOGE(TAG, "Managed App stop failed: %s: %s", app.manifest.id.c_str(), result.error().c_str());
    }
    if (shell_id_ != INVALID_APP_ID) {
        auto result = stop_app(shell_id_);
        if (!result) ESP_LOGE(TAG, "Circular Shell stop failed: %s", result.error().c_str());
    }
    foreground_app_id_.store(INVALID_APP_ID, std::memory_order_release);
    foreground_restoration_.reset();
    quick_settings_cover_ = false;
    pending_card_.reset();
}

void System::on_deinit()
{
    shutdown_runtime_render_probe();
    stop_assistant();
    if (brightness_) brightness_->invalidate();
    brightness_.reset();
    stop_runtime_navigation();
    if (card_actions_) card_actions_->close();
    card_session_.reset();
    card_actions_.reset();
    card_factories_.clear();
    test_adapter_.reset();
    test_snapshots_.reset();
    developer_mode_.reset();
    launcher_admissions_.clear();
    launcher_generation_.fetch_add(1, std::memory_order_release);
    shell_.reset();
    settings_adapter_.reset();
    if (card_store_) card_drain_ = std::make_shared<CardStoreDrain>(card_store_->close());
    card_store_.reset();
    cards_.reset();
    settings_id_ = esp_brookesia::system::core::INVALID_APP_ID;
    decltype(page_navigators_) retired_navigators;
    {
        std::lock_guard lock(page_navigators_mutex_);
        retired_navigators = std::move(page_navigators_);
        runtime_pages_.clear();
    }
    for (const auto &[app_id, navigator] : retired_navigators) {
        navigator->stop();
        navigator->set_availability_handler({});
    }
    power_key_monitor_.reset();
    test_touch_input_.reset();
    test_power_input_.reset();
    shell_id_ = esp_brookesia::system::core::INVALID_APP_ID;
    foreground_app_id_.store(
        esp_brookesia::system::core::INVALID_APP_ID,
        std::memory_order_release
    );
    foreground_token_->store(0, std::memory_order_release);
    stopping_.store(false, std::memory_order_release);
    display_on_.store(true, std::memory_order_release);
    foreground_restoration_.reset();
    quick_settings_cover_ = false;

    product_initialized_ = false;
    product_fonts_.reset();
    stop_display();
}

} // namespace espocket
