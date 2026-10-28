#pragma once
#include <cstdint>
#include <expected>
#include <functional>
#include <memory>
#include <optional>
#include <string>

namespace espocket {
// One preference Owner serializes every UI/Assistant save. Storage callbacks
// retain only persistence state, never the Shell/GUI or an Assistant Session.
class WatchFacePreference {
public:
    using Result = std::expected<void, std::string>;
    using Completion = std::function<void(Result)>;
    using Save = std::function<bool(std::string, Completion)>;
    enum class State { Pending, Succeeded, Failed, Uncertain };
    struct Snapshot { uint64_t version; std::string id; State state; std::string detail; };
    explicit WatchFacePreference(Save save);
    std::expected<uint64_t, std::string> request(std::string id);
    std::optional<Snapshot> observe(uint64_t version) const;
    std::optional<Snapshot> latest() const;
private:
    struct Impl;
    std::shared_ptr<Impl> impl_;
};
}
