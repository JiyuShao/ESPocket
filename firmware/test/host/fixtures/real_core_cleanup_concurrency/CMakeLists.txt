cmake_minimum_required(VERSION 3.20)
# Reuse the accepted complete native component closure and hardware mock.
if(NOT REFERENCE_FIXTURE)
    message(FATAL_ERROR "REFERENCE_FIXTURE must name the frozen real_owner_lifecycle fixture")
endif()
include(${REFERENCE_FIXTURE}/CMakeLists.txt)
target_compile_options(lib_utils PRIVATE -O0 -fno-inline -fno-omit-frame-pointer)
target_compile_options(system_core PRIVATE -O0 -fno-inline -fno-omit-frame-pointer)
target_compile_options(native_proof PRIVATE -O0 -fno-inline -fno-omit-frame-pointer)
if(APPLE)
    target_link_options(native_proof PRIVATE -Wl,-export_dynamic)
else()
    target_link_options(native_proof PRIVATE -rdynamic)
endif()

# SystemCore's actual dependency binding requires the existing Device service.
# Default Device init/start performs no HAL operation without requested polling.
component(service_device 2)
target_include_directories(service_device PUBLIC ${I}/brookesia_service_helper/include)
target_link_libraries(service_device PUBLIC service_manager hal_interface)
target_link_libraries(native_proof PRIVATE service_device)
