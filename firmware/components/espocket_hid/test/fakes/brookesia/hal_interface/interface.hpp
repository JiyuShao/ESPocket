#pragma once
#include <memory>
#include <string_view>
namespace esp_brookesia::hal {
class Interface {public: explicit Interface(std::string_view){} virtual ~Interface()=default;};
inline std::shared_ptr<Interface> test_interface;
template<class T> class InterfaceHandle {
public:
 std::shared_ptr<T> value;
 explicit operator bool() const{return bool(value);} T* operator->()const{return value.get();}
 void reset(){value.reset();}
};
template<class T> InterfaceHandle<T> acquire_first_interface(){return {std::dynamic_pointer_cast<T>(test_interface)};}
}
