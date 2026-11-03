// Host file transport used by the full RuntimeJS backend.
class HostStorage final: public svc::ServiceBase {
public:
 explicit HostStorage(std::filesystem::path root):ServiceBase({.name="Storage",.description="Native fixture file transport",.version="0.0.0"}),root_(std::move(root)){}
 std::vector<svc::FunctionSchema> get_function_schemas() override {
  using namespace svc;
  return {{.name="FSStat",.parameters={{.name="Path",.type=FunctionValueType::String}},.require_scheduler=false,.return_value=FunctionReturnSchema{.type=FunctionValueType::Object}},
  {.name="FSRead",.parameters={{.name="Path",.type=FunctionValueType::String},{.name="Buffer",.type=FunctionValueType::RawBuffer}},.require_scheduler=false,.return_value=FunctionReturnSchema{.type=FunctionValueType::Number}},
  {.name="FSReadText",.parameters={{.name="Path",.type=FunctionValueType::String}},.require_scheduler=false,.return_value=FunctionReturnSchema{.type=FunctionValueType::String}}};
 }
 FunctionHandlerList get_function_handlers() override {
  return {[this](svc::FunctionParameterMap&&p){auto path=checked(p);bool exists=std::filesystem::is_regular_file(path);return svc::FunctionResult{.success=true,.data=boost::json::object{{"type",exists?"File":"Missing"},{"exists",exists},{"size",exists?std::filesystem::file_size(path):0},{"mtime_ms",0}}};},
  [this](svc::FunctionParameterMap&&p){auto path=checked(p);auto buffer=std::get<svc::RawBuffer>(p.at("Buffer"));std::ifstream f(path,std::ios::binary);f.read(buffer.to_ptr<char>(),buffer.data_size);return svc::FunctionResult{.success=true,.data=double(f.gcount())};},
  [this](svc::FunctionParameterMap&&p){std::ifstream f(checked(p));std::ostringstream out;out<<f.rdbuf();return svc::FunctionResult{.success=true,.data=out.str()};}};
 }
private:
 std::filesystem::path checked(const svc::FunctionParameterMap&p){auto path=std::filesystem::weakly_canonical(std::get<std::string>(p.at("Path")));auto relative=path.lexically_relative(root_);if(relative.empty()||*relative.begin()=="..")throw std::runtime_error("outside fixture root");return path;}
 std::filesystem::path root_;
};
