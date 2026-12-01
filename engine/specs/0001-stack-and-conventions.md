# engine/0001: Stack & Conventions

- **Status:** Accepted
- **Scope:** `engine/`
- **Related:** [specs/0003-environment](../../specs/0003-environment.md), [specs/0004-build-and-test](../../specs/0004-build-and-test.md), [core/0001](../core/specs/0001-event-bus.md), [core/0002](../core/specs/0002-domain-model.md)

## Summary

The C++ language standard, libraries and coding conventions for everything under `engine/`. Toolchain *versions* are pinned in [0003](../../specs/0003-environment.md).

## Design

Decided 2026-11-28.

### Language & build

- **C++23**, mainly for `std::expected` ([below](#errors)). The host's GCC 9 is too old, so the Nix toolchain is required. CMake presets + Ninja ([0004](../../specs/0004-build-and-test.md)).
  - Confirmed on 2026-11-29: GCC 15.3 and Clang 21.1 from nixpkgs 26.05 both compile and run `std::expected` and the standard time-zone support, so no C++20 fallback is needed.
- **One CMake target per subfolder** (`engine_core`, `engine_adapters`, ...), with link dependencies that enforce the layering (e.g. `strategies` must not link `brokers`).

### Errors

- **Result values (`std::expected`) for failures that are expected to happen:** an invalid config, a malformed capture row, a venue rejection, a network error. The caller has to handle them.
- **Exceptions only for bugs:** broken invariants, such as an illegal order state change or a number overflow ([core/0002](../core/specs/0002-domain-model.md#prices-quantities-and-money)). They fail the session ([core/0001](../core/specs/0001-event-bus.md#dispatch)).
- Exceptions are never used for normal control flow.

### Threads

- **One thread per session** runs its bus, strategy, risk gate, portfolio and broker logic ([specs/0010](../../specs/0010-sessions.md)).
- **One network thread for all connections:** the server ([server/0001](../server/specs/0001-frontend-bridge.md#threads)), and later the shared live feeds and venue brokers, on one Boost.Asio event loop. More threads only if profiling shows a need.
- **spdlog's background thread** writes the logs ([specs/0009](../../specs/0009-observability.md)).
- **Nothing on a session thread waits on I/O**, except reading replay files ([adapters/0001](../adapters/specs/0001-market-data-adapters.md#data-sources)). Network results reach a session through its inbox ([core/0001](../core/specs/0001-event-bus.md#threads-and-inputs)).

### Libraries

All come from nixpkgs and are found with `find_package` ([0003](../../specs/0003-environment.md)). A library must be packaged in nixpkgs.

| Need | Library | Notes |
|---|---|---|
| Networking | **Boost.Beast** (on Boost.Asio) | One library for the server (HTTP for the frontend bundle plus WebSocket, on one port) and later the venue connections (WebSocket and REST over TLS). The old repo used websocketpp |
| Wider integers | Boost.Multiprecision, if needed | For the wider intermediate in price × quantity ([core/0002](../core/specs/0002-domain-model.md#prices-quantities-and-money)) |
| Wire and session-config JSON | Protobuf's JSON mapping | [specs/0005](../../specs/0005-wire-protocol.md), [specs/0007](../../specs/0007-configuration.md) |
| Capture-file JSON | **simdjson** | Chosen for replay speed. It must hand back a number's exact text, for Kraken's `time` ([adapters/0001](../adapters/specs/0001-market-data-adapters.md#kraken-trade-field-mapping)); confirmed when the replay adapter is built |
| SHA-256 (determinism hash) | **OpenSSL** | Also gives the venue connections TLS |
| Time zones | `std::chrono` time zones | For the calendars and the 8 PM New York trading day ([core/0002](../core/specs/0002-domain-model.md#calendars-and-the-trading-day)). Both compilers support them, since both use GCC's standard library. **The time-zone rules come from Nix's `tzdata` package, pinned by `flake.lock`**, never from the host's `/usr/share/zoneinfo`, which the library reads by default (checked 2026-11-29, when the host had 2025b and nixpkgs 2026f). Otherwise two machines could give the same backtest different times and a different determinism hash. The library is pointed at Nix's copy when the time code is written. If that turns out not to be possible, Howard Hinnant's date library, which takes a folder, is used instead |
| Compression | zlib | Carried over, for `.jsonl.gz` |
| Logging | spdlog | [specs/0009](../../specs/0009-observability.md) |
| Tests | GoogleTest with gmock | Tests in `engine/<folder>/tests/` ([specs/0004](../../specs/0004-build-and-test.md)) |

No SQLite: v0.1 has none, and a later candle store is decided when it's needed ([specs/0008](../../specs/0008-data-management.md#derived-data)).

### Conventions

- **Namespaces:** `eng::<folder>`, e.g. `eng::core` (the old repo used `eng`).
- **Files:** named after their main class, e.g. `EventBus.hpp` (carried over). Headers sit next to their sources and are included by path from `engine/`, e.g. `#include "core/EventBus.hpp"`.
- **Ownership:** no raw `new`/`delete`. Factories return smart pointers.
- **Money and quantities:** the 128-bit fixed-point `Price`, `Quantity` and `Money` types, with `double` only for indicator math ([core/0002](../core/specs/0002-domain-model.md#prices-quantities-and-money)).
- **Time:** one `TimePoint` type (microseconds since the Unix epoch, UTC, [specs/0005](../../specs/0005-wire-protocol.md#numbers-and-time)) and one clock abstraction, so backtests use simulated time.
- **Formatting:** clang-format, with a committed `.clang-format`. The old repo had none.
- **Warnings:** `-Wall -Wextra -Wpedantic` (carried over), treated as errors in every build, locally and in CI, so a build fails the same way everywhere (owner, 2026-11-30).
- **Linting:** clang-tidy with its bug-finding and performance checks, from a committed `.clang-tidy`. Failures fail CI ([specs/0004](../../specs/0004-build-and-test.md#ci-github-actions)).

## Open questions

- [x] Fixed-point vs `double` for prices and quantities. **128-bit fixed-point** (2026-11-27, core/0002).
- [x] Exceptions vs result types. **Result values for expected failures, exceptions only for bugs** (2026-11-28).
- [x] Threading model. **A thread per session, one network thread, and nothing on a session thread waits on I/O except replay reads** (2026-11-28).
- [x] Which libraries? **Boost.Beast, simdjson, OpenSSL, zlib, spdlog and GoogleTest, plus Protobuf. Standard time zones, with the rules from Nix** (2026-11-28, time zones confirmed 2026-11-29).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-22: Libraries come from nixpkgs.
- 2026-11-23: The numeric types must meet the precision requirements in core/0002.
- 2026-11-23: GoogleTest decided (0004).
- 2026-11-23: `TimePoint` is in microseconds (0005).
- 2026-11-27: Prices, quantities and money are 128-bit fixed-point (core/0002).
- 2026-11-28: Owner review. C++23, to be confirmed against the pinned compilers. Result values for expected failures and exceptions only for bugs. A thread per session plus one network thread. Boost.Beast, simdjson, OpenSSL and time-zone support. No SQLite. Namespaces, file names, formatting, warnings and linting.
- 2026-11-28: Accepted by the owner.
- 2026-11-29: C++23 confirmed with GCC 15.3 and Clang 21.1 from nixpkgs 26.05, so the C++20 fallback is dropped. The time-zone rules come from Nix's pinned copy, never the host's (owner, during the Nix setup).
- 2026-11-30: Warnings are errors in every build, not only in CI (owner, while planning #6).
