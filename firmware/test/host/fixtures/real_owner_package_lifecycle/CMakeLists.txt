cmake_minimum_required(VERSION 3.20)
if(NOT REFERENCE_FIXTURE)
 message(FATAL_ERROR "REFERENCE_FIXTURE must name the frozen accepted real-owner closure")
endif()
include("${REFERENCE_FIXTURE}/CMakeLists.txt")
target_include_directories(native_proof PRIVATE "${REFERENCE_FIXTURE}")
# Only package.cpp has an ESP-gated digest. Its complete production TU stays
# unchanged; real native dependency headers are loaded before source selection.
set_source_files_properties("${INPUT_ROOT}/brookesia_system_core/src/app/package.cpp"
    PROPERTIES COMPILE_OPTIONS "-include;${CMAKE_CURRENT_SOURCE_DIR}/native_package_platform.hpp")
