configure_file("${CMAKE_CURRENT_LIST_DIR}/resources/gui.json" "${CMAKE_CURRENT_BINARY_DIR}/nes_mario_gui.json" COPYONLY)
idf_component_register(
    SRCS "src/nes_mario_app.cpp" "src/mario_input.cpp" "src/nes_dispatch_idle_trace.cpp"
    INCLUDE_DIRS "include"
    EMBED_TXTFILES "${CMAKE_CURRENT_BINARY_DIR}/nes_mario_gui.json"
    REQUIRES brookesia_system_core espocket_navigation espocket_imu brookesia_emulation_nes brookesia_service_display brookesia_gui_lvgl
    PRIV_REQUIRES esp_timer pthread heap
)
target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_23)

set_property(GLOBAL APPEND PROPERTY ESPOCKET_NATIVE_RESOURCE_PACKAGES
    "${CMAKE_CURRENT_LIST_DIR}/resources/launcher")
