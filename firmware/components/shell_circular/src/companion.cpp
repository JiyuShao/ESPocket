#include "espocket/companion.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>

namespace espocket {
const CompanionAsset *Companion::current() const
{
    return assets_.empty() ? nullptr : &assets_[index_];
}

void Companion::restore(std::string_view saved)
{
    std::istringstream input{std::string(saved)};
    unsigned version = 0, id = 0;
    std::array<Record, 8> records{};
    if (!(input >> version >> id) || version != 1) return;
    for (size_t i = 0; i < records.size(); ++i) {
        auto &record = records[i];
        unsigned record_id = 0;
        if (!(input >> record_id >> record.first_utc >> record.day) || record_id > 65535 || record.first_utc < 0 ||
            record.first_utc > 4'102'444'800LL || record.day > 100'000 ||
            (record.first_utc == 0) != (record.day == 0) || (!record_id && record.first_utc)) return;
        record.id = static_cast<uint16_t>(record_id);
        for (size_t previous = 0; record.id && previous < i; ++previous)
            if (records[previous].id == record.id) return;
    }
    input >> std::ws;
    if (!input.eof()) return;
    records_ = {};
    for (size_t i = 0; i < assets_.size() && i < records_.size(); ++i) {
        for (const auto &record : records) if (record.id == assets_[i].id) records_[i] = record;
    }
    index_ = 0;
    for (size_t i = 0; i < assets_.size(); ++i) if (assets_[i].id == id) index_ = i;
    dirty_ = false;
}

std::string Companion::saved() const
{
    std::ostringstream output;
    output << "1 " << (current() ? current()->id : 0);
    for (const auto &record : records_) output << ' ' << record.id << ' ' << record.first_utc << ' ' << record.day;
    return output.str();
}

void Companion::next(int64_t now)
{
    if (assets_.size() > 1) { index_ = (index_ + 1) % assets_.size(); dirty_ = true; }
    idle_started_us_ = now;
    deadline_us_ = now + rotation_us;
    rotation_due_ = false;
    notice_until_us_ = 0;
}

void Companion::cancel(int64_t now, bool screen_off)
{
    if (action_ == CompanionAction::Exit && !screen_off) next(now);
    action_ = CompanionAction::Idle;
    notice_until_us_ = 0;
    idle_started_us_ = now;
}

void Companion::display(bool on, int64_t now)
{
    if (on == environment_.display_on) return;
    cancel(now, !on);
    rotation_due_ = false;
    if (!on && environment_.enabled && current()) {
        next(now);
        entry_pending_ = assets_.size() > 1;
    }
    environment_.display_on = on;
    deadline_us_ = on && environment_.enabled ? now + rotation_us : 0;
}

void Companion::tick(int64_t now, const CompanionEnvironment &env)
{
    // Caller initializes enabled state before dispatching real display edges.
    if (env.enabled != environment_.enabled) {
        cancel(now);
        deadline_us_ = env.enabled && env.display_on ? now + rotation_us : 0;
        rotation_due_ = false;
    }
    const bool was_visible = environment_.visible && !environment_.selecting;
    environment_ = env;
    if (env.battery >= 0 && env.battery < 20) low_ = true;
    else if (env.battery >= 25) low_ = false;
    if (action_ == CompanionAction::Idle || !env.visible || env.selecting) night_ = env.night;
    if (env.enabled && env.display_on && deadline_us_ && now >= deadline_us_) rotation_due_ = true;
    if (!env.enabled || !env.display_on || !env.visible || env.selecting) {
        cancel(now);
        return;
    }
    if (!was_visible) idle_started_us_ = now;
    const auto elapsed = now - started_us_;
    if (action_ != CompanionAction::Idle && elapsed >=
        (action_ == CompanionAction::Exit ? 240'000 : action_ == CompanionAction::Enter ? 320'000 :
         action_ == CompanionAction::Pet ? 1'200'000 : 2'200'000)) {
        const bool exiting = action_ == CompanionAction::Exit;
        action_ = CompanionAction::Idle;
        idle_started_us_ = now;
        night_ = env.night;
        if (exiting) { next(now); entry_pending_ = true; }
    }
    if (entry_pending_ && action_ == CompanionAction::Idle) {
        entry_pending_ = false;
        if (!quiet()) { action_ = CompanionAction::Enter; started_us_ = now; }
    }
    if (rotation_due_ && action_ == CompanionAction::Idle && !env.pointer_held) {
        rotation_due_ = false;
        if (quiet()) next(now);
        else { action_ = CompanionAction::Exit; started_us_ = now; }
    }
}

bool Companion::interact(CompanionAction action, int64_t now, int64_t utc)
{
    if (!current() || !environment_.enabled || !environment_.display_on || !environment_.visible ||
        environment_.selecting || action_ != CompanionAction::Idle ||
        (action != CompanionAction::Pet && action != CompanionAction::Feed)) return false;
    action_ = action;
    started_us_ = now;
    notice_until_us_ = 0;
    if (environment_.time_valid && utc > 0 && utc <= 4'102'444'800LL && index_ < records_.size()) {
        auto &record = records_[index_];
        record.id = current()->id;
        if (!record.first_utc) record.first_utc = utc;
        if (utc >= record.first_utc) {
            const auto day = static_cast<unsigned>((utc - record.first_utc) / 86400 + 1);
            if (day > record.day) {
                record.day = day; dirty_ = true;
                notice_day_ = day; notice_until_us_ = now + 2'000'000;
            }
        }
    }
    return true;
}

bool Companion::voice_allowed(int64_t now) const
{
    return !quiet() && now - last_voice_us_ >= 2'000'000 &&
        (action_ == CompanionAction::Pet || action_ == CompanionAction::Feed);
}

std::span<const int16_t> Companion::voice_pcm() const
{
    const auto *asset = current();
    if (!asset) return {};
    if (action_ == CompanionAction::Feed && !asset->feed_pcm.empty()) return asset->feed_pcm;
    return asset->pcm;
}

CompanionPose Companion::pose(int64_t now) const
{
    CompanionPose result;
    const auto *asset = current();
    if (!asset || asset->frames.empty()) return result;
    if (environment_.visible && !environment_.selecting && environment_.display_on && !quiet() &&
        action_ != CompanionAction::Enter && action_ != CompanionAction::Exit) {
        const auto ms = static_cast<uint32_t>(std::max<int64_t>(0, now - idle_started_us_) / 1000 % asset->frames.back().end_ms);
        while (result.frame + 1 < asset->frames.size() && ms >= asset->frames[result.frame].end_ms) ++result.frame;
    }
    const float elapsed = static_cast<float>(std::max<int64_t>(0, now - started_us_));
    if (action_ == CompanionAction::Exit || action_ == CompanionAction::Enter) {
        const bool exit = action_ == CompanionAction::Exit;
        float t = std::clamp(elapsed / (exit ? 240'000.f : 320'000.f), 0.f, 1.f);
        t = exit ? t * t : 1 - (1 - t) * (1 - t);
        result.y_offset = std::lround(exit ? -4 * t : -6 * (1 - t));
        result.scale = std::lround(256 * (exit ? 1 - .1f * t : .92f + .08f * t));
        result.opacity = std::lround(255 * (exit ? 1 - t : t));
    } else if (action_ == CompanionAction::Pet || action_ == CompanionAction::Feed) {
        const float t = std::clamp(elapsed / (action_ == CompanionAction::Pet ? 1'200'000.f : 2'200'000.f), 0.f, 1.f);
        const float bounce = t < .25f ? t / .25f : t < .6f ? (.6f - t) / .35f : 0;
        result.y_offset = -std::lround((night_ ? 4 : 8) * bounce);
        result.heart_opacity = std::lround(255 * (t < .25f ? t / .25f : (1 - t) / .75f));
        result.heart_y = 110 - std::lround(22 * t);
        if (action_ == CompanionAction::Feed) {
            result.ball_opacity = t < .1f ? std::lround(64 * (1-t/.1f)) : 0;
            const int end_x = asset->mouth_x - 14, end_y = asset->mouth_y - 14;
            const int waypoint = std::min(130, end_y);
            result.berry_opacity = t < .08f ? std::lround(255 * t / .08f) : t < .68f ? 255 : t < .8f ? std::lround(255 * (.8f - t) / .12f) : 0;
            if (t >= .08f && t < .42f) result.berry_y = std::lround(216 + (waypoint - 216) * (t - .08f) / .34f);
            else if (t >= .42f) {
                const float progress = std::min(1.f, (t - .42f) / .26f);
                result.berry_x = std::lround(138 + (end_x - 138) * progress);
                result.berry_y = std::lround(waypoint + (end_y - waypoint) * progress);
            }
        }
    }
    result.day = now < notice_until_us_ ? notice_day_ : 0;
    return result;
}
} // namespace espocket
