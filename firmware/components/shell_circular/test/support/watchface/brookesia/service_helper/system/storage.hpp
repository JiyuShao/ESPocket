#pragma once
#include <cassert>
#include <deque>
#include <expected>
#include <functional>
#include <string>
#include <vector>

namespace esp_brookesia::service {
struct FunctionResult { bool success; std::string error_message; };
}

namespace esp_brookesia::service::helper {
struct Storage {
    struct Entry { std::string key; };
    struct PendingSave {
        std::string name_space, key, value;
        std::function<void(FunctionResult &&)> completion;
    };
    inline static std::deque<PendingSave> pending_saves;
    static bool save_key_value_async(const std::string &name_space, const std::string &key,
                                    const std::string &value, std::function<void(FunctionResult &&)> completion) {
        pending_saves.push_back({name_space, key, value, std::move(completion)});
        return true;
    }
    static void complete_next_save() {
        assert(!pending_saves.empty());
        auto save = std::move(pending_saves.front());
        pending_saves.pop_front();
        const auto result = save_key_value(save.name_space, save.key, save.value, 1000);
        save.completion(FunctionResult{result.has_value(), result ? "" : result.error()});
    }
    inline static std::string stored;
    inline static bool fail_read = false, fail_write = false;
    inline static int writes = 0;
    static std::expected<std::vector<Entry>, std::string> kv_list(const std::string &, unsigned) {
        if (fail_read) return std::unexpected("read failure");
        std::vector<Entry> entries;
        if (!stored.empty()) entries.push_back({"watch_face"});
        return entries;
    }
    template<class T> static std::expected<T, std::string> get_key_value(const std::string &, const std::string &, unsigned) {
        if (fail_read) return std::unexpected("read failure");
        return stored;
    }
    static std::expected<void, std::string> save_key_value(const std::string &, const std::string &, const std::string &value, unsigned) {
        if (fail_write) return std::unexpected("write failure");
        stored = value;
        ++writes;
        return {};
    }
};
}
