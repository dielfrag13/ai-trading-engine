# 0002: Architecture

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0001-overview](0001-overview.md), [0004-build-and-test](0004-build-and-test.md)

## Summary

This spec covers the top-level components, what each one is responsible for, how they talk to each other, and how the repo is laid out. Internal design within a component belongs in that component's own `specs/` folder.

## System shape

- The **engine** is a long-running process that hosts many **sessions** at once. Each session is a backtest or a live session, isolated with its own event bus, clock, broker and strategy ([0010](0010-sessions.md)).
- The **frontend** is the main control surface. It connects to the engine over WebSocket, creates and controls sessions, and shows each one as a tab ([frontend/0003](../frontend/specs/0003-ui-workflow.md)).
- A **launcher** starts and stops all components with one command, in the style of docker-compose (`up` / `down`).
- **Headless mode:** the engine can also run a single session from a config file with no server or frontend, for scripts and CI.

## Repository layout

Every folder that has a `specs/` folder owns the specs inside it. A component gets a `specs/` folder when it first needs one. See the index in [`specs/README.md`](README.md).

```
flake.nix, flake.lock  Nix toolchain (0003)
.envrc                 direnv: loads the Nix dev shell (0003)
justfile               task runner: build, test, lint, up/down (0004)
process-compose.yaml   launcher (0004)
.github/               CI workflows (0004)
schema/                wire protocol schema; C++ and TS types are generated from it (0005)
specs/                 repo-wide specs
engine/                C++ engine
  specs/               engine-wide specs (stack & conventions)
  core/                event bus, message envelope, domain types, instrument registry, clock
  sessions/            session runtime and session manager
  adapters/            market data adapters (IMarketData impls)
  strategies/          trading logic (IStrategy impls)
  risk/                risk gate
  brokers/             order execution (IBroker impls: simulated with its fill model, null, venue)
  portfolio/           positions, P&L and equity (after v0.1)
  backtest/            replay clock, playback pacing, end of run, reports
  server/              frontend bridge (WebSocket / RPC); serves the production frontend bundle
  plugins/             registry of strategies, brokers and adapters (static in v0.1)
  app/                 main executable: server mode and headless mode
frontend/              React + TypeScript UI
scripts/               Python helpers: data capture (Kraken, Alpaca), tooling
testdata/              small test datasets, laid out like $DATA_DIR (0008)
```

Where tests live (per subfolder or one `engine/tests/`) is decided in [0004](0004-build-and-test.md).

## Components

### Engine (C++)

Each folder is one CMake target. Its link dependencies enforce the layering ([engine/0001](../engine/specs/0001-stack-and-conventions.md)): `core` depends on nothing, and only `sessions`, `server` and `app` depend on many targets.

- **`core/`:** the event bus (one per session), the message envelope and determinism hash ([0011](0011-events-and-commands.md)), domain types ([engine/core/0002](../engine/core/specs/0002-domain-model.md)), the instrument registry and the clock abstraction.
  - *In:* nothing. Everything else builds on it.
  - *Out:* types and the bus.
  - *Never:* depends on another engine folder, or knows about sessions, venues or the wire.
- **`sessions/`:** the session runtime builds one session from its config (bus, clock, adapter, strategy, risk gate, broker). The session manager creates, starts, pauses and stops sessions, and later persists and restores them ([0010](0010-sessions.md)). It is the only component that knows about more than one session.
  - *In:* session commands and configs, through each session's channel.
  - *Out:* each session's events, through its channel.
  - *Never:* lets session code call the manager, the server or another session directly (the channel rule), or shares mutable state between sessions.
- **`adapters/`:** turns external data (capture files; later, live feeds) into market data events ([engine/adapters/0001](../engine/adapters/specs/0001-market-data-adapters.md)).
  - *In:* files and feeds.
  - *Out:* `TradePrint`, `EndOfData` and similar.
  - *Never:* reads orders or account state, or publishes data timestamped after the session clock (no lookahead).
- **`strategies/`:** trading logic ([engine/strategies/0001](../engine/strategies/specs/0001-strategy-interface.md)).
  - *In:* market data events and its own orders' events.
  - *Out:* `SignalGenerated`, and `SubmitOrder` / `CancelOrder` commands.
  - *Never:* calls a broker or adapter directly, reads wall-clock time, uses unseeded randomness, or depends on a specific venue or broker.
- **`risk/`:** the risk gate, the single handler of `SubmitOrder` ([0006](0006-trading-modes-and-risk.md)). In v0.1 it has no checks.
  - *In:* `SubmitOrder`; later, positions and limits.
  - *Out:* `OrderSent`, or `RiskCheckFailed` followed by `OrderRejected`.
  - *Never:* is bypassed. Nothing reaches a broker without passing it.
- **`brokers/`:** executes orders ([engine/brokers/0001](../engine/brokers/specs/0001-brokers.md)). The simulated broker and its fill model live here (the model is specified in [engine/backtest/0001](../engine/backtest/specs/0001-backtest-methodology.md)), because `paper` sessions use it too.
  - *In:* `OrderSent` and `CancelOrder`.
  - *Out:* order lifecycle events and fills.
  - *Never:* assigns client order IDs, publishes a `Fill` before `OrderAccepted`, or tracks positions (that's `portfolio/`).
- **`portfolio/`** (after v0.1): positions, P&L and equity, computed from fills and prices.
  - *In:* fills and market data.
  - *Out:* position events and `EquitySnapshot`.
  - *Never:* places or cancels orders.
- **`backtest/`:** the replay clock, playback pacing, end-of-run handling, and later reports and metrics.
  - *In:* a backtest session's config and its replayed data.
  - *Out:* end-of-run status, and later `BacktestProgress` and `ReportReady`.
  - *Never:* lets playback speed change a result, or lets a strategy see data after the simulated time.
- **`server/`:** the frontend bridge ([engine/server/0001](../engine/server/specs/0001-frontend-bridge.md)). It turns client commands into session-manager commands, and session events into wire messages tagged with the session ID.
  - *In:* client messages, and session events from the session manager.
  - *Out:* wire messages ([0005](0005-wire-protocol.md)). In the built variant, it also serves the production frontend bundle over HTTP on the same port.
  - *Never:* talks to a session's bus directly, holds authoritative state, or lets a slow client slow down a session.
- **`plugins/`:** the registry where strategies, brokers and adapters register by name, so session configs and the UI's lists can refer to them. In v0.1 everything is linked in. Runtime loading may come later behind the same registry ([engine/plugins/0001](../engine/plugins/specs/0001-plugin-loading.md)).
  - *Never:* makes callers care whether a plugin was linked in or loaded.
- **`app/`:** the executable. Server mode runs the session manager and the server. Headless mode runs one session from a config file ([engine/app/README](../engine/app/README.md)).
  - *Never:* contains trading logic.

### Frontend (JS/TS)

The main control surface: landing view, session creation, tabbed session display, and session history ([frontend/0003](../frontend/specs/0003-ui-workflow.md)). It holds no authoritative state. The engine owns all state, and every connected window shows the same thing.

The frontend **computes nothing financial**. P&L, positions and equity arrive from the engine already computed. The frontend only formats and converts values for display, e.g. it turns UTC timestamps into the display time zone.

### Launcher

One command starts and stops the engine and the frontend (and any later components), like docker-compose: `just up` / `just down`, run by process-compose ([0004](0004-build-and-test.md)). The dev variant runs the Vite dev server with hot reload. The built variant runs a release engine, which also serves the production frontend bundle.

### Scripts

Python helpers ([scripts/0001](../scripts/specs/0001-stack-and-conventions.md)): data capture today (Kraken and Alpaca day captures), and analysis and dev tooling later. Their tests run in CI ([0004](0004-build-and-test.md)). Scripts that run backtests are clients of the engine and never contain backtest logic themselves ([engine/backtest/0001](../engine/backtest/specs/0001-backtest-methodology.md)).

## Component interaction

```
Browser ⇄ Server ⇄ Session Manager ⇄ [channel] ⇄ Session 1 ┐
                                    ⇄ [channel] ⇄ Session 2 ├─ each:
                                    ⇄ [channel] ⇄ Session N ┘

Within one session (events, plus commands such as SubmitOrder, see 0011):
  Market Data Adapter → EventBus → Strategy ─SubmitOrder→ Risk gate → Broker → EventBus → (channel out)

Shared live feeds (one connection per venue/feed) fan out read-only into each subscribed session.
```

Inside a session, this is the old repo's loop (adapters → bus → strategy → broker → bus). Three things change: sessions and their channels wrap it, strategies send orders as commands to the risk gate instead of through a central engine orchestrator, and the server talks only to the session manager.

## Cross-component contracts

- **Engine ↔ Frontend wire protocol:** see [0005](0005-wire-protocol.md).
- **Engine ↔ Scripts:** data file formats and locations, see [0008](0008-data-management.md). How backtests are started, see [engine/backtest/0001](../engine/backtest/specs/0001-backtest-methodology.md).

## Design rules

1. All state changes flow through the EventBus as commands and events. Components never call across their boundaries directly.
2. The session assigns a deterministic client order ID when an order is submitted. The broker/venue assigns its own order ID on acceptance ([engine/core/0002](../engine/core/specs/0002-domain-model.md)).
3. `OrderAccepted` is published before any `Fill` for that order.
4. Market data adapters are write-only into the system.
5. Strategies get their instruments from config and never depend on a specific venue or broker.
6. Sessions share no mutable state and talk to the outside only through their channel ([0010](0010-sessions.md)).
7. Requests are commands with exactly one handler. Facts are events with any number of subscribers. Every message carries its cause ([0011](0011-events-and-commands.md)).
8. Every order, whether from a strategy or (if allowed) a user, goes through the risk gate. Nothing reaches a broker without passing it ([0006](0006-trading-modes-and-risk.md)).
9. **Only the data source and the broker differ between modes.** A backtest differs from a live session only in its data source (historical replay or a live feed). The session clock comes with the data source, running on replay time or real time. Paper differs from real trading only in the broker the session config picks (simulated or a venue). Every other component behaves the same in every mode, can't tell which one it's in, and never checks ([0006](0006-trading-modes-and-risk.md#modes)).

## Open questions

- [x] Folder name for the C++ backend: `engine/` or `backend/`? **`engine/`** (2026-11-23).
- [x] Keep runtime-loaded (`dlopen`) plugins from the start, or link statically first? **Link statically through a registry in v0.1.** `dlopen` may come later behind the same registry (2026-11-23).
- [x] Wire protocol: JSON with a schema, or a binary format? **Moved to [0005](0005-wire-protocol.md)**, which owns the protocol (2026-11-23).
- [x] In the built variant, what serves the production frontend bundle? **The engine's own server, on the same port as the WebSocket** (2026-11-23). `vite build` produces static files (HTML, JS, CSS), and something has to serve them over HTTP. The alternatives were a separate static file server started by the launcher (e.g. Caddy or nginx), or nginx inside a Docker image. One process and one origin is simplest for a single-user local app.
- [x] Is the session manager its own folder or part of `core/`? **Its own folder, `engine/sessions/`**, so `core/` depends on nothing (2026-11-23).
- [x] Where do the risk gate and portfolio accounting live? **`engine/risk/` and `engine/portfolio/`.** Brokers only report fills (2026-11-23).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Engine reshaped as a long-running host of isolated sessions. Added the frontend-first role, the launcher and headless mode. Resolved: backtests run as sessions inside the same engine (orchestration scripts become clients of headless mode).
- 2026-11-21: Added the commands/events split and the risk gate to the data flow. Design rules 2–3 reworded for client/venue order IDs and `OrderAccepted`. Added rules 7–8.
- 2026-11-23: Owner review. Kept `engine/`. Added `sessions/`, `risk/` and `portfolio/`, the root-level files and `schema/` to the layout. Plugins are linked statically in v0.1. Wrote the engine component descriptions. The frontend computes nothing financial. Filled in the launcher and scripts sections. Design rules confirmed, with rules 1 and 5 reworded.
- 2026-11-23: In the built variant, the engine serves the frontend bundle.
- 2026-11-23: Accepted by the owner.
- 2026-11-25: Added `testdata/` to the layout (0008).
- 2026-11-25: Added design rule 9: only the data source and the broker differ between modes (owner, during the 0006 review).
