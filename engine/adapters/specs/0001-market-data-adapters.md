# engine/adapters/0001: Market Data Adapters

- **Status:** Accepted
- **Scope:** `engine/adapters/`
- **Related:** [core/0001-event-bus](../../core/specs/0001-event-bus.md), [core/0002-domain-model](../../core/specs/0002-domain-model.md), [specs/0008-data-management](../../../specs/0008-data-management.md), [specs/0010-sessions](../../../specs/0010-sessions.md), [specs/0006-trading-modes-and-risk](../../../specs/0006-trading-modes-and-risk.md)

## Summary

The data sources that bring external data (capture files; later, live feeds) into a session as normalized market data events. They write into the system only and never read orders or account state.

## Design

Decided 2026-11-27.

### Data sources

- **A session takes its market data from one data source**, picked by the session config ([specs/0002](../../../specs/0002-architecture.md#design-rules) rule 9). The session thread asks it for the next message only when the bus queue is empty, so each message's consequences are finished before the next one arrives ([core/0001](../../core/specs/0001-event-bus.md#threads-and-inputs)). Components can't tell which kind of source it is.
  - **Replay** reads the capture files on the session's thread. There is no extra queue, thread or lock.
  - **Live** is the session's inbox. A shared feed connection, one per venue and feed and outside the sessions ([specs/0010](../../../specs/0010-sessions.md#isolation-model-decided-one-bus-per-session-in-one-process)), fills each subscribed session's inbox from its own thread. When the inbox is empty, the session thread sleeps until a message arrives. It never spins checking.
- **Replay clock:** replay speed (`0` = as fast as possible, `1.0` = real time) is set by the session clock, not by `sleep` inside the adapter.
- **No `ProviderMarketData` aggregator.** In the old repo it was meant to merge feeds, rename symbols and choose between feeds, but it only forwarded callbacks.
  - The shared live feed connections do the merging.
  - A venue's symbol (e.g. Kraken's `XBTUSD`) is mapped to the engine's instrument through the instrument definitions ([core/0002](../../core/specs/0002-domain-model.md#instrument-definitions)).
  - Several feeds for one instrument, e.g. a backup feed, can come later if needed.

### Events

- **Emitted** ([specs/0011](../../../specs/0011-events-and-commands.md)): `TradePrint`, `Quote`, `DataGapDetected`, `EndOfData` (replay), `FeedConnected`/`FeedDisconnected`/`FeedReconnecting` (live). Later: `BookSnapshot`/`BookDelta`, `InstrumentStatusChanged`, `MarkPrice`/`FundingRate`, `CorporateAction`, `ContractExpiry`.
- **Candles and session boundaries:** `CandleUpdated`/`CandleClosed` and `MarketSessionBoundary` are derived from trades and the market calendar by a candle aggregator downstream of the adapter, so every adapter gets them for free. The calendar is the engine's own, from committed calendar files ([core/0002](../../core/specs/0002-domain-model.md#calendars-and-the-trading-day)).
- **Market sessions:** stock data covers every market session (pre-market, regular, after-hours, overnight; [core/0002](../../core/specs/0002-domain-model.md)), not just regular hours.

### Trades

- **A `TradePrint` carries:** time, instrument, price, quantity, the taker's side (buy, sell, or unknown when the source doesn't say), the venue's trade ID where it has one, and whether it sets the price. Only a trade that sets the price moves the last price and a candle's open, high, low and close, or can fill a simulated order ([engine/backtest/0001](../../backtest/specs/0001-backtest-methodology.md#fill-model)). Every `TradePrint` counts toward volume. Every Kraken trade sets the price. For stocks, the trade's conditions decide ([below](#which-stock-trades-count)).
- **No maker/taker on market trades.** Every trade has both a maker and a taker, so the label means nothing on a public trade. Maker/taker is recorded on the session's own fills ([core/0002](../../core/specs/0002-domain-model.md#fills-positions-and-accounts)).
- **Venue fields not used yet**, such as Kraken's order type and `misc`, stay in the capture files, which keep every raw field ([scripts/0002](../../../scripts/specs/0002-kraken-day-capture.md)). An adapter can add one later and still read old captures.
- **Times are microseconds** ([specs/0005](../../../specs/0005-wire-protocol.md#numbers-and-time)). Kraken's REST times have 7 decimal places, so the adapter drops the 7th, explicitly and always the same way (truncation). The order of trades within a file is kept, so no ordering is lost.

### File replay

- **Reads every capture file the session's range overlaps**, in time order, and trims to the exact range ([specs/0008](../../../specs/0008-data-management.md#replay)).
- **Bad data fails the session**, naming the file and line: a malformed row, an unexpected value, or a time earlier than the row before. Nothing is skipped silently.
- **Several instruments** (later): their trades are merged by time. Trades at the same time are ordered by the instruments' order in the session config, then by their order within the file, so the hash stays deterministic.

### Live feeds (later)

- **Reconnect on their own**, emitting `FeedDisconnected`, `FeedReconnecting` and `FeedConnected`, so a session trading overnight recovers with nobody watching ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#trading-around-the-clock)).
  - A dropped feed retries with growing waits, up to a cap, for as long as a subscribed session runs. The waits are set when the live adapters are built.
  - After reconnecting, `DataGapDetected` names the missing time range.
  - **Missed trades are never fed into a running session.** They would arrive after newer events and break time order. A long outage halts the session through the stale-data limit ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#when-a-limit-is-crossed)).
- **Cleaned to the replay's shape:** a live adapter deals with duplicate and out-of-order messages before passing them on, so components see the same clean stream in every mode ([specs/0002](../../../specs/0002-architecture.md#design-rules), rule 9). Duplicates are dropped by trade ID. What happens to out-of-order messages is decided with the live adapters.

### Planned adapters

- `KrakenFileReplayAdapter`: `.jsonl.gz` replay (carried over; field mapping below). Kraken is the v0.1 data source for crypto. It can't supply US stock data (see open questions).
- `AlpacaFileReplayAdapter`: replays the Alpaca stock/ETF captures ([scripts/0003](../../../scripts/specs/0003-alpaca-day-capture.md)), the v0.1 stock data source. Field mapping below.
- `FixtureReplayAdapter`: replays `testdata/` files in a neutral trade format (time, price, quantity, side): synthetic data and stripped slices of real data ([specs/0008](../../../specs/0008-data-management.md#test-fixtures)).
- Later: a Kraken live WebSocket adapter, live adapters for Alpaca, and other sources as needed (candidates: Interactive Brokers, Massive (formerly Polygon), Binance, CME).

### Kraken trade field mapping

From Kraken's REST `Trades` endpoint, as the capture stores it. Each trade is `[price, volume, time, buy/sell, market/limit, miscellaneous, trade_id]` (Kraken's API docs, read 2026-11-27).

| Kraken field | Field | Mapping |
|---|---|---|
| `pair` | instrument | through the instrument definitions |
| `price` | price | exact, from the decimal string |
| `volume` | qty | exact, from the decimal string |
| `time` | time | Unix seconds → microseconds, converted from the exact decimal, with the 7th decimal place dropped |
| `side` | side | `b` → buy, `s` → sell. Anything else is a malformed row. Kraken's WebSocket docs say this is the taker's side. Its REST docs don't say |
| `trade_id` | venue trade ID | direct |
| `ordertype`, `misc` | none | not used, kept in the capture |

The old adapter compared `side` with `buy`/`sell` and `ordertype` with `market`/`limit`, but Kraken's REST examples use `b`/`s` and `m`/`l`. Kraken's docs define no values for `misc`, and their examples leave it empty. The old adapter read a maker flag from it.

### Alpaca trade field mapping

From Alpaca's historical trades endpoint (`GET /v2/stocks/{symbol}/trades`, `feed=sip`), as the capture stores it ([scripts/0003](../../../scripts/specs/0003-alpaca-day-capture.md); Alpaca's docs, read 2026-11-29).

| Alpaca field | Field | Mapping |
|---|---|---|
| the symbol | instrument | through the instrument definitions |
| `t` | time | RFC-3339 with nanoseconds → microseconds, truncated as for Kraken |
| `p` | price | exact, from the JSON number's text |
| `s` | qty | direct (a whole number of shares) |
| none | side | always unknown: the consolidated tape doesn't say who was the taker |
| `x` and `i` | venue trade ID | the exchange code plus Alpaca's trade ID, since Alpaca's docs don't say the ID is unique across exchanges |
| `c` | sets the price, and whether the trade counts | through the trade-condition rules ([below](#which-stock-trades-count)) |
| `u` | none | `canceled` or `incorrect`: the trade is skipped. Missing or `corrected`: a valid trade |
| `z` | none | the tape. Not used, kept in the capture |

### Which stock trades count

- **Alpaca's published rules for minute bars decide** (Alpaca's market data FAQ, read 2026-11-29). For each trade condition and tape, they say whether a trade updates a minute bar's open, high, low and close, and whether it updates volume. A trade with several conditions follows the strictest rule.
  - A trade that doesn't update the price, e.g. an odd lot (`I`) or one reported out of sequence (`Z`), becomes a `TradePrint` that doesn't set the price ([Trades](#trades)).
  - A trade that updates neither the price nor volume, e.g. the official open and close prints (`Q`, `M`), is skipped.
- **The rules are a committed, dated reference file**, copied from Alpaca's table, like the market calendars ([specs/0008](../../../specs/0008-data-management.md#reference-data)).
- **An unknown condition code fails the session**, like any other bad replay data ([File replay](#file-replay)).

## Open questions

- [x] Keep the `ProviderMarketData` aggregator? **No. Shared live feeds merge, and the instrument definitions map symbols** (2026-11-27).
- [x] Reconnect / gap-detection policy for live feeds. **Retry with growing waits up to a cap, and report the gap. Missed trades never reach a running session. The numbers come with the live adapters** (2026-11-27).
- [x] What does Kraken's API offer for US stocks? **Nothing usable from the US** (checked in Kraken's docs, 2026-11-23):
  - **xStocks** are tokenized stocks, such as `AAPLx`. They're in the public API (`aclass_base=tokenized_asset` on AssetPairs, `asset_class=tokenized_asset` on Trades) and trade 24/5. Kraken says they are "not accessible in the US, Canada, UK, or Australia".
  - **Kraken's real US stock trading** ("11,000 stocks and ETFs") is described as available in the Kraken app and Pro. Kraken's API docs have no equities API.

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-21: Emitted events listed per specs/0011. Candles and session boundaries come from a shared aggregator.
- 2026-11-23: Kraken is the v0.1 source for crypto and stocks. Stock data covers every trading session.
- 2026-11-23: Kraken's API has no US stock data for US users. Kraken is the v0.1 source for crypto only.
- 2026-11-23: Added `AlpacaFileReplayAdapter` for v0.1 stock data.
- 2026-11-23: Renamed "trading session" to "market session", to avoid a clash with engine sessions (glossary in specs/0001).
- 2026-11-23: Timestamps map to microseconds (0005).
- 2026-11-25: File replay covers any range across files. Added `FixtureReplayAdapter` for test data (0008).
- 2026-11-25: Live feeds are cleaned to the replay's shape (specs/0002 rule 9) and reconnect on their own (specs/0006).
- 2026-11-27: The engine owns the market calendar (core/0002).
- 2026-11-27: Owner review. A session's data source is pulled when the bus queue is empty: replay reads files on the session thread, and live is the session's inbox, which sleeps when empty. No `ProviderMarketData`. `TradePrint` carries time, instrument, price, quantity, the taker's side and the trade ID, with no maker/taker. Kraken times truncated to microseconds. Bad replay data fails the session. A fixed order for trades at the same time. Live reconnects report gaps and never feed missed trades into a running session. Kraken field mapping checked against Kraken's docs.
- 2026-11-27: Accepted by the owner.
- 2026-11-29: Added the Alpaca field mapping and the rules for which stock trades count. A `TradePrint` says whether it sets the price (scripts/0003).
