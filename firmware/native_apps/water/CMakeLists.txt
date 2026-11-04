configure_file("${CMAKE_CURRENT_LIST_DIR}/resources/gui.json" "${CMAKE_CURRENT_BINARY_DIR}/water_gui.json" COPYONLY)
idf_component_register(
    SRCS "src/water_app.cpp" "src/water_simulation.cpp" "src/water_worker.cpp" "src/water_content.cpp"
    INCLUDE_DIRS "include"
    EMBED_TXTFILES "${CMAKE_CURRENT_BINARY_DIR}/water_gui.json"
    REQUIRES espocket_imu brookesia_system_core espocket_navigation
    PRIV_REQUIRES brookesia_gui_lvgl esp_timer lvgl pthread heap
)
if(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST)
    target_sources(${COMPONENT_LIB} PRIVATE "src/water_stage_probe.cpp")
endif()
target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_23)

# App-owned Launcher resources are staged by the product assembly.
set_property(GLOBAL APPEND PROPERTY ESPOCKET_NATIVE_RESOURCE_PACKAGES
    "${CMAKE_CURRENT_LIST_DIR}/resources/launcher")
