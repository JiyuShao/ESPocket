int main() {
 using namespace espocket;
 CircularShell shell;shell.start_status();
 const std::pair<const char*,const char*> states[]={{"Idle","Off"},{"Inited","Off"},{"Started","On"},{"Disconnecting","On"},{"Connecting","Connecting"},{"Connected","Connected"},{"FutureState","Unavailable"}};
 for(auto [state,text]:states){test::wifi=state;shell.refresh_wifi();assert(shell.wifi_text==text);assert(shell.wifi_active.has_value()==(std::string(text)!="Unavailable"));if(shell.wifi_active)assert(*shell.wifi_active==(std::string(text)!="Off"));}
 for(auto value:{boost::json::value(),boost::json::value(5),boost::json::value(false)}) {test::wifi=value;shell.refresh_wifi();assert(shell.wifi_text=="Unavailable");}
 test::wifi="Connected";test::failed=true;shell.refresh_wifi();assert(shell.wifi_text=="Unavailable");
 test::failed=false;shell.refresh_wifi();assert(shell.wifi_text=="Connected");
 shell.wifi_binding_.valid=false;shell.refresh_wifi();assert(shell.wifi_text=="Unavailable");shell.wifi_binding_.valid=true;
 auto battery=[&](boost::json::value value,int percentage,const char* text){test::battery=value;shell.refresh_battery();assert(shell.watch_face_battery_==percentage);assert(shell.context.g.text["battery"]==text);assert(shell.context.g.text["quick_battery"]==text);};
 battery({{"is_present",true},{"percentage",75}},75,"Battery: 75%");
 for(auto value:{boost::json::value(),boost::json::value("wrong"),boost::json::value(boost::json::object{}),boost::json::value({{"is_present",true}}),boost::json::value({{"is_present",true},{"percentage",nullptr}}),boost::json::value({{"is_present",true},{"percentage","75"}}),boost::json::value({{"is_present",true},{"percentage",101}}),boost::json::value({{"is_present",false},{"percentage",75}})}) battery(value,-1,"Battery: ?");
 // Reject raw non-integers before the real uint8 decoder can truncate them.
 // Seed a current valid value before every failure, then recover independently.
 const std::vector<boost::json::value> invalid_percentages{
     -1, 101, 255, 256, std::numeric_limits<int64_t>::min(),
     std::numeric_limits<uint64_t>::max(), 75.5, 100.5, -0.5,
     75.0, 0.0, 100.0, true, "75", nullptr,
     boost::json::array{}, boost::json::object{}
 };
 for (const auto &percentage : invalid_percentages) {
     battery({{"is_present",true},{"percentage",75}},75,"Battery: 75%");
     battery({{"is_present",true},{"percentage",percentage}},-1,"Battery: ?");
     battery({{"is_present",true},{"percentage",25}},25,"Battery: 25%");
 }
 // Both JSON integer representations are valid at the exact boundaries.
 for (auto percentage : {uint64_t{0}, uint64_t{100}}) {
     const auto text = "Battery: " + std::to_string(percentage) + "%";
     battery({{"is_present",true},{"percentage",percentage}},percentage,text.c_str());
 }
 battery({{"is_present",true},{"percentage",100}},100,"Battery: 100%");
 test::failed=true;shell.refresh_battery();assert(shell.watch_face_battery_==-1);assert(shell.context.g.text["battery"]=="Battery: ?");assert(shell.context.g.text["quick_battery"]=="Battery: ?");
 test::failed=false;battery({{"is_present",true},{"percentage",0}},0,"Battery: 0%");
 shell.device_binding_.valid=false;shell.refresh_battery();assert(shell.watch_face_battery_==-1);shell.device_binding_.valid=true;
 test::synced=true;shell.refresh_clock();assert(shell.watch_face_time_synced_);
 test::wifi="Idle";shell.refresh_status();assert(shell.watch_face_time_synced_); // Network state cannot veto the time Owner.
 for(auto value:{boost::json::value(false),boost::json::value(),boost::json::value("true")}) {test::synced=value;shell.refresh_clock();assert(!shell.watch_face_time_synced_);}
 test::synced=true;test::failed=true;shell.refresh_clock();assert(!shell.watch_face_time_synced_);test::failed=false;shell.refresh_clock();assert(shell.watch_face_time_synced_);
 shell.sntp_binding_.valid=false;shell.refresh_clock();assert(!shell.watch_face_time_synced_);shell.sntp_binding_.valid=true;
 // Notifications only mark dirty. No Service re-entry or GUI under callback mutex.
 int reads=test::reads,writes=test::gui_writes;
 test::battery_event();test::time_event();test::timezone_event();test::wifi_event();
 assert(shell.quick_status_dirty_ && test::reads==reads && test::gui_writes==writes);
 shell.stop_status();shell.quick_status_dirty_=false;
 reads=test::reads;writes=test::gui_writes;
 test::battery_event();test::time_event();test::timezone_event();test::wifi_event();
 assert(!shell.quick_status_dirty_ && test::reads==reads && test::gui_writes==writes);
 assert(!shell.wifi_binding_.valid && !shell.device_binding_.valid && !shell.sntp_binding_.valid);
 // A fresh lifecycle does not revive callbacks captured by the stopped lifecycle.
 auto late=test::battery_event;shell.callback_state_=std::make_shared<CircularShell::CallbackState>();shell.callback_state_->owner=&shell;shell.start_status();shell.quick_status_dirty_=false;late();assert(!shell.quick_status_dirty_);
}
