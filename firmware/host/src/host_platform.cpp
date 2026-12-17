#include "host_platform.hpp"

#include <algorithm>
#include <array>
#include <cctype>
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

std::string trim(std::string_view value)
{
    const auto first = value.find_first_not_of(" \t\r\n");
    if (first == std::string_view::npos) return {};
    const auto last = value.find_last_not_of(" \t\r\n");
    return std::string(value.substr(first, last - first + 1));
}

bool parse_integer(std::string_view value, int& result)
{
    const auto text = trim(value);
    if (text.empty()) return false;
    try {
        size_t used = 0;
        const auto parsed = std::stoll(text, &used);
        if (used != text.size() || parsed < -2147483648LL || parsed > 2147483647LL) return false;
        result = static_cast<int>(parsed);
        return true;
    } catch (...) { return false; }
}

bool parse_unsigned(std::string_view value, uint64_t& result)
{
    const auto text = trim(value);
    if (text.empty() || text.front() == '-') return false;
    try {
        size_t used = 0;
        result = std::stoull(text, &used);
        return used == text.size();
    } catch (...) { return false; }
}

bool parse_touch_point(std::string_view object, TouchPoint& point)
{
    const auto trimmed = trim(object);
    if (trimmed.size() < 2 || trimmed.front() != '{' || trimmed.back() != '}') return false;
    std::string_view body = trimmed;
    body.remove_prefix(1);
    body.remove_suffix(1);
    bool have_x = false, have_y = false, have_elapsed = false, have_pressed = false;
    while (!body.empty()) {
        while (!body.empty() && std::isspace(static_cast<unsigned char>(body.front()))) body.remove_prefix(1);
        if (body.empty()) break;
        if (body.front() != '"') return false;
        const auto end_key = body.find('"', 1);
        if (end_key == std::string_view::npos) return false;
        const auto key = body.substr(1, end_key - 1);
        body.remove_prefix(end_key + 1);
        while (!body.empty() && std::isspace(static_cast<unsigned char>(body.front()))) body.remove_prefix(1);
        if (body.empty() || body.front() != ':') return false;
        body.remove_prefix(1);
        const auto end_value = body.find_first_of(",}");
        const auto value = trim(body.substr(0, end_value));
        if (value.empty()) return false;
        if (key == "x") {
            if (have_x || !parse_integer(value, point.x)) return false;
            have_x = true;
        } else if (key == "y") {
            if (have_y || !parse_integer(value, point.y)) return false;
            have_y = true;
        } else if (key == "elapsedMs") {
            if (have_elapsed || !parse_unsigned(value, point.elapsed_ms)) return false;
            have_elapsed = true;
        } else if (key == "pressed") {
            if (have_pressed || (value != "true" && value != "false")) return false;
            point.pressed = value == "true";
            have_pressed = true;
        } else {
            return false;
        }
        if (end_value == std::string_view::npos) break;
        const auto delimiter = body[end_value];
        body.remove_prefix(end_value + 1);
        if (delimiter == ',') {
            if (body.empty()) return false;
        } else {
            if (!body.empty()) return false;
            break;
        }
    }
    return have_x && have_y && have_elapsed && have_pressed;
}

bool parse_touch_trace(std::string_view json, std::vector<TouchPoint>& points)
{
    const auto key = json.find("\"points\"");
    if (key == std::string_view::npos) return false;
    const auto open = json.find('[', key + 8);
    if (open == std::string_view::npos) return false;
    size_t cursor = open + 1;
    while (cursor < json.size()) {
        while (cursor < json.size() && std::isspace(static_cast<unsigned char>(json[cursor]))) ++cursor;
        if (cursor >= json.size()) return false;
        if (json[cursor] == ']') return !points.empty();
        if (json[cursor] != '{') return false;
        const auto close = json.find('}', cursor + 1);
        if (close == std::string_view::npos) return false;
        TouchPoint point;
        if (!parse_touch_point(json.substr(cursor, close - cursor + 1), point)) return false;
        points.push_back(point);
        if (points.size() > 16) return false;
        cursor = close + 1;
        while (cursor < json.size() && std::isspace(static_cast<unsigned char>(json[cursor]))) ++cursor;
        if (cursor >= json.size()) return false;
        if (json[cursor] == ',') { ++cursor; continue; }
        if (json[cursor] == ']') return points.size() >= 2;
        return false;
    }
    return false;
}

std::string bool_json(bool value) { return value ? "true" : "false"; }

std::string sha256(const std::vector<uint8_t>& input)
{
    static constexpr std::array<uint32_t, 64> k = {
        0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,
        0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,
        0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau,
        0x983e5152u,0xa831c66du,0xb00327c8u,0xbf597fc7u,0xc6e00bf3u,0xd5a79147u,0x06ca6351u,0x14292967u,
        0x27b70a85u,0x2e1b2138u,0x4d2c6dfcu,0x53380d13u,0x650a7354u,0x766a0abbu,0x81c2c92eu,0x92722c85u,
        0xa2bfe8a1u,0xa81a664bu,0xc24b8b70u,0xc76c51a3u,0xd192e819u,0xd6990624u,0xf40e3585u,0x106aa070u,
        0x19a4c116u,0x1e376c08u,0x2748774cu,0x34b0bcb5u,0x391c0cb3u,0x4ed8aa4au,0x5b9cca4fu,0x682e6ff3u,
        0x748f82eeu,0x78a5636fu,0x84c87814u,0x8cc70208u,0x90befffau,0xa4506cebu,0xbef9a3f7u,0xc67178f2u};
    std::vector<uint8_t> data = input;
    const uint64_t bits = static_cast<uint64_t>(data.size()) * 8;
    data.push_back(0x80);
    while ((data.size() % 64) != 56) data.push_back(0);
    for (int shift = 56; shift >= 0; shift -= 8) data.push_back(static_cast<uint8_t>(bits >> shift));
    std::array<uint32_t, 8> h = {0x6a09e667u,0xbb67ae85u,0x3c6ef372u,0xa54ff53au,0x510e527fu,0x9b05688cu,0x1f83d9abu,0x5be0cd19u};
    const auto rotr = [](uint32_t x, unsigned n) { return (x >> n) | (x << (32 - n)); };
    for (size_t block = 0; block < data.size(); block += 64) {
        std::array<uint32_t, 64> w{};
        for (size_t i = 0; i < 16; ++i)
            w[i] = (static_cast<uint32_t>(data[block + i * 4]) << 24) | (static_cast<uint32_t>(data[block + i * 4 + 1]) << 16) | (static_cast<uint32_t>(data[block + i * 4 + 2]) << 8) | data[block + i * 4 + 3];
        for (size_t i = 16; i < 64; ++i) {
            const auto s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
            const auto s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        auto a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
        for (size_t i = 0; i < 64; ++i) {
            const auto S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
            const auto ch = (e & f) ^ (~e & g);
            const auto temp1 = hh + S1 + ch + k[i] + w[i];
            const auto S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
            const auto maj = (a & b) ^ (a & c) ^ (b & c);
            const auto temp2 = S0 + maj;
            hh = g; g = f; f = e; e = d + temp1; d = c; c = b; b = a; a = temp1 + temp2;
        }
        h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }
    std::ostringstream output;
    output << std::hex << std::setfill('0');
    for (const auto value : h) output << std::setw(8) << value;
    return output.str();
}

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
    std::vector<TouchPoint> points;
    if (!parse_touch_trace(line, points) || points.size() < 2 || points.size() > 16) return fail("bad_request");
    if (points.front().elapsed_ms != 0 || !points.front().pressed || points.back().pressed ||
        points.back().x != points[points.size() - 2].x || points.back().y != points[points.size() - 2].y)
        return fail("bad_request");
    for (size_t i = 0; i < points.size(); ++i) {
        const auto& point = points[i];
        if (point.x < 0 || point.x >= 466 || point.y < 0 || point.y >= 466 || point.elapsed_ms > 2000 ||
            (i && point.elapsed_ms < points[i - 1].elapsed_ms) ||
            (i && point.elapsed_ms - points[i - 1].elapsed_ms < 40) ||
            (i + 1 < points.size() && !point.pressed))
            return fail("bad_request");
    }
    if (snapshot_.input_busy) return fail("busy");
    snapshot_.input_busy = true;
    touch_points_ = std::move(points);
    next_touch_point_ = 0;
    touch_started_at_ms_ = now_ms_;
    touch_due_at_ms_ = now_ms_;
    return advance_touch();
}

void Platform::apply_touch_point(const TouchPoint& point)
{
    if (point.pressed) return;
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
    ++snapshot_.state_revision; ++snapshot_.frame_revision;
}

Reply Platform::advance_touch()
{
    while (!touch_points_.empty() && now_ms_ >= touch_due_at_ms_) {
        apply_touch_point(touch_points_[next_touch_point_]);
        ++next_touch_point_;
        if (next_touch_point_ == touch_points_.size()) {
            touch_points_.clear();
            next_touch_point_ = 0;
            snapshot_.input_busy = false;
            touch_due_at_ms_ = 0;
            break;
        }
        touch_due_at_ms_ = touch_started_at_ms_ + touch_points_[next_touch_point_].elapsed_ms;
    }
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
    const auto touch = advance_touch();
    if (!touch.ok) return touch;
    return success("{\"nowMs\":" + std::to_string(now_ms_) + "}");
}

Reply Platform::screenshot()
{
    if (!snapshot_.display) return fail("invalid_state");
    frame_.assign(466u * 466u * 2u, static_cast<uint8_t>(snapshot_.frame_revision & 0xff));
    ++capture_id_;
    capture_expires_at_ms_ = now_ms_ + 60'000;
    frame_sha256_ = sha256(frame_);
    write_frame_evidence();
    return success("{\"screenshot\":{\"capture_id\":" + std::to_string(capture_id_) +
                   ",\"width\":466,\"height\":466,\"size\":" + std::to_string(frame_.size()) + ",\"format\":\"rgb565le\",\"sha256\":\"" + frame_sha256_ +
                   "\",\"source\":\"host-synthetic-framebuffer\",\"stateRevision\":" + std::to_string(snapshot_.state_revision) + ",\"frameRevision\":" + std::to_string(snapshot_.frame_revision) + "}}");
}

bool Platform::capture_valid() const
{
    return !frame_.empty() && now_ms_ < capture_expires_at_ms_ && snapshot_.display;
}

Reply Platform::screenshot_read(std::string_view line)
{
    const auto id = number(line, "capture_id");
    const auto offset = number(line, "offset");
    const auto length = number(line, "length");
    if (!id || !offset || !length || *id == 0) return fail("bad_request");
    if (!capture_valid() || *id != capture_id_) return fail("invalid_state");
    if (!*length || *length > 512 || *offset >= frame_.size() || *length > frame_.size() - *offset)
        return fail("bad_request");
    constexpr char hex[] = "0123456789abcdef";
    std::string pixels;
    pixels.reserve(*length * 2);
    for (uint64_t i = 0; i < *length; ++i) {
        const auto byte = frame_[*offset + i]; pixels += hex[byte >> 4]; pixels += hex[byte & 15];
    }
    return success("{\"capture_id\":" + std::to_string(capture_id_) + ",\"offset\":" + std::to_string(*offset) + ",\"pixel_hex\":\"" + pixels + "\",\"sha256\":\"" + frame_sha256_ + "\"}");
}

Reply Platform::release()
{
    if (std::getenv("ESPOCKET_HOST_FAIL_RELEASE")) {
        release_failed_ = true; return fail("cleanup_failed");
    }
    snapshot_.input_busy = false; frame_.clear(); frame_sha256_.clear(); capture_expires_at_ms_ = 0; touch_points_.clear(); next_touch_point_ = 0; released_ = true;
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
