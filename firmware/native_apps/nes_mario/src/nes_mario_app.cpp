#include "espocket/nes_mario_app.hpp"

#include <algorithm>
#include <array>
#include <filesystem>

#include "brookesia/gui_lvgl/display_source.hpp"
#include "brookesia/service_display.hpp"
#include "esp_timer.h"
#include "nes_file_io.hpp"
#include "nes_dispatch_idle_trace.hpp"

namespace espocket {
namespace {

namespace core = esp_brookesia::system::core;
using Display = esp_brookesia::service::Display;
using DisplaySource = esp_brookesia::gui::lvgl::DisplaySource;
using Nes = esp_brookesia::emulation::Nes;
using NesHelper = esp_brookesia::service::helper::Nes;

constexpr char ROM_PATH[] = "/littlefs/roms/super_mario_bros.nes";
constexpr char SAVE_PATH[] = "/littlefs/roms/super_mario_bros.save";
constexpr char SOURCE_NAME[] = "ESPocket.Mario.NES";
constexpr uint32_t TICK_MS = 16;

extern const char nes_mario_gui_json_start[] asm("_binary_nes_mario_gui_json_start");

} // namespace

NesMarioApp::NesMarioApp()
    : nes_(Nes::get_instance())
{}

NesMarioApp::~NesMarioApp() = default;

PageDeclaration NesMarioApp::get_page_declaration() const
{
    return {.app_id = "espocket.app.nes_mario", .root_page_id = "root", .page_ids = {"root"}};
}

bool NesMarioApp::present_page(std::string_view from, std::string_view to) const
{
    return from.empty() && to == "root";
}

core::AppManifest NesMarioApp::get_manifest() const
{
    core::AppManifest manifest;
    manifest.id = "espocket.app.nes_mario";
    manifest.icon_id = "launcher_icon";
    manifest.icon_path = "images/index.json";
    manifest.resource_dir = manifest.id + "/res";
    manifest.name = "超级马里奥";
    manifest.localized_names = {{"zh_CN", "超级马里奥"}, {"en", "Super Mario"}};
    manifest.version = "0.1.0";
    manifest.kind = core::AppKind::Native;
    manifest.visible = true;
    manifest.supported_systems = {"espocket"};
    return manifest;
}

core::AppGuiDescriptor NesMarioApp::get_gui_descriptor() const
{
    return {
        .root_kind = core::GuiRootKind::JsonString,
        .root = std::string(nes_mario_gui_json_start),
        .resources = {},
        .screen_flows = {{.screen_flow = "main", .layer = core::GuiAppLayer::AppDefault}},
    };
}

std::expected<void, std::string> NesMarioApp::on_start(core::AppContext &context)
{
    const auto execution = context.system_service().execution_state();
    if (!execution) return std::unexpected("Running instance unavailable");
    instance_ = execution->instance;
    runtime_running_ = false;
    runtime_paused_ = false;
    input_mapper_.reset();
    input_ = {};
    last_touch_sequence_ = 0;
    right_mg_ = 0.0F;

    // Missing content is a usable instruction page, not a failed App launch.
    auto has_rom = mario::file_io([]() -> std::expected<bool, std::string> {
        std::error_code error;
        const bool exists = std::filesystem::is_regular_file(ROM_PATH, error);
        if (error && error != std::errc::no_such_file_or_directory) {
            return std::unexpected("Cannot read ROM: " + error.message());
        }
        return exists;
    });
    if (!has_rom) return std::unexpected(has_rom.error());
    if (!*has_rom) return {};
    // The GUI remains behind the NES display source and is shown during
    // Quick Settings restoration. Retire the missing-content instruction.
    if (auto cleared = context.gui().set_text("/root/hint", ""); !cleared) {
        return std::unexpected(cleared.error());
    }

    auto timer = context.timer().start_periodic("nes.mario.tick", TICK_MS);
    if (!timer) return std::unexpected(timer.error());
    timer_ = *timer;

    auto started = start_emulator();
    if (!started) {
        context.timer().stop(timer_);
        timer_ = 0;
        return started;
    }
    return {};
}

std::expected<void, std::string> NesMarioApp::start_emulator()
{
    if (runtime_running_) return {};
    output_name_ = DisplaySource::get_instance().output_name();
    if (output_name_.empty()) return std::unexpected("GUI display output is unavailable");

    nes_binding_ = esp_brookesia::service::ServiceManager::get_instance().bind(NesHelper::get_name().data());
    if (!nes_binding_.is_valid()) return std::unexpected("NES service is unavailable");

    Nes::Config config{
        .rom_path = ROM_PATH,
        .save_path = SAVE_PATH,
        .display_output_name = output_name_,
        .display_source_name = SOURCE_NAME,
        // Preserve the complete 8:7 picture inside the circular screen. The GUI
        // provides a separate title, control hint and Start target around it.
        .video_area = NesHelper::VideoArea{.x = 105, .y = 96, .width = 256, .height = 224},
        .video_mode = Nes::VideoMode::Native,
        .audio_mode = Nes::AudioMode::Auto,
        .auto_activate_display = false,
    };
    if (auto loaded = mario::file_io([&] { return nes_.load(std::move(config)); }); !loaded) {
        (void)nes_.stop();
        nes_binding_.release();
        return std::unexpected(loaded.error());
    }
    auto &display = Display::get_instance();
    const auto sources = display.get_sources();
    const auto source = std::find_if(sources.begin(), sources.end(), [](const auto &item) {
        return item.name == SOURCE_NAME;
    });
    if (source == sources.end()) {
        (void)nes_.stop(); nes_binding_.release();
        return std::unexpected("NES display source is unavailable");
    }
    source_id_ = source->id;
    auto selected = display.set_active_source(output_name_, SOURCE_NAME,
        Display::SourceSelectionGuard{DisplaySource::get_instance().source_id(), source_id_});
    if (!selected) {
        (void)nes_.stop(); nes_binding_.release(); source_id_ = 0;
        return selected;
    }
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    mario::fixture::start();
#endif
    if (auto started = nes_.start(); !started) {
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
        mario::fixture::stop();
#endif

        (void)restore_gui();
        (void)nes_.stop();
        nes_binding_.release();
        source_id_ = 0;
        return std::unexpected(started.error());
    }

    runtime_running_ = true;
    runtime_paused_ = false;
    imu_.start();
    return {};
}

std::expected<void, std::string> NesMarioApp::stop_emulator()
{
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    mario::fixture::stop();
#endif

    input_ = {};
    input_mapper_.reset();
    if (!runtime_running_) return {};
    auto imu_stopped = imu_.stop();
    (void)nes_.set_gamepad_state({});
    // Quiesce frame work before serializing emulator state.
    auto paused = nes_.pause();
    auto saved = paused ? mario::file_io([this] { return nes_.save(); }) : paused;
    auto restored = restore_gui();
    auto stopped = nes_.stop();
    if (!stopped) return stopped;
    runtime_running_ = false;
    runtime_paused_ = false;
    // The visual operation releases its source. Routing belongs to Display and
    // System; an exiting App must not overwrite a newer Owner's selection.
    nes_binding_.release();
    source_id_ = 0;
    output_name_.clear();
    if (!restored) return restored;
    if (!imu_stopped) return std::unexpected(imu::error_name(imu_stopped.error()));
    return saved;
}

std::expected<void, std::string> NesMarioApp::restore_gui()
{
    auto &display = Display::get_instance();
    const auto active = display.get_active_source(output_name_);
    if (!active) return std::unexpected(active.error());
    if (*active != SOURCE_NAME) return {};
    return display.set_active_source(output_name_, esp_brookesia::gui::lvgl::DISPLAY_SOURCE_NAME,
        Display::SourceSelectionGuard{source_id_, DisplaySource::get_instance().source_id()});
}

std::expected<void, std::string> NesMarioApp::on_pause(core::AppContext &)
{
    if (!runtime_running_ || runtime_paused_) return {};
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    mario::fixture::stop();
#endif

    input_ = {};
    input_mapper_.reset();
    auto cleared = nes_.set_gamepad_state({});
    auto imu_stopped = imu_.stop();
    auto paused = nes_.pause();
    if (paused) runtime_paused_ = true;
    if (!cleared) return cleared;
    if (!imu_stopped) return std::unexpected(imu::error_name(imu_stopped.error()));
    return paused;
}

std::expected<void, std::string> NesMarioApp::on_resume(core::AppContext &)
{
    if (!runtime_running_ || !runtime_paused_) return {};
    input_mapper_.reset();
    input_ = {};
    right_mg_ = 0.0F;
    if (auto cleared = nes_.set_gamepad_state({}); !cleared) return cleared;
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    mario::fixture::start();
#endif
    auto resumed = nes_.resume();
    if (!resumed) {
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
        mario::fixture::stop();
#endif
        return resumed;
    }
    imu_.start();
    runtime_paused_ = false;
    return {};
}

std::expected<void, std::string> NesMarioApp::on_stop(core::AppContext &context)
{
    auto stopped = stop_emulator();
    if (timer_) context.timer().stop(timer_);
    timer_ = 0;
    instance_ = 0;
    return stopped;
}

std::expected<void, std::string> NesMarioApp::update_input(uint64_t now_us)
{
    auto snapshot = Display::get_instance().get_touch_snapshot(output_name_);
    if (!snapshot) {
        input_mapper_.reset();
        input_ = {};
        (void)nes_.set_gamepad_state({});
        return std::unexpected(snapshot.error());
    }

    std::array<mario::TouchPoint, 1> point{};
    const bool touched = snapshot->valid && !snapshot->points.empty();
    if (touched) point[0] = {snapshot->points.front().x, snapshot->points.front().y};
    if (auto sample = imu_.read(now_us)) {
        const auto screen = imu::board_screen_acceleration(*sample);
        right_mg_ = screen.right_mg;
    }

    const auto next = input_mapper_.map(
        std::span(point).first(touched ? 1 : 0), imu_.available(), right_mg_, false
    );
    if (next != input_) {
        Nes::GamepadState gamepad{
            .up = next.up,
            .down = next.down,
            .left = next.left,
            .right = next.right,
            .a = next.a,
            .b = next.b,
            .select = next.select,
            .start = next.start,
        };
        if (auto result = nes_.set_gamepad_state(gamepad); !result) return result;
        input_ = next;
    }
    return {};
}

std::expected<void, std::string> NesMarioApp::on_timer(core::AppContext &context, core::TimerId id, std::string_view)
{
    const auto state = context.system_service().execution_state();
    if (!runtime_running_ || runtime_paused_ || id != timer_ || !state || state->instance != instance_ || state->suspended()) return {};
    const auto now_us = static_cast<uint64_t>(esp_timer_get_time());
    auto updated = update_input(now_us);
    if (!updated) return updated;

    auto snapshot = Display::get_instance().get_touch_snapshot(output_name_);
    if (snapshot && snapshot->valid && !snapshot->points.empty() && snapshot->sequence != last_touch_sequence_) {
        if (state->activity_epoch) context.system_service().report_user_activity(instance_, *state->activity_epoch);
        last_touch_sequence_ = snapshot->sequence;
    }
    return {};
}

} // namespace espocket
