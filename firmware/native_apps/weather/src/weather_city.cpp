#include "espocket/weather_city.hpp"
#include <algorithm>
#include <cmath>
#include <set>
#include <optional>
#include <boost/json.hpp>

namespace espocket::weather {
namespace {
std::string text(const boost::json::object &o, const char *key)
{
    const auto *v=o.if_contains(key);
    return v && v->is_string() ? std::string(v->as_string()) : std::string{};
}
std::optional<double> number(const boost::json::object &o, const char *key)
{
    const auto *v=o.if_contains(key);
    if (!v || !v->is_number()) return std::nullopt;
    const auto n=v->to_number<double>();
    return std::isfinite(n) ? std::optional<double>(n) : std::nullopt;
}
std::string trimmed(std::string value)
{
    const auto first=value.find_first_not_of(" \t\r\n");
    if (first==std::string::npos) return {};
    return value.substr(first,value.find_last_not_of(" \t\r\n")-first+1);
}
std::optional<size_t> utf16_length(std::string_view value)
{
    size_t count=0;
    for (size_t i=0;i<value.size();) {
        const auto first=static_cast<unsigned char>(value[i++]);
        uint32_t cp=first; size_t extra=0;
        if (first>=0xc2 && first<=0xdf) { cp=first&31; extra=1; }
        else if (first>=0xe0 && first<=0xef) { cp=first&15; extra=2; }
        else if (first>=0xf0 && first<=0xf4) { cp=first&7; extra=3; }
        else if (first>=0x80) return std::nullopt;
        for (size_t j=0;j<extra;++j) {
            if (i==value.size()) return std::nullopt;
            const auto c=static_cast<unsigned char>(value[i++]);
            if ((c&0xc0)!=0x80) return std::nullopt;
            cp=(cp<<6)|(c&63);
        }
        if ((extra==1 && cp<0x80) || (extra==2 && cp<0x800) || (extra==3 && cp<0x10000) ||
            (cp>=0xd800 && cp<=0xdfff) || cp>0x10ffff || cp==0) return std::nullopt;
        count+=cp>0xffff?2:1;
    }
    return count;
}
bool bounded_text(std::string_view value,size_t max)
{ const auto length=utf16_length(value); return length && *length<=max; }
std::optional<City> decode_city(const boost::json::object &o, bool search)
{
    const auto id=number(o,search?"id":"geonamesId");
    const auto lat=number(o,"latitude"), lon=number(o,"longitude");
    if (!id || *id<=0 || *id>9007199254740991.0 || std::floor(*id)!=*id || !lat || !lon ||
        text(o,search?"country_code":"countryCode")!="CN") return std::nullopt;
    City city;
    city.geonames_id=static_cast<int64_t>(*id);
    city.id="geo_"+std::to_string(city.geonames_id);
    city.name=trimmed(text(o,"name")); city.latitude=*lat; city.longitude=*lon;
    city.timezone=text(o,"timezone"); city.country=text(o,"country"); city.admin1=text(o,"admin1");
    if (search && city.timezone.empty()) city.timezone="Asia/Shanghai";
    if (city.country.empty()) city.country="中国";
    if (!search && text(o,"id")!=city.id) return std::nullopt;
    if (!valid_city(city)) return std::nullopt;
    if (search) for (const auto &builtin:builtin_cities())
        if (builtin.geonames_id==city.geonames_id) return builtin;
    return city;
}
boost::json::object encode_city(const City &c)
{
    return {{"id",c.id},{"geonamesId",c.geonames_id},{"name",c.name},
            {"latitude",c.latitude},{"longitude",c.longitude},{"timezone",c.timezone},
            {"countryCode",c.country_code},{"country",c.country},{"admin1",c.admin1}};
}
}
bool valid_city(const City &c)
{
    if (c.country_code!="CN" || c.geonames_id<=0 || c.geonames_id>9007199254740991LL || c.name.empty() || !bounded_text(c.name,64) ||
        c.timezone.empty() || !bounded_text(c.timezone,64) || !bounded_text(c.country,64) || !bounded_text(c.admin1,64) ||
        !std::isfinite(c.latitude) || c.latitude < -90 || c.latitude > 90 ||
        !std::isfinite(c.longitude) || c.longitude < -180 || c.longitude > 180) return false;
    // A builtin identity always retains its verified coordinates, not a supplied override.
    for (const auto &builtin:builtin_cities()) if (builtin.id==c.id) return builtin==c;
    return c.id=="geo_"+std::to_string(c.geonames_id);
}
std::expected<std::string,std::string> normalize_search_query(std::string_view query)
{
    auto value=trimmed(std::string(query)); const auto length=utf16_length(value);
    if (!length || *length<2 || *length>32) return std::unexpected("weather_search_query_invalid");
    return value;
}
std::string encode_url_component(std::string_view query)
{
    constexpr char hex[]="0123456789ABCDEF";
    std::string encoded;
    for (const unsigned char c:query) {
        if ((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='-' || c=='_' || c=='.' || c=='~') encoded+=static_cast<char>(c);
        else { encoded+='%'; encoded+=hex[c>>4]; encoded+=hex[c&15]; }
    }
    return encoded;
}
std::string geocoding_url(std::string_view query)
{
    const auto encoded=encode_url_component(query);
    return "https://geocoding-api.open-meteo.com/v1/search?name="+encoded+"&count=5&language=zh&countryCode=CN&format=json";
}
std::expected<std::vector<City>,std::string> parse_geocoding(std::string_view body)
{
    boost::system::error_code error; const auto v=boost::json::parse(body,error);
    if (error || !v.is_object() || v.as_object().if_contains("error")) return std::unexpected("weather_search_invalid_response");
    std::vector<City> cities; std::set<std::string> seen;
    const auto *results=v.as_object().if_contains("results");
    if (!results) return cities;
    if (!results->is_array()) return std::unexpected("weather_search_invalid_response");
    for (const auto &row:results->as_array()) {
        if (!row.is_object()) continue;
        const auto c=decode_city(row.as_object(),true);
        if (c && seen.insert(c->id).second) cities.push_back(*c);
        if (cities.size()==max_search_results) break;
    }
    return cities;
}
const City &Cities::current() const
{
    return *std::find_if(favorites_.begin(),favorites_.end(),[this](const auto &c){return c.id==current_id_;});
}
std::expected<void,std::string> Cities::select(size_t index)
{
    if (index>=favorites_.size()) return std::unexpected("weather_city_not_found");
    current_id_=favorites_[index].id; return {};
}
std::expected<void,std::string> Cities::add_and_select(const City &city)
{
    if (!valid_city(city)) return std::unexpected("weather_city_invalid");
    const auto it=std::find_if(favorites_.begin(),favorites_.end(),[&](const auto &c){return c.id==city.id;});
    if (it==favorites_.end()) {
        if (favorites_.size()==max_favorites) return std::unexpected("weather_favorites_full");
        favorites_.push_back(city);
    } else *it=city;
    current_id_=city.id; return {};
}
std::expected<void,std::string> Cities::erase(size_t index)
{
    if (index>=favorites_.size()) return std::unexpected("weather_city_not_found");
    if (favorites_.size()<=1 || favorites_[index].id==current_id_) return std::unexpected("weather_current_city_required");
    favorites_.erase(favorites_.begin()+index); return {};
}
std::string Cities::save() const
{
    boost::json::array ids, custom;
    for (const auto &c:favorites_) {
        ids.push_back(boost::json::value(c.id));
        if (c.id.starts_with("geo_")) custom.push_back(encode_city(c));
    }
    return boost::json::serialize(boost::json::object{{"version",1},{"currentCityId",current_id_},{"favoriteCityIds",std::move(ids)},{"customCities",std::move(custom)}});
}
std::expected<void,std::string> Cities::restore(std::string_view state)
{
    auto invalid=[] {return std::unexpected(std::string("weather_city_state_invalid"));};
    if (state.size()>8192) return invalid();
    boost::system::error_code error; const auto v=boost::json::parse(state,error);
    if (error || !v.is_object()) return invalid();
    const auto &o=v.as_object();
    if (number(o,"version")!=1) return invalid();
    const auto *ids=o.if_contains("favoriteCityIds"), *custom=o.if_contains("customCities");
    if (!ids || !ids->is_array() || ids->as_array().empty() || ids->as_array().size()>max_favorites ||
        !custom || !custom->is_array() || custom->as_array().size()>max_favorites) return invalid();
    auto catalog=builtin_cities(); std::set<std::string> custom_ids;
    for (const auto &row:custom->as_array()) {
        if (!row.is_object()) return invalid();
        const auto city=decode_city(row.as_object(),false);
        if (!city || !custom_ids.insert(city->id).second) return invalid();
        catalog.push_back(*city);
    }
    std::vector<City> next; std::set<std::string> seen;
    for (const auto &id:ids->as_array()) {
        if (!id.is_string()) return invalid();
        const std::string key(id.as_string());
        const auto it=std::find_if(catalog.begin(),catalog.end(),[&](const auto &c){return c.id==key;});
        if (it==catalog.end() || !seen.insert(key).second) return invalid();
        next.push_back(*it);
    }
    for (const auto &id:custom_ids) if (!seen.contains(id)) return invalid();
    const auto current=text(o,"currentCityId");
    if (!seen.contains(current)) return invalid();
    favorites_=std::move(next); current_id_=current; return {};
}
}
