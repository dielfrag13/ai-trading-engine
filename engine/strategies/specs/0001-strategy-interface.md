# engine/strategies/0001: Strategy Interface

- **Status:** Accepted
- **Scope:** `engine/strategies/`
- **Related:** [core/0001-event-bus](../../core/specs/0001-event-bus.md), [core/0002-domain-model](../../core/specs/0002-domain-model.md), [specs/0007-configuration](../../../specs/0007-configuration.md), [specs/0011-events-and-commands](../../../specs/0011-events-and-commands.md), [plugins/0001](../../plugins/specs/0001-plugin-loading.md)

## Summary

The `IStrategy` interface: how strategies receive market data and fills, how they act, and how they declare their parameters. Strategies get their instruments from the session config, and know nothing about venues, brokers, the mode, or whether anyone is watching ([specs/0002](../../../specs/0002-architecture.md#design-rules), rules 5 and 9).

**Which strategies exist, and how they trade, is not specified here.** Strategies are experiments, changed freely by trial and error (owner, 2026-11-28). The only exceptions are the [test strategies](#test-strategies).

## Design

Decided 2026-11-28.

### Callbacks

- **A strategy overrides only the callbacks it needs:** `on_start`, `on_trade`, `on_candle_closed`, `on_market_session`, `on_order_update`, `on_fill`, `on_timer`, `on_end_of_data` and `on_stop`. Later: `on_candle_updated`, `on_quote`, and callbacks for position events.
- **The session subscribes the strategy** to the matching events at setup, since the wiring is fixed once a session starts ([core/0001](../../core/specs/0001-event-bus.md#subscriptions-commands-and-taps)). A strategy sees only its own orders' events.
- **Inputs** ([specs/0011](../../../specs/0011-events-and-commands.md)): market data (`TradePrint`, `Quote`, `CandleUpdated`/`CandleClosed`, `MarketSessionBoundary`, `EndOfData`), its own order lifecycle events and `Fill`s, position events (after v0.1), and `TimerFired`.
- **No lookahead:** a strategy only ever sees messages up to the current simulated time ([backtest/0001](../../backtest/specs/0001-backtest-methodology.md)).

### The context

A strategy acts only through a context it is given at setup. The context is the strategy's publishing handle ([core/0001](../../core/specs/0001-event-bus.md#envelope)) with a friendlier face: it publishes as the strategy, and the bus fills in the envelope. It replaces the old repo's `get_trade_action()` polling.

| Call | Publishes | Notes |
|---|---|---|
| `ctx.submit_order(...)` | `SubmitOrder` | Returns the client order ID straight away, so the strategy can cancel that order later. The ID is the session's counter, taken when the command is published, so it stays deterministic. The order always goes through the risk gate |
| `ctx.cancel(order_id)` | `CancelOrder` | Later: `ModifyOrder` |
| `ctx.signal(...)` | `SignalGenerated` | Every trading decision, even one that results in no order. Orders trace back to their signal through `correlation_id` |
| `ctx.indicator(name, value)` | `IndicatorUpdated` | A named value the strategy computed, such as its SMA. Data only, with no display instructions. The frontend decides whether and how to draw it |
| `ctx.annotate(text)` | `Annotation` | A note tied to the current time |
| `ctx.schedule_timer(...)` / `ctx.cancel_timer(...)` | `ScheduleTimer` / `CancelTimer` | Later |
| `ctx.warmup_complete()` | `WarmupComplete` | Later |
| `ctx.now()` | none | The session clock: the only time a strategy may read |
| `ctx.random()` | none | A generator seeded from the session config: the only randomness a strategy may use |

- **The engine publishes** `StrategyStarted`, `StrategyStopped` and `StrategyError` on the strategy's behalf.
- **A strategy that throws fails the session** ([core/0001](../../core/specs/0001-event-bus.md#dispatch), [specs/0010](../../../specs/0010-sessions.md)).

### Positions and P&L (after v0.1)

- **Read through the context, never tracked by the strategy itself:** `ctx.position(instrument)`, `ctx.open_orders()` and `ctx.pnl()` read the portfolio's numbers, read-only. The old repo's strategies kept their own tally of fills, a second copy that could drift from the real numbers.
- **The session wires the portfolio in before the strategy**, so when a fill arrives, the strategy's `on_fill` already sees the updated position.
- **v0.1 has no portfolio component** ([specs/0002](../../../specs/0002-architecture.md)), so a v0.1 strategy tracks its own fills.

### One strategy per session

- **A session runs one strategy.** To run several strategies, run several sessions, each with its own P&L, risk limits and tab ([specs/0010](../../../specs/0010-sessions.md)).
- **One strategy trading several instruments** (e.g. pairs trading) comes later. v0.1 sessions have one instrument.

### Parameters

Each strategy declares its parameters (name, type, default, min/max, description), for validation, the frontend's form and later parameter sweeps ([specs/0007](../../../specs/0007-configuration.md#session-config)). In v0.1 a strategy runs on its defaults.

### Warm-up

- **v0.1:** a strategy that needs history for its indicators handles that itself, by not trading until it has enough.
- **Later:** a warm-up period in the session config replays data from before the start time, so trading begins at the start with indicators ready. It is designed together with live sessions, since a live warm-up needs recent history from somewhere.

### Language

C++ only, linked into the engine ([plugins/0001](../../plugins/specs/0001-plugin-loading.md)). Writing strategies in Python, e.g. for machine learning, would be a separate decision later, if wanted.

### Test strategies

These live with the tests and are used by the determinism regression and the end-to-end test ([specs/0004](../../../specs/0004-build-and-test.md#test)). **Their rules are fixed:** changing one changes the expected hashes, so experiments go in other strategies.

- **`NullStrategy`:** never trades (carried over).
- **`BasicSma`:** a basic simple-moving-average strategy, long only, on 1-minute candles:
  - at each `CandleClosed`, it first cancels its order if one is still open;
  - it then compares the close with the average of the last 20 closes (`double` math, [core/0002](../../core/specs/0002-domain-model.md#prices-quantities-and-money));
  - holding nothing and the close above the average: a limit buy at the close;
  - holding a position and the close below the average: a limit sell of the whole position at the close;
  - it doesn't trade until 20 candles have closed;
  - it publishes a signal for each order and its average as an indicator;
  - the order quantity is a parameter, default 1.

  It produces every event v0.1 shows on the chart: signals, orders submitted, fills and cancels.

## Open questions

- [x] Return-value actions vs injected order context. **A context** (2026-11-28).
- [x] Do strategies see their own positions and P&L, and through what API? **Yes, read-only through the context, from the portfolio, after v0.1** (2026-11-28).
- [x] One strategy across several instruments? Several strategies at once? **One strategy per session. Several instruments later** (2026-11-28).
- [x] Which language are strategies written in? **C++ only for now** (2026-11-28).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-21: Inputs, commands and published events defined against specs/0011.
- 2026-11-28: Owner review. Strategies act through a context, and `submit_order` returns the client order ID. `ctx.indicator` publishes data only. Positions and P&L are read from the portfolio after v0.1. One strategy per session. Warm-up is the strategy's own job in v0.1. C++ only. The strategies themselves are left unspecified, except the fixed `NullStrategy` and `BasicSma` test strategies.
- 2026-11-28: Accepted by the owner.
