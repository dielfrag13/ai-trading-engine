# scripts/0002: Kraken Day Capture

- **Status:** Accepted
- **Scope:** `scripts/`
- **Related:** [specs/0008-data-management](../../specs/0008-data-management.md), [engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md), [0001-stack-and-conventions](0001-stack-and-conventions.md)

## Summary

A tool that downloads historical Kraken trades for a pair and a time range, and writes them in the capture format the replay adapter reads. It is rewritten from the old `scripts/kraken_day_capture.py`, and does only the capture ([0001](0001-stack-and-conventions.md#scripts)).

## Design

Decided 2026-11-29.

### Source

- **Kraken's public REST `Trades` endpoint** (Kraken's API docs, read 2026-11-29). It needs no API key, and each request returns up to 1,000 trades.
- **This script supplies v0.1's crypto data** ([specs/0001](../../specs/0001-overview.md#milestones)).
- **Kraken's bulk downloads (maybe later):** CSVs of every trade for every pair since the pair's first trade, about 2 GB for the full history, plus a new file each quarter (Kraken's support page, updated 2026-10-12). Their columns are the same seven fields the API returns, sorted by time. If months of history are ever needed, an importer converts them into the same file layout. Kraken doesn't state their timestamp precision, so that is checked then.
- **No US stocks:** Kraken's API has no US stock data for US users ([engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md)).

### Inputs

- **One or more pairs**, given as e.g. `XBTUSD` or `BTC/USD`. Each is looked up in Kraken's public `AssetPairs` list, and an unknown pair is an error. The old script passed unknown input through.
- **A time range:** a start and an end, a date range, or "last N hours/days". Times and dates are in a chosen time zone (default US Eastern, `America/New_York`) and converted to a UTC range ([0001](0001-stack-and-conventions.md#conventions)).
- **A range that reaches the present ends one minute before the capture started.** Kraken doesn't say how quickly a trade shows up in the API. Files never change, so a file must never cover time the source may not have published yet ([specs/0008](../../specs/0008-data-management.md#captured-market-data)).

### Fetching

- **Paging:** the first request passes the range's start as `since`, and each next request passes the `last` value the previous response returned, as the old script did. Kraken's docs don't state the unit of `since` or whether the boundary is inclusive, so both are confirmed against real responses when the script is built.
- **Repeats are dropped by trade ID**, in case pages overlap at a boundary.
- **Missed trades:** if trade IDs turn out to be consecutive for each pair (also confirmed when built), the script checks that none are missing, and fails if one is. A quiet stretch with no trades isn't a gap.
- **Rate limits:** one request per second by default. Kraken's rate-limit docs describe only the counters for requests made with an API key. On `EAPI:Rate limit exceeded` or `EService: Throttled`, the script waits longer each time and retries. After 5 failed retries it stops with an error.
- **Resumable and idempotent:** only the parts of the range not already on disk are fetched ([specs/0008](../../specs/0008-data-management.md#captured-market-data)). A run that stops keeps the files it finished, and the next run picks up from there.

### Output

- **Files under `$DATA_DIR/kraken/<pair>/`**, named by Kraken's short pair name, e.g. `kraken/XBTUSD/`. Each file covers an exact UTC range within one day, and is written to a temporary name and renamed when complete ([specs/0008](../../specs/0008-data-management.md#captured-market-data)).
- **One JSON object per trade**, with every field Kraken returns ([engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md#kraken-trade-field-mapping)): `pair` (the short name, as in the folder), `price`, `volume`, `time`, `side`, `ordertype`, `misc` and `trade_id`. The old script dropped the trade ID.
- **Exact values:** `price` and `volume` are stored exactly as the strings Kraken returns. `time` arrives as a JSON number, so it is parsed as an exact decimal and written with the same digits, never through a float ([0001](0001-stack-and-conventions.md#conventions)). The old script turned all three into floats, which breaks the precision rules in [engine/core/0002](../../engine/core/specs/0002-domain-model.md#prices-quantities-and-money).
- **Trades are written in time order**, keeping Kraken's order for trades at the same time, and the script checks this. The replay fails on a time that goes backwards ([engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md#file-replay)).

### Tests

- **Parsing, paging, repeats, range splitting and the file format** are tested against recorded, trimmed API responses, with no network ([specs/0004](../../specs/0004-build-and-test.md#test)). The paging tests include pages that overlap.
- **Recording those responses** takes a few calls to Kraken's public API, made only with the owner's approval ([AGENTS.md](../../AGENTS.md#trading-specific-rules)).

## Open questions

- [x] REST trades endpoint vs Kraken's bulk historical downloads. **The REST API. A bulk importer maybe later, for months of history** (2026-11-29).
- [x] Day boundary for a capture? **Files cover exact UTC ranges within one UTC day, so any range can be captured. Requests are made in a time zone** (2026-11-25, [specs/0008](../../specs/0008-data-management.md#captured-market-data)).
- [x] Can this script capture US stocks from Kraken? **No.** Kraken's API has no US stock data for US users ([engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md)).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-23: This script supplies v0.1's data. Values are stored exactly as strings.
- 2026-11-23: Dates are requested in a time zone, and storage stays per UTC day. Kraken can't supply US stocks.
- 2026-11-25: Captures any time range, stored as files covering exact UTC ranges within a day (0008).
- 2026-11-27: Keep every field including the trade ID, parse `time` exactly, and write trades in time order (engine/adapters/0001).
- 2026-11-29: Owner review. The REST API, with bulk downloads maybe later. Pairs are looked up in `AssetPairs`, and folders are named by Kraken's short name. Paging through `since` and `last`, repeats dropped by trade ID, and a check for missed trades if IDs are consecutive. One request per second, with retries. A range that reaches the present ends a minute before the capture started. Rewritten from the old script, capture only (0001).
- 2026-11-29: Accepted by the owner.
