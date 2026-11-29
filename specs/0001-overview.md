# 0001: Overview

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0002-architecture](0002-architecture.md)

## Summary

`ai-trading-engine` is a C++ trading and backtesting engine with a JavaScript (React) frontend for watching and controlling it. It is a rewrite of [`dielfrag13/trading-engine`](https://github.com/dielfrag13/trading-engine): it keeps that project's event-driven design and is built from the start with specs, tests and reproducible builds. Claude Code and Codex develop it together.

## Purpose

A place for the owner to practice and showcase modern software engineering methods and capabilities, built around a hobby: trading. It is at once:

- a personal research platform for trading strategies;
- hopefully a path to live trading that turns some form of profit;
- a learning project.

## Goals

- Backtest strategies against historical market data, with results that come out the same on every run.
- Run the same strategy code in backtest, paper and (eventually) live modes without changing it.
- Stay independent of any venue or asset class. The asset classes, in priority order: **stocks and ETFs**, then **crypto**, then **options**, then **futures** (decided 2026-11-23). v0.1 covers stocks/ETFs (data from Alpaca) and crypto (data from Kraken).
- Make it cheap to write a new strategy, broker or data adapter.
- Make the browser frontend the main way to configure and control the engine. One command starts the system, and everything else happens in the browser.
- Run several sessions (backtests and live sessions) at once, each in its own tab ([0010](0010-sessions.md)).
- Keep a headless mode: any session the UI can create can also run from a config file with no browser.

## Milestones

### v0.1: the bare minimum, end to end

v0.1 shows the whole loop working on real data, and nothing more:

1. **Data:** trades over any range from a minute up to at least a week ([0008](0008-data-management.md#replay)), for both:
   - **a crypto pair** (e.g. `XBTUSD`) from Kraken, captured with the Kraken day capture ([scripts/0002](../scripts/specs/0002-kraken-day-capture.md));
   - **a stock/ETF** (e.g. `SPY`) from Alpaca's free market data plan, captured with the Alpaca day capture ([scripts/0003](../scripts/specs/0003-alpaca-day-capture.md)). It needs a free Alpaca account, with API keys in environment variables.
2. **Start:** in the browser, a minimal "New backtest" form: pick an instrument, a time range and the strategy, then start ([frontend/0003](../frontend/specs/0003-ui-workflow.md#v01-scope)).
3. **Replay:** the chosen range replays on a price chart, with play/pause, a speed selector and a progress bar. The chart picks its candle size from how much time is on screen, so a week stays readable ([frontend/0003](../frontend/specs/0003-ui-workflow.md#charts)).
4. **Strategy:** a simple strategy that trades with limit orders. Its actions (signals, orders submitted, fills and cancellations) appear on the same chart.
5. **Broker:** the simulated broker accepts every order, fills a limit order once a trade goes through its limit price, and always cancels successfully. Latency and commission are configurable ([engine/backtest/0001](../engine/backtest/specs/0001-backtest-methodology.md)). Submission and fill are separate events with separate markers, so the latency is visible.

Behind this, v0.1 keeps the core architecture:

- one session with its own bus;
- every order passing through the risk gate, which has no checks yet;
- deterministic replay, with the determinism hash checked in CI;
- the engineering baseline from [0003](0003-environment.md) and [0004](0004-build-and-test.md).

**Not in v0.1:**

- several sessions or tabs at once, sessions that survive a restart, and reports;
- `watch`, `paper` and `live` sessions;
- risk limits and the kill switch;
- market orders and partial fills;
- per-broker market-session rules;
- everything else the specs mark *later*.

Specs mark what's in v0.1 with `v0.1` (e.g. the event catalog in [0011](0011-events-and-commands.md)).

### After v0.1

Versions stay at 0.x, growing feature by feature, until the owner declares 1.0.

## Non-goals

- Ultra-low-latency / HFT-grade performance (at least initially).
- Multi-user or hosted SaaS operation.
- Being a general-purpose charting or analytics product.

## Guiding principles

- **Spec first.** See [`specs/README.md`](README.md).
- **Tested from day one.** No component is "done" without tests in CI.
- **Reproducible.** Any machine (or agent) builds the same thing from the same commit.
- **Event-driven core.** Carried over from the previous design. Details in [0002](0002-architecture.md).
- **Frontend first.** In the previous repo the frontend was added late. Here, the UI workflow is designed alongside the engine, not after it.

## Lessons carried over from the previous repo

- Keep: the EventBus-centered design, the plugin interfaces (`IStrategy`, `IBroker`, `IMarketData`), the venue-agnostic instrument model, and the React + WebSocket push model.
- Fix: scattered docs (replaced by specs), tests that were not wired in, runtime-typed events (`std::any`), hand-maintained wire messages, and dependencies tied to whatever the machine had installed.

## Glossary

| Term | Meaning |
|---|---|
| **Broker** | The component that takes orders that passed the risk gate and reports what happens to them: accepted, filled, canceled. `SimulatedBroker` in backtests. Venue brokers (Kraken, later e.g. Alpaca) for real trading ([engine/brokers/0001](../engine/brokers/specs/0001-brokers.md)). |
| **Candle** | A summary of the trades in a fixed interval (e.g. 1 second): open, high, low, close and volume. `CandleUpdated` while forming, `CandleClosed` when complete. |
| **Client order ID** | The order ID the session assigns when an order is submitted. A deterministic counter, and the ID strategies and the UI use. Compare *venue order ID*. |
| **Command** | A request to do something, such as `SubmitOrder`. It has exactly one handler and may be refused ([0011](0011-events-and-commands.md)). Compare *event*. |
| **Data source** | Where market data comes from: Kraken for crypto, Alpaca for stocks/ETFs in v0.1. It can differ from the broker. |
| **Determinism hash** | A hash over everything in a session that can affect its results (its simulation stream), so pauses and playback-speed changes don't change it. The same inputs must give the same hash ([0011](0011-events-and-commands.md)). |
| **Event** | A fact: something happened, such as `Fill`. Any number of components may listen ([0011](0011-events-and-commands.md)). |
| **Instrument** | Something that can be traded on a venue, such as BTC/USD on Kraken or SPY. It carries its asset class, currency, tick size and quantity step ([engine/core/0002](../engine/core/specs/0002-domain-model.md)). |
| **Market session** | A period of a market's trading day: pre-market, regular, after-hours or overnight, or `continuous` for markets that never close. Not the same as a *session*. |
| **Order states** | SUBMITTED → SENT → ACCEPTED → PARTIALLY_FILLED / FILLED / CANCELED / EXPIRED, or REJECTED along the way. Stop orders pass through TRIGGERED after ACCEPTED ([engine/core/0002](../engine/core/specs/0002-domain-model.md)). |
| **Quantity step** | The smallest quantity increment an instrument allows (`qty_step`). |
| **Risk gate** | The single handler of `SubmitOrder`. Every order passes through it before reaching the broker ([0006](0006-trading-modes-and-risk.md)). |
| **Session** | One run of a strategy with its own event bus, clock and broker, shown as one tab in the UI. Its kind is `backtest`, `watch`, `paper` or `live` ([0010](0010-sessions.md)). Not the same as a *market session*. |
| **Session ID** | The ID the engine assigns to a session, used on the wire, in storage and in logs. It is a [ULID](https://github.com/ulid/spec): a 26-character ID made of a millisecond timestamp plus random bits, so IDs sort by creation time and never clash across engine restarts. It is outside the determinism hash ([0010](0010-sessions.md)). Compare *client order ID*. |
| **Strategy** | Code that reacts to market data and its own orders' events, and issues commands such as orders ([engine/strategies/0001](../engine/strategies/specs/0001-strategy-interface.md)). |
| **Tick** | Avoided in these specs: it can mean a trade or a price increment. Say *trade print* or *tick size*. (The old repo used "tick" for a trade print.) |
| **Tick size** | The smallest price increment an instrument allows (`tick_size`). |
| **Trade print** | One trade that happened on a venue: price, quantity, time, and side if known (`TradePrint`). |
| **Trading day** | The period after which daily P&L and loss limits reset. It starts at 8 PM New York time for every market ([engine/core/0002](../engine/core/specs/0002-domain-model.md#calendars-and-the-trading-day)). |
| **Venue** | The exchange or broker where an instrument trades, such as Kraken. |
| **Venue order ID** | The order ID the broker or venue assigns when it accepts an order. Kept for reconciliation and debugging. |

## Open questions

- [x] Is live trading with real money in scope for v0.1, or only later? **Later. v0.1 has no live sessions** (2026-11-23). When it comes, it is offered in the UI behind the gates in [0006](0006-trading-modes-and-risk.md).
- [x] Which asset classes are needed? **Stocks/ETFs, crypto, options, futures, in that order. v0.1 covers stocks/ETFs and crypto** (2026-11-23).
- [x] Venue and data source for crypto? **Kraken** (2026-11-23). More brokers (e.g. Interactive Brokers) come later.
- [x] Data source for stocks/ETFs? **Alpaca's free market data plan, in v0.1** (2026-11-23). Kraken's API has no US stock data for US users ([engine/adapters/0001](../engine/adapters/specs/0001-market-data-adapters.md)).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Added goals for a frontend-first workflow, concurrent sessions and headless mode.
- 2026-11-23: Asset class priority: stocks/ETFs, crypto, options, futures.
- 2026-11-23: Added milestones. v0.1 covers stocks/ETFs and crypto, with Kraken as the data source for both.
- 2026-11-23: Defined the bare-minimum v0.1 scope: replay one day of Kraken data for a stock/ETF or crypto pair, with a simple limit-order strategy and an always-succeeding simulated broker.
- 2026-11-23: Kraken has no US stock data for US users. Stock data source reopened as a question, and the v0.1 data example is now crypto.
- 2026-11-23: Alpaca is the v0.1 stock/ETF data source.
- 2026-11-23: Owner review: added the purpose, and confirmed the goals, non-goals, lessons and v0.1 scope. Added the glossary. Trading-hours periods are now called "market sessions".
- 2026-11-23: Accepted by the owner.
- 2026-11-23: The determinism hash covers the simulation stream only (0011).
- 2026-11-23: Added *session ID* to the glossary.
- 2026-11-25: v0.1 replays any range from a minute up to at least a week, not just one day (0008).
- 2026-11-25: The v0.1 chart picks its candle size from the visible range (frontend/0003).
- 2026-11-27: No WORKING order state, and the trading day starts at 8 PM New York time (engine/core/0002).
- 2026-11-28: v0.1 limit orders fill on a trade through the limit, not one that only touches it (engine/backtest/0001).
- 2026-11-28: The v0.1 session view has a progress bar (frontend/0003).
