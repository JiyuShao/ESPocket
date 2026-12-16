cmake_minimum_required(VERSION 3.20)
project(real_product_assembly_failure C CXX)
# Actual Product/Shell/child Owner translation units.
include(${REFERENCE_FIXTURE}/CMakeLists.txt)
get_target_property(storage_definitions service_storage COMPILE_DEFINITIONS)
list(TRANSFORM storage_definitions REPLACE "BROOKESIA_SERVICE_STORAGE_VER_PATCH=2" "BROOKESIA_SERVICE_STORAGE_VER_PATCH=3")
set_property(TARGET service_storage PROPERTY COMPILE_DEFINITIONS "${storage_definitions}")
set_property(TARGET service_storage PROPERTY INTERFACE_COMPILE_DEFINITIONS "${storage_definitions}")
set(P ${PRODUCT_ROOT}/firmware)
set(H ${CMAKE_CURRENT_SOURCE_DIR}/hardware)
file(MAKE_DIRECTORY ${CMAKE_BINARY_DIR}/generated)
file(CREATE_LINK ${INPUT_ROOT}/lvgl__lvgl ${CMAKE_BINARY_DIR}/generated/lvgl SYMBOLIC)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
execute_process(COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/process_control.py
    --generator-group-receipt ${CMAKE_BINARY_DIR}/generated/resource-process.json
    ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/prepare_resources.py
    ${PRODUCT_ROOT} ${CMAKE_BINARY_DIR}/generated COMMAND_ERROR_IS_FATAL ANY)
set(PROJECT_DIR ${P})
include(${CMAKE_BINARY_DIR}/generated/builtin-policy.cmake)
configure_file(${CMAKE_CURRENT_BINARY_DIR}/espocket_builtin_packages.hpp ${CMAKE_BINARY_DIR}/generated/espocket_builtin_packages.hpp COPYONLY)
execute_process(COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/process_control.py
    --generator-group-receipt ${CMAKE_BINARY_DIR}/generated/texture-process.json
    ${Python3_EXECUTABLE} ${P}/native_apps/solar_system/tools/pack_textures.py
    --upstream ${P}/native_apps/badge/upstream --lock ${P}/native_apps/badge/upstream.lock.json
    --output ${CMAKE_BINARY_DIR}/generated/orbit_texture_data.hpp
    --report ${CMAKE_BINARY_DIR}/generated/orbit_texture_data.json COMMAND_ERROR_IS_FATAL ANY)
file(GLOB component_headers ${P}/components/*/include ${P}/native_apps/*/include ${INPUT_ROOT}/*/include)
include_directories(BEFORE ${P}/native_apps/settings/include ${H} ${component_headers}
    ${INPUT_ROOT}/lvgl__lvgl ${P}/components/espocket_system/src ${CMAKE_BINARY_DIR}/generated)
add_compile_definitions(LV_CONF_SKIP BOOST_NO_USER_CONFIG BOOST_THREAD_DONT_USE_ATOMIC)
add_compile_options($<$<COMPILE_LANGUAGE:CXX>:-include${H}/freertos/task.h>)
file(GLOB_RECURSE lvgl_sources ${INPUT_ROOT}/lvgl__lvgl/src/*.c)
add_library(actual_lvgl STATIC ${lvgl_sources})
target_include_directories(actual_lvgl PUBLIC ${INPUT_ROOT}/lvgl__lvgl)
target_compile_definitions(actual_lvgl PUBLIC LV_USE_STDLIB_MALLOC=1 LV_USE_TJPGD=1 LV_USE_LODEPNG=1 LV_USE_RLE=1 LV_BIN_DECODER_RAM_LOAD=0 LV_USE_FS_MEMFS=1 LV_FS_MEMFS_LETTER=77)
foreach(size 10 12 14 16 18 20 24 32 48)
 target_compile_definitions(actual_lvgl PUBLIC LV_FONT_MONTSERRAT_${size}=1)
endforeach()
component(service_display 2)
component(service_device 2)
component(service_audio 2)
component(emulation_nes 2)
component(app_store 2)
target_link_libraries(service_display PUBLIC service_storage hal_interface)
target_link_libraries(service_device PUBLIC service_manager hal_interface)
target_link_libraries(service_audio PUBLIC service_manager hal_interface)
target_include_directories(service_audio PRIVATE ${I}/brookesia_service_helper/include)
target_link_libraries(emulation_nes PUBLIC service_manager)
target_compile_definitions(emulation_nes PRIVATE CONFIG_BROOKESIA_EMULATION_NES_ENABLE_NOFRENDO=1)
target_include_directories(emulation_nes PRIVATE ${I}/brookesia_emulation_nes/src/nofrendo)
file(GLOB_RECURSE nofrendo_sources ${I}/brookesia_emulation_nes/src/nofrendo/*.c)
target_sources(emulation_nes PRIVATE ${nofrendo_sources})
file(GLOB gui_sources ${I}/brookesia_gui_lvgl/src/*.cpp)
add_library(actual_gui STATIC ${gui_sources} ${I}/brookesia_gui_lvgl/src/port/sdl/threading.cpp ${I}/brookesia_gui_lvgl/src/port/sdl/display_source.cpp)
target_include_directories(actual_gui PRIVATE ${I}/brookesia_gui_lvgl/src)
target_include_directories(actual_gui BEFORE PRIVATE ${H})
target_link_libraries(actual_gui PUBLIC actual_lvgl gui_interface service_display)
file(GLOB_RECURSE product_sources ${P}/components/espocket_system/src/*.cpp
 ${P}/components/espocket_navigation/src/*.cpp ${P}/components/espocket_semantics/src/*.cpp
 ${P}/components/espocket_test_adapter/src/*.cpp ${P}/native_apps/settings/src/*.cpp
 ${P}/components/shell_circular/src/*.cpp ${P}/components/espocket_app_effects/src/*.cpp
 ${P}/native_apps/*/src/*.cpp)
list(FILTER product_sources EXCLUDE REGEX "/product_fonts.cpp$")
file(GLOB settings_sources ${P}/native_apps/settings/src/*.cpp)
set_source_files_properties(${settings_sources} PROPERTIES INCLUDE_DIRECTORIES ${P}/native_apps/settings/src)
file(GLOB_RECURSE shell_sources ${P}/components/shell_circular/src/*.cpp)
set_source_files_properties(${shell_sources} PROPERTIES INCLUDE_DIRECTORIES ${P}/components/shell_circular/src)
set_source_files_properties(${P}/components/espocket_test_adapter/src/display_screenshot.cpp
 PROPERTIES COMPILE_DEFINITIONS "CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_PRIORITY=10;CONFIG_BROOKESIA_GUI_LVGL_DISPLAY_SOURCE_TASK_PRIORITY=6")
add_library(actual_product OBJECT ${product_sources} ${P}/components/espocket_imu/src/imu_source.cpp ${P}/components/espocket_hid/src/mouse_model.cpp ${P}/components/espocket_hid/src/mouse_endpoint.cpp)
target_link_libraries(actual_product PUBLIC system_core runtime_js actual_gui emulation_nes service_device app_store)
target_include_directories(actual_product BEFORE PRIVATE ${P}/native_apps/settings/include ${H})
target_sources(native_proof PRIVATE $<TARGET_OBJECTS:actual_product> hardware.cpp ${CMAKE_BINARY_DIR}/generated/resources.cpp)
target_include_directories(native_proof BEFORE PRIVATE ${P}/native_apps/settings/include ${H})
target_include_directories(native_proof PRIVATE ${P}/components/shell_circular/src)
if(APPLE)
 target_link_options(native_proof PRIVATE -Wl,-export_dynamic)
else()
 target_link_options(native_proof PRIVATE -rdynamic)
endif()
target_link_libraries(native_proof PRIVATE actual_gui emulation_nes service_device service_audio app_store)

target_compile_definitions(actual_product PRIVATE BROOKESIA_APP_SETTINGS_VER_MAJOR=0 BROOKESIA_APP_SETTINGS_VER_MINOR=8 BROOKESIA_APP_SETTINGS_VER_PATCH=3 CONFIG_ESPOCKET_RUNTIME_IMAGE_CACHE_BYTES=1048576)
target_compile_definitions(actual_product PRIVATE SETTINGS_VER_MAJOR=0 SETTINGS_VER_MINOR=8 SETTINGS_VER_PATCH=3)

if(HOST_PRODUCT_MAIN)
 # Keep the fault fixture and the headless process on the same production graph.
 add_executable(espocket_sim ${HOST_PRODUCT_MAIN} hardware.cpp ${CMAKE_BINARY_DIR}/generated/resources.cpp)
 set_target_properties(espocket_sim PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
 target_include_directories(espocket_sim PRIVATE ${P}/components/espocket_test_adapter/src)
 target_link_libraries(espocket_sim PRIVATE actual_product service_audio)
 target_compile_definitions(espocket_sim PRIVATE ESPOCKET_HOST_JSONL=1)
 # Only synthetic trace scheduling uses virtual time. Owner waits retain their real deadlines.
 set_source_files_properties(${P}/components/espocket_system/src/system_test_input.cpp
     PROPERTIES COMPILE_DEFINITIONS "esp_timer_get_time=host_input_time_us")
endif()

# Separately admitted opt-in BLE business chain. Normal five scenarios keep the
# same graph and assertions; only the named hardware transport is supplied here.
if(NOT ESPOCKET_BLE_CHAIN_FIXTURE AND DEFINED ENV{ESPOCKET_BLE_CHAIN_FIXTURE})
 set(ESPOCKET_BLE_CHAIN_FIXTURE "$ENV{ESPOCKET_BLE_CHAIN_FIXTURE}")
endif()
if(ESPOCKET_BLE_CHAIN_FIXTURE)
 set(BLE_FIXTURE "${ESPOCKET_BLE_CHAIN_FIXTURE}")
 set(BLE_PROFILE "${INPUT_ROOT}/brookesia_hal_adaptor/src/bluetooth/ble/mouse_profile.cpp")
 target_sources(native_proof PRIVATE "${BLE_FIXTURE}/chain.cpp" "${BLE_PROFILE}")
 target_sources(actual_product PRIVATE "${P}/components/espocket_hid/src/board_endpoint.cpp")
 set_source_files_properties("${P}/components/espocket_hid/src/board_endpoint.cpp"
     PROPERTIES COMPILE_DEFINITIONS "ESP_PLATFORM;CONFIG_BROOKESIA_HAL_ADAPTOR_ENABLE_BLE_DEVICE=1")
 set_source_files_properties("${P}/components/espocket_hid/src/mouse_endpoint.cpp"
     PROPERTIES COMPILE_DEFINITIONS ESP_PLATFORM)
 set_source_files_properties("${BLE_PROFILE}"
     PROPERTIES INCLUDE_DIRECTORIES "${BLE_FIXTURE}/ble_fakes;${INPUT_ROOT}/brookesia_hal_adaptor/src/bluetooth/ble")
 set_source_files_properties("${BLE_FIXTURE}/chain.cpp"
     PROPERTIES INCLUDE_DIRECTORIES "${BLE_FIXTURE}/ble_fakes;${INPUT_ROOT}/brookesia_hal_adaptor/src/bluetooth/ble")
 target_compile_definitions(native_proof PRIVATE ESPOCKET_BLE_CHAIN=1)
endif()
