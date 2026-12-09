#include "host_platform.hpp"

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <random>
#include <regex>
#include <sstream>
#include <stdexcept>

namespace espocket::host {
namespace {

std::string field(std::string_view json, std::string_view key)
{
    const std::regex pattern("\\\"" + std::string(key) + "\\\"\\s*:\\s*\\\"([^\\\"]*)\\\"");
    std::cmatch match;
    const std::string text(json);
    return std::regex_search(text.c_str(), match, pattern) ? match[1].str() : "";
}

std::optional<uint64_t> number(std::string_view json, std::string_view key)
{
    const std::regex pattern("\\\"" + std::string(key) + "\\\"\\s*:\\s*([0-9]+)");
    std::cmatch match;
    const std::string text(json);
    if (!std::regex_search(text.c_str(), match, pattern)) return std::nullopt;
    try { return std::stoull(match[1].str()); } catch (...) { return std::nullopt; }
}

bool has_key(std::string_view json, std::string_view key)
{
    return json.find('"' + std::string(key) + '"') != std::string_view::npos;
}

std::string bool_json(bool value) { return value ? "true" : "false"; }

} // namespace

Platform::Platform(std::filesystem::path evidence_root)
{
    std::error_code error;
    std::filesystem::create_directories(evidence_root, error);
    if (error) throw std::runtime_error("cannot create evidence root");
    std::mt19937_64 random(std::random_device{}());
    const auto stamp = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();
    attempt_root_ = std::move(evidence_root) / (std::to_string(stamp) + "-" + std::to_string(random()));
    std::filesystem::create_directories(attempt_root_ / "storage/nvs", error);
    std::filesystem::create_directories(attempt_root_ / "storage/runtime", error);
    std::filesystem::create_directories(attempt_root_ / "storage/appdata", error);
    std::filesystem::create_directories(attempt_root_ / "storage/cache", error);
    if (error) throw std::runtime_error("cannot create attempt storage");
    commands_.open(attempt_root_ / "command.jsonl");
    if (!commands_) throw std::runtime_error("cannot open command log");
    std::ofstream(attempt_root_ / "attempt.json")
        << "{\"attemptId\":\"" << json_escape(attempt_root_.filename().string())
        << "\",\"backend\":\"Host\",\"width\":466,\"height\":466}\n";
    write_snapshot("snapshot.initial.json");
}

Platform::~Platform()
{
    if (!stopped_) {
        (void)release();
        write_snapshot("snapshot.final.json");
        write_report("FAIL", "eof_or_exception");
    }
}

Reply Platform::fail(std::string_view error) const
{
    return {false, std::string(error), "{}", 0, {}};
}

Reply Platform::success(std::string body) const { return {true, {}, std::move(body), 0, {}}; }

Reply Platform::hello() const
{
    return success("{\"image_identity\":\"espocket-host\",\"capabilities\":[\"hello\",\"snapshot\",\"stimulus.touch\",\"stimulus.powerShort\",\"input_tick\",\"screenshot\",\"screenshot.read\",\"release\",\"stop\"]}");
}

Reply Platform::snapshot_reply()
{
    ++snapshot_.seq;
    std::ostringstream body;
    body << "{\"snapshot\":{\"seq\":" << snapshot_.seq
         << ",\"observationSeq\":" << snapshot_.seq
         << ",\"stateRevision\":" << snapshot_.state_revision
         << ",\"frameRevision\":" << snapshot_.frame_revision
         << ",\"surface\":\"" << json_escape(snapshot_.surface)
         << "\",\"display\":" << bool_json(snapshot_.display)
         << ",\"foregroundAppId\":\"" << json_escape(snapshot_.foreground_app_id)
         << "\",\"pageId\":\"" << json_escape(snapshot_.page_id)
         << "\",\"canBack\":" << bool_json(snapshot_.can_back)
         << ",\"backPending\":" << bool_json(snapshot_.back_pending)
         << ",\"inputBusy\":" << bool_json(snapshot_.input_busy)
         << ",\"navigationAvailable\":" << bool_json(snapshot_.navigation_available) << "}}";
    return success(body.str());
}

Reply Platform::touch(std::string_view line)
{
    if (!has_key(line, "points") || line.find('[') == std::string_view::npos) return fail("bad_request");
    if (line.find("\"x\":466") != std::string_view::npos || line.find("\"y\":466") != std::string_view::npos)
        return fail("bad_request");
    if (snapshot_.input_busy) return fail("busy");
    snapshot_.input_busy = true;
    if (snapshot_.surface == "watch_face") {
        snapshot_.surface = "launcher";
        snapshot_.foreground_app_id.clear(); snapshot_.page_id.clear(); snapshot_.can_back = false;
    } else if (snapshot_.surface == "launcher" && snapshot_.foreground_app_id.empty()) {
        snapshot_.foreground_app_id = "espocket.app.hello"; snapshot_.page_id = "root";
    } else if (snapshot_.foreground_app_id == "espocket.app.hello" && snapshot_.page_id == "root") {
        snapshot_.page_id = "detail"; snapshot_.can_back = true;
    } else if (snapshot_.page_id == "detail") {
        snapshot_.page_id = "root"; snapshot_.can_back = false;
    }
    snapshot_.input_busy = false;
    ++snapshot_.state_revision; ++snapshot_.frame_revision;
    return success();
}

Reply Platform::power_short()
{
    if (snapshot_.input_busy) return fail("busy");
    snapshot_.display = !snapshot_.display;
    if (snapshot_.display) {
        snapshot_.surface = "watch_face"; snapshot_.foreground_app_id.clear(); snapshot_.page_id.clear(); snapshot_.can_back = false;
    }
    ++snapshot_.state_revision; ++snapshot_.frame_revision;
    return success();
}

Reply Platform::input_tick(std::string_view line)
{
    auto delta = number(line, "advance_ms");
    if (!delta) delta = number(line, "elapsedMs");
    if (!delta || *delta > 60'000) return fail("bad_request");
    now_ms_ += *delta;
    return success("{\"nowMs\":" + std::to_string(now_ms_) + "}");
}

Reply Platform::screenshot()
{
    frame_.assign(466u * 466u * 2u, static_cast<uint8_t>(snapshot_.frame_revision & 0xff));
    ++capture_id_;
    write_frame_evidence();
    return success("{\"screenshot\":{\"captureId\":" + std::to_string(capture_id_) +
                   ",\"width\":466,\"height\":466,\"size\":433552,\"format\":\"rgb565le\",\"stateRevision\":" + std::to_string(snapshot_.state_revision) + ",\"frameRevision\":" + std::to_string(snapshot_.frame_revision) + "}}");
}

Reply Platform::screenshot_read(std::string_view line)
{
    const auto id = number(line, "captureId");
    const auto offset = number(line, "offset");
    const auto length = number(line, "length");
    if (!id || !offset || !length || *id != capture_id_ || !length || *length > 512 || *offset >= frame_.size() || *length > frame_.size() - *offset)
        return fail(*id != capture_id_ ? "invalid_state" : "bad_request");
    constexpr char hex[] = "0123456789abcdef";
    std::string pixels;
    pixels.reserve(*length * 2);
    for (uint64_t i = 0; i < *length; ++i) {
        const auto byte = frame_[*offset + i]; pixels += hex[byte >> 4]; pixels += hex[byte & 15];
    }
    return success("{\"captureId\":" + std::to_string(capture_id_) + ",\"offset\":" + std::to_string(*offset) + ",\"pixelHex\":\"" + pixels + "\"}");
}

Reply Platform::release()
{
    if (std::getenv("ESPOCKET_HOST_FAIL_RELEASE")) {
        release_failed_ = true; return fail("cleanup_failed");
    }
    snapshot_.input_busy = false; frame_.clear(); released_ = true;
    return success();
}

Reply Platform::stop()
{
    const auto cleanup = release();
    stopped_ = true;
    const bool failed = !cleanup.ok || std::getenv("ESPOCKET_HOST_FAIL_STOP");
    failed_ = failed;
    write_snapshot("snapshot.final.json");
    write_report(failed ? "FAIL" : "PASS", cleanup.ok && !failed ? "ok" : (cleanup.ok ? "stop_failed" : cleanup.error));
    if (failed) return fail(cleanup.ok ? "stop_failed" : cleanup.error);
    return success();
}

Reply Platform::dispatch(std::string_view line)
{
    commands_ << line << '\n';
    auto reply_for = [&](Reply reply) {
        reply.request_id = number(line, "request_id").value_or(0);
        reply.operation = field(line, "op");
        return reply;
    };
    const auto version = number(line, "version");
    const auto request_id = number(line, "request_id");
    const auto operation = field(line, "op");
    if (!version || *version != 1 || !request_id || operation.empty()) return reply_for(fail("bad_request"));
    if (stopped_) return reply_for(fail("invalid_state"));
    const auto op = operation;
    if (op == "hello") return reply_for(hello());
    if (op == "snapshot") return reply_for(snapshot_reply());
    if (op == "stimulus.touch") return reply_for(touch(line));
    if (op == "stimulus.powerShort") return reply_for(power_short());
    if (op == "input_tick") return reply_for(input_tick(line));
    if (op == "screenshot") return reply_for(screenshot());
    if (op == "screenshot.read") return reply_for(screenshot_read(line));
    if (op == "release") return reply_for(release());
    if (op == "stop") return reply_for(stop());
    return reply_for(fail("unsupported"));
}

void Platform::write_snapshot(std::string_view name)
{
    std::ofstream out(attempt_root_ / name);
    out << snapshot_reply().body << '\n';
}

void Platform::write_frame_evidence() const
{
    std::filesystem::create_directories(attempt_root_ / "frames");
    std::ofstream output(attempt_root_ / "frames" / ("frame-" + std::to_string(capture_id_) + ".rgb565"), std::ios::binary);
    output.write(reinterpret_cast<const char*>(frame_.data()), static_cast<std::streamsize>(frame_.size()));
}

void Platform::write_report(std::string_view status, std::string_view cleanup) const
{
    std::ofstream out(attempt_root_ / "report.json", std::ios::trunc);
    out << "{\"status\":\"" << status << "\",\"cleanup\":\"" << json_escape(cleanup)
        << "\",\"evidence\":\"Host\"}\n";
}

std::string Platform::json_escape(std::string_view value)
{
    std::string result;
    for (const char c : value) {
        if (c == '\\' || c == '"') result += '\\';
        result += c;
    }
    return result;
}

} // namespace espocket::host
