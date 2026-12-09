# engine

The C++ trading and backtesting engine. See [`specs/0002-architecture.md`](../specs/0002-architecture.md) for how it fits into the repo and what each folder may and may not do, and [`specs/`](specs/) for engine-wide specs.

| Folder | Purpose | Specs |
|---|---|---|
| [`core/`](core/) | Event bus, message envelope, domain types, instrument registry, clock | [`core/specs/`](core/specs/) |
| [`sessions/`](sessions/) | Session runtime and session manager | not yet ([specs/0010](../specs/0010-sessions.md)) |
| [`adapters/`](adapters/) | Market data adapters (`IMarketData`) | [`adapters/specs/`](adapters/specs/) |
| [`strategies/`](strategies/) | Trading logic (`IStrategy`) | [`strategies/specs/`](strategies/specs/) |
| [`risk/`](risk/) | Risk gate | not yet ([specs/0006](../specs/0006-trading-modes-and-risk.md)) |
| [`brokers/`](brokers/) | Order execution (`IBroker`), including the simulated broker | [`brokers/specs/`](brokers/specs/) |
| `portfolio/` | Positions, P&L, equity (after v0.1) | not yet |
| [`backtest/`](backtest/) | Replay clock, playback pacing, end of run, reports | [`backtest/specs/`](backtest/specs/) |
| [`server/`](server/) | Frontend bridge (WebSocket / RPC) | [`server/specs/`](server/specs/) |
| [`plugins/`](plugins/) | Registry of strategies, brokers and adapters | [`plugins/specs/`](plugins/specs/) |
| [`app/`](app/) | Executable entry point(s) | n/a |

So far only `core/` (the build identity) and `app/` hold real code. Every other folder holds a placeholder and its test, which the folder's first real code replaces.

## Build and test

Everything runs in the Nix dev shell ([specs/0003](../specs/0003-environment.md)). From the repo root:

| Command | What it does |
|---|---|
| `just build-engine [preset]` | Configure and build with a CMake preset |
| `just test-engine [preset]` | Build, then run the tests through CTest |
| `just fmt-engine` | Format the C++ with clang-format |
| `just lint-engine` | Check the formatting and run clang-tidy |
| `nix build .#engine` | A release build in the Nix sandbox, tests included. `nix flake check` runs it too |

The presets, in [`CMakePresets.json`](CMakePresets.json), are `debug` (the default), `release` and `asan` (a debug build with AddressSanitizer and UndefinedBehaviorSanitizer), built with GCC, and the same three with Clang: `clang-debug`, `clang-release` and `clang-asan`. Each one builds in `build/<preset>/`, which git ignores, and writes `compile_commands.json` there. clangd reads the `debug` one.

Plain CMake works the same way from this folder, e.g. `cmake --preset asan`, `cmake --build --preset asan`, then `ctest --preset asan`.

Every build uses C++23, treats `-Wall -Wextra -Wpedantic` as errors, and never uses fast-math or floating-point contraction ([specs/0001](specs/0001-stack-and-conventions.md)).

## Layout and layering

- **One static library per folder,** `engine_<folder>`, added in the folder's `CMakeLists.txt` with `engine_add_library` ([`cmake/EngineTargets.cmake`](cmake/EngineTargets.cmake)). Its `DEPS` are the engine folders it may use, following [specs/0002](../specs/0002-architecture.md#engine-c):

  | Target | May use |
  |---|---|
  | `engine_core` | nothing |
  | `engine_adapters`, `engine_strategies`, `engine_risk`, `engine_brokers`, `engine_backtest`, `engine_plugins` | `core` |
  | `engine_sessions` | `core` and the six above |
  | `engine_server` | `core`, `sessions` |
  | `engine_app`, the `ai-trading-engine` executable | `core`, `sessions`, `server`, `plugins`, plus `adapters`, `strategies` and `brokers` for the list of built-ins ([plugins/0001](plugins/specs/0001-plugin-loading.md#the-registry)) |

  A folder may only use folders added before it in [`CMakeLists.txt`](CMakeLists.txt), so cycles can't form.
- **Headers sit next to their sources** and are included by their path from this folder, e.g. `#include "core/BuildInfo.hpp"`.
- **Tests live in `<folder>/tests/`,** added with `engine_add_tests`. Each test program links only its own folder's library.

## Build identity

The binary records the git commit it was built from, and whether tracked files had uncommitted changes ([plugins/0001](plugins/specs/0001-plugin-loading.md#build-identity)). `ai-trading-engine --version` prints it, e.g. `ai-trading-engine <commit> (modified)`. It's recorded at build time, so a new commit needs no reconfigure. A build from a tree without a `.git` folder passes `-DENGINE_GIT_COMMIT=<commit>` and `-DENGINE_GIT_MODIFIED=ON` or `OFF` instead, as the Nix build does.
