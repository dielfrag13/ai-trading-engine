# engine/server/0001: Frontend Bridge

- **Status:** Accepted
- **Scope:** `engine/server/`
- **Related:** [specs/0005-wire-protocol](../../../specs/0005-wire-protocol.md), [specs/0010-sessions](../../../specs/0010-sessions.md), [specs/0011-events-and-commands](../../../specs/0011-events-and-commands.md), [core/0001-event-bus](../../core/specs/0001-event-bus.md)

## Summary

The engine-side server that relays session events to connected clients and answers their queries. It implements the contract in [0005](../../../specs/0005-wire-protocol.md).

A **client** is one connection to the engine's WebSocket: in practice, one browser tab or window running the frontend. A page showing several session tabs is still one client. Scripts, or a phone reaching the UI, could later be clients too. Headless mode isn't one: it runs inside the engine process.

## Design

Decided 2026-11-28.

### Routing

- **Talks to the session manager, never to a session's bus directly** ([specs/0010](../../../specs/0010-sessions.md)). It receives each session's outgoing events from its channel and tags them with `session_id` on the wire.
- **Session control RPCs** (create / list / start / pause / stop / delete / validate) are passed to the session manager. **Data queries** (candles, orders, positions, viewport, report) are routed to the named session.
- **Multiple clients, all seeing the same state.** Each client has its own subscriptions to session streams ([specs/0005](../../../specs/0005-wire-protocol.md)). Lifecycle events go to every client.
- **Commands from clients** are stamped with `source: user:<client>` before being passed on, so every user action is audited. The server emits engine-level `ClientConnected`/`ClientDisconnected` and relays `Notification`s.
- **Frontend bundle:** in the built variant, the server also serves the production frontend bundle (`vite build` output) over HTTP on the same port as the WebSocket ([specs/0002](../../../specs/0002-architecture.md)). In development, the Vite dev server serves the frontend instead.

### Threads

- **The server runs on its own network thread** and never blocks a session. It encodes and sends the events each session's channel hands it.
- **A data query goes into the named session's inbox.** The session's thread answers it between two messages, outside the bus and the determinism hash ([core/0001](../../core/specs/0001-event-bus.md#threads-and-inputs)). Nothing reads a session's data from another thread.

### Slow clients

- **Each client has a bounded outgoing queue.** A slow client never slows down a session or any other client.
- **What may be dropped follows the stream tiers** ([specs/0011](../../../specs/0011-events-and-commands.md)). The server sends only event types whose tier isn't `none`.
  - `lossy` events are merged when a client falls behind, e.g. only the latest version of each forming candle is kept. The client is told with `EventsDropped`.
  - `lossless` events are never dropped. If a client's backlog of them passes a limit, the client has probably stalled, so the server **disconnects it**. The client reconnects and catches up from a snapshot. Memory stays bounded without ever dropping a lossless event.

### Snapshots

- **When:** a client gets a snapshot when it subscribes to a session, and when it reconnects, e.g. after a browser refresh. This replaces the old repo's 5-second startup wait.
- **Built by the session itself, between two messages**, and tagged with the last `seq` of each stream. Events after that `seq` follow without a gap.
- **Contents:** the session's status and config, the current simulated time, the playback speed, open orders, and later positions.
- **Chart data isn't in the snapshot.** The client asks for the candles and order markers of the range it shows, through the existing queries ([specs/0005](../../../specs/0005-wire-protocol.md#messages)).
- **v0.1 always catches up with a snapshot.** Resending only the missed messages ([specs/0005](../../../specs/0005-wire-protocol.md#delivery)) comes later.

### Security

- **Localhost only.** The default address is `localhost:8080` (carried over). The engine refuses any address beyond localhost until authentication exists. Reaching the UI from a phone, e.g. over Tailscale, belongs to the live-trading review ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#deferred-to-the-live-trading-review)).
- **`Origin` and `Host` are checked on every connection.** Browsers let any website open a WebSocket to `localhost`, so without this check any page the user has open could connect to the engine and send commands. Only the engine's own pages and the Vite dev server are allowed.

The WebSocket/HTTP library is chosen in [engine/0001](../../specs/0001-stack-and-conventions.md).

## Open questions

- [x] Snapshot-on-connect semantics. **Built by the session between two messages and tagged with the last `seq`. Status, config, time, speed and open orders. Chart data comes from queries** (2026-11-28).
- [x] Does the server also serve the built frontend bundle? **Yes, in the built variant** (2026-11-23, [specs/0002](../../../specs/0002-architecture.md)).
- [x] Backpressure per client: one slow browser must not slow sessions or other clients. **A bounded queue per client. `lossy` events are merged, and a client stalled on `lossless` events is disconnected and catches up from a snapshot** (2026-11-28).
- [x] Does the server run on its own thread? **Yes, a network thread. Queries are answered by the session's own thread** (2026-11-28).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Session-aware routing, per-client subscriptions, all clients in sync.
- 2026-11-21: Stream tiers, `EventsDropped`, auditing of user commands.
- 2026-11-23: Serves the production frontend bundle in the built variant.
- 2026-11-28: Owner review. Defined a client. Its own network thread, with queries answered by the session's thread. A bounded queue per client: `lossy` events are merged, and a client stalled on `lossless` events is disconnected and resyncs. Snapshots are built by the session and tagged with the last `seq`. v0.1 always resyncs with a snapshot. Localhost only, with `Origin` and `Host` checks.
- 2026-11-28: Accepted by the owner.
