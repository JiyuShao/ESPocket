# Keep the product's version prefix independent of its Native component name.
file(READ "${COMPONENT_DIR}/idf_component.yml" espocket_settings_manifest)
string(REGEX MATCH "(^|\n)version: [\"']?([0-9]+)\\.([0-9]+)\\.([0-9]+)"
    espocket_settings_version "${espocket_settings_manifest}")
if(NOT espocket_settings_version)
    message(FATAL_ERROR "Settings manifest must declare a semantic version")
endif()
target_compile_definitions(${COMPONENT_LIB} PRIVATE
    ESPOCKET_SETTINGS_VER_MAJOR=${CMAKE_MATCH_2}
    ESPOCKET_SETTINGS_VER_MINOR=${CMAKE_MATCH_3}
    ESPOCKET_SETTINGS_VER_PATCH=${CMAKE_MATCH_4}
)
