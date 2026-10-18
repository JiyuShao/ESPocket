#pragma once
#include <expected>
#include <string>
#include <vector>

namespace esp_brookesia::service::helper {
struct Storage {
    struct Entry { std::string key; };
    inline static std::string stored;
    inline static std::string pet_stored;
    inline static bool fail_read = false, fail_write = false;
    inline static int writes = 0;
    inline static int pet_writes = 0, pet_attempts = 0;
    static std::expected<std::vector<Entry>, std::string> kv_list(const std::string &, unsigned) {
        if (fail_read) return std::unexpected("read failure");
        std::vector<Entry> entries;
        if (!stored.empty()) entries.push_back({"watch_face"});
        if (!pet_stored.empty()) entries.push_back({"pet_v1"});
        return entries;
    }
    template<class T> static std::expected<T, std::string> get_key_value(const std::string &, const std::string &key, unsigned) {
        if (fail_read) return std::unexpected("read failure");
        return key == "pet_v1" ? pet_stored : stored;
    }
    static std::expected<void, std::string> save_key_value(const std::string &, const std::string &key, const std::string &value, unsigned) {
        if (key == "pet_v1") ++pet_attempts;
        if (fail_write) return std::unexpected("write failure");
        if (key == "pet_v1") { pet_stored = value; ++pet_writes; }
        else { stored = value; ++writes; }
        return {};
    }
};
}
