#include "espocket/interaction_test_adapter.hpp"
#include "espocket/usb_connection_watchdog.hpp"
#include "usb_frame.hpp"

#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <utility>

#include "boost/json.hpp"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_app_desc.h"
#include "esp_ota_ops.h"
#include "esp_partition.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_lv_adapter.h"
#include "freertos/idf_additions.h"
#include "esp_log.h"

namespace espocket {
namespace {

constexpr char TAG[] = "ESPocket.Test";
constexpr std::string_view FRAME_PREFIX = detail::TEST_FRAME_PREFIX;
constexpr size_t MAX_LINE_SIZE = 1024;
// Synchronous screenshot rendering exceeded the former 8 KiB USB stack.
// Keep the render caller's stack in PSRAM, alongside the capture buffer.
constexpr uint32_t USB_TASK_STACK_BYTES = 32 * 1024;
// Keep accepted input schedulable while the display adapter renders a frame.
// The bounded USB read still yields between ticks; do not extend trace deadlines.
constexpr UBaseType_t USB_TASK_PRIORITY = ESP_LV_ADAPTER_DEFAULT_TASK_PRIORITY;

std::optional<uint64_t> unsigned_field(const boost::json::object &object, std::string_view key)
{
    const auto *value = object.if_contains(key);
    if (value == nullptr) {
        return std::nullopt;
    }
    if (value->is_uint64()) {
        return value->as_uint64();
    }
    if (value->is_int64() && value->as_int64() >= 0) {
        return static_cast<uint64_t>(value->as_int64());
    }
    return std::nullopt;
}

} // namespace

struct InteractionTestAdapter::ModeRequest {
    enum class State : uint8_t { Pending, Started, Cancelled, Done };

    explicit ModeRequest(bool requested_enabled) : enabled(requested_enabled)
    {
        completed = xSemaphoreCreateBinary();
    }

    ~ModeRequest()
    {
        if (completed != nullptr) {
            vSemaphoreDelete(completed);
        }
    }

    bool enabled;
    SemaphoreHandle_t completed = nullptr;
    std::expected<void, std::string> result;
    std::atomic<State> state = State::Pending;
};

InteractionTestAdapter::InteractionTestAdapter(std::shared_ptr<DeveloperMode> mode,
                                             TestProtocol::SnapshotReader snapshot_reader,
                                             TestProtocol::Command power_short,
                                             TestProtocol::Command release,
                                             TestProtocol::TouchCommand touch,
                                             TestProtocol::Command input_tick,
                                             TestProtocol::ScreenshotReader screenshot_reader,
                                             TestProtocol::Command assistant_acceptance)
    : mode_(std::move(mode)), snapshot_reader_(std::move(snapshot_reader)),
      power_short_(std::move(power_short)), release_(std::move(release)), touch_(std::move(touch)),
      input_tick_(std::move(input_tick)), screenshot_reader_(std::move(screenshot_reader)),
      assistant_acceptance_(std::move(assistant_acceptance))
{}

InteractionTestAdapter::~InteractionTestAdapter()
{
    stop();
}

std::expected<void, std::string> InteractionTestAdapter::start()
{
    if (running_.load(std::memory_order_acquire)) {
        return {};
    }
    if (!mode_) {
        return std::unexpected("Developer mode control is unavailable");
    }
    if (usb_serial_jtag_is_driver_installed()) {
        return std::unexpected("USB Serial/JTAG is already owned by another input reader");
    }
    stopped_ = xSemaphoreCreateBinary();
    if (stopped_ == nullptr) {
        return std::unexpected("USB test stop semaphore allocation failed");
    }
    std::array<char, 65> image_sha{};
    esp_app_get_elf_sha256(image_sha.data(), image_sha.size());
    protocol_ = std::make_unique<TestProtocol>(*mode_, std::string(image_sha.data()), snapshot_reader_,
                                              power_short_, release_, touch_, screenshot_reader_, TestProtocol::Clock{}, assistant_acceptance_);
    running_.store(true, std::memory_order_release);
    driver_ready_.store(false, std::memory_order_release);
    const auto created = xTaskCreateWithCaps(task_entry, "espocket_test_usb", USB_TASK_STACK_BYTES,
                                             this, USB_TASK_PRIORITY, &task_, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (created != pdPASS) {
        running_.store(false, std::memory_order_release);
        protocol_.reset();
        vSemaphoreDelete(stopped_);
        stopped_ = nullptr;
        return std::unexpected("USB test task creation failed");
    }
    usb_serial_jtag_driver_config_t config = {
        // A 512-byte pixel chunk becomes 1024 hex characters plus its envelope.
        // Enqueue the complete response atomically with respect to console writers.
        .tx_buffer_size = 2048,
        .rx_buffer_size = 512,
    };
    const auto installed = usb_serial_jtag_driver_install(&config);
    if (installed != ESP_OK) {
        ESP_LOGW(TAG, "USB transport unavailable; device developer-mode control remains active");
        return std::unexpected(std::string("USB test driver install failed: ") +
                               esp_err_to_name(installed));
    }
    driver_owned_ = true;
    // Direct console FIFO writes can interleave with the driver's TX ISR.
    // Route console bytes and complete response frames through the same queue.
    usb_serial_jtag_vfs_use_driver();
    driver_ready_.store(true, std::memory_order_release);
    ESP_LOGI(TAG, "USB Test Adapter ready; developer mode %s",
             mode_->enabled() ? "enabled" : "disabled");
    return {};
}

void InteractionTestAdapter::stop()
{
    if (!running_.exchange(false, std::memory_order_acq_rel)) {
        return;
    }
    driver_ready_.store(false, std::memory_order_release);
    if (stopped_ != nullptr && xSemaphoreTake(stopped_, pdMS_TO_TICKS(1000)) != pdTRUE) {
        ESP_LOGW(TAG, "USB Test Adapter task is still stopping");
        xSemaphoreTake(stopped_, portMAX_DELAY);
    }
    std::shared_ptr<ModeRequest> pending_request;
    {
        std::lock_guard lock(mode_request_mutex_);
        pending_request.swap(pending_mode_request_);
    }
    if (pending_request) {
        pending_request->state.store(ModeRequest::State::Cancelled, std::memory_order_release);
        pending_request->result = std::unexpected("Developer mode worker stopped");
        xSemaphoreGive(pending_request->completed);
    }
    task_ = nullptr;
    protocol_.reset();
    if (stopped_ != nullptr) {
        vSemaphoreDelete(stopped_);
        stopped_ = nullptr;
    }
    if (driver_owned_) {
        usb_serial_jtag_vfs_use_nonblocking();
        usb_serial_jtag_driver_uninstall();
        driver_owned_ = false;
    }
}

std::expected<void, std::string> InteractionTestAdapter::set_developer_mode(bool enabled)
{
    if (!running_.load(std::memory_order_acquire)) {
        return std::unexpected("Developer mode worker is unavailable");
    }
    auto request = std::make_shared<ModeRequest>(enabled);
    if (request->completed == nullptr) {
        return std::unexpected("Developer mode request allocation failed");
    }
    {
        std::lock_guard lock(mode_request_mutex_);
        if (pending_mode_request_) {
            return std::unexpected("Developer mode request is busy");
        }
        pending_mode_request_ = request;
    }
    if (xSemaphoreTake(request->completed, pdMS_TO_TICKS(5000)) != pdTRUE) {
        auto pending = ModeRequest::State::Pending;
        if (request->state.compare_exchange_strong(pending, ModeRequest::State::Cancelled)) {
            return std::unexpected("Developer mode storage timed out before it started");
        }
        // An NVS write already started; wait for its real result instead of
        // reporting a timeout while the gate could still change.
        xSemaphoreTake(request->completed, portMAX_DELAY);
    }
    return request->result;
}

void InteractionTestAdapter::task_entry(void *context)
{
    auto *self = static_cast<InteractionTestAdapter *>(context);
    self->run();
    xSemaphoreGive(self->stopped_);
    vTaskDeleteWithCaps(nullptr);
}

void InteractionTestAdapter::run()
{
    std::string line;
    line.reserve(256);
    std::array<uint8_t, 256> buffer{};
    bool discarding_oversized_line = false;
    bool was_connected = false;
    UsbConnectionWatchdog link;
    while (running_.load(std::memory_order_acquire)) {
        protocol_->expire_screenshot();
        std::shared_ptr<ModeRequest> mode_request;
        {
            std::lock_guard lock(mode_request_mutex_);
            mode_request.swap(pending_mode_request_);
        }
        if (mode_request) {
            auto pending = ModeRequest::State::Pending;
            if (mode_request->state.compare_exchange_strong(pending, ModeRequest::State::Started)) {
                mode_request->result = mode_->set_enabled(mode_request->enabled);
            }
            mode_request->state.store(ModeRequest::State::Done, std::memory_order_release);
            xSemaphoreGive(mode_request->completed);
        }
        if (!driver_ready_.load(std::memory_order_acquire)) {
            vTaskDelay(pdMS_TO_TICKS(20));
            continue;
        }
        const bool connected = link.observe(usb_serial_jtag_is_connected(),
            static_cast<uint64_t>(xTaskGetTickCount()) * portTICK_PERIOD_MS);
        if (was_connected && !connected) {
            ESP_LOGI(TAG, "USB sustained disconnect: clearing input and screenshot");
            line.clear();
            discarding_oversized_line = false;
        }
        if (!connected || !mode_->enabled()) {
            protocol_->clear_screenshot();
            if (release_) { (void)release_(); }
        }
        if (connected && mode_->enabled() && input_tick_) {
            auto result = input_tick_();
            if (!result) { ESP_LOGW(TAG, "Synthetic input tick failed: %s", result.error().c_str()); }
        }
        was_connected = connected;
        const int count = usb_serial_jtag_read_bytes(buffer.data(), buffer.size(), pdMS_TO_TICKS(20));
        for (int i = 0; i < count; ++i) {
            const char ch = static_cast<char>(buffer[static_cast<size_t>(i)]);
            if (ch == '\n') {
                if (discarding_oversized_line) {
                    discarding_oversized_line = false;
                    line.clear();
                    continue;
                }
                if (!line.empty() && line.back() == '\r') {
                    line.pop_back();
                }
                handle_line(line);
                line.clear();
            } else if (discarding_oversized_line) {
                continue;
            } else if (line.size() < MAX_LINE_SIZE) {
                line.push_back(ch);
            } else {
                line.clear();
                discarding_oversized_line = true;
                send_error(0, "bad_request");
            }
        }
    }
    if (release_) {
        for (int attempt = 0; attempt < 5; ++attempt) {
            auto cleaned = release_();
            if (cleaned) { break; }
            ESP_LOGW(TAG, "Input cleanup during stop failed: %s", cleaned.error().c_str());
            vTaskDelay(pdMS_TO_TICKS(20));
        }
    }
}

void InteractionTestAdapter::handle_line(std::string_view line)
{
    if (!line.starts_with(FRAME_PREFIX)) {
        return;
    }
    boost::system::error_code error;
    auto request = boost::json::parse(line.substr(FRAME_PREFIX.size()), error);
    if (error || !request.is_object()) {
        send_error(0, "bad_request");
        return;
    }
    const auto &object = request.as_object();
    const auto request_id = unsigned_field(object, "request_id");
    const auto version = unsigned_field(object, "version");
    const auto *op = object.if_contains("op");
    if (!request_id || !version || *version > UINT32_MAX || op == nullptr || !op->is_string()) {
        send_error(request_id.value_or(0), "bad_request");
        return;
    }
    const auto &operation = op->as_string();
    if (operation=="acceptance.assistant" && object.size()!=3) {
        send_error(*request_id,"bad_request");return;
    }
    std::vector<TouchInputStep> steps;
    uint64_t capture_id = 0, offset = 0, length = 0;
    if (operation == "screenshot.read") {
        auto id = unsigned_field(object, "capture_id");
        auto start = unsigned_field(object, "offset");
        auto count = unsigned_field(object, "length");
        if (!id || !start || !count) { send_error(*request_id, "bad_request"); return; }
        capture_id = *id; offset = *start; length = *count;
    }
    if (operation == "stimulus.touch") {
        const auto *trace = object.if_contains("points");
        if (!trace || !trace->is_array() || trace->as_array().size() > 16) {
            send_error(*request_id, "bad_request");
            return;
        }
        for (const auto &value : trace->as_array()) {
            if (!value.is_object()) { send_error(*request_id, "bad_request"); return; }
            const auto &point = value.as_object();
            auto x = unsigned_field(point, "x");
            auto y = unsigned_field(point, "y");
            auto elapsed = unsigned_field(point, "elapsedMs");
            const auto *pressed = point.if_contains("pressed");
            if (!x || !y || !elapsed || *x > INT32_MAX || *y > INT32_MAX || *elapsed > UINT32_MAX ||
                    !pressed || !pressed->is_bool()) {
                send_error(*request_id, "bad_request"); return;
            }
            steps.push_back({static_cast<int32_t>(*x), static_cast<int32_t>(*y),
                             static_cast<uint32_t>(*elapsed), pressed->as_bool()});
        }
    }
    const auto reply = protocol_->dispatch(static_cast<uint32_t>(*version),
                                           std::string_view(operation.data(), operation.size()), std::move(steps),
                                           capture_id, offset, length);
    boost::json::object response = {
        {"version", TestProtocol::VERSION},
        {"request_id", *request_id},
        {"ok", reply.ok},
    };
    if (reply.ok) {
        if (reply.screenshot) {
            const auto &frame = *reply.screenshot;
            response["screenshot"] = boost::json::object{
                {"capture_id", reply.capture_id}, {"width", frame.width}, {"height", frame.height},
                {"size", frame.size}, {"format", "rgb565le"}, {"sha256", frame.sha256},
            };
        } else if (!reply.pixel_hex.empty()) {
            response["capture_id"] = reply.capture_id;
            response["offset"] = reply.offset;
            response["pixel_hex"] = reply.pixel_hex;
        } else if (reply.snapshot) {
            const auto &state = *reply.snapshot;
            response["snapshot"] = boost::json::object{
                {"seq", state.seq}, {"surface", state.surface}, {"display", state.display},
                {"foregroundAppId", state.foreground_app_id}, {"pageId", state.page_id},
                {"canBack", state.can_back}, {"backPending", state.back_pending},
                {"inputBusy", state.input_busy},
                {"navigationAvailable", state.navigation_available},
                {"packageId", state.package_id},
                {"packageVersion", state.package_version},
                {"packageSha256", state.package_sha256},
                {"runtimeInstance", state.runtime_instance},
            };
        } else if (!reply.image_identity.empty()) {
            response["image_identity"] = reply.image_identity;
            // Only screenshot clients request the full running image digest;
            // hashing the App partition is unnecessary on ordinary hello calls.
            const auto *proof = object.if_contains("image_proof");
            if (proof && proof->is_bool() && proof->as_bool()) {
                const auto *partition = esp_ota_get_running_partition();
                std::array<uint8_t, 32> image_hash{};
                if (!partition || esp_partition_get_sha256(partition, image_hash.data()) != ESP_OK) {
                    send_error(*request_id, "internal"); return;
                }
                const auto hex = [](const auto &bytes) {
                    constexpr char digits[] = "0123456789abcdef";
                    std::string result;
                    for (auto byte : bytes) {
                        result += digits[byte >> 4];
                        result += digits[byte & 15];
                    }
                    return result;
                };
                response["image_sha256"] = hex(image_hash);
                response["elf_sha256"] = hex(esp_app_get_description()->app_elf_sha256);
            }
            boost::json::array capabilities;
            for (const auto &capability : reply.capabilities) {
                capabilities.emplace_back(capability);
            }
            response["capabilities"] = std::move(capabilities);
        }
    } else {
        response["error_code"] = reply.error_code;
    }
    send_line(detail::encode_usb_response(boost::json::serialize(response)));
}

void InteractionTestAdapter::send_error(uint64_t request_id, std::string_view code)
{
    boost::json::object response = {
        {"version", TestProtocol::VERSION},
        {"request_id", request_id},
        {"ok", false},
        {"error_code", code},
    };
    send_line(detail::encode_usb_response(boost::json::serialize(response)));
}

void InteractionTestAdapter::send_line(std::string_view line)
{
    size_t written = 0;
    while (written < line.size() && running_.load(std::memory_order_acquire)) {
        const int count = usb_serial_jtag_write_bytes(
            line.data() + written, line.size() - written, pdMS_TO_TICKS(100)
        );
        if (count <= 0) {
            ESP_LOGW(TAG, "USB Test Adapter response write failed");
            if (release_) { (void)release_(); }
            return;
        }
        written += static_cast<size_t>(count);
    }
}

} // namespace espocket
