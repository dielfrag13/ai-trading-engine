engine_add_library(backtest
    SOURCES Placeholder.cpp
    DEPS core)

engine_add_tests(backtest
    SOURCES tests/PlaceholderTest.cpp)
