# The C++ engine (engine/specs/0001). Configure it through CMakePresets.json, e.g.
# `cmake --preset debug`, or through the `just` recipes (specs/0004).
cmake_minimum_required(VERSION 3.28)
project(ai_trading_engine VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
# No C++ modules are used, and scanning for them makes every compile uncacheable by ccache.
set(CMAKE_CXX_SCAN_FOR_MODULES OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
# Errors in every build, locally and in CI (engine/specs/0001).
# `cmake --compile-no-warning-as-error` overrides it for a local experiment.
set(CMAKE_COMPILE_WARNING_AS_ERROR ON)

option(ENGINE_SANITIZERS "Build with AddressSanitizer and UndefinedBehaviorSanitizer" OFF)

# The build records its git commit (engine/plugins/specs/0001). A build from a source
# tree without a .git folder, such as a Nix build, passes the commit in instead.
set(ENGINE_GIT_COMMIT "" CACHE STRING "Git commit to record instead of asking git")
option(ENGINE_GIT_MODIFIED "With ENGINE_GIT_COMMIT: the tree had uncommitted changes" OFF)
find_package(Git QUIET)

find_program(CCACHE_PROGRAM ccache)
if(CCACHE_PROGRAM AND NOT CMAKE_CXX_COMPILER_LAUNCHER)
    set(CMAKE_CXX_COMPILER_LAUNCHER "${CCACHE_PROGRAM}")
endif()

# Every library in engine/specs/0001's table, found up front so a packaging problem
# shows up here rather than in the first feature that needs it.
find_package(Boost REQUIRED CONFIG)
find_package(simdjson REQUIRED CONFIG)
find_package(OpenSSL REQUIRED)
find_package(spdlog REQUIRED CONFIG)
find_package(GTest REQUIRED CONFIG)
find_package(Protobuf REQUIRED CONFIG)
find_package(ZLIB REQUIRED)

include(GoogleTest)
include(cmake/EngineTargets.cmake)

enable_testing()

# Each folder is one target (specs/0002). A folder may only depend on folders added
# before it, which engine_add_library checks.
add_subdirectory(core)
add_subdirectory(adapters)
add_subdirectory(strategies)
add_subdirectory(risk)
add_subdirectory(brokers)
add_subdirectory(backtest)
add_subdirectory(plugins)
add_subdirectory(sessions)
add_subdirectory(server)
add_subdirectory(app)
