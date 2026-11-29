# engine/brokers/0001: Brokers

- **Status:** Accepted
- **Scope:** `engine/brokers/`
- **Related:** [core/0002-domain-model](../../core/specs/0002-domain-model.md), [specs/0006-trading-modes-and-risk](../../../specs/0006-trading-modes-and-risk.md), [specs/0011-events-and-commands](../../../specs/0011-events-and-commands.md), [specs/0010-sessions](../../../specs/0010-sessions.md), [backtest/0001](../../backtest/specs/0001-backtest-methodology.md)

## Summary

The `IBroker` interface and its implementations: taking the orders that passed risk, canceling them, and reporting what happened (acceptances, fills, cancels) and the account's state as events. Position and P&L accounting belongs to `engine/portfolio/` ([specs/0002](../../../specs/0002-architecture.md)), and the session assigns client order IDs ([core/0002](../../core/specs/0002-domain-model.md#identifiers)).

## Design

Decided 2026-11-28.

### Interface

- **Receives** orders that passed risk (`OrderSent`), and handles `CancelOrder`. Later: `ModifyOrder` and `SyncAccount`.
- **Events it emits** ([specs/0011](../../../specs/0011-events-and-commands.md)): `OrderAccepted` (with the venue order ID), `OrderRejected{stage: broker|venue}`, `Fill`, `OrderPartiallyFilled`/`OrderFilled`, `OrderCanceled`, `CommandRejected` (e.g. cancel too late), `AccountUpdated`. Later: `AccountSnapshot`, `ReconciliationCompleted`/`ReconciliationMismatch`, `OrderExpired`, `OrderTriggered`, `OrderModified`, `OrderStateUnknown`, `FillCorrected`/`FillBusted`, venue connectivity events.
- **No direct queries.** Components learn the account's state only from events. To ask for it, they send `SyncAccount` on the bus. The broker fetches the account on its own connection thread, and the answer arrives later as an `AccountSnapshot` event, through the session's inbox. Nothing waits on a call, and both the request and the answer are in the event log.
- **Rules:** it follows the order state machine in [core/0002](../../core/specs/0002-domain-model.md#order-state-machine), and `OrderAccepted` precedes any `Fill`.

### IDs

- **The broker numbers fills with a session counter** (fill 1, 2, 3, ...) in every implementation, as [AGENTS.md](../../../AGENTS.md) requires.
- **The venue's own order and fill IDs are kept alongside**, for syncing with the venue and for debugging ([core/0002](../../core/specs/0002-domain-model.md#identifiers)).
- The simulated broker generates its "venue" IDs with counters too.

### Syncing with the account

- **The venue's account is the source of truth.** A broker syncs with it:
  - on a schedule, at an interval set in the config that stays within the venue's rate limits;
  - after every reconnect, before taking new orders;
  - when asked, by a `SyncAccount` command from a strategy or the user. The UI has a **Sync now** button.
- **Each sync publishes an `AccountSnapshot`:** cash, positions and open orders, as the broker reports them. The broker checks the open orders against it, and the portfolio checks positions and balances. The result is `ReconciliationCompleted` or `ReconciliationMismatch` ([specs/0011](../../../specs/0011-events-and-commands.md)).
- **A mismatch halts the session** ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#when-a-limit-is-crossed)), and the UI shows the broker's numbers next to the engine's. A bug in the engine's events is caught at the next sync and can't drift on silently. Adopting the broker's numbers and resuming is part of the live-trading review ("resuming after a halt", [specs/0006](../../../specs/0006-trading-modes-and-risk.md#deferred-to-the-live-trading-review)).
- **Starting state:** the portfolio starts from the broker's first `AccountSnapshot`, published when the session starts: cash, positions and open orders. A venue broker reports the real account, which may not be empty. The simulated broker reports the starting state the session config gives. Either way, the portfolio code is the same ([specs/0002](../../../specs/0002-architecture.md#design-rules), rule 9).
- **Shared accounts** (later, [specs/0010](../../../specs/0010-sessions.md#possible-later-step-sessions-sharing-a-broker-account)): the sync runs once per account, outside the sessions, and its snapshot reaches every session using the account. A mismatch halts all of them.
- **Backtests run the same check.** The simulated broker keeps its own ledger of cash, positions and orders, as a venue does, and syncs on event time, so the hash still holds. This also tests the portfolio's bookkeeping in every backtest.
- **Reconnecting:** a venue broker reconnects on its own and syncs before taking new orders. Where the venue can cancel orders automatically when the connection drops, the broker uses that. (The old repo had `test_balance_sync.sh`.)

### Venue rules

- **Market sessions:** each broker declares which market sessions ([core/0002](../../core/specs/0002-domain-model.md)) it supports, per asset class or instrument, matching the brokerage it represents. It also declares any extra rules outside regular hours (for example, brokerages that accept only limit orders then). An order the broker can't take in the current session is rejected with `OrderRejected{stage: broker}`. This is later work: in v0.1 the simulated broker trades in every session.
  - **Example, Alpaca** (from its docs, read 2026-11-25). Hours in ET: pre-market 4:00–9:30, regular 9:30–16:00, after-hours 16:00–20:00, and overnight 20:00–4:00 from Sunday night to Friday morning, following the NYSE holiday calendar. Outside regular hours it accepts only limit orders, with time in force `day` or `gtc` and the `extended_hours` flag set. Bracket orders aren't allowed then, and trailing stops don't trigger.
- **Actions the venue takes on its own** are part of a broker's declared rules too, such as Alpaca canceling unfilled day orders at 8 PM ET. The simulated broker applies the configured venue's actions the same way, so backtests and paper runs see what the venue would do.
- **Short selling** (after v0.1, with order rejections): the simulated broker has a short-selling setting in the session config, so a backtest behaves like the brokerage being practiced for. When it's off, a sell larger than the position is rejected with `OrderRejected{stage: broker}`. v0.1 accepts every order, shorts included.
  - **Kraken** spot trading can't short. Shorting needs margin, which is open to eligible US retail clients on Kraken Pro (Kraken's help pages, read 2026-11-27).
  - **Alpaca** needs a margin account with at least $2,000 of equity to short. A hard-to-borrow stock also needs Alpaca's approval to borrow the shares first (Alpaca's docs, read 2026-11-27).
  - Margin itself (borrowing costs, margin calls, liquidation) is out of scope until it's wanted.
- **Fees:** each venue's fee model is part of its rules:
  - maker and taker rates as a percentage of the trade's value, plus any fixed charge per order or per unit;
  - charged in the fee's currency, and always rounded explicitly ([core/0002](../../core/specs/0002-domain-model.md#prices-quantities-and-money));
  - where rates depend on trading volume, the account's current tier is a config value, not worked out from trading history.

  The simulated broker uses the configured venue's fee model, so a backtest pays what the venue would charge. v0.1 has a flat commission instead, defaulting to 0 ([backtest/0001](../../backtest/specs/0001-backtest-methodology.md)).
- **Situations backtests otherwise never see** (later): the simulated broker can produce, on demand, what real brokers do:
  - rejections, e.g. insufficient buying power, a halted instrument, or an instrument that can't trade in the current market session;
  - cancels by the venue;
  - lost confirmations (`OrderStateUnknown`);
  - partial fills.

  They are switched on in the session config and driven by a seed, so runs stay deterministic. The code that handles them is then tested before it meets real money.

### Implementations

- `SimulatedBroker`: used in backtest and paper modes. The fill model is defined in backtest/0001. Its supported sessions come from the session config ([specs/0007](../../../specs/0007-configuration.md)), so a backtest can follow a real brokerage's rules.
  - **v0.1:** limit orders only. It accepts every order, fills it by the v0.1 fill model in backtest/0001 (configurable latency and commission), and always cancels an open order successfully.
- `NullBroker`: accepts orders and never fills them, for tests.
- Venue brokers: Kraken first, others later (e.g. Alpaca for stocks, since it is already the stock data source, and Interactive Brokers). They come after the live-trading review ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#deferred-to-the-live-trading-review)).
- Venue paper accounts: a venue broker pointed at the venue's paper environment, such as Alpaca's paper account. It runs the real broker code with no money at stake ([specs/0006](../../../specs/0006-trading-modes-and-risk.md#deferred-to-the-live-trading-review)).

## Open questions

- [x] Does the broker or a separate portfolio component own position/P&L accounting? **A separate component, `engine/portfolio/`. Brokers only report fills** (2026-11-23, [specs/0002](../../../specs/0002-architecture.md)).
- [x] `SimulatedBroker`'s default sessions: all of them, or regular hours only? **The configured venue's sessions. With no venue configured, every session, as in v0.1** (2026-11-25).
- [x] Are account and position queries allowed, or is all state learned from events? **Events only. `SyncAccount` asks, `AccountSnapshot` answers, and the broker also syncs on a schedule and after reconnecting** (2026-11-28).
- [x] Who assigns fill IDs? **The broker, with a session counter. The venue's IDs are kept alongside** (2026-11-28).
- [x] Can backtests mimic a brokerage's shorting rules? **Yes, with a short-selling setting on the simulated broker, after v0.1** (2026-11-28).
- [ ] Do Alpaca and Kraken accept one order that flips a position (e.g. long 5, sell 8)? If a venue rejects it, that's one of its rules, and the simulated broker copies it. The engine's records of a flip don't change either way ([core/0002](../../core/specs/0002-domain-model.md#fills-positions-and-accounts)).
  - **Kraken** (help pages, read 2026-11-27): a margin position can be flipped with one larger opposing order, but "only available on Kraken Classic", not Kraken Pro, where US retail margin is offered. A long and a short margin position can't be open at the same time.
  - **Alpaca:** its docs don't say. Check with the paper account when the Alpaca broker is built.

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-21: Commands handled and events emitted, per specs/0011. Order ID rule updated (client ID at submit, venue ID at accept).
- 2026-11-23: Brokers decide which trading sessions they trade in. Kraken is the first venue broker.
- 2026-11-23: Defined `SimulatedBroker`'s v0.1 behavior.
- 2026-11-23: Alpaca named as a later stock broker.
- 2026-11-23: Renamed "trading session" to "market session", to avoid a clash with engine sessions (glossary in specs/0001).
- 2026-11-23: Portfolio accounting moved to `engine/portfolio/`. Brokers only report fills.
- 2026-11-25: Added actions the venue takes on its own, on-demand broker situations for the simulated broker, the starting state, and venue paper accounts (specs/0006 review).
- 2026-11-25: Alpaca's rules outside regular hours as an example. Venue brokers reconnect on their own and check against the venue before trading again. The simulated broker defaults to the configured venue's sessions (specs/0006).
- 2026-11-27: Open question: do venues accept one order that flips a position (core/0002 review).
- 2026-11-28: Owner review. State comes only from events: `SyncAccount` asks and `AccountSnapshot` answers. Brokers sync with the venue on a schedule, after reconnecting and on request, and the check also runs in backtests. Fill IDs are session counters, with the venue's IDs alongside. A short-selling setting on the simulated broker, after v0.1. Fee models per venue. Kraken's and Alpaca's shorting and flip rules from their docs.
- 2026-11-28: Accepted by the owner.
