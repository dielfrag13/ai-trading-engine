# engine/backtest/0001: Backtest Methodology

- **Status:** Accepted
- **Scope:** `engine/backtest/`
- **Related:** [brokers/0001](../../brokers/specs/0001-brokers.md), [specs/0008-data-management](../../../specs/0008-data-management.md), [specs/0004-build-and-test](../../../specs/0004-build-and-test.md), [specs/0010-sessions](../../../specs/0010-sessions.md)

## Summary

How backtests are run and why their results can be trusted. A backtest is not a separate engine: it is a session whose data source is a replay and whose broker is the simulated broker ([specs/0002](../../../specs/0002-architecture.md#design-rules) rule 9). This spec covers what is specific to that combination: the simulated clock and pacing, the fill model, avoiding bias, and the report.

## Goals

- **Deterministic:** the same data, config and code always produce the same report.
- **No lookahead:** a strategy can never see data timestamped after the current simulated time.
- **Honest fills:** a configurable model, conservative by default.

## Design

Decided 2026-11-28.

### Clock and pacing

- **Simulated clock:** event time drives everything.
  - Through a gap in the data, the clock still emits `Heartbeat`s on event time, as it does live, so timers and stale-data checks run as they would live ([specs/0011](../../../specs/0011-events-and-commands.md)).
  - A strategy's compute time doesn't advance simulated time, so a slow strategy looks fine in a backtest and falls behind live. The tick-to-order latency metric ([specs/0009](../../../specs/0009-observability.md)) shows what it would cost.
- **Playback speed:** each backtest session has a playback speed that the user can change *while it runs* ([frontend/0003](../../../frontend/specs/0003-ui-workflow.md)), along with pause/resume.
  - **The engine accepts any speed:** `max` (as fast as possible, the default for headless mode) or any positive multiple of real time. The UI offers presets: `max`, `1×`, `10×`, `60×`, `600×` and `3600×`.
  - Speed only controls **pacing**: how much wall-clock time passes between simulated events. It must never change results. The same backtest gives an identical report at any speed, including with pauses and speed changes along the way. Tested in [specs/0004](../../../specs/0004-build-and-test.md).
  - When the frontend can't keep up (e.g. at `max`), the server downsamples or batches what it streams ([specs/0005](../../../specs/0005-wire-protocol.md)). The session itself is never slowed down by a client.

### Fill model

- **v0.1 model** ([specs/0001](../../../specs/0001-overview.md#milestones)), limit orders only:
  - Each order reaches the simulated venue after a configurable **latency**, measured in simulated time so results stay deterministic. `OrderAccepted` is published at that moment.
  - If the last trade price is then strictly better than the limit (below a buy's limit, above a sell's), the order fills in full at that price, as a taker.
  - Otherwise it rests until a trade goes **through** its limit (below a buy's limit, above a sell's), then fills in full at its limit price, as a maker. A trade exactly at the limit doesn't fill it: other orders were probably ahead in line.
  - No partial fills and no queue position. An order stays open until it is filled or canceled.
  - **Only trades that set the price count**, both for the last trade price and for trades through the limit. E.g. an odd-lot stock trade through the limit doesn't fill it ([adapters/0001](../../adapters/specs/0001-market-data-adapters.md#which-stock-trades-count)).
  - A cancel always succeeds while the order is open, after the same latency. A cancel for an order that has already filled is refused with `CommandRejected`.
  - **Still optimistic in one way:** it fills the whole order on any trade through the limit, however small. That misleads most in thin markets, such as overnight. It is a stated v0.1 limitation, since partial fills come after v0.1.
- **v0.1 commission:** configurable per fill, as a percentage of notional and/or a flat amount.
- **Defaults:** latency and commission both default to 0. Both are set in the backtest form, so a strategy can be run on the defaults and then quickly re-run with other values ([frontend/0003](../../../frontend/specs/0003-ui-workflow.md#v01-scope)). With zero latency, an order's submission and fill share a timestamp.
- **After v0.1, the default model:**
  - fills only on trades through the limit, and only up to the size of those trades, so a 1 BTC order against a 0.1 BTC trade fills 0.1;
  - an order filled on arrival is a taker, and one filled later while resting is a maker;
  - market orders fill at the next trade's price plus a configurable slippage;
  - queue position and filling against the order book come once book data exists (`BookSnapshot`/`BookDelta` in [specs/0011](../../../specs/0011-events-and-commands.md));
  - the session config picks the fill model, and the default is the most conservative one.
- **Costs:** each venue's fee model, maker and taker rates included ([brokers/0001](../../brokers/specs/0001-brokers.md#venue-rules)), plus slippage.
- **Market sessions:** the simulated broker fills an order only in a market session that both the broker supports and the order allows ([brokers/0001](../../brokers/specs/0001-brokers.md#venue-rules), [core/0002](../../core/specs/0002-domain-model.md#market-sessions)). In v0.1 it trades in every session.

### Known limitations

- **Corporate actions (not in v0.1):** splits and dividends aren't modeled yet (`CorporateAction` is *later* in [specs/0011](../../../specs/0011-events-and-commands.md)). Until they are, unless the data is already split-adjusted, a split inside a backtest's date range shows up as a sudden price jump. Dividends aren't paid either, so results that span those dates are off.

### Running and finishing

- **Backtests are sessions** ([specs/0010](../../../specs/0010-sessions.md)). A backtest runs as a `backtest` session, created from the UI or headless from a session config file. Several can run at once (after v0.1), and running alongside others must not change a backtest's result.
- **End of run:** the backtest finishes when the data source emits `EndOfData`. The session then emits `SessionStatusChanged → finished`, and later `ReportReady` first. `BacktestProgress` (later) streams while it runs ([specs/0011](../../../specs/0011-events-and-commands.md)).
- **Parameter sweeps** (later): a sweep is a group of ordinary backtest sessions, one per set of parameters. Each reproduces on its own, and the group runs in parallel up to the concurrent-backtest limit ([specs/0010](../../../specs/0010-sessions.md)). Comparing the results side by side in the UI comes with it.
  - Sweeps make it easy to fit a strategy to one stretch of history by chance. A later option picks parameters on one time range and tests them on a separate one.
- **Orchestration:** multi-day and multi-symbol runs, and parameter sweeps. Scripts (the old `orchestrator.py`'s role) drive headless mode or the session RPCs, and never implement backtest logic themselves.

### Reports (after v0.1)

v0.1 has no reports ([specs/0001](../../../specs/0001-overview.md#milestones)).

- **Format:** JSON (carried over).
- **Contents:**
  - the config;
  - the git commit, marked as modified if the build had uncommitted changes ([plugins/0001](../../plugins/specs/0001-plugin-loading.md#build-identity));
  - the hashes of the capture files and of the calendar and instrument files the run read ([specs/0008](../../../specs/0008-data-management.md#reference-data));
  - the **determinism hash** of the event log ([specs/0011](../../../specs/0011-events-and-commands.md)), so the run can be reproduced and verified.
- **Stats:** trade-level stats come from `PositionClosed` events, and the equity curve from `EquitySnapshot`s.
- **Metrics:** total and daily P&L, max drawdown, Sharpe/Sortino, win rate, turnover, exposure. Each metric's exact definition is decided when reports are built, e.g. how Sharpe is annualized for 24/7 crypto versus stocks, and the risk-free rate.
- **Frontend:** a running backtest streams into its tab. A finished one shows its saved report, and can be reopened after a restart once sessions are saved ([specs/0008](../../../specs/0008-data-management.md#session-data)).

## Open questions

- [x] Default fill model after v0.1 (v0.1's model is above). **Fills through the limit, up to the crossing trades' size. Maker or taker by when it fills. Market orders with slippage. Picked in the session config, conservative by default** (2026-11-28).
- [x] The v0.1 model fills on a touch, and in full on any trade, which isn't conservative. Change it, or keep it as a stated v0.1 limitation? **Fill only on a trade through the limit. Full fills on any such trade remain a stated v0.1 limitation** (2026-11-28).
- [x] v0.1 default latency and commission values? **Both 0** (2026-11-23).
- [x] Is a parameter sweep one session that runs many variants, or many sessions grouped together? **A group of ordinary sessions** (2026-11-28).
- [x] Which playback speeds, and is a custom value allowed? **Any speed. The UI offers presets** (2026-11-28).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Backtests run as sessions. Orchestration scripts are clients only.
- 2026-11-20: Added playback speed (changeable at runtime, never affects results) and pause/resume.
- 2026-11-21: End-of-run events. The report carries the determinism hash and derives its stats from 0011 events.
- 2026-11-23: Fills follow the broker's trading sessions. Corporate actions are a known v0.1 limitation.
- 2026-11-23: Added the v0.1 fill model (limit orders, latency, commission, cancels).
- 2026-11-23: Latency and commission default to 0.
- 2026-11-25: Heartbeats run through data gaps. Strategy compute time is shown by the latency metric. The v0.1 fill model is flagged as optimistic (specs/0006 review).
- 2026-11-23: Renamed "trading session" to "market session", to avoid a clash with engine sessions (glossary in specs/0001).
- 2026-11-28: Owner review. A backtest is a session with a replay and the simulated broker (specs/0002 rule 9). The v0.1 model fills only on a trade through the limit. The default model after v0.1, any playback speed with UI presets, sweeps as groups of sessions, reference-data hashes in the report, and reports and metrics marked as after v0.1.
- 2026-11-28: Accepted by the owner.
- 2026-11-28: The report's commit is marked as modified for builds with uncommitted changes (plugins/0001).
- 2026-11-29: Only trades that set the price can fill an order (adapters/0001, scripts/0003).
