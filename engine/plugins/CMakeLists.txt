engine_add_library(plugins
    SOURCES Placeholder.cpp
    DEPS core)

engine_add_tests(plugins
    SOURCES tests/PlaceholderTest.cpp)
