# engine/core/0001: Event Bus

- **Status:** Accepted
- **Scope:** `engine/core/`
- **Related:** [specs/0002-architecture](../../../specs/0002-architecture.md), [specs/0010-sessions](../../../specs/0010-sessions.md), [specs/0011-events-and-commands](../../../specs/0011-events-and-commands.md), [specs/0005-wire-protocol](../../../specs/0005-wire-protocol.md), [0002-domain-model](0002-domain-model.md)

## Summary

The publish/subscribe hub that a session's components communicate through. It replaces the old repo's bus, which used string topic names, held payloads as `std::any` and called every handler inside `publish`. The new bus carries typed messages and delivers them from a queue.

## Goals

- **One bus instance per session** ([specs/0010](../../../specs/0010-sessions.md)). There is no global bus and no session tagging on events. A bus is owned by its session and runs on that session's thread.
- A handler for the wrong event type is a compile error, not a runtime `std::any_cast` failure.
- Event delivery order is deterministic, which backtests depend on.
- No allocation per event on the hot path, if possible.

## Design

Decided 2026-11-27.

### Scope

- **Simulation stream only:** the bus carries the session's simulation stream ([specs/0011](../../../specs/0011-events-and-commands.md#simulation-and-control-streams)). Lifecycle and pacing messages (the control stream) are handled by the session manager and session clock, outside the bus.
- **Message types:** the catalog in [specs/0011](../../../specs/0011-events-and-commands.md). The old repo's topics (`ProviderTick`, `OrderPlaced`, `OrderFilled`, `OrderRejected`, `PositionUpdated`) map onto it.

### Messages

- **Plain C++ structs**, using the domain types for prices, quantities and time ([0002](0002-domain-model.md)). Protobuf's generated classes are not used on the bus: they allocate memory for every message and hold prices as text.
- **One closed list:** a `std::variant` of every simulation-stream message type, commands and events alike.
- **Conversion to Protobuf happens only at the edges:** the bridge to the session's channel (for the wire and the event log), and the hash's canonical encoding ([specs/0005](../../../specs/0005-wire-protocol.md#messages)).
- **Each message type is defined twice**, once in the schema and once as a struct. A round-trip test for each type catches the two drifting apart. If the catalog grows large, the structs are generated from the schema instead.

### Dispatch

- **A queue, handled one message at a time.** Publishing adds a message to the back of the session's queue. The bus delivers each message to every subscriber before starting the next one. A handler that publishes never causes delivery in the middle of another.
  - The old bus delivered a published message on the spot. If a handler published, the new message reached everyone before the remaining subscribers had seen the first one, so some components saw an effect before its cause.
- **`seq` order is delivery order**, and the order the hash and the event log see. The cause of each message is the one being handled when it was published.
- **Subscribers of a type are called in the order they registered.** Hash-map order never decides delivery ([AGENTS.md](../../../AGENTS.md)).
- **A handler that throws fails the session** ([specs/0010](../../../specs/0010-sessions.md#isolation-model-decided-one-bus-per-session-in-one-process)), naming the message and the handler. The bus never skips a handler and carries on, which would leave components disagreeing about what happened.

### Subscriptions, commands and taps

- **Events:** `subscribe<OrderAccepted>(handler)`. Any number of subscribers.
- **Commands:** `handle<SubmitOrder>(handler)` registers the single handler. A second handler for the same command fails session setup. A command sent with no handler is a wiring bug and fails the session.
- **Commands and events can't be mixed up:** `subscribe` accepts only event types and `handle` only command types. Either one given a type outside the list is a compile error.
- **Taps** see every message, commands included, in `seq` order: the determinism hash, the event-log writer ([specs/0008](../../../specs/0008-data-management.md)) and the bridge to the session's channel ([specs/0010](../../../specs/0010-sessions.md)). They only watch and never publish.
- **The wiring is fixed before the session starts.** Every subscription, handler and tap is registered during setup, in a fixed order, and then the bus is locked. Nothing subscribes or unsubscribes while the session runs. This keeps delivery order, the session config and the hash simple (owner, 2026-11-27).
  - Changing a running session's wiring, e.g. swapping its strategy mid-day, may be reconsidered after v0.1 if use shows a need ([specs/0007](../../../specs/0007-configuration.md#session-config)). The queue already gives a safe moment for such a change: between two messages.

### Envelope

- **Each component gets a publishing handle tied to its `source` name**, so it can't publish as another component.
- **The bus fills in the envelope** ([specs/0011](../../../specs/0011-events-and-commands.md#envelope)): `seq`, `event_time` from the session clock, `processing_time`, and `causation_id` and `correlation_id` from the message being handled. Publishers don't fill these in.
- **Determinism hash:** the hash tap updates the session's running hash with every simulation message ([specs/0011](../../../specs/0011-events-and-commands.md#determinism-hash)).

### Threads and inputs

- **Inbox:** live data feeds and broker connections run on their own threads, and drop messages into a thread-safe inbox for each session. The session's thread moves the next inbox message onto the bus only when the queue is empty, and numbers it then.
- **Backtests:** the replay runs on the session's thread and is read the same way. Its next message is taken only when the queue is empty, merged with any due timers in event-time order. A timer due at the same time as a data message fires first.

### Performance

No allocation per message on the hot path, if possible: the queue reuses its storage, and the handler lists are plain vectors fixed at setup.

## Open questions

- [x] Synchronous vs queued dispatch. **Queued, one message at a time** (2026-11-27).
- [x] Variant vs per-type channels. **One `std::variant` and one queue** (2026-11-27).
- [x] One bus for commands and events, or a separate command dispatcher? **One bus** (2026-11-27).
- [x] Can subscriptions change while a session runs? **No. The wiring is fixed at setup, and may be reconsidered after v0.1** (2026-11-27).
- [x] Protobuf classes or plain structs on the bus? **Plain structs, converted at the edges** (2026-11-27).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: One bus per session (from specs/0010).
- 2026-11-21: Commands vs events, envelope stamping, the determinism hash and the persistence tap (from specs/0011).
- 2026-11-23: The bus carries only the simulation stream (0011).
- 2026-11-27: Owner review. A queue handled one message at a time, one `std::variant` of plain structs, commands on the same bus with a single handler each, taps, wiring fixed at setup, publishing handles tied to their source, an inbox for other threads, timers before data at the same time, and a throwing handler fails the session.
- 2026-11-27: Accepted by the owner.
