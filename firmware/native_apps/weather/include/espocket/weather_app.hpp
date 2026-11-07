#pragma once

#include "brookesia/system_core.hpp"
#include "espocket/page_navigator.hpp"
#include "weather_client.hpp"
#include "weather_paging.hpp"

namespace espocket {
class WeatherApp final : public esp_brookesia::system::core::IApp {
public:
    explicit WeatherApp(std::shared_ptr<weather::Source> source = weather::make_open_meteo_source(),
                        weather::Clock clock = weather::monotonic_ms);
    ~WeatherApp() override;
    PageDeclaration get_page_declaration() const;
    bool present_page(std::string_view from, std::string_view to);
    void set_navigator(std::weak_ptr<PageNavigator> navigator) { navigator_=std::move(navigator); }
    esp_brookesia::system::core::AppManifest get_manifest() const override;
    esp_brookesia::system::core::AppGuiDescriptor get_gui_descriptor() const override;
    std::expected<void,std::string> on_start(esp_brookesia::system::core::AppContext &) override;
    std::expected<void,std::string> on_stop(esp_brookesia::system::core::AppContext &) override;
    std::expected<void,std::string> on_pause(esp_brookesia::system::core::AppContext &) override;
    std::expected<void,std::string> on_resume(esp_brookesia::system::core::AppContext &) override;
    std::expected<void,std::string> on_action(esp_brookesia::system::core::AppContext &,std::string_view) override;
    std::expected<void,std::string> on_timer(esp_brookesia::system::core::AppContext &,
        esp_brookesia::system::core::TimerId,std::string_view) override;
private:
    using Context = esp_brookesia::system::core::AppContext;
    struct KeyboardMailbox {
        std::mutex mutex;
        std::optional<esp_brookesia::system::core::KeyboardResult> result;
    };
    struct PointerMailbox { std::mutex mutex; weather::PagingGesture gesture; };
    std::expected<void,std::string> connect_pointer(Context &);
    void disconnect_pointer();
    std::expected<void,std::string> turn_page(int direction);
    void append_details(std::vector<esp_brookesia::gui::BindingValueUpdate> &,const weather::Snapshot *) const;
    bool valid_instance(Context &) const;
    std::expected<void,std::string> bind(Context &,std::string_view path,std::string_view key,std::string value);
    std::expected<void,std::string> bind_many(Context &,const std::vector<esp_brookesia::gui::BindingValueUpdate> &);
    std::expected<void,std::string> clear_weather(Context &);
    void append_hourly(std::vector<esp_brookesia::gui::BindingValueUpdate> &,const weather::Snapshot *) const;
    std::expected<void,std::string> show_snapshot(Context &,const weather::Snapshot &);
    std::expected<void,std::string> show_status(Context &,std::string_view);
    std::expected<void,std::string> show_picker(Context &);
    std::expected<void,std::string> close_picker(Context &);
    std::expected<void,std::string> select_city(Context &,weather::Cities);
    void save_state(Context &);
    void close_keyboard(Context &);
    std::weak_ptr<PageNavigator> navigator_;
    Context *context_ = nullptr;
    size_t page_ = 0;
    std::shared_ptr<PointerMailbox> pointer_;
    std::vector<esp_brookesia::gui::ScopedConnection> pointer_connections_;
    std::shared_ptr<weather::Source> source_;
    weather::Clock clock_;
    std::unique_ptr<weather::Worker> worker_;
    weather::Cities cities_;
    std::shared_ptr<KeyboardMailbox> keyboard_;
    esp_brookesia::system::core::KeyboardRequestId keyboard_request_ = 0;
    esp_brookesia::system::core::TimerId timer_ = 0;
    std::vector<weather::City> search_results_;
    std::map<std::string,std::string> bindings_;
    std::string query_, search_status_ = "输入英文名或拼音搜索中国城市", save_error_;
    uint64_t instance_ = 0, last_ui_refresh_ = 0, cache_revision_ = 0;
    bool presented_ = false, running_ = false, picker_open_ = false, searching_ = false, dirty_ = false;
};
}
