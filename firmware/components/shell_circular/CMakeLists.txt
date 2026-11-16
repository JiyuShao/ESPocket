# Unique generated name avoids ESP-IDF basename symbol collisions.
execute_process(
    COMMAND "${PYTHON}" "${CMAKE_CURRENT_LIST_DIR}/tools/verify_companions.py"
    RESULT_VARIABLE companion_verification_result
    ERROR_VARIABLE companion_verification_error
)
if(NOT companion_verification_result EQUAL 0)
    message(FATAL_ERROR "Companion verification failed: ${companion_verification_error}")
endif()
execute_process(
    COMMAND "${PYTHON}" "${CMAKE_CURRENT_LIST_DIR}/tools/verify_watch_faces.py"
    RESULT_VARIABLE watch_face_verification_result
    ERROR_VARIABLE watch_face_verification_error
)
if(NOT watch_face_verification_result EQUAL 0)
    message(FATAL_ERROR "Watch Face verification failed: ${watch_face_verification_error}")
endif()
configure_file("${CMAKE_CURRENT_LIST_DIR}/resources/gui.json" "${CMAKE_CURRENT_BINARY_DIR}/shell_gui.json" COPYONLY)

idf_component_register(
    SRCS "src/circular_shell.cpp" "src/shell_document.cpp"
        "src/shell_navigation.cpp" "src/shell_gesture.cpp" "src/shell_keyboard.cpp" "src/shell_message_dialog.cpp" "src/shell_overlay.cpp" "src/shell_status.cpp"
        "src/shell_quick_settings.cpp" "src/shell_assistant.cpp"
        "src/launcher_projection.cpp" "src/shell_launcher.cpp"
        "src/watch_face.cpp"
        "src/watch_face_preference.cpp" "src/shell_watch_face.cpp" "src/generated/watch_face_catalog.cpp"
        "src/companion.cpp" "src/shell_companion.cpp" "src/companions_generated/companion_assets.cpp"
    INCLUDE_DIRS "include"
    PRIV_INCLUDE_DIRS "src"
    EMBED_TXTFILES "${CMAKE_CURRENT_BINARY_DIR}/shell_gui.json"
    REQUIRES brookesia_system_core brookesia_service_manager brookesia_lib_utils
    PRIV_REQUIRES
        esp_lvgl_adapter lvgl brookesia_service_display brookesia_service_device
        brookesia_service_wifi brookesia_service_sntp brookesia_service_helper esp_timer
        espocket_app_effects
)

target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_23)

# This System document is independent from Core's optional App transition.
# Configure-time copying tracks the asset and precedes LittleFS image creation;
# Runtime App stage cleanup touches apps/, never this System resource tree.
idf_component_get_property(espocket_shell_core_dir espressif__brookesia_system_core COMPONENT_DIR)
include("${espocket_shell_core_dir}/cmake/runtime_paths.cmake")
brookesia_system_core_get_esp_runtime_system_stage_root(espocket_shell_system_stage)
include("${CMAKE_CURRENT_LIST_DIR}/tools/stage_startup.cmake")
espocket_stage_circular_startup("${espocket_shell_system_stage}")
