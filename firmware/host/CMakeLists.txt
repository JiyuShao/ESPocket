cmake_minimum_required(VERSION 3.20)
project(espocket_sim LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

option(ESPOCKET_HOST_ENABLE_REAL_FIXTURE
       "Build the minimal real System Core/Runtime/QuickJS/GUI production fixture"
       OFF)

add_executable(espocket_sim src/main.cpp src/host_platform.cpp)
target_compile_options(espocket_sim PRIVATE -Wall -Wextra -Wpedantic)

if(ESPOCKET_HOST_ENABLE_REAL_FIXTURE)
    if(NOT INPUT_ROOT OR NOT CRYPTO_ROOT)
        message(FATAL_ERROR
            "ESPOCKET_HOST_ENABLE_REAL_FIXTURE requires INPUT_ROOT and CRYPTO_ROOT; "
            "run scripts/firmware/prepare_host_dependencies.py first")
    endif()
    # This is the existing, audited minimal real-owner composition. It compiles
    # complete patched production TUs; it deliberately does not claim Shell or
    # LVGL startup until their Host seams are available.
    add_subdirectory(
        "${CMAKE_CURRENT_LIST_DIR}/../test/host/fixtures/real_owner_lifecycle"
        "${CMAKE_BINARY_DIR}/real-owner-lifecycle")
    add_custom_target(espocket_host_production_fixture DEPENDS native_proof)
endif()
