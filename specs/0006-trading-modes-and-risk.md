# 0006: Trading Modes & Risk Controls

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0001-overview](0001-overview.md), [0007-configuration](0007-configuration.md), [0010-sessions](0010-sessions.md), [0011-events-and-commands](0011-events-and-commands.md), [engine/brokers/specs/0001](../engine/brokers/specs/0001-brokers.md), [frontend/0003-ui-workflow](../frontend/specs/0003-ui-workflow.md)

## Summary

This spec defines the operating modes and the risk controls that apply in each. The core rule: one strategy codebase runs in every mode, and it must be impossible to trade with real money by accident. **The mode is a property of a session, not of the engine** ([0010](0010-sessions.md)). One engine may run backtests, paper sessions and live sessions at the same time.

## Goals

- Only the data source and the broker change between modes. Every other component, the strategy included, behaves the same in every mode and can't tell which one it's in ([0002](0002-architecture.md#design-rules), rule 9).
- Picking a real-money broker requires explicit, deliberate opt-in.
- Sessions act on their own in every market session, after hours and overnight included, with nobody watching.
- Risk checks sit between strategies and brokers, and strategies cannot bypass them.

## Design

Decided 2026-11-25.

### v0.1

v0.1 needs only the risk gate ([below](#risk-gate)), with no checks yet. It has no `watch`, `paper` or `live` sessions ([0001](0001-overview.md#milestones)). Everything else here is later work.

**This spec gets a dedicated review before live trading is built.** That review settles the items under [Deferred to the live-trading review](#deferred-to-the-live-trading-review) and anything else building it turns up.

### Modes

- **A mode is a choice of data source and broker**, made when the session is configured. The session kinds name the combinations: `backtest` (historical replay, simulated broker), `watch` (live data, no broker or strategy), `paper` (live data, simulated broker), `live` (live data, real broker) ([0010](0010-sessions.md#session-kinds)).
- **Nothing else changes.** The risk gate, portfolio, strategy and session runtime work the same in every mode. A rule in this spec applies to every session unless it names the data source or the broker.
- **The mode is always visible:** each session's mode is shown on its tab and in its logs. `live` gets an unmistakable treatment ([frontend/0003](../frontend/specs/0003-ui-workflow.md#session-tabs)).

### Trading around the clock

- **Every session runs around the clock** and trades in every market session its data source and broker allow: pre-market, regular hours, after-hours and overnight ([engine/core/0002](../engine/core/specs/0002-domain-model.md#market-sessions)). A backtest over those hours behaves the same way.
- **Orders say which market sessions they may fill in**, and strategies always know the current market session ([engine/core/0002](../engine/core/specs/0002-domain-model.md#market-sessions)). A strategy can then trade differently overnight.
- **The broker decides what it accepts in each market session.** The simulated broker follows the configured venue's rules, so a backtest can't fill an order the venue would reject at 2 AM ([brokers/0001](../engine/brokers/specs/0001-brokers.md)).
- **The engine is the stop-loss outside regular hours.** Some venues hold no stop orders then: Alpaca accepts only limit orders outside regular hours. Only the engine, watching prices, can act, which is why staying connected matters.
- **Recovery:** live data sources and real brokers reconnect on their own ([adapters/0001](../engine/adapters/specs/0001-market-data-adapters.md), [brokers/0001](../engine/brokers/specs/0001-brokers.md)). After reconnecting, a broker syncs with the venue before taking new orders. It also syncs on a schedule and on request, and a mismatch halts every session on that account. Where a venue can cancel orders automatically when the connection drops, the engine uses that.
- **With nobody watching**, the risk gate is the safety net, and important alerts reach the user's phone ([0009](0009-observability.md)).

### Picking a real-money broker

The gates are part of configuring the session: a session config that picks a broker trading real money is accepted only if it passes every gate. A venue's paper account trades no real money, so the gates don't apply to it. Each gate is required, and none has a default:

- real trading is enabled at engine startup by an explicit flag, which is off by default ([0007](0007-configuration.md#engine-config));
- the venue's credentials are present in environment variables ([0007](0007-configuration.md#secrets));
- the user types a confirmation in the UI for each session, such as the instrument name. Clicking OK is not enough;
- the session config sets the most capital the session may use. A live config without it is refused.

Headless mode can't use a real-money broker until a later decision allows it. After an engine restart, live-data sessions come back `stopped` and are never resumed automatically ([0010](0010-sessions.md#identity--persistence)).

### Stopping a session

Every session with a broker offers the same three ways to stop. The user chooses what happens to the session's open orders and positions, and the tab has a button for each option ([frontend/0003](../frontend/specs/0003-ui-workflow.md#session-tabs)). v0.1 has only plain **Stop**.

| Button | Open orders | Positions |
|---|---|---|
| **Stop** | Left working at the broker | Left open |
| **Stop and cancel orders** | Canceled | Left open |
| **Stop and close** | Canceled | Closed |

- **The strategy stops in every case.** Plain **Stop** leaves the account exactly as it was. That suits times when it's better for the user to choose how to close out, if at all. With a venue broker, whatever a stopped session leaves behind is then handled at the venue, since a stopped session never runs again ([0010](0010-sessions.md#lifecycle)).
- **Cancels and closing orders are user commands on the simulation stream**, like manual orders ([0011](0011-events-and-commands.md#user-commands)). They pass the risk gate and are recorded in the session's log. The session stops once they are done.

### Where limits live

- **Each session's limits are in its session config**, which is fixed once the session starts ([0007](0007-configuration.md#session-config)).
- **Account-wide limits are in the engine config.** They cap the total, such as gross exposure, across all sessions trading through the same broker account. Each simulated broker has its own account, so in practice they bind only sessions sharing a venue account.
- **A running session's limits can be tightened, never loosened**, by an explicit command. Loosening a limit means starting a new session.

### Sharing a broker account

- **At first, a broker account serves at most one session per instrument.** The venue reports one net position per instrument per account, so it can't tell two sessions' positions apart, and checking each session against the venue would break.
- **Later, several sessions share an account and know what each other is doing** (owner, 2026-11-25). See [0010](0010-sessions.md#possible-later-step-sessions-sharing-a-broker-account). Account-wide limits already cap their total.

### Risk gate

- **The single handler of `SubmitOrder`** ([0011](0011-events-and-commands.md)). Every order, from a strategy or a user, passes through it. It either emits `OrderSent` to the broker, or `RiskCheckFailed` followed by `OrderRejected{stage: risk}`. In v0.1 it has no checks yet and passes every order on with `OrderSent`, so the order path is already in its final shape.
- **It runs in every session kind, backtests included** (after v0.1). Its rejections and halts are simulation-stream messages, so they are covered by the determinism hash. A backtest then shows the rejections and halts the strategy would hit live.
- **Pre-trade checks:** max order size, max position per instrument, max gross exposure, price sanity band, order rate limit. Later, a max-spread check refuses orders while the bid–ask spread is too wide (it needs quote data).
- **Limits per market session:** any limit can be set tighter for a given market session, e.g. smaller orders and a narrower price band overnight. Thin markets are where bad fills happen.
- **Ongoing limits (circuit breakers):**
  - daily loss limit, which resets at the start of each [trading day](0001-overview.md#glossary). Where a trading day starts is decided in [engine/core/0002](../engine/core/specs/0002-domain-model.md);
  - max drawdown;
  - stale data (`StaleDataDetected`). How long without data counts as stale depends on the market session, so a quiet minute overnight isn't mistaken for a dead feed. When no market session is open, no data is expected, so nothing is stale. This works the same in backtests: a weekend gap in historical stock data is treated exactly like a live weekend.
- **Kill switch:** the `ActivateKillSwitch` command, from the UI, the CLI or the risk gate itself, for one session or the whole engine. It emits `KillSwitchActivated` and halts order flow until `ReleaseKillSwitch`.

### When a limit is crossed

Fixed rules, not a setting per limit:

| When | What happens | Events |
|---|---|---|
| A pre-trade check fails | Only that order is rejected | `RiskCheckFailed`, `OrderRejected{stage: risk}` |
| A daily loss, drawdown or stale-data limit is crossed | The session halts: it places no new orders and its open orders are canceled. Positions are left alone | `RiskLimitBreached`, `TradingHalted` |
| A sync with the broker finds that orders, positions or balances don't match ([brokers/0001](../engine/brokers/specs/0001-brokers.md#syncing-with-the-account)) | Every session trading through that account halts | `ReconciliationMismatch`, `TradingHalted` |
| An account-wide limit is crossed | Every session trading through that account halts | `RiskLimitBreached`, `TradingHalted` |
| The kill switch is activated | The same as a halt, for one session or every session | `KillSwitchActivated` |

Nothing ever closes positions automatically. Only the user does, for example with **Stop and close**.

### Deferred to the live-trading review

- **A process per real-money session.** The in-process session model can't contain a crash ([0010](0010-sessions.md#possible-later-step-a-process-per-session)). Leaning yes, so a crash elsewhere can't take down a session holding real positions. This is about where a session runs, not how its components behave.
- **Stops the user didn't choose.** What happens to a session's orders and positions when it fails or the engine shuts down. With a venue broker, nothing can act after a crash, so they stay at the venue.
- **Stop and close details:** how long it waits for the closing orders to fill, and what happens if one doesn't.
- **Reduce-only orders during a halt:** whether orders that only shrink a position may pass a halt or the kill switch, e.g. so **Stop and close** works on a halted session.
- **Resuming after a halt:** how a session halted by a breach resumes, if it can.
- **Headless real-money sessions:** whether, and when, headless mode may use a real-money broker.
- **Where the engine runs overnight.** Today it runs in WSL2 on the owner's PC, so Windows sleeping or installing updates would stop it, and outside regular hours the engine is the stop-loss. Options: keep the PC awake, or run the engine on an always-on machine from the Nix-built images ([0004](0004-build-and-test.md#containers)).
- **Reaching the UI and the kill switch from a phone**, over a private network such as Tailscale, never the open internet.
- **Real-time overnight stock data.** On Alpaca's free plan, live overnight trades arrive 15 minutes late and quotes are only indicative. Real-time overnight data needs a paid plan (Alpaca's docs, read 2026-11-25). Crypto on Kraken trades 24/7 and isn't affected.
- **Venue paper accounts** as one more broker choice, such as Alpaca's paper account on its real API ([brokers/0001](../engine/brokers/specs/0001-brokers.md)). They run the real broker code with no money at stake.
- **Checking that only the data source and broker differ:** record the live feed during paper and live sessions, replay it as a backtest, and compare the orders. Different orders from the same data mean some component knows its mode. This needs the engine to record its live feed in the capture format; today the engine only reads data ([0008](0008-data-management.md#replay)).

## Open questions

- [x] Is `live` enabled in v0.1, or offered in the UI but locked until a later milestone? **Neither. v0.1 has no `watch`, `paper` or `live` sessions** (2026-11-23, see 0001).
- [x] Which gates must a live session pass? **Picking a real-money broker requires the engine flag, credentials, a typed confirmation and a max-capital limit** (2026-11-25).
- [x] What happens to open live positions when a live session is stopped (leave them, flatten, or ask)? **The user picks: Stop, Stop and cancel orders, or Stop and close, with a button for each, on every session with a broker** (2026-11-25).
- [x] What happens when a limit is crossed? **Fixed rules: reject the order, or halt the session or every session on the account. Positions are never closed automatically** (2026-11-25).
- [x] Where risk configuration lives, and whether it can change at runtime. **Session limits in the session config, account-wide limits in the engine config. A running session's limits can only be tightened** (2026-11-25).
- [x] Can sessions act after hours and overnight? **Yes, in every market session the data source and broker allow, with nobody watching** (2026-11-25).
- [x] Does anything besides the data source and broker differ between modes? **No** (owner, 2026-11-25; [0002](0002-architecture.md#design-rules) rule 9).
- [x] Do risk checks run in backtests? **Yes, after v0.1, inside the determinism hash** (2026-11-25).
- [ ] Must `live` sessions run in their own process? Deferred to the live-trading review, leaning yes.

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: The mode is per session. Added the `watch` mode, live trading gates, engine-wide limits and the no-auto-resume rule.
- 2026-11-21: The risk gate is the single `SubmitOrder` handler. Limits, circuit breakers and the kill switch are expressed as 0011 commands and events.
- 2026-11-23: v0.1 has a pass-through risk gate and no live sessions.
- 2026-11-25: Owner review. Live gates add a typed confirmation and a required max-capital limit. Three stop options, each with its own button. Fixed rules for crossed limits, which never close positions automatically. Session limits live in the session config and can only be tightened while running. Risk checks run in backtests. The daily loss limit resets on the trading day. The remaining live details get a dedicated review before live trading is built.
- 2026-11-25: Only the data source and the broker differ between modes (0002 rule 9). The gates attach to picking a real-money broker. The stop options apply to every session with a broker. Engine-wide limits became account-wide limits.
- 2026-11-25: An account serves at most one session per instrument until sessions can share an account (later, 0010). Added venue paper accounts and the replay check to the live-trading review.
- 2026-11-25: Trading around the clock: sessions act in every market session, with nobody watching. Orders name the market sessions they may fill in. Limits can be tighter per market session. Brokers and data sources recover on their own, and a mismatch after reconnecting halts the session. The stale-data check knows when the market is closed. The engine's host, phone access, overnight data and the trading-day start join the live-trading review.
- 2026-11-25: Accepted by the owner.
- 2026-11-27: The trading-day start left the live-trading review: 8 PM New York time for every market (engine/core/0002).
- 2026-11-28: A mismatch found by any sync with the broker (on a schedule, after reconnecting or on request) halts every session on that account (engine/brokers/0001).
