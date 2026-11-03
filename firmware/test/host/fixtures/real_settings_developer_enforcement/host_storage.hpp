#pragma once
#include <filesystem>
#include <fstream>
#include <sstream>
#include "brookesia/service_storage.hpp"
namespace fs = std::filesystem;
namespace svc = esp_brookesia::service;

// Disk transport only. Dispatch retains actual helper schemas, ServiceManager
// call context and the real Storage singleton's installed Core guards.
class HostStorage final : public svc::ServiceBase {
public:
 explicit HostStorage(fs::path root) : ServiceBase({.name="Storage",.description="Disk-backed native package transport",.version="0.0.0"}),root_(std::move(root)) {}
 std::function<void(const fs::path&,const fs::path&)> before_rename;
 fs::path fail_promotion_to;
 unsigned injected=0;
 bool fail_mode_persist=false;
 unsigned mode_persist_failures=0;
 std::vector<std::string> reads;
 std::vector<std::string> effects;
 std::vector<svc::FunctionSchema> get_function_schemas() override {
  auto schemas=svc::Storage::get_instance().get_function_schemas();
  for(auto &s:schemas)s.require_scheduler=false;
  return schemas;
 }
 FunctionHandlerList get_function_handlers() override {
  FunctionHandlerList out;
  for(const auto &s:get_function_schemas())out.push_back([this,name=s.name](svc::FunctionParameterMap&&p){
   try{return dispatch(name,p);}catch(const std::exception&e){return svc::FunctionResult{.success=false,.error_message=e.what()};}
  });
  return out;
 }
 static std::string read(const fs::path&p){std::ifstream f(p,std::ios::binary);if(!f)throw std::runtime_error("read failed: "+p.string());std::ostringstream b;b<<f.rdbuf();return b.str();}
private:
 fs::path root_;
 static void need(std::expected<void,std::string> r){if(!r)throw std::runtime_error(r.error());}
 fs::path checked(const std::string&s){auto p=fs::weakly_canonical(s);auto rel=p.lexically_relative(root_);if(rel.empty()||*rel.begin()=="..")throw std::runtime_error("outside fixture root: "+s);return p;}
 static boost::json::object stat(const fs::path&p){auto s=fs::symlink_status(p);bool exists=fs::exists(s);return {{"exists",exists},{"type",fs::is_symlink(s)?"Other":fs::is_directory(s)?"Directory":fs::is_regular_file(s)?"File":"Missing"},{"size",fs::is_regular_file(s)?fs::file_size(p):0},{"mtime_ms",exists?std::chrono::duration_cast<std::chrono::milliseconds>(fs::file_time_type::clock::to_sys(fs::last_write_time(p)).time_since_epoch()).count():0}};}
 svc::FunctionResult dispatch(const std::string&name,svc::FunctionParameterMap&p){
  auto text=[&](const char*k){return std::get<std::string>(p.at(k));};
  auto ok=[](){return svc::FunctionResult{.success=true};};
  if(name=="KVList"){auto path=root_/"kv-6573706f636b6574.json";boost::json::array entries;if(fs::exists(path)){auto kv=boost::json::parse(read(path)).as_object();for(auto &v:kv)entries.push_back(boost::json::object{{"key",std::string(v.key())},{"type","Bool"}});}return {.success=true,.data=entries};}
  if(name=="KVGet"||name=="KVSet"){
   auto nspace=text("Nspace");need(svc::Storage::get_instance().authorize_key_value_access(nspace));
   // Namespace is a filename only after byte encoding; no path interpretation.
   std::string encoded;constexpr char hex[]="0123456789abcdef";for(unsigned char c:nspace){encoded+=hex[c>>4];encoded+=hex[c&15];}
   auto path=root_/("kv-"+encoded+".json");boost::json::object kv;if(fs::exists(path))kv=boost::json::parse(read(path)).as_object();
   if(name=="KVSet"){if(nspace=="espocket"&&fail_mode_persist){++mode_persist_failures;return {.success=false,.error_message="injected mode persistence failure"};}for(auto &v:std::get<boost::json::object>(p.at("KeyValuePairs")))kv[v.key()]=v.value();std::ofstream f(path);f<<boost::json::serialize(kv);f.close();if(!f)throw std::runtime_error("KV persist failed");return ok();}
   boost::json::object result;auto keys=std::get<boost::json::array>(p.at("Keys"));if(keys.empty())result=kv;else for(auto &key:keys){auto found=kv.find(key.as_string());if(found!=kv.end())result[found->key()]=found->value();}
   return {.success=true,.data=result};
  }
  if(name=="GetFileSystems")return {.success=true,.data=boost::json::array{boost::json::object{{"mount_point",root_.string()},{"root_path",root_.string()},{"supports_directories",true},{"fs_type","LittleFS"},{"medium_type","Flash"}}}};
  if(name=="GetFileSystemCapacity"){auto cap=fs::space(checked(text("MountPoint")));return {.success=true,.data=boost::json::object{{"total_bytes",cap.capacity},{"used_bytes",cap.capacity-cap.available},{"free_bytes",cap.available}}};}
  if(name=="FSRename"||name=="FSCopyTree"){
   auto from=checked(text("From")),to=checked(text("To"));
   if(name=="FSRename")need(svc::Storage::get_instance().authorize_file_system_mutation(from));
   need(svc::Storage::get_instance().authorize_file_system_mutation(to));
   effects.push_back(name+":"+from.string()+"->"+to.string());
   if(name=="FSRename"){
    if(before_rename)before_rename(from,to);
    if(!fail_promotion_to.empty()&&to==fail_promotion_to&&from.string().find("/.installing/")!=std::string::npos&&fs::is_directory(from)){++injected;return {.success=false,.error_message="injected staging promotion rename failure"};}
    fs::rename(from,to);
   }else fs::copy(from,to,fs::copy_options::recursive|fs::copy_options::overwrite_existing);
   return ok();
  }
  auto path=checked(text("Path"));
  if(name=="FSList"||name=="FSRead"||name=="FSReadText")reads.push_back(name+":"+path.string());
  if(name=="FSStat")return {.success=true,.data=stat(path)};
  if(name=="FSList"){boost::json::array items;for(const auto&e:fs::directory_iterator(path))items.push_back(boost::json::object{{"name",e.path().filename().string()},{"info",stat(e.path())}});return {.success=true,.data=items};}
  if(name=="FSReadText")return {.success=true,.data=read(path)};
  if(name=="FSRead"){auto b=std::get<svc::RawBuffer>(p.at("Buffer"));std::ifstream f(path,std::ios::binary);if(!f)throw std::runtime_error("read buffer failed");f.read(b.to_ptr<char>(),b.data_size);return {.success=true,.data=double(f.gcount())};}
  need(svc::Storage::get_instance().authorize_file_system_mutation(path));
  if(name=="FSMkdir")fs::create_directories(path);
  else if(name=="FSRemove")fs::remove_all(path);
  else if(name=="FSWriteText"||name=="FSWrite"){
   std::ofstream f(path,std::ios::binary);if(name=="FSWriteText")f<<text("Data");else {auto b=std::get<svc::RawBuffer>(p.at("Data"));f.write(b.to_ptr<char>(),b.data_size);}f.close();if(!f)throw std::runtime_error("write failed: "+path.string());
  }else throw std::runtime_error("unsupported fixture Storage call: "+name);
  effects.push_back(name+":"+path.string());return ok();
 }
};
