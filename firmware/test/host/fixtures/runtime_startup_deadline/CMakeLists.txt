cmake_minimum_required(VERSION 3.20)
project(espocket_real_owner_lifecycle C CXX)
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
if(NOT INPUT_ROOT OR NOT CRYPTO_ROOT)
    message(FATAL_ERROR "INPUT_ROOT and CRYPTO_ROOT must name verified prepared inputs")
endif()
set(I "${INPUT_ROOT}")
set(Q "${I}/quickjs-ng/quickjs-ng")
set(BOOST "${I}/esp-boost/src")
find_package(Threads REQUIRED)

# Complete native engine sources; ESP port stubs/compatibility headers are absent.
add_library(qjs STATIC
    ${Q}/dtoa.c ${Q}/libregexp.c ${Q}/libunicode.c
    ${Q}/quickjs.c ${Q}/quickjs-libc.c)
target_compile_definitions(qjs PRIVATE QUICKJS_NG_BUILD _GNU_SOURCE)
target_include_directories(qjs PUBLIC ${Q})
target_link_libraries(qjs PUBLIC Threads::Threads ${CMAKE_DL_LIBS} m)
add_library(boost_native STATIC
    ${BOOST}/boost/json/src/src.cpp
    ${BOOST}/boost/thread/src/pthread/thread.cpp
    ${BOOST}/boost/thread/src/pthread/once.cpp
    ${BOOST}/boost/thread/src/future.cpp ${BOOST}/boost/chrono/src/chrono.cpp)
target_include_directories(boost_native PUBLIC ${BOOST})
target_link_libraries(boost_native PUBLIC Threads::Threads)
target_compile_definitions(boost_native PUBLIC BOOST_NO_USER_CONFIG BOOST_THREAD_DONT_USE_ATOMIC)

# Use whole prepared production TUs, never extracted/reimplemented method bodies.
function(component name patch_version)
    set(root "${I}/brookesia_${name}")
    file(GLOB_RECURSE sources CONFIGURE_DEPENDS "${root}/src/*.cpp")
    list(FILTER sources EXCLUDE REGEX "/examples/")
    if(NOT sources)
        message(FATAL_ERROR "No production translation units for ${name}")
    endif()
    add_library(${name} STATIC ${sources})
    target_include_directories(${name} PUBLIC ${root}/include PRIVATE ${root}/src)
    string(TOUPPER "BROOKESIA_${name}" prefix)
    target_compile_definitions(${name} PUBLIC
        ${prefix}_VER_MAJOR=0 ${prefix}_VER_MINOR=8 ${prefix}_VER_PATCH=${patch_version})
    target_link_libraries(${name} PUBLIC boost_native)
endfunction()
component(lib_utils 2)
component(service_manager 2)
component(runtime_manager 2)
component(runtime_js 3)
component(gui_interface 2)
component(hal_interface 2)
component(service_storage 2)
component(system_core 4)

target_include_directories(service_manager PUBLIC ${I}/brookesia_hal_interface/include)
foreach(name runtime_js gui_interface service_storage)
    target_include_directories(${name} PUBLIC ${I}/brookesia_service_helper/include)
endforeach()
target_link_libraries(service_manager PUBLIC lib_utils)
target_link_libraries(runtime_manager PUBLIC lib_utils)
target_link_libraries(runtime_js PUBLIC runtime_manager service_manager qjs)
target_compile_definitions(runtime_js PRIVATE
    BROOKESIA_RUNTIME_JS_HAS_QUICKJS=1
    CONFIG_BROOKESIA_RUNTIME_JS_ENABLE_AUTO_REGISTER=1
    BROOKESIA_RUNTIME_JS_PLUGIN_SYMBOL=runtime_js_backend_symbol)
target_link_libraries(gui_interface PUBLIC service_manager)
target_link_libraries(hal_interface PUBLIC lib_utils)
target_link_libraries(service_storage PUBLIC service_manager hal_interface)

# Existing pinned mbedTLS/TF-PSA sources close the full Core's link dependencies.
find_package(ZLIB REQUIRED)
set(ENABLE_PROGRAMS OFF CACHE BOOL "" FORCE)
set(ENABLE_TESTING OFF CACHE BOOL "" FORCE)
set(GEN_FILES OFF CACHE BOOL "" FORCE)
set(DISABLE_PACKAGE_CONFIG_AND_INSTALL ON CACHE BOOL "" FORCE)
add_subdirectory(${CRYPTO_ROOT} ${CMAKE_BINARY_DIR}/crypto EXCLUDE_FROM_ALL)
target_include_directories(system_core PRIVATE
    ${CRYPTO_ROOT}/include ${CRYPTO_ROOT}/tf-psa-crypto/include
    ${CRYPTO_ROOT}/tf-psa-crypto/drivers/builtin/include
    ${CMAKE_BINARY_DIR}/crypto-overlay)
target_link_libraries(system_core PUBLIC
    gui_interface runtime_manager service_storage ZLIB::ZLIB tfpsacrypto)

add_executable(native_proof main.cpp adapter.cpp)
target_compile_definitions(native_proof PRIVATE BROOKESIA_RUNTIME_JS_HAS_QUICKJS=1
    CONFIG_BROOKESIA_RUNTIME_JS_ENABLE_AUTO_REGISTER=1
    BROOKESIA_RUNTIME_JS_PLUGIN_SYMBOL=runtime_js_backend_symbol
    CONFIG_BROOKESIA_RUNTIME_JS_STARTUP_TIMEOUT_MS=${STARTUP_TIMEOUT_MS})
target_include_directories(native_proof PRIVATE ${I}/brookesia_runtime_js/src
    ${OWNER_FIXTURE})
target_include_directories(native_proof PRIVATE ${I}/brookesia_system_core/src)
# Bootstrap and state observation only: no public API or production source edit.
target_compile_options(native_proof PRIVATE -fno-access-control)
target_link_libraries(native_proof PRIVATE system_core runtime_js)
