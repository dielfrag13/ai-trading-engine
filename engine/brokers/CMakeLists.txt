engine_add_library(brokers
    SOURCES Placeholder.cpp
    DEPS core)

engine_add_tests(brokers
    SOURCES tests/PlaceholderTest.cpp)
