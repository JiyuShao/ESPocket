cmake_minimum_required(VERSION 3.20)
project(real_same_object_lifecycle C CXX)
# Reuse the complete Product graph and the named hardware boundary unchanged.
# This is a full build entry, not permission to rebuild under a small audit lease.
get_filename_component(HOST_FIXTURES "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
set(PRODUCT_ASSEMBLY_FIXTURE "${HOST_FIXTURES}/real_product_assembly_failure")
if(NOT REFERENCE_FIXTURE)
    set(REFERENCE_FIXTURE "${HOST_FIXTURES}/real_owner_lifecycle")
endif()
add_subdirectory("${PRODUCT_ASSEMBLY_FIXTURE}" product_assembly)
# Runtime package admission must exercise the complete production TU's real
# mbedTLS path. Reuse the established native-ABI compilation seam; no digest or
# Owner implementation is replaced and the remaining graph stays native.
set_source_files_properties("${INPUT_ROOT}/brookesia_system_core/src/app/package.cpp"
    TARGET_DIRECTORY system_core
    PROPERTIES COMPILE_OPTIONS
        "-include;${HOST_FIXTURES}/real_owner_package_lifecycle/native_package_platform.hpp")
get_target_property(proof_sources native_proof SOURCES)
set(original_entry_count 0)
foreach(source IN LISTS proof_sources)
    if(source MATCHES "(^|/)lifecycle[.]cpp$")
        math(EXPR original_entry_count "${original_entry_count} + 1")
    endif()
endforeach()
if(NOT original_entry_count EQUAL 1)
    message(FATAL_ERROR "Expected exactly one original Product lifecycle entry")
endif()
list(FILTER proof_sources EXCLUDE REGEX "(^|/)lifecycle[.]cpp$")
set_property(TARGET native_proof PROPERTY SOURCES "${proof_sources}")
target_sources(native_proof PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/lifecycle.cpp")
