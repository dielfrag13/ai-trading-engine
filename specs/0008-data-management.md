# 0008: Data Management

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [scripts/specs/0002](../scripts/specs/0002-kraken-day-capture.md), [engine/adapters/specs/0001](../engine/adapters/specs/0001-market-data-adapters.md), [engine/backtest/specs/0001](../engine/backtest/specs/0001-backtest-methodology.md)

## Summary

This spec covers market data and engine output: formats, where files live on disk, naming, what (if anything) is committed, and how long data is kept.

## Goals

- Captured market data never goes into git, except the small test datasets in `testdata/`.
- One directory convention shared by scripts (which produce data) and the engine (which consumes it).
- Capture files are immutable once written.

## Design

Decided 2026-11-25.

### Captured market data

- **Format: `.jsonl.gz`** (carried over): one JSON object per trade, gzipped. v0.1 is tested with ranges up to a week. Parquet may pay off for histories of months, but in C++ it needs Apache Arrow, another heavy dependency, so ranges of months wait until a second format is needed.
- **Layout:** `$DATA_DIR/<source>/<symbol>/<YYYY-MM-DD>/<HHMMSS>-<HHMMSS>.jsonl.gz`. Each file covers an exact, half-open UTC time range (start included, end excluded) within one UTC day. A full day is `000000-240000.jsonl.gz`. `<source>` is where the data came from (`kraken`, `alpaca`). It isn't called a venue, because Alpaca's stock data is the consolidated feed of every US exchange.
- **Any range can be captured**, from a minute to weeks ([scripts/0002](../scripts/specs/0002-kraken-day-capture.md), [scripts/0003](../scripts/specs/0003-alpaca-day-capture.md)). The capture splits it at UTC midnights and fetches only the parts not already on disk. E.g. after capturing 14:47–14:48, capturing that whole day fetches just the two gaps around that minute.
- **Files never overlap and never change** once written:
  - a file is written to a temporary name and renamed when complete, so a half-written file never appears;
  - no file covers time the source hasn't published yet (for Alpaca, the latest 15 minutes);
  - an existing file is replaced only when explicitly asked.
- **Time:** all stored data is in UTC. Time zones apply only to display and to how a requested range maps to UTC ([frontend/0003](../frontend/specs/0003-ui-workflow.md#time-display)).

### Replay

- A backtest's range can be anything from a minute up. v0.1 must handle at least a week.
- The replay reads every file its range overlaps, in time order, and trims to the exact range.
- **The engine never downloads data.** Capturing is a separate step. Before a session starts, the engine checks that its whole range is on disk. If it isn't, it refuses the session (`CommandRejected`, [0011](0011-events-and-commands.md)) and names the missing pieces.
- **Integrity:** the engine records the SHA-256 of each file a session reads, with the session's config (in its report, once reports exist). Files never change, so these hashes name the exact data a run used. There is no separate manifest.

### Reference data

- **Market calendars, instrument definitions and the stock trade-condition rules are committed**, unlike market data ([engine/core/0002](../engine/core/specs/0002-domain-model.md#calendars-and-the-trading-day), [engine/adapters/0001](../engine/adapters/specs/0001-market-data-adapters.md#which-stock-trades-count)). They are small and change rarely, and a backtest must read the same versions every time it runs.
- A session records the SHA-256 of each reference file it reads, as it does for capture files.
- It also records the version of the time-zone rules it used. They come from Nix's pinned copy, never the host's ([engine/0001](../engine/specs/0001-stack-and-conventions.md#libraries)).

### Derived data

- **No SQLite in v0.1.** The session builds candles in memory as it replays, and `QueryCandles` ([0005](0005-wire-protocol.md)) reads them from there.
- **Any later candle store is a cache:** safe to delete, and rebuilt from the captures. A rebuild replaces old entries rather than adding to them (see the old repo's crash below).

### Session data

- **v0.1 saves no sessions** ([0010](0010-sessions.md#v01)). To see a session again, run it again. Determinism gives the same result.
- **Later:** each session persists under `$DATA_DIR/sessions/<session-id>/`: config, status, report (backtests), and its **event log**. This lets sessions survive engine restarts.
- **Event log (later):** an append-only log of every `persist: yes` command and event ([0011](0011-events-and-commands.md)). It holds both of the session's streams (simulation and control), each in its own `seq` order. It is the session's record: reopening a finished session in the UI reads this log, and nothing is re-run. The final determinism hash is stored in the report. Leaning towards gzipped JSON lines, in the same Protobuf JSON as the wire. The format and an index by time and type are decided when persistence is built.
- **Session index (later):** the engine lists saved sessions by scanning `$DATA_DIR/sessions/`, until that is too slow.

### Default `DATA_DIR`

`~/.local/share/ai-trading-engine`, the standard Linux location for application data. It is outside the repo, so data can't end up in git. On WSL it is on the fast Linux filesystem, not `/mnt/c`. A command-line flag or environment variable overrides it ([0007](0007-configuration.md#engine-config)).

### Test fixtures

- **`testdata/`** at the repo root, laid out like `$DATA_DIR`, so a test just points `DATA_DIR` at it. The engine tests, the determinism regression and e2e share it ([0004](0004-build-and-test.md)).
- **Real data is allowed** in short slices (minutes to an hour, around 1 MB per file at most, since git keeps every file forever). Slices are stripped to a neutral trade format (time, price, quantity, side), with nothing that identifies the provider. A test replay adapter reads that format ([engine/adapters/0001](../engine/adapters/specs/0001-market-data-adapters.md)).
- **Small synthetic files** cover cases real data rarely hits on demand, such as a trade exactly at a limit price or a long stretch with no trades.
- Fixtures are plain `.jsonl`, so diffs are readable. `.gitignore` ignores only `*.jsonl.gz` ([0003](0003-environment.md#gitignore)).
- The capture scripts' own tests use trimmed API responses ([scripts/0002](../scripts/specs/0002-kraken-day-capture.md), [scripts/0003](../scripts/specs/0003-alpaca-day-capture.md)).

## Known issues to avoid (old repo)

- Re-running against an existing `backtest.db` with overlapping candle buckets crashed the engine (old issue #15).
- Data files and DBs ended up in the repo tree.

## Open questions

- [x] Default `DATA_DIR` location? **`~/.local/share/ai-trading-engine`** (2026-11-25).
- [x] Is SQLite kept for candle storage? **Not in v0.1. Any later store is a cache** (2026-11-25).
- [x] Parquet for large histories? **Later, if `.jsonl.gz` proves too slow for long ranges** (2026-11-25).
- [x] One file per UTC day, or arbitrary ranges? **Files cover exact UTC ranges within a day, so any range can be captured and replayed** (2026-11-25).
- [x] Checksums or a manifest per capture? **The engine records each file's SHA-256 with the session. No manifest** (2026-11-25).
- [x] Can real market data be committed for tests? **Yes, in short slices stripped to a neutral format** (2026-11-25).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Run outputs replaced by per-session persistence.
- 2026-11-21: Added the per-session event log as the session's record.
- 2026-11-23: Stored data and file names are UTC.
- 2026-11-23: The event log holds both of a session's streams (0011).
- 2026-11-25: Owner review. Captures cover exact UTC ranges within a day, so any range from a minute to weeks can be captured and replayed (at least a week in v0.1). Files are immutable and written atomically. The engine checks coverage and records file hashes. No SQLite in v0.1. v0.1 saves no sessions. Default `DATA_DIR`. Test fixtures in `testdata/`, including short slices of real data.
- 2026-11-25: Accepted by the owner.
- 2026-11-27: Market calendars and instrument definitions are committed reference data (engine/core/0002).
- 2026-11-29: The stock trade-condition rules are committed reference data too (engine/adapters/0001).
- 2026-11-29: A session records the version of the time-zone rules it used (engine/0001).
