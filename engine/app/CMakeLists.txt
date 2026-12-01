# The engine executable. It holds the list of built-in strategies, brokers and adapters
# (engine/plugins/specs/0001), so it may depend on many folders (specs/0002).
add_executable(engine_app main.cpp)
set_target_properties(engine_app PROPERTIES OUTPUT_NAME ai-trading-engine)
target_link_libraries(engine_app PRIVATE
    engine_options
    engine_core engine_sessions engine_server engine_plugins
    engine_adapters engine_strategies engine_brokers)
install(TARGETS engine_app)

# The app runs, exits with 0 and prints its build identity. A test with a pass regex
# ignores the exit code, so the exit code is checked separately.
add_test(NAME app.usage COMMAND engine_app)
add_test(NAME app.version COMMAND engine_app --version)
add_test(NAME app.version-format COMMAND engine_app --version)
set_tests_properties(app.version-format PROPERTIES
    PASS_REGULAR_EXPRESSION "^ai-trading-engine ([0-9a-f]+|unknown)( \\(modified\\))?\n$")
