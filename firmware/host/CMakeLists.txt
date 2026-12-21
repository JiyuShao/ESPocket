cmake_minimum_required(VERSION 3.20)
project(espocket_sim LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

option(ESPOCKET_HOST_ENABLE_REAL_FIXTURE
       "Build the minimal real System Core/Runtime/QuickJS/GUI production fixture"
       OFF)
option(ESPOCKET_HOST_ENABLE_REAL_PRODUCT_FIXTURE
       "Build the explicit real ESPocket System/CircularShell/Watch Face/Launcher fixture"
       OFF)

if(ESPOCKET_HOST_ENABLE_REAL_FIXTURE AND ESPOCKET_HOST_ENABLE_REAL_PRODUCT_FIXTURE)
    message(FATAL_ERROR "Select only one real Host fixture")
endif()

if(NOT ESPOCKET_HOST_ENABLE_REAL_PRODUCT_FIXTURE)
    add_executable(espocket_sim src/main.cpp src/host_platform.cpp)
    target_compile_options(espocket_sim PRIVATE -Wall -Wextra -Wpedantic)
endif()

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
elseif(ESPOCKET_HOST_ENABLE_REAL_PRODUCT_FIXTURE)
    foreach(required REFERENCE_FIXTURE PRODUCT_ROOT INPUT_ROOT CRYPTO_ROOT)
        if(NOT ${required})
            message(FATAL_ERROR
                "ESPOCKET_HOST_ENABLE_REAL_PRODUCT_FIXTURE requires ${required}; "
                "use scripts/firmware/build_host_sim.py --product-fixture")
        endif()
    endforeach()
    set(HOST_PRODUCT_MAIN "${CMAKE_CURRENT_SOURCE_DIR}/src/product_main.cpp")
    # This target reuses the complete, audited product fixture: System::init/
    # start, CircularShell, Watch Face and Launcher TUs plus host hardware.
    # It is opt-in because its prepared product/dependency inputs are large and
    # are intentionally not part of the default synthetic protocol smoke.
    add_subdirectory(
        "${CMAKE_CURRENT_LIST_DIR}/../test/host/fixtures/real_product_assembly_failure"
        "${CMAKE_BINARY_DIR}/real-product-assembly")
    # Enable Core's real mbedTLS digest only for the ESP-gated package TU.
    set_source_files_properties("${INPUT_ROOT}/brookesia_system_core/src/app/package.cpp"
        TARGET_DIRECTORY system_core PROPERTIES COMPILE_OPTIONS
        "-include;${CMAKE_CURRENT_LIST_DIR}/../test/host/fixtures/real_owner_package_lifecycle/native_package_platform.hpp")
    add_custom_target(espocket_host_real_product_fixture DEPENDS native_proof espocket_sim)
endif()
