# scripts/0003: Alpaca Day Capture

- **Status:** Accepted
- **Scope:** `scripts/`
- **Related:** [0002-kraken-day-capture](0002-kraken-day-capture.md), [0001-stack-and-conventions](0001-stack-and-conventions.md), [specs/0008-data-management](../../specs/0008-data-management.md), [engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md), [specs/0007-configuration](../../specs/0007-configuration.md)

## Summary

A tool that downloads historical US stock/ETF trades from Alpaca's market data API and writes them in a capture format the replay adapter reads. It is the stock counterpart of the Kraken day capture ([0002](0002-kraken-day-capture.md)) and supplies v0.1's stock data ([specs/0001](../../specs/0001-overview.md#milestones)). It is new, not ported from the old repo.

## Goals

- Capture at least one full day of trades for a stock/ETF symbol (e.g. `SPY`) using Alpaca's free market data plan.
- Behave like the Kraken capture, with the same inputs, day rules and output layout, so the engine replays stocks the same way it replays crypto.

## Non-goals

- Live streaming. This script captures history only.
- Paid Alpaca data plans. If the free plan turns out not to be enough, that is a new decision.
- Trading through Alpaca. A broker plugin for it is later work ([engine/brokers/0001](../../engine/brokers/specs/0001-brokers.md)).

## Design

Decided 2026-11-29, from Alpaca's market data docs (read 2026-11-29; most pages were updated 2026-11-24).

### Source

- **Alpaca's historical trades endpoint for one symbol**, `GET /v2/stocks/{symbol}/trades` on `https://data.alpaca.markets`, with `feed=sip`: the trades of every US exchange. Alpaca's multi-symbol endpoint isn't used, because one symbol can fill a whole page of it.
- **The free "Basic" plan covers it.** It can query `sip` data whose end is at least 15 minutes old, back to 2016, at 200 requests per minute. The first real call confirms this.
- **v0.1 captures `sip` only:** pre-market, regular hours and after-hours, 4 AM to 8 PM ET ([engine/core/0002](../../engine/core/specs/0002-domain-model.md)).
- **Overnight (later),** 8 PM to 4 AM ET. Alpaca's docs are unclear on whether the free plan includes it:
  - they say historical overnight trades come from `feed=boats` (Blue Ocean ATS), but also that the overnight data is "available for a monthly fee";
  - from December 6, 2026, the major US exchanges join overnight trading too.

  Overnight is added once a real call shows what the free plan includes. How its files are stored is decided then.
- **Calendar changes:** the December 6 change, and the nightly 8–9 PM ET pause the docs mention with it, go into the dated stock calendar ([engine/core/0002](../../engine/core/specs/0002-domain-model.md#calendars-and-the-trading-day)).

### Account and keys

- **The owner creates a free Alpaca account.** Keys come from its **paper** account only. The data API accepts paper keys, so live-account keys never need to exist on this machine.
- **`APCA_API_KEY_ID` and `APCA_API_SECRET_KEY`**, the names Alpaca's docs use. They are sent as the `APCA-API-KEY-ID` and `APCA-API-SECRET-KEY` headers.
- **From environment variables only**, kept locally in the git-ignored `.env`, with `.env.example` listing the names ([specs/0003](../../specs/0003-environment.md#data-and-secrets), [specs/0007](../../specs/0007-configuration.md#secrets)). Never from config files, and never logged.

### Inputs

- **One or more symbols**, e.g. `SPY`.
- **A time range:** a start and an end, a date range, or "last N hours/days", in a chosen time zone (default US Eastern) and converted to a UTC range, exactly as in [0002](0002-kraken-day-capture.md#inputs).
- **A range never ends later than 15 minutes before the capture started**, since Alpaca's free plan doesn't serve the latest 15 minutes, and a file must never cover time the source hasn't published ([specs/0008](../../specs/0008-data-management.md#captured-market-data)).

### Fetching

- **Paging:** `start` and `end` in RFC-3339 UTC, `limit=10000` (the maximum) and `sort=asc`, then `next_page_token` until it is empty.
- **Rate limits:** the capture stays under 200 requests per minute, using the `X-RateLimit-Remaining` and `X-RateLimit-Reset` headers Alpaca returns. If Alpaca says the limit was hit, the capture waits until the reset, then retries as in [0002](0002-kraken-day-capture.md#fetching). After 5 failed retries it stops with an error.
- **Refusals:** if Alpaca refuses a request, e.g. with "subscription does not permit querying recent SIP data", the capture stops and shows Alpaca's message.
- **Resumable and idempotent:** only the parts of the range not already on disk are fetched ([specs/0008](../../specs/0008-data-management.md#captured-market-data)). A run that stops keeps the files it finished.
- **No check for missed trades:** Alpaca's docs don't say its trade IDs are consecutive, so there is nothing to check them against.

### Output

- **Files under `$DATA_DIR/alpaca/<symbol>/`**, each covering an exact UTC range within one day, and written to a temporary name and renamed when complete ([specs/0008](../../specs/0008-data-management.md#captured-market-data)).
- **One JSON object per trade**, with the symbol and every field Alpaca returns: `t`, `x`, `p`, `s`, `c`, `i`, `z`, and `u` when present. Their mapping to the engine's trade record is in [engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md#alpaca-trade-field-mapping).
- **Exact values:**
  - `p` (the price) arrives as a JSON number. It is parsed as an exact decimal and written with the same digits, never through a float, like Kraken's `time` ([0001](0001-stack-and-conventions.md#conventions));
  - `t` stays Alpaca's RFC-3339 text, with its nanoseconds.
- **Every trade is kept**, including canceled and incorrect ones, and those that don't set the price. The replay decides which ones count ([engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md#which-stock-trades-count)).
- **Trades are written in time order**, in the order Alpaca returns them, and the script checks this, as in [0002](0002-kraken-day-capture.md#output).

### Tests

- **Parsing, paging, range splitting and the file format** are tested against recorded, trimmed API responses, with no network ([specs/0004](../../specs/0004-build-and-test.md#test)).
- **Recording those responses** takes real calls with the owner's paper keys, made only with the owner's approval ([AGENTS.md](../../AGENTS.md#trading-specific-rules)). The first call also confirms that the free plan includes historical trades.

## Alternatives considered

- **Kraken:** its API has no US stock data for US users ([engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md)).
- **Tiingo** (free tier limited to 50 requests per hour), **Massive** (formerly Polygon.io; stocks plans start at $199/month) and **Interactive Brokers** (needs a funded account; its pricing page couldn't be checked). Alpaca's free plan is the closest match to Kraken's free crypto data.

## Open questions

- [x] Does the free plan include historical trades, or only bars? **Trades, according to Alpaca's docs, for `sip` data at least 15 minutes old. The first real call confirms it** (2026-11-29).
- [x] Is the overnight session covered on the free plan? **Alpaca's docs are unclear. v0.1 captures without it, and overnight is added once a real call shows what the plan includes** (2026-11-29).
- [x] Field mapping from Alpaca's trade records to the engine's `TradePrint`. **In [engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md#alpaca-trade-field-mapping)** (2026-11-29).
- [x] Which Alpaca trade conditions count toward candles and the last price (e.g. odd lots, corrections)? **Alpaca's rules for minute bars, kept as a committed reference file. A trade that doesn't set the price can't fill a simulated order. Canceled and incorrect trades are ignored** (2026-11-29).
- [x] Environment variable names for the keys. **`APCA_API_KEY_ID` and `APCA_API_SECRET_KEY`, with keys from the paper account** (2026-11-29).

## Changelog

- 2026-11-23: Created. Alpaca is the v0.1 source for stock/ETF data.
- 2026-11-23: Renamed "trading session" to "market session", to avoid a clash with engine sessions (glossary in specs/0001).
- 2026-11-25: Captures any time range, stored as files covering exact UTC ranges within a day (0008).
- 2026-11-25: Alpaca's docs say the free plan has historical overnight data (`feed=boats`). Still to be confirmed with a real call.
- 2026-11-29: Owner review, from Alpaca's docs read that day. The single-symbol trades endpoint with `feed=sip`. Overnight later, once a real call shows what the free plan includes. Keys from the paper account, as `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY`. Paging, rate limits and retries. Every trade and field kept, with the field mapping and the trade-condition rules in engine/adapters/0001.
- 2026-11-29: Accepted by the owner.
