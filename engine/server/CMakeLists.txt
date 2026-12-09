engine_add_library(server
    SOURCES Placeholder.cpp
    DEPS core sessions)

engine_add_tests(server
    SOURCES tests/PlaceholderTest.cpp)
