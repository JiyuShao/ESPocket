idf_component_register(
    SRCS "src/imu_source.cpp" "src/board_source.cpp" "src/qmi8658_bounded.c"
    INCLUDE_DIRS "include"
    PRIV_INCLUDE_DIRS "upstream/include"
    PRIV_REQUIRES esp_board_manager esp_driver_i2c esp_timer
)

target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_23)
