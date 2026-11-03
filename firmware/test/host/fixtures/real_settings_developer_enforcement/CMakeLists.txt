cmake_minimum_required(VERSION 3.20)
include("${REFERENCE_FIXTURE}/CMakeLists.txt")
target_include_directories(native_proof PRIVATE "${REFERENCE_FIXTURE}" "${CMAKE_CURRENT_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}/product/include")
target_sources(native_proof PRIVATE product/developer_mode.cpp product/developer_mode_nvs.cpp)
set_source_files_properties("${INPUT_ROOT}/brookesia_system_core/src/app/package.cpp"
 PROPERTIES COMPILE_OPTIONS "-include;${CMAKE_CURRENT_SOURCE_DIR}/native_package_platform.hpp")
