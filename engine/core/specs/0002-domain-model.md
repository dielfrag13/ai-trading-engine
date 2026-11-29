# engine/core/0002: Domain Model

- **Status:** Accepted
- **Scope:** `engine/core/`
- **Related:** [0001-event-bus](0001-event-bus.md), [specs/0011-events-and-commands](../../../specs/0011-events-and-commands.md), [specs/0005-wire-protocol](../../../specs/0005-wire-protocol.md), [specs/0006-trading-modes-and-risk](../../../specs/0006-trading-modes-and-risk.md), [specs/0008-data-management](../../../specs/0008-data-management.md), [engine/0001](../../specs/0001-stack-and-conventions.md), [brokers/0001](../../brokers/specs/0001-brokers.md)

## Summary

The core types every component shares: instruments, market data, orders, fills, positions, accounts, and the order state machine. The list of events and commands that carry these types, and the envelope they travel in, are defined in [specs/0011](../../../specs/0011-events-and-commands.md).

## Design

Decided 2026-11-27. The starting point is the old repo's venue-agnostic model.

- **Generic enums:** `TradeSide`, `OrderType`, `TradeLiquidity`, `AssetClass`. `AssetClass` covers equities (stocks and ETFs), crypto, options and futures (priority order in [specs/0001](../../../specs/0001-overview.md)).
- **Instrument + InstrumentRegistry:** `id, symbol, asset_class, exchange, currency, multiplier, underlying, strike, tick_size, qty_step, metadata`, plus the minimum order size. `tick_size` and `qty_step` are the smallest price and quantity increments, taken from the venue. Option and futures fields (expiry, call or put) come with those asset classes.
- **Market data:** `TradePrint`, `Quote`, `Candle`. Later: order book levels.
  - **`TradePrint`:** time, instrument, price, quantity, the taker's side, the venue's trade ID, and whether it sets the price (e.g. an odd-lot stock trade doesn't). No maker/taker, which only means something on the session's own fills ([adapters/0001](../../adapters/specs/0001-market-data-adapters.md#trades)).
  - **No string map of venue extras** on market data (the old `MetaMap`). It allocated memory on every trade, and its entries have no fixed order, which the hash's canonical encoding needs ([specs/0011](../../../specs/0011-events-and-commands.md#determinism-hash)). A venue field that matters becomes a typed field, e.g. Alpaca's trade conditions ([scripts/0003](../../../scripts/specs/0003-alpaca-day-capture.md)).

### Market sessions

- `MarketSession` values: `pre_market`, `regular`, `after_hours`, `overnight`, plus `continuous` for markets that never close (crypto).
- **Watching:** market data covers every session. Prices can be watched pre-market, in regular hours, after hours and overnight, as in Robinhood.
- **Trading:** orders are possible in every session, but the **broker plugin decides** which sessions it supports, matching the brokerage it connects to ([brokers/0001](../../brokers/specs/0001-brokers.md)).
- **Each order says which market sessions it may fill in**, such as regular hours only or every session the broker supports. A broker maps this to the venue's own setting, such as Alpaca's `extended_hours` flag ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#trading-around-the-clock)).
- `MarketSessionBoundary` ([specs/0011](../../../specs/0011-events-and-commands.md)) marks each change of session. **Strategies always know the current market session**, so they can trade differently outside regular hours.

### Calendars and the trading day

- **The engine owns the market calendars.** Each market has a calendar file, committed in the repo ([specs/0008](../../../specs/0008-data-management.md#reference-data)): its market session times, holidays and half days.
  - **Entries are dated**, because hours change over time, e.g. when a venue adds an overnight session. A backtest of a past day uses the hours that applied then.
  - **Never fetched during a run.** Calendars are updated by hand or by a script, from the venue's published hours and holidays.
  - Crypto's calendar is `continuous`.
- **The trading day starts at 8 PM New York time (`America/New_York`) for every market.** That is where Alpaca starts its trading day, when the overnight session opens. Crypto never closes, so any fixed time would do, and one shared time gives a session's daily P&L and daily loss limit a single reset time ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#risk-gate)).
  - The start is fixed in the calendar and never follows the display time-zone setting.
  - In UTC it moves by an hour with daylight saving time.
  - `MarketSessionBoundary` marks it ([specs/0011](../../../specs/0011-events-and-commands.md)).
- **Daily P&L statistics (later)** can be limited to chosen market sessions by a user setting ([specs/0007](../../../specs/0007-configuration.md)): regular hours, plus any of pre-market, after-hours and overnight. The default is all of them, the whole trading day. Markets with a `continuous` calendar always use the whole day.
  - The setting never changes the daily loss limit, which always covers the whole trading day ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#risk-gate)).
  - How the engine provides these figures is decided when they are built.

### Instrument definitions

- **Committed files, like the calendars** ([specs/0008](../../../specs/0008-data-management.md#reference-data)): each instrument's tick size, quantity step and minimum order size.
- **Taken from the venue by a script.** It calls the venue's API, so it is run only with the owner's OK ([AGENTS.md](../../../AGENTS.md)).
- **A session records which versions it used** (the file hashes, as for capture files), so a backtest reproduces exactly.

### Prices, quantities and money

**Requirements:**

- **Quantities can be fractional** (fractional shares, crypto). The quantity type holds at least 8 decimal places exactly (1 satoshi = 0.00000001 BTC). It also holds the very large quantities used for low-priced tokens.
- **Prices are exact to each instrument's `tick_size`**, including sub-cent prices (stocks under $1, low-priced tokens).
- The same precision must survive the wire to the frontend ([specs/0005](../../../specs/0005-wire-protocol.md)).

**The types:** `Price`, `Quantity` and `Money`, all **fixed-point**. Each value is a whole number of a fixed smallest unit, stored in a 128-bit integer. This settles the numeric question in [engine/0001](../../specs/0001-stack-and-conventions.md).

- **Why not `double`** (the old repo's choice):
  - it can't hold values such as 0.1 exactly, so sums drift;
  - GCC and Clang may round some calculations differently, so the same backtest could give different hashes on the two compilers CI builds with ([specs/0004](../../../specs/0004-build-and-test.md)).
- **Why 128 bits:** 64 bits can't hold both a tiny token price, with many decimal places, and a huge token quantity. GCC and Clang both support 128-bit integers.
- **The size of the smallest unit** is chosen when the types are built, and checked against the real precision of Kraken and Alpaca.
- **No silent loss of precision:**
  - multiplying a price by a quantity uses a wider intermediate value;
  - a result that would overflow or lose digits is an error, never quietly rounded;
  - where rounding is needed, e.g. for a fee or when a strategy turns a computed `double` into a price, the code rounds explicitly. A price is rounded to the instrument's `tick_size`.
- **`Money` carries its currency.** Adding or comparing amounts in different currencies is an error.
- **On the wire**, values are decimal strings ([specs/0005](../../../specs/0005-wire-protocol.md#numbers-and-time)), and converting to and from them is exact.
- **`double` stays allowed for indicator math**, such as moving averages. Prices, quantities and money never use it.
  - Every build turns off fast-math and floating-point contraction (fused multiply-add), so both compilers compute the same results.
  - CI compares the determinism hash from GCC and Clang builds, so any difference is caught ([specs/0004](../../../specs/0004-build-and-test.md#test)).

### Identifiers

All IDs generated inside a session are **deterministic** (counters scoped to the session), so the determinism hash holds ([specs/0011](../../../specs/0011-events-and-commands.md)).

| ID | Assigned by | When |
|---|---|---|
| Client order ID | session (on `SubmitOrder`) | `OrderSubmitted` |
| Venue order ID | venue (the simulated broker: a counter) | `OrderAccepted` |
| Fill ID | broker (a session counter) | `Fill` |
| Venue fill ID | venue (the simulated broker: a counter) | `Fill` |
| Position ID (one per round trip) | portfolio accounting | `PositionOpened` |

Strategies and the UI refer to orders by client order ID and to fills by fill ID. The venue's order and fill IDs are kept for syncing with the venue and for debugging ([brokers/0001](../../brokers/specs/0001-brokers.md#ids)).

### Order state machine

```
SubmitOrder ─► SUBMITTED ─┬─► REJECTED (stage: risk)
                          ▼
                        SENT ─┬─► REJECTED (stage: broker | venue)
                              ▼
                          ACCEPTED ─► [TRIGGERED]*
                                            │
            ┌───────────────────┬───────────┴────────┐
            ▼                   ▼                    ▼
     PARTIALLY_FILLED ──► FILLED          CANCELED / EXPIRED*
            │      (more fills)
            └──► CANCELED / EXPIRED*  (remaining qty; fills so far stand)

Any broker*:  any non-final state ─► UNKNOWN ─(reconciliation)─► actual state

[TRIGGERED]: stop and stop-limit orders only
*later
```

- **ACCEPTED means the order is live at the venue.** There is no separate WORKING state (owner, 2026-11-27).
  - A limit order can fill, be canceled or expire from ACCEPTED.
  - A stop or stop-limit order waits in ACCEPTED until `OrderTriggered`, and can fill only from TRIGGERED. It can be canceled or expire from either.
- **Final states:** `FILLED`, `CANCELED`, `EXPIRED`, `REJECTED`. No transitions leave a final state.
- **Each transition is exactly one event** from the order lifecycle in [specs/0011](../../../specs/0011-events-and-commands.md). Illegal transitions are a bug and fail the session.
- `OrderAccepted` is always published before any `Fill` for that order.
- **UNKNOWN can happen with any broker**, not only a venue one: the simulated broker can lose confirmations on demand ([brokers/0001](../../brokers/specs/0001-brokers.md), [specs/0002](../../../specs/0002-architecture.md#design-rules) rule 9).

### Time in force

- **v0.1: GTC only.** An order stays open until it fills or is canceled.
- **Later:** day, IOC (immediate or cancel), FOK (fill or kill) and GTD (good till date), each ending with `OrderExpired` ([specs/0011](../../../specs/0011-events-and-commands.md)).
- **When a day order ends comes from the venue's rules** in its broker plugin, e.g. 8 PM ET on Alpaca ([brokers/0001](../../brokers/specs/0001-brokers.md)). The simulated broker applies the configured venue's rules.

### Fills, positions and accounts

- **Fill:** fill ID, venue fill ID, client order ID, qty, price, fee (amount + currency), maker/taker, `event_time`.
- **Position:** instrument, qty, average cost, realized and unrealized P&L. A position is *opened* when qty leaves zero and *closed* when it returns to zero (one round trip = one position ID).
- **Realized P&L uses average cost**, not first-in-first-out. Tax lots are out of scope: the broker's tax forms cover them.
- **A fill that flips a position closes it and opens a new one.** E.g. long 5, then a sell of 8 fills:
  - the long 5 closes (position P1), with its realized P&L worked out on those 5;
  - a short 3 opens as a new position (P2) at the fill price;
  - both are caused by the same `Fill`;
  - the fee is split by quantity (5/8 to P1, 3/8 to P2), rounded so the two parts add up to the whole fee.

  The venue sees one order and one fill. The split exists only in the engine's position records.
- **Account:** balances per currency, equity, fees paid to date.

## Open questions

- [x] Order types in v0.1? **Limit orders only.** Market orders come later, then stop, stop-limit, OCO and brackets if wanted (2026-11-23).
- [x] Time-in-force options. **v0.1 GTC only. Later day, IOC, FOK and GTD, with the end of a day order taken from the venue's rules** (2026-11-27).
- [x] Cost-basis method for realized P&L: average cost vs FIFO. **Average cost. Tax lots are out of scope** (2026-11-27).
- [x] A position that flips sign in one fill (long → short): one close + one open, or one event? **One close and one open, both caused by the same fill, with the fee split by quantity** (2026-11-27).
- [x] Is `MetaMap` (string map) kept, or replaced with typed venue extensions? **Dropped. Venue fields that matter become typed fields** (2026-11-27).
- [x] Where do market-session schedules and market holidays come from: a built-in US market calendar, or the venue? **Dated calendar files owned by the engine and committed in the repo, never fetched during a run** (2026-11-27).
- [x] When does the trading day start for stocks, given the overnight session, and for 24/7 crypto? **8 PM New York time for every market** (2026-11-27).
- [x] Which numeric type for prices, quantities and money (from [engine/0001](../../specs/0001-stack-and-conventions.md))? **128-bit fixed-point integers. `double` only for indicator math** (2026-11-27).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-21: Added identifiers and the full order state machine. The event list moved to specs/0011. The client order ID is assigned at submission; the venue ID at acceptance.
- 2026-11-23: `AssetClass` covers equities, crypto, options and futures.
- 2026-11-23: Added trading sessions (watch and trade in all of them, gated by the broker), fractional quantities and exact prices, and `tick_size`/`qty_step` on instruments. "v1" renamed to "v0.1".
- 2026-11-23: v0.1 orders are limit orders with GTC time in force.
- 2026-11-23: Renamed "trading session" to "market session", to avoid a clash with engine sessions (glossary in specs/0001).
- 2026-11-25: Orders name the market sessions they may fill in, and strategies know the current market session. 8 PM ET noted as the candidate trading-day start for stocks (specs/0006).
- 2026-11-27: Owner review. 128-bit fixed-point `Price`, `Quantity` and `Money`, with `double` only for indicator math. Dated market calendars and instrument definitions as committed files. Typed venue fields instead of `MetaMap`. The trading day starts at 8 PM New York time for every market. Later time-in-force options. Average-cost P&L. A flip is one close and one open. No WORKING state: ACCEPTED means live at the venue. UNKNOWN can happen with any broker.
- 2026-11-27: Accepted by the owner.
- 2026-11-27: `TradePrint` fields (adapters/0001).
- 2026-11-28: Fill IDs are session counters assigned by the broker, with the venue's fill ID kept alongside (brokers/0001).
- 2026-11-29: Daily P&L statistics can be limited to chosen market sessions by a user setting (owner, during the frontend/0003 review).
- 2026-11-29: A `TradePrint` says whether it sets the price (adapters/0001, scripts/0003).
