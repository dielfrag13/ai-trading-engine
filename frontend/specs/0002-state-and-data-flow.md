# frontend/0002: State & Data Flow

- **Status:** Accepted
- **Scope:** `frontend/`
- **Related:** [specs/0005-wire-protocol](../../specs/0005-wire-protocol.md), [0001-stack-and-conventions](0001-stack-and-conventions.md), [engine/server/0001](../../engine/server/specs/0001-frontend-bridge.md)

## Summary

How the frontend connects to the engine, routes incoming messages into stores, and renders large, fast-moving data without freezing up.

## Design

Decided 2026-11-28.

### Connection

- **A singleton WebSocket client** plus a connection-lifecycle hook (carried over: `engineWS.ts`, `useEngineConnection`). It reconnects with backoff, then catches up ([specs/0005](../../specs/0005-wire-protocol.md#delivery)). The connection status is always shown ([specs/0009](../../specs/0009-observability.md)).
- **No gap detection on `seq`:** jumps in `seq` are normal on the wire, and nothing is lost within a connection. After a reconnect, the client sends the last `seq` it saw in each of a session's streams ([specs/0011](../../specs/0011-events-and-commands.md#simulation-and-control-streams)) and the engine catches it up. In v0.1 that is always a snapshot ([engine/server/0001](../../engine/server/specs/0001-frontend-bridge.md#snapshots)).

### Stores

- **Engine-owned state:** the frontend only mirrors state. All session state comes from the engine, so every window shows the same thing.
- **Session-scoped stores:** orders, candles, markers, events and account/positions are **keyed by `session_id`** ([specs/0010](../../specs/0010-sessions.md)), so tabs never mix data. A global store holds the session list and lifecycle, engine status and the open tabs.
- **A snapshot replaces, events update.** A snapshot replaces the session's stores. The events in [specs/0011](../../specs/0011-events-and-commands.md) then update them (e.g. the orders store from the order lifecycle events). Later, a finished session's event log is read through the same update code, so live and reopened sessions look identical.
- **No individual trades.** The browser receives trades only as candles ([specs/0005](../../specs/0005-wire-protocol.md#delivery)), so there is no store of trades.
- **Derived data:** none financial. P&L, cost basis, positions and equity are received from the engine already computed ([specs/0002](../../specs/0002-architecture.md)). The frontend only formats and converts for display (e.g. UTC to the display time zone).

### Commands

- **UI actions send commands.** The UI shows the action as pending until the resulting event (or `CommandRejected`) arrives, matched by `causation_id`. It never updates state optimistically.
- **A pending command is cleared when the session catches up** after a reconnect, since the snapshot shows what actually happened.

### Background tabs and hidden pages

- **Every open session tab stays subscribed**, selected or not, and so does a hidden page (another browser tab selected, the window minimized, the screen locked). Events keep updating the stores, so whatever is shown again is already current, as if it had never been hidden. Later, sounds can announce activity in the background ([0003](0003-ui-workflow.md#alerts-and-status)).
- **While the page is hidden, updates skip the per-frame batch.** Browsers pause animation frames on hidden pages, so the batches would pile up in memory. The stores are updated as messages arrive instead, and the chart is redrawn once when the page is shown.
- **Closing a session tab unsubscribes after 10 seconds** ([0003](0003-ui-workflow.md#session-tabs)), so a tab reopened within that time carries on without a catch-up.
- **If the page still falls behind, nothing stays missing:**
  - after `EventsDropped`, the chart re-fetches its visible range with `QueryCandles`;
  - a page the browser froze, or one the server disconnected because it stalled ([engine/server/0001](../../engine/server/specs/0001-frontend-bridge.md#slow-clients)), catches up from a snapshot when it's back. The chart then fetches its visible range's candles and markers.

### Rendering fast data

- **Store updates are batched once per animation frame** while the page is visible.
- **Markers are never dropped.** After v0.1, overlapping markers are grouped ([0001](0001-stack-and-conventions.md#charts)). v0.1 draws every marker ([0003](0003-ui-workflow.md#charts)). The old repo dropped markers and kept a store of individual trades, to make up for its chart's performance.
- **Zoom data loading:** when the visible range or resolution changes, the matching candles are fetched with `QueryCandles` ([specs/0005](../../specs/0005-wire-protocol.md)), cached per `(session, instrument, resolution, range)`. Live updates are merged into the cached series at the current resolution. Markers are fetched with `QueryMarkers` and cached per `(session, instrument, range)`.
- **Views:** defined in [0003-ui-workflow](0003-ui-workflow.md).

## Open questions

- [x] Background-tab policy: keep buffering vs unsubscribe and re-snapshot. **Stay subscribed, for background tabs and hidden pages alike. Closing a tab unsubscribes after 10 seconds** (2026-11-28, revised the same day during the 0003 review).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Stores keyed by session. Views moved to 0003.
- 2026-11-20: Added zoom data loading (candle fetching per resolution, caching).
- 2026-11-21: Stores built from 0011 events. Added gap detection, and commands handled without optimistic updates.
- 2026-11-23: The frontend computes nothing financial.
- 2026-11-23: Gaps are detected per stream (0011).
- 2026-11-23: `seq` gap detection replaced by resync after a reconnect (0005).
- 2026-11-28: Owner review. Hidden session tabs and hidden pages unsubscribe after a grace period. A snapshot replaces the stores and events update them. Pending commands clear on catch-up. Removed the store of individual trades and marker downsampling.
- 2026-11-28: Accepted by the owner.
- 2026-11-28: Background session tabs and hidden pages stay subscribed, replacing unsubscribe-when-hidden. Closing a tab unsubscribes after 10 seconds. After `EventsDropped` or a catch-up, the chart re-fetches candles and markers (`QueryMarkers`). Marker grouping comes after v0.1 (owner, during the frontend/0003 review).
