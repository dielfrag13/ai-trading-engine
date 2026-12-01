engine_add_library(sessions
    SOURCES Placeholder.cpp
    DEPS core adapters strategies risk brokers backtest plugins)

engine_add_tests(sessions
    SOURCES tests/PlaceholderTest.cpp)
