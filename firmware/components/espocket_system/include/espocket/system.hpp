#pragma once

#include <atomic>
#include <cstdint>
#include <expected>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "brookesia/service_manager/service/manager.hpp"
#include "brookesia/system_core.hpp"
#include "espocket/page_navigator.hpp"
#include "espocket/native_page_installation.hpp"
#include "espocket/card_registry.hpp"
#include "espocket/card_model.hpp"
#include "espocket/brightness.hpp"
#include "espocket/foreground_restoration.hpp"

namespace esp_brookesia::app::settings { struct ProductSettingsBridge; }

namespace espocket {

namespace hid { class Endpoint; }

class CircularShell;
class AssistantRuntime;
class AssistantProvider;
struct AssistantAcceptanceState;
struct CapabilityRequest;
struct AssistantOwnerWork;
class PowerKeyMonitor;
class ProductFonts;
class TestInputQueue;
class TouchInputSequence;
class OwnerSnapshotQueue;
struct TouchInputStep;
class PageNavigator;
class DeveloperMode;
class InteractionTestAdapter;
class SettingsNavigationAdapter;
class RuntimePageAdapter;
class NavigationRequestQueue;
class CardConfigurationStore;
class CardStoreDrain;
struct CardPersistenceResult;
class ResetResumeCheckpoint;
class CardSession;
struct TestSnapshot;
struct LauncherApp;
enum class ShellSurface : uint8_t;

class System final : public esp_brookesia::system::core::System {
public:
    System();
    ~System() override;
    std::expected<void, std::string> init();
    void report_startup_failure(std::string_view reason);
    bool runtime_stop_failed() const { return runtime_stop_failed_.load(std::memory_order_acquire); }
    std::expected<PageSnapshot, std::string> foreground_page_snapshot() const;
    std::expected<InstalledPageApp, std::string> install_navigated_app(
        std::shared_ptr<esp_brookesia::system::core::IApp> app,
        PageDeclaration declaration,
        PageNavigator::Presenter presenter,
        CardModelFactory cards = {}
    );
    // Serialized Core request; success here means admitted, not persisted.
    std::expected<uint64_t, std::string> request_cards_configuration(CardConfiguration configuration);
    std::expected<CardPersistenceResult, std::string> observe_cards_configuration(uint64_t request);
    CardConfiguration card_configuration() const;
    std::vector<CardKey> available_cards() const;
    std::expected<void, std::string> update_navigated_declaration(
        esp_brookesia::system::core::AppId id, PageDeclaration declaration);

protected:
    esp_brookesia::system::core::SystemInfo on_get_system_info() const override;
    std::expected<void, std::string> on_init() override;
    std::expected<void, std::string> on_start() override;
    void on_stop() override;
    void on_deinit() override;
    std::expected<void, std::string> on_app_installed(
        const esp_brookesia::system::core::AppInfo &app) override;
    std::expected<void, std::string> on_app_uninstalled(
        const esp_brookesia::system::core::AppInfo &app
    ) override;
    void on_app_content_invalidated(
        const esp_brookesia::system::core::AppInfo &app) override;
    void on_app_replacement_prepared(
        const esp_brookesia::system::core::AppInfo &old_app
    ) override;
    std::expected<void, std::string> on_app_replaced(
        const esp_brookesia::system::core::AppInfo &old_app,
        const esp_brookesia::system::core::AppInfo &new_app
    ) override;
    std::expected<void, std::string> on_app_replacement_committed(
        const esp_brookesia::system::core::AppInfo &old_app,
        const esp_brookesia::system::core::AppInfo &new_app
    ) override;
    std::expected<void, std::string> on_app_replacement_rolled_back(
        const esp_brookesia::system::core::AppInfo &failed_app,
        const esp_brookesia::system::core::AppInfo &restored_app
    ) override;
    std::expected<void, std::string> on_app_started(
        const esp_brookesia::system::core::AppInfo &app
    ) override;
    void on_app_start_failed(
        const esp_brookesia::system::core::AppInfo &app,
        std::string_view reason
    ) override;
    void on_app_stopped(const esp_brookesia::system::core::AppInfo &app) override;
    void on_app_stop_failed(
        const esp_brookesia::system::core::AppInfo &app,
        std::string_view reason
    ) override;
    std::expected<void, std::string> on_show_app_loading(esp_brookesia::system::core::AppId app_id) override;
    void on_hide_app_loading(esp_brookesia::system::core::AppId app_id) override;
    std::expected<void, std::string> on_show_app_keyboard(
        esp_brookesia::system::core::AppId app_id,
        esp_brookesia::system::core::KeyboardRequestId request_id,
        const esp_brookesia::system::core::KeyboardRequestOptions &options
    ) override;
    void on_hide_app_keyboard(
        esp_brookesia::system::core::AppId app_id,
        esp_brookesia::system::core::KeyboardRequestId request_id
    ) override;

    std::expected<void, std::string> on_show_message_dialog(
        esp_brookesia::system::core::AppId app_id,
        esp_brookesia::system::core::MessageDialogRequestId request_id,
        const esp_brookesia::system::core::MessageDialogOptions &options) override;
    std::expected<void, std::string> on_update_message_dialog(
        esp_brookesia::system::core::AppId app_id,
        esp_brookesia::system::core::MessageDialogRequestId request_id,
        const esp_brookesia::system::core::MessageDialogOptions &options) override;
    void on_hide_message_dialog(esp_brookesia::system::core::AppId app_id,
        esp_brookesia::system::core::MessageDialogRequestId request_id) override;

private:
    std::unique_ptr<ProductFonts> product_fonts_;
    bool product_initialized_ = false;
    std::expected<void, std::string> init_product_theme();
    std::expected<void, std::string> restore_product_theme();
    void init_cards();
    std::expected<void, std::string> init_card_samples();
    std::expected<void, std::string> step_card(bool left, bool inward);
    void card_surface_changed(ShellSurface surface);
    void drain_card_actions();
    void pause_card();
    std::expected<void, std::string> resume_card();
    void init_runtime_navigation();
    void stop_runtime_navigation();
    void drain_runtime_navigation();
    std::shared_ptr<RuntimePageAdapter> runtime_adapter_for(esp_brookesia::system::core::AppId id) const;
    bool runtime_page_matches(esp_brookesia::system::core::AppId id) const;
    std::expected<TestSnapshot, std::string> read_test_snapshot() const;
    std::expected<void, std::string> start_display();
    void stop_display();
    std::expected<void, std::string> start_test_touch(std::vector<TouchInputStep> steps);
    std::expected<void, std::string> tick_test_touch();
    std::expected<void, std::string> release_test_input();
    void poll_system_input();
    std::expected<void, std::string> init_assistant();
    void tick_assistant();
    void stop_assistant();
    void open_assistant();
    std::expected<void,std::string> request_assistant_acceptance();
    void tick_assistant_acceptance();
    std::atomic_bool assistant_acceptance_requested_{false};
    std::shared_ptr<AssistantAcceptanceState> assistant_acceptance_;
    void assistant_screen_off();
    bool assistant_holds_display() const;
    std::unique_ptr<AssistantRuntime> assistant_;
    std::unique_ptr<AssistantProvider> assistant_provider_;
    std::expected<AssistantOwnerWork,std::string> prepare_assistant_capability(const CapabilityRequest &request);
    struct PendingAssistantSettingsPage { uint64_t session; uint32_t app_id; std::string page_id; };
    std::optional<PendingAssistantSettingsPage> pending_assistant_settings_page_;
    std::atomic<uint64_t> display_transition_generation_{0};
    std::atomic<uint32_t> display_power_jobs_pending_{0};
    std::expected<void,std::string> publish_display_on(bool on);
    std::expected<void,std::string> request_home();
    std::shared_ptr<NavigationRequestQueue> assistant_requests_;
    std::expected<void, std::string> prepare_package_acceptance();
    void tick_package_acceptance(uint64_t now_ms);
    std::expected<std::vector<LauncherApp>, std::string> launcher_apps(std::string_view language) const;
    uint8_t package_acceptance_phase_ = 0;
    uint64_t package_acceptance_at_ms_ = 0;
    bool package_acceptance_original_mode_ = false;
    bool package_acceptance_rebooted_ = false;
    bool package_acceptance_fail_update_ = false;
    bool package_acceptance_interrupt_update_ = false;
    std::string package_acceptance_data_path_;
    void tick_runtime_package_policy(bool developer_enabled, uint64_t now_ms);
    void handle_power_short_press();
    void handle_screen_timeout();
    void handle_back();
    struct NavigationBackReceipt { std::shared_ptr<const BackReceipt> navigator; };
    std::expected<NavigationBackReceipt, std::string> request_navigation_back(
        RunningInstanceIdentity instance, const PageSnapshot &target,
        const std::shared_ptr<PageNavigator> &owner);
    void handle_back_timeout();
    std::expected<void, std::string> launch_app(std::string_view manifest_id, ShellSurface source);
    std::expected<void, std::string> set_display_on(bool on);
    std::expected<void, std::string> set_quick_settings_display(bool visible, bool restore);
    esp_brookesia::app::settings::ProductSettingsBridge make_settings_bridge();
    uint32_t read_screen_timeout_seconds() const;
    std::expected<void, std::string> set_screen_timeout_seconds(uint32_t seconds);
    std::string read_device_name() const;
    std::expected<void, std::string> set_device_name(std::string name);
    std::expected<void, std::string> reset_product_settings();
    void sync_foreground_suspension();
    void show_watch_face();
    void restore_surface(ShellSurface surface);
    void init_reset_resume();
    void remember_reset_resume(const esp_brookesia::system::core::AppInfo &app);
    void clear_reset_resume();
    void restore_after_hardware_reset();
    std::optional<RunningInstanceIdentity> current_foreground_instance() const;
    void clear_foreground(const esp_brookesia::system::core::AppInfo &app);
    void restore_home_after_lifecycle(const esp_brookesia::system::core::AppInfo &app);
    std::shared_ptr<PageNavigator> navigator_for(esp_brookesia::system::core::AppId app_id) const;
    void remember_replaced_card_state(std::string_view app_id);
    std::expected<void, std::string> restore_replaced_card_state(std::string_view app_id);
    void register_navigator(
        esp_brookesia::system::core::AppId app_id,
        std::shared_ptr<PageNavigator> navigator
    );


    esp_brookesia::service::ServiceBinding display_binding_;
    std::shared_ptr<CircularShell> shell_;
    std::shared_ptr<SettingsNavigationAdapter> settings_adapter_;
    esp_brookesia::system::core::AppId settings_id_ = esp_brookesia::system::core::INVALID_APP_ID;
    std::unordered_map<esp_brookesia::system::core::AppId, std::shared_ptr<PageNavigator>> page_navigators_;
    mutable std::mutex page_navigators_mutex_;
    struct RuntimePages { std::shared_ptr<RuntimePageAdapter> adapter; std::string flow; };
    std::unordered_map<esp_brookesia::system::core::AppId, RuntimePages> runtime_pages_;
    std::shared_ptr<NavigationRequestQueue> runtime_requests_;
    std::unique_ptr<CardRegistry> cards_;
    std::unique_ptr<CardConfigurationStore> card_store_;
    std::shared_ptr<CardStoreDrain> card_drain_;
    std::unique_ptr<ResetResumeCheckpoint> reset_resume_;
    std::unordered_set<esp_brookesia::system::core::AppId> reset_resume_apps_;
    bool card_samples_active_ = false;
    std::unique_ptr<CardSession> card_session_;
    std::shared_ptr<NavigationRequestQueue> card_actions_;
    struct ReplacedCardState {
        std::string app_id;
        PageDeclaration declaration;
        CardConfiguration configuration;
        bool had_declaration = true;
    };
    std::optional<ReplacedCardState> replaced_card_state_;
    std::unordered_map<esp_brookesia::system::core::AppId, CardModelFactory> card_factories_;
    uint64_t card_generation_ = 0;
    uint64_t next_card_generation_ = 0;
    esp_brookesia::system::core::AppId card_owner_id_ = esp_brookesia::system::core::INVALID_APP_ID;
    std::optional<CardKey> pending_card_;
    std::shared_ptr<DeveloperMode> developer_mode_;
    std::shared_ptr<hid::Endpoint> ble_endpoint_;
    mutable std::mutex product_settings_mutex_;
    std::atomic<uint32_t> screen_timeout_seconds_{30};
    std::string device_name_;
    std::string ble_selected_peer_;
    struct LauncherAdmission {
        std::string manifest_id;
        std::string version;
        std::string artifact_sha256;
        bool requires_developer = false;
    };
    // Admission is cached only from Core install/discovery hooks. Core still
    // revalidates the bytes at start; Launcher never treats this as a trust root.
    std::unordered_map<esp_brookesia::system::core::AppId, LauncherAdmission> launcher_admissions_;
    std::atomic<uint64_t> launcher_generation_ = 0;
    std::unique_ptr<InteractionTestAdapter> test_adapter_;
    std::unique_ptr<OwnerSnapshotQueue> test_snapshots_;
    std::unique_ptr<PowerKeyMonitor> power_key_monitor_;
    std::unique_ptr<TestInputQueue> test_power_input_;
    std::unique_ptr<TouchInputSequence> test_touch_input_;
    std::atomic<uint64_t> test_touch_cancellation_epoch_ = 0;
    std::shared_ptr<std::atomic<uint64_t>> foreground_token_ =
        std::make_shared<std::atomic<uint64_t>>(0);
    esp_brookesia::system::core::AppId shell_id_ = esp_brookesia::system::core::INVALID_APP_ID;
    std::atomic_bool default_back_visible_ = false;
    std::atomic_bool edge_back_enabled_ = false;
    std::atomic_bool edge_back_reserved_ = false;
    std::atomic<esp_brookesia::system::core::AppId> foreground_app_id_{
        esp_brookesia::system::core::INVALID_APP_ID
    };
    uint64_t foreground_generation_ = 0;
    uint32_t display_width_ = 0;
    uint32_t display_height_ = 0;
    uint32_t display_output_id_ = 0;
    std::unique_ptr<semantic::Brightness> brightness_;
    bool display_started_ = false;
    bool package_developer_was_enabled_ = true;
    uint64_t package_policy_retry_at_ms_ = 0;
    uint32_t package_policy_retry_delay_ms_ = 1000;
    std::atomic_bool display_on_ = true;
    bool quick_settings_cover_ = false; // Product reason; Core owns lifecycle transitions.
    ForegroundRestorationProjection foreground_restoration_;
    bool startup_failed_ = false;
    std::atomic_bool stopping_ = false;
    std::atomic_bool runtime_stop_failed_ = false;
};

} // namespace espocket
