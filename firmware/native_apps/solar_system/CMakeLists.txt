configure_file("${CMAKE_CURRENT_LIST_DIR}/resources/gui.json" "${CMAKE_CURRENT_BINARY_DIR}/solar_system_gui.json" COPYONLY)
idf_component_register(
    SRCS "src/solar_system_app.cpp" "src/orbit_motion.cpp" "src/orbit_renderer.cpp" "src/orbit_textures.cpp" "src/orbit_worker.cpp" "src/orbit_content.cpp"
    INCLUDE_DIRS "include"
    EMBED_TXTFILES "${CMAKE_CURRENT_BINARY_DIR}/solar_system_gui.json"
    REQUIRES brookesia_system_core espocket_navigation
    PRIV_REQUIRES brookesia_gui_lvgl esp_timer lvgl pthread heap esp_rom
)
set(ORBIT_UPSTREAM "${CMAKE_CURRENT_LIST_DIR}/../badge/upstream")
set(ORBIT_LOCK "${CMAKE_CURRENT_LIST_DIR}/../badge/upstream.lock.json")
set(ORBIT_TEXTURE_DATA "${CMAKE_CURRENT_BINARY_DIR}/orbit_texture_data.hpp")
set(ORBIT_TEXTURE_REPORT "${CMAKE_CURRENT_BINARY_DIR}/orbit_texture_data.json")
set(ORBIT_TEXTURE_INPUTS)
foreach(name moon earth sun jupiter)
    list(APPEND ORBIT_TEXTURE_INPUTS "${ORBIT_UPSTREAM}/main/assets/orb_tex_${name}.h")
endforeach()
add_custom_command(OUTPUT "${ORBIT_TEXTURE_DATA}" "${ORBIT_TEXTURE_REPORT}"
    COMMAND "${PYTHON}" "${CMAKE_CURRENT_LIST_DIR}/tools/pack_textures.py"
        --upstream "${ORBIT_UPSTREAM}" --lock "${ORBIT_LOCK}"
        --output "${ORBIT_TEXTURE_DATA}" --report "${ORBIT_TEXTURE_REPORT}"
    DEPENDS "${CMAKE_CURRENT_LIST_DIR}/tools/pack_textures.py" "${ORBIT_LOCK}" ${ORBIT_TEXTURE_INPUTS}
    VERBATIM)
add_custom_target(orbit_texture_assets DEPENDS "${ORBIT_TEXTURE_DATA}" "${ORBIT_TEXTURE_REPORT}")
target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_23)
target_include_directories(${COMPONENT_LIB} PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
add_dependencies(${COMPONENT_LIB} orbit_texture_assets)

# App-owned Launcher resources are staged by the product assembly.
set_property(GLOBAL APPEND PROPERTY ESPOCKET_NATIVE_RESOURCE_PACKAGES
    "${CMAKE_CURRENT_LIST_DIR}/resources/launcher")
