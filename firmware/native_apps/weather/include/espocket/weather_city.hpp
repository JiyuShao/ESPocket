#pragma once

#include <cstdint>
#include <expected>
#include <string>
#include <string_view>
#include <vector>

namespace espocket::weather {
// Weather 0.2.0 model.js/lifecycle.js: CN search, three defaults, six favorites.
inline constexpr size_t max_favorites = 6;
inline constexpr size_t max_search_results = 5;
inline constexpr uint64_t network_refresh_ms = 15 * 60 * 1000;
inline constexpr uint64_t ui_refresh_ms = 5 * 60 * 1000;
struct City {
    std::string id;
    int64_t geonames_id = 0;
    std::string name;
    double latitude = 0;
    double longitude = 0;
    std::string timezone = "Asia/Shanghai";
    std::string country = "中国";
    std::string admin1;
    std::string country_code = "CN";
    bool operator==(const City &) const = default;
};
inline std::vector<City> builtin_cities()
{
    return {{"beijing",1816670,"北京",39.9042,116.4074,"Asia/Shanghai","中国","北京市"},
            {"shanghai",1796236,"上海",31.2304,121.4737,"Asia/Shanghai","中国","上海市"},
            {"shenzhen",1795565,"深圳",22.5431,114.0579,"Asia/Shanghai","中国","广东"}};
}
inline City default_city() { return builtin_cities()[1]; }
bool valid_city(const City &city);
std::expected<std::vector<City>, std::string> parse_geocoding(std::string_view body);
std::expected<std::string,std::string> normalize_search_query(std::string_view query);
std::string encode_url_component(std::string_view value);
std::string geocoding_url(std::string_view query);

class Cities {
public:
    Cities() = default;
    const std::vector<City> &favorites() const { return favorites_; }
    const City &current() const;
    std::expected<void, std::string> select(size_t index);
    std::expected<void, std::string> add_and_select(const City &city);
    std::expected<void, std::string> erase(size_t index);
    // Same version1 JSON schema as the original state_v1; Native AppData is a
    // separate Owner namespace. No implicit reads/writes of the old Store App.
    std::expected<void, std::string> restore(std::string_view state);
    std::string save() const;
private:
    std::vector<City> favorites_ = builtin_cities();
    std::string current_id_ = "shanghai";
};
}
