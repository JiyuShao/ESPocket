configure_file("${CMAKE_CURRENT_LIST_DIR}/resources/gui.json" "${CMAKE_CURRENT_BINARY_DIR}/brick_breaker_gui.json" COPYONLY)
idf_component_register(
    SRCS "src/brick_breaker_app.cpp" "src/brick_model.cpp" "src/brick_content.cpp"
    INCLUDE_DIRS "include"
    EMBED_TXTFILES "${CMAKE_CURRENT_BINARY_DIR}/brick_breaker_gui.json"
    REQUIRES espocket_imu brookesia_system_core espocket_navigation espocket_app_effects
    PRIV_REQUIRES brookesia_gui_lvgl esp_timer lvgl
)
target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_23)

# App-owned Launcher resources are staged by the product assembly.
set_property(GLOBAL APPEND PROPERTY ESPOCKET_NATIVE_RESOURCE_PACKAGES
    "${CMAKE_CURRENT_LIST_DIR}/resources/launcher")
