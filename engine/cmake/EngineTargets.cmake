# Helpers that give every engine folder the same build settings (engine/specs/0001).

# Compile and link settings every engine target uses.
add_library(engine_options INTERFACE)
target_compile_options(engine_options INTERFACE
    -Wall -Wextra -Wpedantic
    # GCC and Clang must compute the same double results (engine/core/specs/0002).
    -fno-fast-math -ffp-contract=off)
if(ENGINE_SANITIZERS)
    set(sanitizer_flags -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
    target_compile_options(engine_options INTERFACE ${sanitizer_flags})
    target_link_options(engine_options INTERFACE ${sanitizer_flags})
endif()

# engine_add_library(<folder> SOURCES <file>... [DEPS <folder>...])
#
# Adds engine_<folder>, a static library. DEPS lists the engine folders it may use, which
# is how the layering in specs/0002 is enforced. A dependency must already be defined, so
# the order in engine/CMakeLists.txt rules out cycles.
function(engine_add_library folder)
    cmake_parse_arguments(PARSE_ARGV 1 arg "" "" "SOURCES;DEPS")
    if(arg_UNPARSED_ARGUMENTS OR NOT arg_SOURCES)
        message(FATAL_ERROR "usage: engine_add_library(<folder> SOURCES <file>... [DEPS <folder>...])")
    endif()

    set(target engine_${folder})
    add_library(${target} STATIC ${arg_SOURCES})
    # Headers are included by their path from engine/, e.g. "core/EventBus.hpp".
    target_include_directories(${target} PUBLIC ${PROJECT_SOURCE_DIR})
    target_link_libraries(${target} PRIVATE engine_options)

    foreach(dep IN LISTS arg_DEPS)
        if(NOT TARGET engine_${dep})
            message(FATAL_ERROR
                "${target} depends on engine_${dep}, which isn't defined yet. A folder may "
                "only depend on folders added before it in engine/CMakeLists.txt.")
        endif()
        target_link_libraries(${target} PUBLIC engine_${dep})
    endforeach()
endfunction()

# engine_add_tests(<folder> SOURCES <file>...)
#
# Adds engine_<folder>_tests, a GoogleTest program run through CTest. It links only its
# folder's library, which also checks the folder's dependencies (specs/0004).
function(engine_add_tests folder)
    cmake_parse_arguments(PARSE_ARGV 1 arg "" "" "SOURCES")
    if(arg_UNPARSED_ARGUMENTS OR NOT arg_SOURCES)
        message(FATAL_ERROR "usage: engine_add_tests(<folder> SOURCES <file>...)")
    endif()

    set(target engine_${folder}_tests)
    add_executable(${target} ${arg_SOURCES})
    target_link_libraries(${target} PRIVATE engine_options engine_${folder} GTest::gmock_main)
    # Listing the tests when CTest runs, not after the build, gives the listing the test
    # environment, e.g. the sanitizer settings in CMakePresets.json.
    gtest_discover_tests(${target} TEST_PREFIX "${folder}." DISCOVERY_MODE PRE_TEST)
endfunction()
