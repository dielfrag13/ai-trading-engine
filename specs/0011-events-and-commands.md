# 0011: Events & Commands

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0010-sessions](0010-sessions.md), [0005-wire-protocol](0005-wire-protocol.md), [0008-data-management](0008-data-management.md), [engine/core/0001-event-bus](../engine/core/specs/0001-event-bus.md), [engine/core/0002-domain-model](../engine/core/specs/0002-domain-model.md), [frontend/0003-ui-workflow](../frontend/specs/0003-ui-workflow.md)

## Summary

The full list of messages that flow through the system, and the rules every message follows. Two kinds of message exist: **commands** (requests that may be refused) and **events** (facts that have happened). Every message carries enough metadata to trace its cause, to replay a session from its saved log, and to prove two runs were identical.

This spec is the readable contract. The machine-readable schema ([0005](0005-wire-protocol.md)) must match it.

## Goals

- Every state change in a session is an event, so a session's saved event log is a complete record of it.
- Every event can be traced back through its causes (fill → order → signal → market data).
- Two runs of the same backtest produce identical event logs, and that is checked by hash. Pausing, resuming or changing the playback speed never changes the hash.
- Each event type states up front whether it is saved, streamed to clients, and droppable.

## Design

### Commands vs events

| | Command | Event |
|---|---|---|
| Meaning | A request ("submit this order") | A fact ("the order was accepted") |
| Naming | Imperative: `SubmitOrder`, `StopSession` | Past tense: `OrderAccepted`, `SessionStatusChanged` |
| Handlers | **Exactly one** handler | Any number of subscribers |
| Outcome | Produces events, or is refused with a rejection event | None. Events are never refused or rolled back |
| Saved | Always (this is the audit trail) | Per type (see tiers) |

A refused command always produces an event saying so: a specific one where it matters (`OrderRejected`) and otherwise the generic `CommandRejected`. Nothing is refused silently.

### Simulation and control streams

A session's messages form two streams, each with its own `seq`:

| | Simulation stream | Control stream |
|---|---|---|
| Holds | Everything that can affect the session's results: market data, time, strategy, orders, portfolio, risk, feeds and venues | Session lifecycle and pacing: create, start, pause, resume, stop, playback speed, progress, reports |
| Carried by | The session's event bus ([engine/core/0001](../engine/core/specs/0001-event-bus.md)) | The session manager and session clock, outside the bus |
| Hashed | Yes ([Determinism hash](#determinism-hash)) | No |

So pausing or changing speed can't shift any `seq` in the simulation stream, and can't change the hash ([0004](0004-build-and-test.md)). The catalog below names each message type's stream.

- **A simulation message never references a control message.** If a control command leads to simulation work (e.g. later, a strategy stopping when its session is stopped), the resulting simulation message is a root cause in its stream.
- **A control message may reference a simulation message.** E.g. `SessionStatusChanged → finished` is caused by `EndOfData`.
- `CommandRejected` goes on the stream of the command it answers.
- Order is guaranteed within each stream, not between the two.

### Envelope

Every command and event carries:

| Field | Meaning |
|---|---|
| `seq` | Strictly increasing sequence number, per session and per stream. With the stream, it is the message's ID within the session |
| `stream` | `simulation` or `control` ([Simulation and control streams](#simulation-and-control-streams)) |
| `type` | Message type name |
| `event_time` | Simulated time (backtest) or market time (live). The only time that session logic may use |
| `processing_time` | Wall-clock time when the engine handled the message. For diagnostics and latency metrics only |
| `causation_id` | ID (stream + `seq`) of the message that directly caused this one (absent for root causes such as market data and user commands) |
| `correlation_id` | ID of the root of the chain. E.g. every message stemming from one signal shares the signal's ID |
| `source` | Who produced it: `adapter:<name>`, `strategy:<name>`, `risk`, `broker:<name>`, `session`, `user:<client>` |

`session_id` is **not** part of the in-session envelope ([0010](0010-sessions.md): no session tagging inside a session). It is added at the boundary, on the wire and in storage. Engine-level messages (not belonging to any session) have no `session_id` and use an engine-wide `seq`.

### Tiers: saved, streamed, droppable

Each **event type** (not each instance) declares:

- **Persist:** whether it is written to the session's event log ([0008](0008-data-management.md)).
- **Stream:**
  - `none` (internal only);
  - `lossless` (every instance reaches every subscribed client, in order);
  - `lossy` (the server may downsample or batch for slow clients, reporting this with `EventsDropped`).

Rules:
- Anything that changes orders, positions, money, risk state or session state is `persist: yes, stream: lossless`, and is never dropped.
- High-volume market data is not persisted (the source capture files already hold it, so a replay can regenerate it) and is streamed `lossy`, if at all.

### Determinism hash

The session keeps a running hash over **every simulation-stream message** (all tiers, including unsaved ones) in `seq` order. Control-stream messages are not hashed. The hash covers `seq`, `type`, `event_time`, `causation_id`, `correlation_id`, `source` and the payload. It excludes `processing_time` and `session_id`. The final hash is saved in the session's report. In v0.1, before reports exist, headless mode outputs it. The same backtest config + data + code version must produce the same hash ([0004](0004-build-and-test.md)).

- **Algorithm:** SHA-256, over a canonical byte encoding of each message, defined in [0005](0005-wire-protocol.md). It only needs to be stable, not secret, but SHA-256 is standard everywhere and fast enough at our message rates.
- **Nothing in the simulation stream depends on pacing.** Playback speed and pauses change only *when* messages are handled in wall-clock time, never which messages exist or what they contain. So in a backtest, timers and heartbeats fire on event time, never wall-clock time.
- **Stopping early does change the hash**, as it should: less of the replay ran.
- **Checkpoints:** every N simulation messages (configurable, e.g. 10,000), the running hash is written to the session's log, and later to its report. When two runs differ, comparing checkpoints shows roughly *where* they diverged, not just that the final hashes differ.

So IDs generated inside a session (`seq`, client order IDs, fill IDs) must be deterministic, e.g. counters. They must not be random UUIDs or wall-clock based.

### Replay from the log

A finished session is reopened in the UI by reading its saved event log, without re-running it. Event types needed to redraw a session's tab (candles at base resolution, orders, fills, positions, equity, indicators, annotations) must therefore be persisted.

### Candle resolutions

- **The base resolution is 1 second**, matching the chart's minimum ([frontend/0001](../frontend/specs/0001-stack-and-conventions.md#charts)). Base candles are what gets persisted.
- Coarser candles (1 minute, 1 hour, 1 day, ...) are aggregated from the base candles. Each `CandleClosed` names its resolution, and a strategy subscribes to the resolutions it wants.

### Equity snapshots (later)

`EquitySnapshot` is published at a fixed interval of event time (e.g. every minute), so the equity curve is evenly spaced whatever the trading activity.

### User commands

- **Manual orders** (buy/sell buttons in the UI) are later work, not v0.1. When they come, they are `SubmitOrder` commands with `source: user:<client>`, pass through the same risk gate as strategy orders, and are marked as manual on the chart and in reports. They are on the simulation stream. In a backtest, a manual order lands at whatever simulated time the user clicked, so that run can be replayed from its log but not reproduced from its config alone.
- **Identity:** each browser connection gets a client ID, and user commands carry `source: user:<client>`. There are no logins. Named users matter only if the engine is ever exposed beyond localhost.

## Catalog

Legend: **P** = persisted. **S** = stream tier (`—` none, `L` lossless, `~` lossy). Each heading names the section's [stream](#simulation-and-control-streams). **v0.1** = in the first milestone ([0001](0001-overview.md#milestones)); *later* = named now so the catalog has room for it, but not implemented yet.

### Commands

| Command | Issued by | Handled by | Outcome events | Stream | v0.1 |
|---|---|---|---|---|---|
| `SubmitOrder` | strategy, user (manual, later) | risk gate | `OrderSubmitted` → … / `OrderRejected` | simulation | v0.1 |
| `CancelOrder` | strategy, user | broker | `OrderCanceled` / `CommandRejected` | simulation | v0.1 |
| `ModifyOrder` | strategy, user | broker | `OrderModified` / `CommandRejected` | simulation | later |
| `SyncAccount` | strategy, user | broker | `AccountSnapshot`, then `ReconciliationCompleted` / `ReconciliationMismatch` | simulation | later |
| `ScheduleTimer` / `CancelTimer` | strategy, risk | session clock | `TimerFired` when due | simulation | later |
| `CreateSession` / `DeleteSession` | user, headless runner | session manager | `SessionCreated` / `SessionDeleted` / `CommandRejected` | control | v0.1 (create only) |
| `StartSession` / `PauseSession` / `ResumeSession` / `StopSession` | user | session manager | `SessionStatusChanged` / `CommandRejected` | control | v0.1 |
| `SetPlaybackSpeed` | user | session clock | `PlaybackSpeedChanged` / `CommandRejected` | control | v0.1 |
| `ActivateKillSwitch` / `ReleaseKillSwitch` | user, risk | risk gate | `KillSwitchActivated` / `KillSwitchReleased` | simulation | later |

All commands are persisted. Commands from the UI carry `source: user:<client>`, so every user action is audited.

### Market data (simulation stream; source: adapters / shared feeds)

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `TradePrint` | A trade on the venue | no | ~ (as candles) | v0.1 |
| `Quote` | Best bid/ask | no | ~ | later |
| `CandleUpdated` | A candle that is still forming changed | no | ~ | later |
| `CandleClosed` | A candle completed (strategies typically act on this) | yes | ~ | v0.1 |
| `MarketSessionBoundary` | Market session changed (pre-market, regular, after-hours, overnight; [engine/core/0002](../engine/core/specs/0002-domain-model.md)); trading day start/end (daily P&L and loss limits reset here) | yes | L | later |
| `DataGapDetected` | Missing data in a feed or capture file | yes | L | later |
| `EndOfData` | Historical replay reached the end of its dataset | yes | L | v0.1 |
| `BookSnapshot` / `BookDelta` | Order book (L2), for realistic limit fills and slippage | no | ~ | later |
| `InstrumentStatusChanged` | Halted, resumed, auction, delisted | yes | L | later |
| `MarkPrice` / `FundingRate` | Derivatives / perpetuals | no / yes | ~ | later |
| `CorporateAction` | Splits, dividends (equities) | yes | L | later |
| `ContractExpiry` | Futures/options expiry and roll | yes | L | later |

### Time (simulation stream; source: session clock)

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `TimerFired` | A timer scheduled via `ScheduleTimer` came due | yes | — | later |
| `Heartbeat` | Clock moved on with no data, so timeouts and stale-data checks still run | no | — | later |

### Strategy (simulation stream; source: strategies)

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `StrategyStarted` / `StrategyStopped` | Lifecycle | yes | L | later |
| `WarmupComplete` | Indicators have enough history; strategy may now trade | yes | L | later |
| `SignalGenerated` | Trading intent (direction, optional strength, reason), whether or not an order follows | yes | L | v0.1 |
| `IndicatorUpdated` | Named values the strategy computed (e.g. its SMA). Data only: the UI decides whether and how to draw them | yes | ~ | later |
| `Annotation` | A free-form note tied to a moment in time, which the UI may show on the chart | yes | L | later |
| `StrategyError` | Strategy raised an error; see [0010](0010-sessions.md) for containment | yes | L | later |

### Order lifecycle (simulation stream; source: risk gate, broker)

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `OrderSubmitted` | A `SubmitOrder` entered the system; deterministic client order ID assigned | yes | L | v0.1 |
| `OrderRejected` | Refused, with `stage` (`risk` / `broker` / `venue`), a reason code and a message | yes | L | later |
| `OrderSent` | Passed risk; handed to the broker/venue | yes | L | v0.1 |
| `OrderAccepted` | Broker/venue acknowledged; venue order ID assigned. Always before any `Fill` for the order | yes | L | v0.1 |
| `Fill` | One execution: fill ID, venue fill ID, qty, price, fee, maker/taker. An order may have many | yes | L | v0.1 |
| `OrderPartiallyFilled` / `OrderFilled` | Order status after a `Fill` (`causation_id` = that fill) | yes | L | v0.1 (`OrderFilled` only) |
| `OrderCanceled` | Cancel took effect (user, strategy, risk or venue initiated) | yes | L | v0.1 |
| `OrderExpired` | Time-in-force ran out (IOC/FOK/day/GTD) | yes | L | later |
| `OrderTriggered` | Stop / stop-limit became active | yes | L | later |
| `OrderModified` | A `ModifyOrder` took effect | yes | L | later |
| `OrderStateUnknown` | A confirmation was lost (any broker; the simulated broker can do this on demand); starts reconciliation | yes | L | later |
| `FillCorrected` / `FillBusted` | The venue amended or canceled a trade | yes | L | later |

State machine: [engine/core/0002](../engine/core/specs/0002-domain-model.md).

### Portfolio & account (simulation stream; source: portfolio accounting, broker)

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `PositionOpened` / `PositionUpdated` | Position went from flat to open / changed (qty, avg cost, unrealized P&L) | yes | L | later |
| `PositionClosed` | Round trip completed: entry/exit, realized P&L, fees, holding time | yes | L | later |
| `EquitySnapshot` | Periodic mark-to-market: cash, position value, equity. This is the equity curve | yes | ~ | later |
| `AccountUpdated` | Balances per currency changed | yes | L | later |
| `AccountSnapshot` | The account as the broker reports it: cash, positions and open orders. At session start, on a schedule, after reconnecting and on `SyncAccount` ([engine/brokers/0001](../engine/brokers/specs/0001-brokers.md#syncing-with-the-account)) | yes | L | later |
| `FeeCharged` | Fees not tied to a fill (fill fees are on `Fill`) | yes | L | later |
| `CashMovement` | Deposit, withdrawal, interest | yes | L | later |
| `FundingPayment` | Perpetual funding paid/received | yes | L | later |
| `MarginUpdated` / `MarginCall` / `Liquidation` | Margin trading | yes | L | later |
| `ReconciliationCompleted` / `ReconciliationMismatch` | The engine's state checked against an `AccountSnapshot` | yes | L | later |

### Risk (simulation stream; source: risk gate, see [0006](0006-trading-modes-and-risk.md))

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `RiskCheckFailed` | A pre-trade check refused an order: which limit, the limit and the actual value. Followed by `OrderRejected{stage: risk}` | yes | L | later |
| `RiskLimitBreached` | An ongoing limit was crossed (daily loss, drawdown, stale data), with the action taken | yes | L | later |
| `TradingHalted` / `TradingResumed` | Order flow stopped / restarted for a session or engine-wide. A circuit breaker is a `RiskLimitBreached` followed by `TradingHalted` | yes | L | later |
| `KillSwitchActivated` / `KillSwitchReleased` | Manual or automatic emergency stop | yes | L | later |
| `RiskLimitWarning` | Approaching a limit (e.g. 80% of daily loss) | yes | L | later |

### Session (control stream; source: session manager, session clock)

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `SessionCreated` / `SessionDeleted` | | yes | L | v0.1 (`SessionCreated` only) |
| `SessionStatusChanged` | `from`, `to`, reason (covers start, pause, resume, stop, finish, fail, restore after restart) | yes | L | v0.1 |
| `PlaybackSpeedChanged` | Backtests only | yes | L | v0.1 |
| `BacktestProgress` | Simulated time vs dataset range, events/sec | no | ~ | later |
| `ReportReady` | Final report saved and available | yes | L | later |
| `CommandRejected` | Any command refused without a more specific rejection event. On the stream of the command it answers | yes | L | v0.1 |

### Feeds & venues (simulation stream; source: adapters, brokers, shared feeds)

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `FeedConnected` / `FeedDisconnected` / `FeedReconnecting` | Live data connection state | yes | L | later |
| `StaleDataDetected` | No data for longer than the configured threshold | yes | L | later |
| `VenueAuthFailed` / `VenueRateLimited` / `VenueMaintenance` / `ClockDriftDetected` | Live trading connectivity | yes | L | later |

### Engine-level (no session or stream; engine-wide `seq`)

| Event | Meaning | P | S | v0.1 |
|---|---|---|---|---|
| `EngineStarted` / `EngineShuttingDown` | | engine log | L | later |
| `ClientConnected` / `ClientDisconnected` | Browser connections | engine log | L | later |
| `Notification` | User-facing alert: severity, message, optional `session_id`. Shown as UI toasts | engine log | L | later |
| `EventsDropped` | Per client: the server downsampled lossy events (which types, how many) | no | L | v0.1 |
| `PluginLoaded` / `PluginFailed` | See [engine/plugins/0001](../engine/plugins/specs/0001-plugin-loading.md) | engine log | L | later |
| `ResourceWarning` | Memory, queue depth, backpressure | engine log | L | later |

## Alternatives considered

- **One status-change event per order instead of separate lifecycle events.** Rejected: separate types make chart markers, filtering and the schema clearer.
- **Separate `CircuitBreakerTripped` event.** Dropped: it is `RiskLimitBreached` + `TradingHalted`.
- **A specific rejection event for every command.** Dropped in favor of `CommandRejected`, except `OrderRejected`, which the chart and reports need.
- **Random UUIDs for IDs.** Rejected: they break the determinism hash.
- **One `seq` per session, hashing only some message types.** Rejected: pause and speed messages would still use up `seq` numbers, shifting every later `seq` and `causation_id`, so the hashed messages would change anyway.

## Open questions

- [x] **Manual orders from the UI**? **Later**, through the same risk gate (2026-11-23, see [User commands](#user-commands)).
- [x] Hash algorithm, and mid-session checkpoints? **SHA-256, with a checkpoint every N messages** (2026-11-23).
- [x] Base candle resolution for `CandleClosed`? **1 second** (2026-11-23).
- [x] `EquitySnapshot` frequency? **A fixed interval of event time, e.g. every minute** (2026-11-23).
- [x] Is `user:<client>` enough identity? **Yes, for a single-user local app** (2026-11-23).

## Changelog

- 2026-11-21: Created.
- 2026-11-23: The "v1" column is now "v0.1" (first milestone). `MarketSessionBoundary` covers every trading-session change.
- 2026-11-23: Trimmed the v0.1 column to the bare-minimum scope in 0001: replay, session control, the order path to fills and cancels, signals, and `CommandRejected`. Everything else is now *later*.
- 2026-11-23: Renamed "trading session" to "market session", to avoid a clash with engine sessions (glossary in specs/0001).
- 2026-11-23: Owner review. SHA-256 hash with checkpoints, 1-second base candles, `EquitySnapshot` on a fixed interval, manual orders later, and `user:<client>` identity.
- 2026-11-23: Split each session's messages into a hashed simulation stream and an unhashed control stream, so pausing or changing speed can't change the hash (0004).
- 2026-11-23: Accepted by the owner.
- 2026-11-27: Dropped the "Live:" labels, since the simulated broker can produce these events too (0002 rule 9, engine/core/0002).
- 2026-11-28: Added `SyncAccount` and `AccountSnapshot` (later), and the venue fill ID on `Fill` (engine/brokers/0001).
- 2026-11-28: `IndicatorUpdated` and `Annotation` carry data only, with no display instructions (engine/strategies/0001).
- 2026-11-28: `EventsDropped` is in v0.1, so a chart can re-fetch what the server merged (frontend/0003).
