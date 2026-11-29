# 0010: Sessions

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0002-architecture](0002-architecture.md), [0005-wire-protocol](0005-wire-protocol.md), [0006-trading-modes-and-risk](0006-trading-modes-and-risk.md), [0007-configuration](0007-configuration.md), [frontend/0003-ui-workflow](../frontend/specs/0003-ui-workflow.md)

## Summary

A **session** is one isolated run of the trading system: a backtest, or a live session (watch, paper or real trading). The engine is a long-running process that hosts any number of sessions at once. Sessions are created, controlled and viewed from the frontend, where each one appears as a tab, or run headless from a config file.

## Goals

- Many sessions run at once in one engine process, with no possible interference between them.
- Every session is fully described by its session config, so it can be reproduced and run headless.
- Sessions and their results survive an engine restart.
- A session can later move into its own OS process without changing session code.

## Design

### v0.1

v0.1 ([0001](0001-overview.md#milestones)) runs one `backtest` session at a time, with play/pause, playback speed and stop. The session isn't persisted, so it's gone after an engine restart. It still follows the isolation model and the channel rule below, so later work adds sessions without reshaping them. Everything else here comes later.

### Session kinds

| Kind | Market data | Broker | Strategy |
|---|---|---|---|
| `backtest` | historical replay | simulated | required |
| `watch` | live | none | none |
| `paper` | live | simulated | required |
| `live` | live | real venue | required. Gated, see [0006](0006-trading-modes-and-risk.md) |

A kind is only a name for the data source and broker a session config picks. No component inside a session knows its kind ([0002](0002-architecture.md#design-rules), rule 9).

### Isolation model (decided: one bus per session, in one process)

Each session owns its **own** EventBus, clock, broker, strategy and execution thread. Sessions share no mutable state.

- **No session tagging inside a session.** Events on a session's bus belong to that session by construction. Session IDs exist only at the boundary (wire protocol, persistence, logs).
- **The channel rule:** a session talks to the rest of the engine *only* through a message channel. Config and commands go in; events go out. Session code must not call the session manager, the server or other sessions directly. Then moving a session into its own process later (option C below) means changing only the channel's transport.
- **Shared inputs are read-only and fan out.** Live market data comes from one connection per venue and feed, managed outside the sessions, and is copied into each subscribed session's inbox ([engine/core/0001](../engine/core/specs/0001-event-bus.md#threads-and-inputs)). Instrument metadata may be shared read-only.
- **Faults are contained per session where possible.** An exception in a session marks *that* session `failed` and leaves the others running. A memory-corruption crash (segfault) still takes down the whole process. This is the main known limitation of this model.

### Lifecycle

```
created → running → finished          (backtest reached end of data)
                  → stopped           (user or system stopped it)
                  → failed            (error; reason recorded)
running ⇄ paused                      (backtests only)
```

Decided 2026-11-23.

- **Only `backtest` sessions pause.** They also have a runtime-adjustable **playback speed** ([engine/backtest/0001](../engine/backtest/specs/0001-backtest-methodology.md)). `watch`, `paper` and `live` sessions run in real time, with no pause and no playback speed: they can only be stopped.
- **`finished`, `stopped` and `failed` are final.** A session in one of them never runs again.
- **Run again = clone.** Re-running creates a new session, with a new ID, from a copy of the old session's config, edited if wanted. In v0.1 the new session replaces the old one ([frontend/0003](../frontend/specs/0003-ui-workflow.md#v01-scope)). Later both are kept.

### Identity & persistence

- Each session has a unique, stable **ULID** assigned by the engine (decided 2026-11-23, see *session ID* in the [glossary](0001-overview.md#glossary)). ULIDs sort by creation time. A counter would restart after an engine restart and clash with saved sessions. This ID is *outside* the determinism hash, so its randomness doesn't matter. Every ID generated *inside* the session is a deterministic counter ([0011](0011-events-and-commands.md)).
- Persisted under `$DATA_DIR/sessions/<id>/`: session config, status, final report (backtests), and the session's event log ([0008](0008-data-management.md)). The log holds every message type that [0011](0011-events-and-commands.md#tiers-saved-streamed-droppable) marks as persisted, with no separate summary (decided 2026-11-23).
- Lifecycle changes are `SessionStatusChanged` events, and control requests are commands (`StartSession`, `StopSession`, …), as listed in [0011](0011-events-and-commands.md). They form the session's control stream, which is outside the determinism hash ([0011](0011-events-and-commands.md#simulation-and-control-streams)).
- **After a restart:** backtests come back as `finished`/`stopped`/`failed` with their reports viewable. Live-data sessions (`watch`/`paper`/`live`) come back `stopped` with their history. They are **never** resumed automatically, and real trading never is.

### Concurrency & resources

- Each running session executes on its own thread. Backtests run as fast as their thread allows.
- A configurable limit on concurrent running backtests, defaulting to the number of CPU cores − 1, so a live session is never starved of CPU (decided 2026-11-23; after v0.1).

### Headless mode

The engine can run one session from a session config file with no frontend or server, exiting when the session ends. This uses the same session runtime and the same config format as the UI. It is used by backtest scripts, parameter sweeps and CI regression tests.

### Possible later step: a process per session

Moving real-money `live` sessions into their own processes (so a crashing backtest strategy can't take down a session holding real positions) must be reconsidered before `live` is enabled. See [0006](0006-trading-modes-and-risk.md).

### Possible later step: sessions sharing a broker account

One day, several sessions may trade through the same broker account, each knowing what its sibling sessions are doing (owner, 2026-11-25). Until then, an account serves at most one session per instrument ([0006](0006-trading-modes-and-risk.md#sharing-a-broker-account)).

- **Likely shape:** the account's activity (orders, fills, positions) flows into each sibling session's bus as read-only events, the way shared market data fans out today ([isolation model](#isolation-model-decided-one-bus-per-session-in-one-process)). The sessions still share no mutable state and still talk only through their channels. Events pushed as things happen fit the event-driven design better than a periodic status message. A periodic snapshot can be added if a strategy needs one.
- **Determinism:** sessions that see each other's activity affect each other's results. A backtest of them would run as one group on one clock, and the group reproduces as a whole, not each session alone. The isolation test in [0004](0004-build-and-test.md#test) covers only sessions that share nothing.
- **Syncing:** the account sync runs once per account, outside the sessions, and its `AccountSnapshot` reaches every session using the account ([engine/brokers/0001](../engine/brokers/specs/0001-brokers.md#syncing-with-the-account)).
- Designed when it's needed.

## Alternatives considered

- **A. One shared bus, events tagged with a session ID.** Rejected:
  - A single missing filter silently cross-wires sessions.
  - No single clock works for sessions running on different simulated times.
  - A flooding backtest delays live sessions.
  - Every subscriber pays to filter every event.
- **C. One process per session from the start.** Deferred: the strongest isolation, but it needs an IPC protocol, worker supervision and fan-out of live feeds across processes. The channel rule keeps this path open.

## Open questions

- [x] Final state list and pause/resume support per kind? **The states above. Only backtests pause. Final states are final** (2026-11-23).
- [x] Default limit on concurrent backtests? **CPU cores − 1** (2026-11-23).
- [x] How much event history is persisted per session (everything vs. summary + downsampled series)? **Everything 0011 marks as persisted** (2026-11-23).
- [x] Can a session's config be edited and re-run as a new session ("clone")? **Yes: Run again creates a new session from a copy of the config** (2026-11-23).
- [x] Session ID format? **ULID** (2026-11-23).

## Changelog

- 2026-11-20: Created. Isolation model B (one bus per session, single process) decided.
- 2026-11-20: Backtests support pause/resume and playback speed.
- 2026-11-21: Deterministic IDs inside sessions. The event log is the persisted record. Lifecycle expressed as 0011 commands and events.
- 2026-11-23: v0.1 runs one unpersisted backtest session at a time.
- 2026-11-23: Lifecycle messages form the control stream, outside the determinism hash (0011).
- 2026-11-23: Owner review. Only backtests pause, final states are final, Run again clones the config into a new session, ULID session IDs, the persisted log follows 0011's tiers, and concurrent backtests default to cores − 1.
- 2026-11-23: Accepted by the owner.
- 2026-11-25: A kind is only a name for the data source and broker a session uses (0002 rule 9).
- 2026-11-25: Added sessions sharing a broker account as a possible later step (owner).
- 2026-11-27: Shared live feeds fill each session's inbox, not its bus (engine/core/0001).
- 2026-11-28: A shared account's sync runs once and reaches every session on it (engine/brokers/0001).
- 2026-11-28: One strategy per session (engine/strategies/0001).
