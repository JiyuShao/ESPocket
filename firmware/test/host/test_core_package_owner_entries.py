"""Execute real Core writer/policy/uninstall bodies against the package fixture.

Storage, package parsing/validation, local HMAC and install transactions are real
host code. Runtime/GUI stop/unload and callbacks are observable collaborators;
managed-root admission is a true fixture seam and task scheduling is inline.
This does not prove live resource/epoch cleanup, queued CallContext propagation,
positive RSA verification, or physical powerloss/NVS durability.
"""
import unittest

try:
    from . import test_runtime_package_admission as package_fixture
except ImportError:  # unittest discovery also imports host modules directly.
    import test_runtime_package_admission as package_fixture

OWNER_ENTRY_ADAPTER = r'''
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS(...)

namespace esp_brookesia::system::core {
constexpr unsigned STORAGE_FS_TIMEOUT_MS=0;
constexpr int SYSTEM_APP_TASK_GROUP=0, SYSTEM_GUI_TASK_GROUP=1;
constexpr uint32_t INVALID_APP_ID=0;
constexpr auto LIFECYCLE_ON_UNINSTALL="on_uninstall";
enum class AppState {Installed,Running,Paused};
using AppId=uint32_t;
struct AppInfo {AppId app_id;AppManifest manifest;AppState state=AppState::Installed;};

namespace detail { inline void release_runtime_dataflow_operations(const std::optional<uint32_t>&){} }
struct HostNative {void on_uninstall(int&){};};
struct HostRecord {AppInfo&info;bool pending_start=false;std::optional<uint32_t>runtime_app_id;HostNative*native_app=nullptr;int*context=nullptr;};
struct System {

 struct Impl {

  RuntimePackagePolicy package_policy_; bool package_transaction_=false;
  System*owner=nullptr;std::unique_ptr<HostRecord> selected_record;
  bool force_pending=false;unsigned runtime_unloads=0,gui_unloads=0,transient_cleanups=0,gui_rollbacks=0;
  std::expected<HostRecord*,std::string>get_record(AppId);
  void unload_runtime(HostRecord&){++runtime_unloads;}
  void unload_gui(HostRecord&){++gui_unloads;}
  std::expected<void,std::string>call_runtime_lifecycle(HostRecord&,const char*){return {};}
  void cleanup_app_transient_resources(HostRecord&){++transient_cleanups;}
  void clear_pending_gui_bindings(AppId){}
  void rollback_installed_app_gui(HostRecord&){++gui_rollbacks;}
  bool is_managed_app_directory(const std::filesystem::path&)const{return true;}
  std::map<std::string,AppId>manifest_id_to_app_;
  struct EraseBoundary{std::function<void(AppId)>erase;}apps_;
  AppId active_app_id_=INVALID_APP_ID;

  bool should_schedule_app_task(){return false;}
  template<class T,class F> T run_task_sync(int,F f,T){return f();}
 };

 Impl storage;Impl*impl_=&storage;unsigned stop_calls=0,invalidated=0,uninstalled=0;
 System(){storage.owner=this;storage.apps_.erase=[this](AppId id){for(auto it=apps.begin();it!=apps.end();++it)if(it->app_id==id){apps.erase(it);break;}};}
 std::expected<void,std::string>write_runtime_app_member(AppId,std::string_view,std::string);
 std::expected<void,std::string>enforce_runtime_package_policy();
 std::expected<void,std::string>uninstall_app(AppId);
 void on_app_content_invalidated(const AppInfo&){++invalidated;}
 std::expected<void,std::string>on_app_uninstalled(const AppInfo&){++uninstalled;return {};}

 std::filesystem::path root;
 std::vector<AppInfo> apps;uint32_t next=1;std::string fail_install_version;bool fail_stop=false;
 bool replacement_prepared=false,replacement_rolled_back=false,replacement_committed=false,fail_replacement_commit=false;
 std::string get_system_type()const{return "espocket";}
 auto get_storage_layout()const{return root;}
 auto list_apps()const{return apps;}
 std::optional<AppInfo> get_app(AppId id)const{for(const auto&a:apps)if(a.app_id==id)return a;return {};}
 std::expected<AppId,std::string> install_runtime_app_package(std::string_view,bool);
 std::expected<AppId,std::string> install_runtime_app_package(std::string_view,const PackageInstallOptions&);
 std::expected<PackageAdmission,std::string> inspect_runtime_package(std::string_view p,std::string_view hash={})const{return core::inspect_runtime_package(p,get_system_type(),impl_->package_policy_,hash);}
 std::expected<void,std::string> stop_app(AppId id){++stop_calls;if(fail_stop)return std::unexpected("stop failure");for(auto&a:apps)if(a.app_id==id)a.state=AppState::Installed;return {};}
 std::expected<void,std::string> detach_app_for_replacement(AppId id){for(auto it=apps.begin();it!=apps.end();++it)if(it->app_id==id){apps.erase(it);return {};}return std::unexpected("not installed");}
 void on_app_replacement_prepared(const AppInfo&){replacement_prepared=true;replacement_rolled_back=false;replacement_committed=false;}
 std::expected<void,std::string> on_app_replaced(const AppInfo&,const AppInfo&){return {};}
 std::expected<void,std::string> on_app_replacement_committed(const AppInfo&,const AppInfo&){replacement_committed=true;if(fail_replacement_commit)return std::unexpected("writer failure");return {};}
 std::expected<void,std::string> on_app_replacement_rolled_back(const AppInfo&,const AppInfo&){replacement_rolled_back=true;return {};}
 std::expected<AppId,std::string> install_runtime_app(const AppManifest&m){
  auto admitted=validate_installed_runtime_package(m.app_path,get_system_type(),impl_->package_policy_,false,impl_->package_transaction_);
  if(!admitted)return std::unexpected(admitted.error());
  if(m.version==fail_install_version)return std::unexpected("activation failure");
  auto id=next++;apps.push_back({id,m});return id;}
};

std::expected<HostRecord*,std::string>System::Impl::get_record(AppId id){
 for(auto &info:owner->apps)if(info.app_id==id){selected_record=std::make_unique<HostRecord>(HostRecord{info,force_pending});return selected_record.get();}
 return std::unexpected("missing app");
}
bool is_safe_app_directory_name(std::string_view s){return s.find('/')==s.npos && s.find('\\')==s.npos && !s.empty();}
std::optional<AppInfo> find_app_by_manifest_id(const System&s,std::string_view id){for(auto&a:s.apps)if(a.manifest.id==id)return a;return {};}
std::string make_unique_install_directory_name(std::string_view s){static int n=0;return std::string(s)+std::to_string(++n);}
std::expected<std::filesystem::path,std::string> get_default_install_app_root(const std::filesystem::path&p){return p;}
std::expected<void,std::string> check_runtime_app_service_requirements(const AppManifest&,const char*){return {};}
'''

OWNER_ENTRY_MATRIX = r'''

 // Actual Core entry-point integration on the existing protected installation.
 {
 auto &s=protected_system;auto id=s.apps.at(0).app_id;auto text=*Storage::fs_read_text(code.string(),0);
 auto warm=[&]{Storage::reset_counts();assert(validate());assert(!Storage::directory_scans&&!Storage::binary_reads);};warm();
 auto no_effects=[&](std::string_view member,unsigned expected_stop_calls=0){auto stops=s.stop_calls;auto unloads=s.impl_->runtime_unloads;auto invalid=s.invalidated;assert(!s.write_runtime_app_member(id,member,"bad"));assert(s.stop_calls==stops+expected_stop_calls&&s.impl_->runtime_unloads==unloads&&s.invalidated==invalid);assert(fs::exists(seal));assert(*Storage::fs_read_text(code.string(),0)==text);};
 developer=false;no_effects("app/app.js");developer=true;
 for(auto path:{"../escape","/absolute",".brookesia-verified.json","data/private","cache/private","files/private"})no_effects(path);
 s.apps.at(0).state=AppState::Running;s.fail_stop=true;no_effects("app/app.js",1);s.fail_stop=false;
 auto invalid=s.invalidated;auto stops=s.stop_calls;
 auto written=s.write_runtime_app_member(id,"app/app.js",text);if(!written)std::cerr<<"write entry: "<<written.error()<<"\n";assert(written);
 assert(s.stop_calls==stops+1&&s.apps.at(0).state==AppState::Installed);
 assert(s.impl_->runtime_unloads==1&&s.impl_->gui_unloads==1&&s.invalidated==invalid+1);
 assert(!fs::exists(seal)&&!is_runtime_package_validation_current(cached.string(),cp));
 Storage::reset_counts();assert(validate());assert(Storage::directory_scans&&Storage::binary_reads);warm();
 // Invalid protected content does not retain the old reusable admission.
 assert(s.write_runtime_app_member(id,"app/app.js","bad"));assert(!validate());
 assert(s.write_runtime_app_member(id,"app/app.js",text));assert(validate());warm();
 // Failed durable invalidation blocks writes through the real public Core entry.
 fs::create_directories(temporary/"child");invalid=s.invalidated;
 assert(!s.write_runtime_app_member(id,"app/app.js","bad"));
 assert(*Storage::fs_read_text(code.string(),0)==text&&!is_runtime_package_validation_current(cached.string(),cp));
 assert(s.invalidated==invalid+1);fs::remove_all(temporary);assert(validate());warm();
 std::cout<<"ENTRY PASS write_runtime_app_member: denial, stop failure, invalidation, unload hooks, tamper, restore, invalidation failure\n";
 // Real Core policy method stops a denied running/paused unsigned instance,
 // using existing authenticated admission without rescanning package bytes.
 developer=false;s.apps.at(0).state=AppState::Running;stops=s.stop_calls;s.fail_stop=true;
 Storage::reset_counts();assert(!s.enforce_runtime_package_policy());assert(s.stop_calls==stops+1&&s.apps.at(0).state==AppState::Running);assert(!Storage::directory_scans&&!Storage::binary_reads);
 s.fail_stop=false;Storage::reset_counts();assert(s.enforce_runtime_package_policy());assert(s.apps.at(0).state==AppState::Installed);assert(!Storage::directory_scans&&!Storage::binary_reads);
 s.apps.at(0).state=AppState::Paused;assert(s.enforce_runtime_package_policy());assert(s.apps.at(0).state==AppState::Installed);assert(!validate());
 developer=true;warm();s.apps.at(0).state=AppState::Running;stops=s.stop_calls;assert(s.enforce_runtime_package_policy());assert(s.stop_calls==stops&&s.apps.at(0).state==AppState::Running);warm();
 std::cout<<"ENTRY PASS enforce_runtime_package_policy: running/paused stop, stop failure, reenable, no rescan\n";
 // Real uninstall must respect in-progress/failed-stop guards and invalidate
 // the seal before on-disk deletion. Its Runtime/GUI callbacks are host seams.
 s.impl_->force_pending=true;stops=s.stop_calls;assert(!s.uninstall_app(id));assert(s.stop_calls==stops&&fs::exists(seal));s.impl_->force_pending=false;
 s.fail_stop=true;assert(!s.uninstall_app(id));assert(fs::exists(seal)&&s.apps.size()==1);s.fail_stop=false;
 Storage::fail_remove_to=cached.string();assert(!s.uninstall_app(id));
 assert(s.apps.size()==1&&fs::exists(cached)&&!fs::exists(seal)&&!is_runtime_package_validation_current(cached.string(),cp));
 Storage::fail_remove_to.clear();assert(validate());s.impl_->active_app_id_=id;
 assert(s.uninstall_app(id));assert(s.apps.empty()&&!fs::exists(cached)&&s.uninstalled==1&&s.impl_->active_app_id_==INVALID_APP_ID);assert(!validate());
 auto reinstalled=s.install_runtime_app_package((root/"update.bpk").string(),options);assert(reinstalled);assert(validate()->manifest.version=="2.0.0");warm();
 std::cout<<"ENTRY PASS uninstall_app: pending/stop guards, delete failure retained record with invalidation, removal, reinstall\n";
 }
'''

VERIFICATION_FAILURE_MATRIX = r'''
 {
 // Corrupt/missing/oversized records must run the real full validator, then
 // rebuild a reusable record. Raw disk corruption deliberately bypasses guard.
 auto full_then_warm=[&]{reboot();Storage::reset_counts();assert(validate());assert(Storage::directory_scans&&Storage::binary_reads);Storage::reset_counts();assert(validate());assert(!Storage::directory_scans&&!Storage::binary_reads);};
 fs::remove(seal);full_then_warm();
 for(auto raw:{"{","[]","{}"}){std::ofstream(seal)<<raw;full_then_warm();}
 std::ofstream(seal)<<std::string(512*1024+1,'x');full_then_warm();
 // Move the entire otherwise valid installation. Its authenticated seal still
 // names the old path; keep real receipt/content intact so only rebinding needs
 // a full check. Move it back afterwards and independently check that binding.
 auto moved=cache_root/"relocated.game";fs::rename(cached,moved);reboot();Storage::reset_counts();
 auto relocated=validate_installed_runtime_package(moved.string(),"espocket",cp);
 assert(relocated&&Storage::directory_scans&&Storage::binary_reads);
 Storage::reset_counts();assert(validate_installed_runtime_package(moved.string(),"espocket",cp));assert(!Storage::directory_scans&&!Storage::binary_reads);
 fs::rename(moved,cached);full_then_warm();
 // KV faults are injected only at the Storage collaborator, after the actual
 // Core namespace guard. Core must not reuse even an existing valid disk seal
 // when it cannot establish the device-local key.
 auto original_key=Storage::kv_values;
 auto denied_key=[&](std::string_view error){reboot();Storage::reset_counts();auto r=validate();assert(!r&&r.error()==error);assert(!is_runtime_package_validation_current(cached.string(),cp));assert(!Storage::directory_scans&&!Storage::binary_reads);};
 Storage::fail_kv_get=true;denied_key("package_verification_key_unavailable");Storage::fail_kv_get=false;
 for(auto malformed:boost::json::array{"",std::string(63,'a'),std::string(64,'G'),42}){
  Storage::kv_values={{"seal_key",malformed}};denied_key("invalid_package_verification_key");
 }
 Storage::kv_values={};Storage::fail_kv_set=true;denied_key("package_verification_key_persistence_failed");assert(Storage::kv_values.empty());Storage::fail_kv_set=false;
 // No key is a supported first-use branch. A new persisted key invalidates the
 // old MAC and must revalidate content, not accept an old boolean or seal.
 Storage::kv_values={};full_then_warm();assert(Storage::kv_values.at("seal_key").as_string().size()==64);
 assert(Storage::kv_values!=original_key);
 // Restoring a previous valid key also invalidates the latest seal and requires
 // a full check, then establishes the current owner for the entry tests below.
 Storage::kv_values=original_key;full_then_warm();
 std::cout<<"ENTRY PASS seal/KV: missing malformed oversized relocated, unavailable malformed and unpersisted key, regenerated key\n";
 }
'''


def actual_method(source, signature):
    """Keep exact source bytes through the top-level closing brace."""
    begin = source.index(signature)
    return source[begin:source.index('\n}', begin) + 2]


class CorePackageOwnerEntriesTest(unittest.TestCase):
    def test_actual_owner_entries_and_verification_failures(self):
        def methods(core):
            app = (core / 'src/app/app.cpp').read_text()
            manager = (core / 'src/app/manager.cpp').read_text()
            bodies = [actual_method(manager, 'std::filesystem::path normalize_filesystem_path(')]
            for name in ('write_runtime_app_member', 'enforce_runtime_package_policy', 'uninstall_app'):
                source = manager if name == 'uninstall_app' else app
                bodies.append(actual_method(source, 'std::expected<void, std::string> System::' + name + '('))
            # The extracted definitions are concatenated unchanged into the
            # compiled harness, alongside actual package_validation.cpp.
            return '\n' + '\n'.join(bodies) + '\n'

        matrix = package_fixture.CACHE_MATRIX.replace(
            ' esp_brookesia::service::storage_guard={};',
            VERIFICATION_FAILURE_MATRIX + OWNER_ENTRY_MATRIX +
            '\n esp_brookesia::service::storage_guard={};')
        package_fixture.RuntimePackageAdmissionTest.run_package_gate(
            self, transaction_adapter=OWNER_ENTRY_ADAPTER,
            additional_methods=methods, cache_matrix=matrix)


if __name__ == '__main__':
    unittest.main()
