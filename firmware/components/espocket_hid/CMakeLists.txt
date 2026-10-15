idf_component_register(
    SRCS "src/mouse_endpoint.cpp" "src/mouse_model.cpp" "src/board_endpoint.cpp"
    INCLUDE_DIRS "include"
    REQUIRES espocket_imu
    PRIV_REQUIRES brookesia_hal_adaptor brookesia_hal_interface pthread heap esp_timer
)
target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_23)
