# 0009: Observability

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0005-wire-protocol](0005-wire-protocol.md), [0006-trading-modes-and-risk](0006-trading-modes-and-risk.md), [0011-events-and-commands](0011-events-and-commands.md), [engine/specs/0001](../engine/specs/0001-stack-and-conventions.md)

## Summary

This spec covers logging, metrics and diagnostics across the engine, frontend and scripts: what gets recorded, in what format, where it goes, and how it's surfaced.

## Goals

- Structured logs that are searchable. Every session-scoped log line carries its session ID ([0010](0010-sessions.md)), and each session's logs can be viewed in its tab.
- Logging is cheap enough not to distort backtest performance.
- Important engine events (mode, errors, risk breaches) are visible in the frontend.
- Important alerts reach the user away from the browser, so a session acting after hours or overnight can be followed with nobody watching ([0006](0006-trading-modes-and-risk.md#trading-around-the-clock)).

## Design

Decided 2026-11-26.

### v0.1

- The engine logs to the console and to a file ([below](#format-and-destinations)). Every session-scoped line carries its session ID and the `seq` of the message being handled.
- The frontend shows the connection status and has an error boundary, which catches a crash in the UI and shows the error instead of a blank page (carried over).
- Scripts log with Python's standard `logging`, to stderr.

Everything else here is later work, including per-session log files (v0.1 saves no sessions, [0008](0008-data-management.md#session-data)), metrics and phone alerts.

### Engine logging

- **Library: spdlog.** It writes on a background thread, so logging doesn't slow backtests down.
- **A logger per engine folder** (`core`, `brokers`, `risk`, ...), each with a level that can be changed while the engine runs. This replaces the old repo's compile-time `ENG_DEBUG` macros.
- **The most detailed level (trace) is compiled out of release builds**, so it costs nothing there.
- **Timestamps are UTC** (ISO 8601 with `Z`). An option to write them in the display time zone (US Eastern by default) may be added later.
- **Logs use wall-clock time.** They are outside the determinism hash, and nothing inside a session reads them, so the engine-clock rule ([0011](0011-events-and-commands.md)) doesn't apply to them.
- **Logs vs events:** events ([0011](0011-events-and-commands.md)) are the record of *what happened*, and logs explain *why*, for debugging. Don't log what an event already records. Log lines include the `seq` of the message being handled, so a log can be lined up with the event log.
- **Secrets are never logged** ([0007](0007-configuration.md#secrets)).

### Format and destinations

- **Console (stderr):** human-readable lines.
- **File:** JSON lines at `$DATA_DIR/logs/engine.jsonl`, one object per line (time, level, logger, session ID, `seq`, message, extra fields). A new file starts at a size limit, and the last few are kept.
- **Per session** (later, with saved sessions): a log under `$DATA_DIR/sessions/<id>/` ([0010](0010-sessions.md#identity--persistence)). A session's log lines also stream to its tab.
- Logs are never committed ([AGENTS.md](../AGENTS.md)).

### Metrics (later)

- **Shown in the app only**, on an engine-health panel: event throughput, bus queue depth, tick-to-order latency, and backtest speed (events per second).
- An export to a monitoring tool (e.g. Prometheus) only if the engine moves to an always-on machine ([0006](0006-trading-modes-and-risk.md#deferred-to-the-live-trading-review)).

### Alerts

- **In the browser:** `Notification` events (severity + message, optionally tied to a session) are shown as toasts. After `EventsDropped`, the chart re-fetches what it shows, so it ends up complete ([frontend/0003](../frontend/specs/0003-ui-workflow.md#charts)).
- **On the phone (later): Pushover**, behind a small notifier interface so others (e.g. ntfy) can be added. Chosen for its one-time price and its emergency priority, which repeats an alert until it is acknowledged (checked 2026-11-25). The app token and user key come from environment variables ([0007](0007-configuration.md#secrets)).
  - **What reaches the phone, and how loudly:**
    - halts, the kill switch, a mismatch with the venue, and session failures repeat until acknowledged;
    - a data feed or broker disconnect is sent only if it lasts longer than a set time;
    - fills are sent as normal alerts, and can be turned off.
  - **Repeated alerts are merged**, so a connection that keeps dropping doesn't flood the phone.
  - **Messages pass through Pushover's servers**, so they leave out anything that identifies the account.
  - **The phone only receives.** It can't send commands. Reaching the UI and the kill switch from a phone is a separate question ([0006](0006-trading-modes-and-risk.md#deferred-to-the-live-trading-review)).
  - **Tests use a fake notifier**, with no network calls.
- **Audit trail:** every command, including user actions tagged `source: user:<client>`, is persisted ([0011](0011-events-and-commands.md)).
- **Health events:** `StaleDataDetected`, feed connection events, and later `ResourceWarning`.

## Open questions

- [x] Logging library. **spdlog** (2026-11-26).
- [x] Do we want metrics export (Prometheus etc.) or just in-app stats? **In-app only. An export only if the engine moves to an always-on machine** (2026-11-26).
- [x] How do alerts reach the phone? **Pushover, behind a notifier interface** (2026-11-26).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Logs are scoped by session ID, with per-session log files.
- 2026-11-21: Logs vs events, notifications, the audit trail and health events.
- 2026-11-23: Log timestamps are UTC.
- 2026-11-25: Important alerts also reach the user's phone (owner, during the 0006 review).
- 2026-11-26: Owner review. The v0.1 scope. spdlog with a runtime level per engine folder. Console lines plus a JSON-lines file under `$DATA_DIR/logs/`. Logs may use wall-clock time. Metrics in the app only. Pushover for phone alerts, with loudness by alert type.
- 2026-11-26: Accepted by the owner.
- 2026-11-28: After `EventsDropped`, the chart re-fetches instead of showing a downsampled indicator (frontend/0003).
