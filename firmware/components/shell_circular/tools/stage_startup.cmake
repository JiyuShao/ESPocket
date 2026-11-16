# Private Shell asset staging, using the Core-resolved System storage root.
function(espocket_stage_circular_startup system_stage_root)
    file(MAKE_DIRECTORY "${system_stage_root}/circular")
    configure_file("${CMAKE_CURRENT_FUNCTION_LIST_DIR}/../resources/startup.json"
        "${system_stage_root}/circular/startup.json" COPYONLY)
endfunction()
