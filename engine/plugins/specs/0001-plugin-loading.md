# engine/plugins/0001: Plugin Loading

- **Status:** Accepted
- **Scope:** `engine/plugins/`
- **Related:** [strategies/0001](../../strategies/specs/0001-strategy-interface.md), [brokers/0001](../../brokers/specs/0001-brokers.md), [adapters/0001](../../adapters/specs/0001-market-data-adapters.md), [backtest/0001](../../backtest/specs/0001-backtest-methodology.md)

## Summary

How strategies, brokers and adapters get into the engine: the registry that session configs and the UI's lists refer to by name ([specs/0002](../../../specs/0002-architecture.md)), and whether they are ever loaded at runtime from shared libraries (`dlopen`) instead of being built in.

## Design

Decided 2026-11-28.

### The registry

- **Everything is built into the engine** (decided for v0.1 on 2026-11-23).
- **Registered explicitly, in one list.** A single function registers every built-in strategy, broker and adapter by name, and is called once at startup. Adding a strategy means adding one line there.
  - **The list lives in `engine/app/`.** `plugins/` holds only the registry and links only `core`, since only `sessions`, `server` and `app` depend on many targets ([specs/0002](../../../specs/0002-architecture.md#engine-c)). Decided by the owner on 2026-11-30.
  - Not self-registering factories, the usual C++ alternative: when that code sits in a static library, the linker drops any file nothing refers to, so a strategy can silently vanish. The order of self-registration isn't defined either.
- **Lists are sorted by name**, e.g. `ListStrategies` ([specs/0005](../../../specs/0005-wire-protocol.md)), so their order never depends on build or registration order.

### No hot reload

A running session's code is never swapped. It would make it impossible to say which code produced a result or a determinism hash, and the session's wiring is fixed at setup ([core/0001](../../core/specs/0001-event-bus.md#subscriptions-commands-and-taps)). A changed strategy runs in a new session (**Run again**).

### Build identity

- **The build embeds its git commit, and whether the tree had uncommitted changes** ([specs/0004](../../../specs/0004-build-and-test.md#engine-c)).
  - **Untracked files don't count as changes.** Draft specs stay untracked by design ([specs/README](../../../specs/README.md#workflow)), and an untracked file can only reach the build through a change to a tracked one, such as a `CMakeLists.txt`.
- **A report shows both**, e.g. `a1b2c3d (modified)` ([backtest/0001](../../backtest/specs/0001-backtest-methodology.md#reports-after-v01)). Strategies are experimented with as uncommitted code, so the commit alone would point at code that didn't produce the result.

### Loading at runtime (maybe later)

- **Decided in the live-trading review, if at all** ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#deferred-to-the-live-trading-review)). Changing a built-in strategy means rebuilding and restarting the engine. That suits backtest experiments, but a restart stops a live session that runs for days.
- **Two possible fixes:**
  - load new strategy libraries without restarting;
  - give each live session its own process, which the live-trading review already leans towards. A new build then simply runs in a new process, and runtime loading may not be needed at all.
- **If runtime loading comes**, it sits behind the same registry, and needs:
  - an ABI version check;
  - a matching destroy function (or a deleter defined inside the plugin);
  - symbol naming;
  - a search path.

  The old repo used an `extern "C"` factory (`create_strategy()`) returning a raw pointer.

## Open questions

- [x] Static-first or `dlopen` from day one? **Static first** (2026-11-23).
- [x] Hot reload, and what happens to a running strategy's state? **No hot reload. A changed strategy runs in a new session** (2026-11-28).
- [x] How do built-in plugins register? **Explicitly, in one list called at startup** (2026-11-28).
- [x] When does runtime loading come? **Decided in the live-trading review, together with a process per live session** (2026-11-28).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-23: Static registry for v0.1.
- 2026-11-28: Owner review. Plugins are registered explicitly in one list, and lists are sorted by name. No hot reload. The build records its commit and uncommitted changes, and reports show them. Runtime loading is decided in the live-trading review.
- 2026-11-28: Accepted by the owner.
- 2026-11-30: The list of built-ins lives in `engine/app/`, so `plugins/` links only `core`. Untracked files don't mark a build as modified (owner, while planning #6).
