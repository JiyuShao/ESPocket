idf_component_register(
    SRCS "app_main.cpp"
    REQUIRES espocket_system
)

target_compile_features(${COMPONENT_LIB} PRIVATE cxx_std_23)

idf_component_get_property(
    brookesia_system_core_dir
    espressif__brookesia_system_core
    COMPONENT_DIR
)
include("${brookesia_system_core_dir}/cmake/runtime_app_stage.cmake")
brookesia_system_core_get_esp_runtime_app_stage_root(runtime_app_stage_root)
include("${PROJECT_DIR}/runtime_apps/builtin_apps.cmake")
set(espocket_runtime_resource_arguments)
foreach(espocket_builtin_app IN LISTS espocket_builtin_apps)
    set(espocket_builtin_source "${PROJECT_DIR}/runtime_apps/${espocket_builtin_app}/src")
    execute_process(
        COMMAND "${PYTHON}" "${PROJECT_DIR}/../scripts/firmware/artifact_policy.py"
            "${espocket_builtin_source}" staging
        COMMAND_ERROR_IS_FATAL ANY
    )
    file(READ "${espocket_builtin_source}/manifest.json" espocket_builtin_manifest)
    string(JSON espocket_builtin_id GET "${espocket_builtin_manifest}" package id)
    brookesia_stage_runtime_app_package(
        PACKAGE_ID "${espocket_builtin_id}"
        SOURCE_DIR "${espocket_builtin_source}"
        STAGE_ROOT "${runtime_app_stage_root}"
        NO_INDEX
    )
    list(APPEND espocket_runtime_resource_arguments --runtime "${espocket_builtin_source}")
endforeach()

# Native code owns each manifest; only its declared resource tree is staged.
# Run after Runtime staging has performed its one-time stage-root cleanup.
get_property(espocket_native_packages GLOBAL PROPERTY ESPOCKET_NATIVE_RESOURCE_PACKAGES)
set(espocket_native_stage_targets)
foreach(espocket_native_source IN LISTS espocket_native_packages)
    file(READ "${espocket_native_source}/resource-package.json" espocket_native_metadata)
    string(JSON espocket_native_id GET "${espocket_native_metadata}" app_id)
    if(NOT espocket_native_id MATCHES "^espocket[.]app[.][a-z_]+$")
        message(FATAL_ERROR "Invalid Native resource package identity")
    endif()
    set(espocket_native_stage "${runtime_app_stage_root}/${espocket_native_id}/res")
    file(MAKE_DIRECTORY "${espocket_native_stage}")
    file(COPY "${espocket_native_source}/res/" DESTINATION "${espocket_native_stage}")
    string(MAKE_C_IDENTIFIER "espocket_stage_${espocket_native_id}" espocket_native_target)
    add_custom_target(${espocket_native_target}
        COMMAND ${CMAKE_COMMAND} -E copy_directory
            "${espocket_native_source}/res" "${espocket_native_stage}"
        VERBATIM
    )
    list(APPEND espocket_native_stage_targets ${espocket_native_target})
    list(APPEND espocket_runtime_resource_arguments --native "${espocket_native_source}")
endforeach()

get_property(runtime_app_stage_targets GLOBAL PROPERTY BROOKESIA_RUNTIME_APP_STAGE_TARGETS)
list(REMOVE_DUPLICATES runtime_app_stage_targets)
# Validate real package inputs at configure time and staged bytes before imaging.
# Settings is a product-owned Native App.  Keep the resource checker pointed at
# the same source selected by the firmware build instead of the registry copy.
idf_component_get_property(espocket_settings_dir settings COMPONENT_DIR)
idf_component_get_property(espocket_store_dir espressif__brookesia_app_store COMPONENT_DIR)
set(espocket_resource_check
    "${PYTHON}" "${CMAKE_CURRENT_LIST_DIR}/check_resources.py"
    ${espocket_runtime_resource_arguments}
    --settings "${espocket_settings_dir}/package"
    --store "${espocket_store_dir}/package"
)
execute_process(COMMAND ${espocket_resource_check} RESULT_VARIABLE espocket_resource_result)
if(NOT espocket_resource_result EQUAL 0)
    message(FATAL_ERROR "Built-in package resource integrity failed")
endif()
add_custom_target(espocket_check_staged_resources
    COMMAND ${espocket_resource_check} --stage-root "${runtime_app_stage_root}"
    DEPENDS ${runtime_app_stage_targets} ${espocket_native_stage_targets}
    VERBATIM
)
littlefs_create_partition_image(
    littlefs_data
    "${CMAKE_BINARY_DIR}/littlefs-root"
    FLASH_IN_PROJECT
    DEPENDS espocket_check_staged_resources
)
