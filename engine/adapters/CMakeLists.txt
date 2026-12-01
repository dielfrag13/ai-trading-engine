engine_add_library(adapters
    SOURCES Placeholder.cpp
    DEPS core)

engine_add_tests(adapters
    SOURCES tests/PlaceholderTest.cpp)
