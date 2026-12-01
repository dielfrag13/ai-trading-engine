# The build identity is written at build time, so a new commit or an edit is picked up
# without reconfiguring. The file is only rewritten when its content changes.
set(build_info_data ${CMAKE_CURRENT_BINARY_DIR}/BuildInfoData.cpp)
add_custom_target(engine_build_info
    COMMAND ${CMAKE_COMMAND}
        -DSOURCE_DIR=${PROJECT_SOURCE_DIR}
        -DOUTPUT=${build_info_data}
        -DGIT_EXECUTABLE=${GIT_EXECUTABLE}
        -DENGINE_GIT_COMMIT=${ENGINE_GIT_COMMIT}
        -DENGINE_GIT_MODIFIED=${ENGINE_GIT_MODIFIED}
        -P ${PROJECT_SOURCE_DIR}/cmake/BuildInfo.cmake
    BYPRODUCTS ${build_info_data}
    VERBATIM)

engine_add_library(core
    SOURCES BuildInfo.cpp ${build_info_data})
add_dependencies(engine_core engine_build_info)

engine_add_tests(core
    SOURCES tests/BuildInfoTest.cpp tests/FloatingPointTest.cpp)
