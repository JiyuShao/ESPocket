#include "system_internal.hpp"
#include "runtime_navigation_provider.hpp"
#include "espocket/navigation_request_queue.hpp"
#include "espocket/runtime_page_adapter.hpp"
#include "espocket/declarative_card.hpp"
#include "brookesia/service_helper/system/storage.hpp"
#include "mbedtls/md.h"
#include <filesystem>
#if CONFIG_ESPOCKET_PACKAGE_ACCEPTANCE_TEST
#include "esp_system.h"
#endif

namespace espocket {
void System::init_runtime_navigation()
{
    if (runtime_requests_) runtime_requests_->close();
    runtime_requests_ = std::make_shared<NavigationRequestQueue>();
    RuntimeNavigationProvider::instance().bind([this, queue = runtime_requests_](
        const esp_brookesia::runtime::NativeArgs &arguments,
        esp_brookesia::runtime::NativeAsyncCallback reply) {
        if (arguments.size() != 1 || !std::holds_alternative<std::string>(arguments.front())) {
            reply(std::unexpected("bad_request")); return;
        }
        auto owner = get_current_runtime_app_owner();
        const auto generation = foreground_token_->load(std::memory_order_acquire);
        if (!owner || *owner != foreground_app_id_.load(std::memory_order_acquire)) {
            reply(std::unexpected("not_started")); return;
        }
        queue->enqueue(*owner, generation, static_cast<uint64_t>(esp_timer_get_time() / 1000),
            std::get<std::string>(arguments.front()), [reply = std::move(reply)](auto result) mutable {
                if (result) reply(esp_brookesia::runtime::NativeValue(std::move(*result)));
                else reply(std::unexpected(std::move(result.error())));
            });
    });
}

void System::stop_runtime_navigation()
{
    RuntimeNavigationProvider::instance().bind({});
    if (runtime_requests_) runtime_requests_->close();
}

std::shared_ptr<RuntimePageAdapter> System::runtime_adapter_for(
    esp_brookesia::system::core::AppId id) const
{
    std::lock_guard lock(page_navigators_mutex_);
    const auto found = runtime_pages_.find(id);
    return found == runtime_pages_.end() ? nullptr : found->second.adapter;
}

bool System::runtime_page_matches(esp_brookesia::system::core::AppId id) const
{
    std::string flow;
    std::shared_ptr<RuntimePageAdapter> adapter;
    {
        std::lock_guard lock(page_navigators_mutex_);
        const auto found = runtime_pages_.find(id);
        if (found == runtime_pages_.end()) return true;
        flow = found->second.flow;
        adapter = found->second.adapter;
    }
    const auto state = gui_get_screen_flow_state(id, flow);
    return state && *state == adapter->navigator()->snapshot().page_id;
}

std::expected<void, std::string> System::on_app_installed(
    const esp_brookesia::system::core::AppInfo &app)
{
    using namespace esp_brookesia::system::core;
    if (app.manifest.kind != AppKind::Runtime || !app.manifest.visible) return {};
#if CONFIG_ESPOCKET_PACKAGE_ACCEPTANCE_TEST
    if (package_acceptance_interrupt_update_ && app.manifest.id == "espocket.test.store_hello" &&
            app.manifest.version == "0.2.0") {
        ESP_LOGW("ESPocket.PackageTest", "CHECKPOINT reset with v2 pending receipt and v1 backup");
        esp_restart();
    }
    if (package_acceptance_fail_update_ && app.manifest.id == "espocket.test.store_hello" &&
            app.manifest.version == "0.2.0") {
        package_acceptance_fail_update_ = false;
        return std::unexpected("acceptance_injected_activation_failure");
    }
#endif
    const auto pending_receipt = esp_brookesia::service::helper::Storage::fs_stat(
        (std::filesystem::path(app.manifest.app_path) / ".brookesia-install.pending").generic_string(), 5000);
    if (!pending_receipt) return std::unexpected(pending_receipt.error());
    auto package = validate_installed_runtime_package(app.manifest.app_path, get_system_type(),
        runtime_package_policy(), false, pending_receipt->exists);
    if (!package) return std::unexpected(package.error());
    auto digest = package->artifact_sha256;
    if (digest.empty() && !package->members.empty()) {
        // Built-ins have no archive. Hash Core's verified, path-sorted receipt once,
        // not the files: UTF-8 relative path, NUL, 64 hex digest bytes per member.
        std::string inventory;
        for (const auto &[name, sha] : package->members) {
            inventory.append(name).push_back('\0');
            inventory.append(sha);
        }
        unsigned char hash[32];
        const auto *algorithm = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
        if (!algorithm || mbedtls_md(algorithm, reinterpret_cast<const unsigned char *>(inventory.data()),
                                     inventory.size(), hash) != 0)
            return std::unexpected("package_digest_unavailable");
        constexpr char hex[] = "0123456789abcdef";
        for (auto byte : hash) { digest += hex[byte >> 4]; digest += hex[byte & 15]; }
    }
    launcher_admissions_[app.app_id] = {app.manifest.id, app.manifest.version, std::move(digest),
                                        package->requires_developer()};
    launcher_generation_.fetch_add(1, std::memory_order_release);
    const auto path = std::filesystem::path(app.manifest.app_path) / app.manifest.resource_dir / "navigation.json";
    auto status = esp_brookesia::service::helper::Storage::fs_stat(path.generic_string(), 5000);
    if (!status) return std::unexpected(status.error());
    if (!status->exists) {
        // Only an admitted external developer package may omit navigation.
        const auto pending = esp_brookesia::service::helper::Storage::fs_stat(
            (std::filesystem::path(app.manifest.app_path) / ".brookesia-install.pending").generic_string(), 5000);
        if (!pending) return std::unexpected(pending.error());
        auto admission = validate_installed_runtime_package(app.manifest.app_path, get_system_type(),
            runtime_package_policy(), false, pending->exists);
        if (admission && admission->requires_developer()) {
            ESP_LOGI(TAG, "Runtime navigation unavailable: %s (developer package)", app.manifest.id.c_str());
            return {};
        }
        return std::unexpected("Runtime navigation declaration missing");
    }
    auto json = esp_brookesia::service::helper::Storage::fs_read_text(path.generic_string(), 5000);
    if (!json) return std::unexpected("Runtime navigation declaration missing: " + json.error());
    auto definition = decode_runtime_pages(*json);
    if (!definition) return std::unexpected(definition.error());
    if (definition->declaration.app_id != app.manifest.id) return std::unexpected("identity_mismatch");
    const auto flow = definition->screen_flow;
    const bool resume_after_reset = definition->resume_after_hardware_reset;
    const auto card_declaration = definition->declaration;
    CardModelFactory card_factory;
    if (!card_declaration.cards.empty()) {
        const auto resources = path.parent_path();
        const auto cards_json = esp_brookesia::service::helper::Storage::fs_read_text((resources / "cards.json").generic_string(), 5000);
        if (!cards_json) return std::unexpected("Runtime Card declaration missing: " + cards_json.error());
        auto cards = decode_declarative_cards(*cards_json, card_declaration);
        if (!cards) return std::unexpected(cards.error());
        card_factory = make_declarative_card_factory(std::move(*cards), resources.generic_string(),
            [this, id = app.app_id]() -> std::optional<CardMetadata> {
                const auto installed = get_app(id);
                if (!installed) return std::nullopt;
                return CardMetadata{installed->manifest.id, installed->manifest.name, installed->manifest.version};
            });
    }
    auto adapter = RuntimePageAdapter::create(std::move(*definition),
        [this, id = app.app_id](auto flow, auto action, auto from, auto to) {
            const auto before = gui_get_screen_flow_state(id, flow);
            if (!before || *before != from) return false;
            if (!gui_trigger_screen_flow(id, flow, action)) return false;
            const auto after = gui_get_screen_flow_state(id, flow);
            return after && *after == to;
        });
    if (!adapter) return std::unexpected(adapter.error());
    if (!cards_) return std::unexpected("card_registry_unavailable");
    auto registered = cards_->register_app(card_declaration);
    if (!registered && registered.error() != CardError::AlreadyRegistered) {
        return std::unexpected("card_declaration_registration_failed");
    }
    if (!registered && !cards_->update_app(card_declaration)) {
        return std::unexpected("card_declaration_update_failed");
    }
    if (card_factory) card_factories_.emplace(app.app_id, std::move(card_factory));
    if (resume_after_reset) reset_resume_apps_.insert(app.app_id);
    else reset_resume_apps_.erase(app.app_id);
    register_navigator(app.app_id, (*adapter)->navigator());
    { std::lock_guard lock(page_navigators_mutex_); runtime_pages_.emplace(app.app_id, RuntimePages{*adapter, flow}); }
    return {};
}

void System::drain_runtime_navigation()
{
    if (!runtime_requests_) return;
    runtime_requests_->drain(foreground_app_id_.load(std::memory_order_acquire),
        foreground_token_->load(std::memory_order_acquire),
        static_cast<uint64_t>(esp_timer_get_time() / 1000),
        [this](uint32_t app, std::string_view request) -> NavigationRequestQueue::Result {
            auto adapter = runtime_adapter_for(app);
            if (!adapter) return std::unexpected("page_adapter_unavailable");
            if (!runtime_page_matches(app)) return std::unexpected("invalid_state");
            return adapter->dispatch(request, static_cast<uint64_t>(esp_timer_get_time() / 1000));
        });
    const auto app = foreground_app_id_.load(std::memory_order_acquire);
    if (runtime_adapter_for(app) && !runtime_page_matches(app)) {
        default_back_visible_.store(false, std::memory_order_release);
        edge_back_enabled_.store(false, std::memory_order_release);
        edge_back_reserved_.store(false, std::memory_order_release);
    }
}
} // namespace espocket
