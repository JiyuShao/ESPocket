configure_file("${CMAKE_CURRENT_LIST_DIR}/resources/gui.json" "${CMAKE_CURRENT_BINARY_DIR}/weather_gui.json" COPYONLY)
idf_component_register(
    SRCS "src/weather_app.cpp" "src/weather_client.cpp" "src/weather_city.cpp"
    INCLUDE_DIRS "include" "src"
    EMBED_TXTFILES "${CMAKE_CURRENT_BINARY_DIR}/weather_gui.json"
    REQUIRES brookesia_system_core espocket_navigation
    PRIV_REQUIRES esp_http_client mbedtls espressif__esp-boost pthread lwip
)
target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_23)
set_property(GLOBAL APPEND PROPERTY ESPOCKET_NATIVE_RESOURCE_PACKAGES
    "${CMAKE_CURRENT_LIST_DIR}/resources/launcher")
