# 0005: Wire Protocol & Event Schema

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0002-architecture](0002-architecture.md), [engine/server/specs/0001](../engine/server/specs/0001-frontend-bridge.md), [frontend/specs/0002](../frontend/specs/0002-state-and-data-flow.md)

## Summary

This spec defines the contract between the engine and its clients (the frontend, and possibly scripts): transport, encoding, message types, and the single schema both sides are generated from.

## Goals

- One source of truth for every message type, with C++ and TypeScript types generated from it.
- Server-pushed events plus a request/response (RPC) channel.
- Breaking changes are visible through a version number.

## Design

Decided 2026-11-23.

### v0.1

v0.1 ([0001](0001-overview.md#milestones)) needs only:

- **Commands:** `CreateSession`, `StartSession`, `PauseSession`, `ResumeSession`, `StopSession` and `SetPlaybackSpeed`.
- **Queries:** `ListSessions` (to find the running session after a reload or in a new window), `ListStrategies`, `ListDatasets` (which instruments and time ranges have data, for the backtest form), `QueryCandles` and `QueryMarkers`.
- **Subscriptions:** `Subscribe` to the one running session.
- **Pushed events:** the v0.1 events in the [0011 catalog](0011-events-and-commands.md#catalog) whose stream tier isn't `none`.

Everything else in this spec is later work.

### Transport and encoding

- **Transport: WebSocket** (carried over). One connection carries both pushed events and request/response queries.
- **Schema: Protobuf.** The `.proto` files in `schema/` ([0002](0002-architecture.md)) are the single source of truth. `protoc` generates the C++ types, and protobuf-es (`@bufbuild/protoc-gen-es`) generates the TypeScript types. Protobuf and the `buf` CLI come from nixpkgs, and protobuf-es from pnpm. All three were checked as current on 2026-11-23.
- **Encoding: JSON in v0.1**, using Protobuf's standard JSON mapping. It is readable in browser devtools and in the Playwright checks of WebSocket traffic ([AGENTS.md](../AGENTS.md)). Protobuf's binary encoding can replace it later, without changing the schema, if replay throughput needs it.
- **Cost:** the Protobuf C++ library is a large dependency (it pulls in abseil). That is accepted in exchange for generated C++ types, which JSON Schema tooling doesn't produce well.
- **Versioning:** one protocol version number. The client sends it when it connects, and on a mismatch the engine refuses the connection with a clear error. In the built variant the engine serves the frontend itself ([0002](0002-architecture.md)), so the two always match there.

### Messages

- **Message classes on the wire:**
  - *client → engine:* commands ([specs/0011](0011-events-and-commands.md)) and queries;
  - *engine → client:* events, query responses and command acknowledgements.

  A command is acknowledged as received. Its *outcome* arrives as events (e.g. `SessionStatusChanged` or `CommandRejected`), linked by `causation_id`.
- **Envelope:** the 0011 envelope (`seq`, `stream`, `type`, `event_time`, `processing_time`, `causation_id`, `correlation_id`, `source`), plus `session_id`. `session_id` is present on every session-scoped message and absent on engine-level ones. `seq` is per session and per stream (simulation or control, [0011](0011-events-and-commands.md#simulation-and-control-streams)), so a reconnecting client can say where it left off in each stream ([Delivery](#delivery)).
- **Canonical encoding for the determinism hash:** a fixed byte encoding of each simulation-stream message ([0011](0011-events-and-commands.md#determinism-hash)), defined with the schema. It must not depend on quirks of the wire encoding, such as JSON key order or number formatting.
- **Which events are sent:** decided by each event type's stream tier in 0011. `lossless` types are never dropped. `lossy` types may be downsampled or batched per client, and the server then sends `EventsDropped`.
- **Session control RPCs** ([0010](0010-sessions.md)): `CreateSession(config)`, `ListSessions`, `GetSession`, `StartSession`, `PauseSession`, `ResumeSession`, `SetPlaybackSpeed(speed)` (backtests only), `StopSession`, `DeleteSession`, `ValidateSessionConfig`, plus catalog queries the UI forms need (`ListStrategies` with parameter schemas, `ListDatasets`, `ListVenues`).
- **Subscriptions:** clients subscribe to one session's event stream at a time or to several (`Subscribe(session_id)` / `Unsubscribe`), and always receive engine-level session lifecycle events (created, status changed), so every window stays in sync.
- **Pushed events:** every 0011 event type with a stream tier other than `none`.
- **RPC** (from the old repo, now scoped to a session): `QueryCandles`, `QueryMarkers`, `QueryOrders`, `QueryPositions`, `QueryDefaultViewport`, plus `GetReport` for finished backtests.
- **Zoom support:** `QueryCandles(session_id, instrument, start, end, resolution)` returns candles at the requested resolution, so the frontend can fetch the right level of detail for each zoom level ([frontend/0003](../frontend/specs/0003-ui-workflow.md)). `QueryMarkers(session_id, instrument, start, end)` returns the events behind the chart's markers in a time range ([frontend/0003](../frontend/specs/0003-ui-workflow.md#charts)), e.g. signals, orders submitted, fills and cancels, so a client that catches up gets them back. The engine (or its candle store, [0008](0008-data-management.md)) aggregates candles at multiple resolutions.

### Delivery

- **Backpressure:** handled per client by the stream tiers above. A slow client never slows down a session. A client that stalls with too many `lossless` events waiting is disconnected, and catches up from a snapshot when it reconnects ([engine/server/0001](../engine/server/specs/0001-frontend-bridge.md#slow-clients)).
- **Nothing is lost silently.** Within a connection, a WebSocket delivers every message, in order. The server's deliberate drops of `lossy` events are announced with `EventsDropped`.
- **A jump in `seq` is normal**, not a sign of loss: `none`-tier messages are never sent, trades go out only as candles, and `lossy` events may be downsampled. Clients don't treat jumps as gaps.
- **Resync after a reconnect:** the client sends the last `seq` it saw in each of the session's streams. The engine either resends what the client missed or sends a fresh snapshot of the session. v0.1 always sends a snapshot ([engine/server/0001](../engine/server/specs/0001-frontend-bridge.md#snapshots)).

### Numbers and time

- **Prices and quantities: decimal strings**, e.g. `"64123.5"`. They must cross the wire without losing precision ([engine/core/0002](../engine/core/specs/0002-domain-model.md)). JSON numbers become JavaScript doubles, which are exact only up to about 9×10¹⁵. Scaled integers would pass that: 10 billion tokens at 8 decimal places is 10¹⁸. Strings stay exact and readable, and the frontend only formats them ([0002](0002-architecture.md)).
- **Timestamps: integer microseconds since the Unix epoch, in UTC**, in the engine, on the wire and in the event log. The sources are finer than milliseconds (Alpaca gives nanoseconds, Kraken fractions of a millisecond), and latency settings can go below 1 ms. Microseconds fit exactly in a JavaScript number until about the year 2255. Nanoseconds don't.

## Open questions

- [x] Transport? **WebSocket** (2026-11-23).
- [x] Encoding choice? **JSON in v0.1, using Protobuf's JSON mapping. Binary later if needed** (2026-11-23).
- [x] Which codegen tool to use? **Protobuf: `protoc` for C++, protobuf-es for TypeScript** (2026-11-23).
- [x] Prices and quantities on the wire? **Decimal strings** (2026-11-23).
- [x] Timestamp unit? **Microseconds** (2026-11-23).
- [x] How clients detect missed messages? **They don't use `seq` jumps. They resync after a reconnect** (2026-11-23).
- [x] Does the frontend compute P&L locally (as before), or does the engine push P&L it has already computed? **The engine pushes it.** The frontend computes nothing financial (2026-11-23, [0002](0002-architecture.md)).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Added session IDs on messages, session control RPCs and per-session subscriptions.
- 2026-11-20: Added pause/resume and playback-speed RPCs, and resolution-aware candle queries for zoom.
- 2026-11-21: Message classes and envelope aligned with specs/0011. Pushed events and backpressure now follow 0011's stream tiers.
- 2026-11-23: Prices and quantities cross the wire without losing precision.
- 2026-11-23: The schema lives in `schema/`. The engine pushes P&L already computed.
- 2026-11-23: `seq` is per stream (simulation or control, 0011), and gaps are detected per stream. Added the canonical encoding the determinism hash uses.
- 2026-11-23: Owner review. WebSocket, a Protobuf schema with JSON on the wire in v0.1, decimal strings for prices and quantities, microsecond timestamps, a protocol version checked on connect (replacing the per-message `version`), and resync after a reconnect instead of `seq` gap detection. Added the v0.1 subset.
- 2026-11-23: Accepted by the owner.
- 2026-11-28: A stalled client is disconnected and resyncs. v0.1 always resyncs with a snapshot (engine/server/0001).
- 2026-11-28: Added `QueryMarkers`, in v0.1. `ListDatasets` returns time ranges, not days (owner, during the frontend/0003 review).
- 2026-11-29: `ListSessions` is in v0.1, so a reloaded page or a new window finds the running session (frontend/0003).
