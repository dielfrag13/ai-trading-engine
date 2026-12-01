# The engine executable. It holds the list of built-in strategies, brokers and adapters
# (engine/plugins/specs/0001), so it may depend on many folders (specs/0002).
add_executable(engine_app main.cpp)
set_target_properties(engine_app PROPERTIES OUTPUT_NAME ai-trading-engine)
target_link_libraries(engine_app PRIVATE
    engine_options
    engine_core engine_sessions engine_server engine_plugins
    engine_adapters engine_strategies engine_brokers)
install(TARGETS engine_app)
