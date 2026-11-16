// Explicit host file transport. ServiceManager, helper dispatch and Core storage
// remain real; no fake Scheduler/GUI/Core lifecycle implementation is present.
class HostStorage final:public svc::ServiceBase {
 std::filesystem::path root_;
 std::filesystem::path checked(const svc::FunctionParameterMap&p){
  auto path=std::filesystem::weakly_canonical(std::get<std::string>(p.at("Path")));
  auto relative=path.lexically_relative(root_);
  if(relative.empty() || *relative.begin()=="..")throw std::runtime_error("outside attempt");
  return path;
 }
public:
 explicit HostStorage(std::filesystem::path root):ServiceBase({.name="Storage",.description="Host POSIX transport",.version="0.0.0"}),root_(std::move(root)){}
 std::vector<svc::FunctionSchema> get_function_schemas()override{
  using namespace svc;
  return {{.name="FSStat",.parameters={{.name="Path",.type=FunctionValueType::String}},.require_scheduler=false,.return_value=FunctionReturnSchema{.type=FunctionValueType::Object}},
          {.name="FSMkdir",.parameters={{.name="Path",.type=FunctionValueType::String}},.require_scheduler=false}};
 }
 FunctionHandlerList get_function_handlers()override{
  return {[this](svc::FunctionParameterMap&&p){auto path=checked(p);bool exists=std::filesystem::exists(path);return svc::FunctionResult{.success=true,.data=boost::json::object{{"type",std::filesystem::is_directory(path)?"Directory":exists?"File":"Missing"},{"exists",exists},{"size",0},{"mtime_ms",0}}};},
          [this](svc::FunctionParameterMap&&p){std::filesystem::create_directories(checked(p));return svc::FunctionResult{.success=true};}};
 }
};
