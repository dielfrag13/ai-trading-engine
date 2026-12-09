# frontend/0003: UI Workflow

- **Status:** Accepted
- **Scope:** `frontend/`
- **Related:** [specs/0010-sessions](../../specs/0010-sessions.md), [0002-state-and-data-flow](0002-state-and-data-flow.md), [specs/0006-trading-modes-and-risk](../../specs/0006-trading-modes-and-risk.md)

## Summary

The frontend is the main way to control the engine. A user opens it in a browser, picks what to do from a landing view, and works with sessions in a tabbed display: one tab per session.

## Goals

- Everything a user needs to create, run, watch and review sessions is available in the browser.
- Several sessions are visible and switchable on one page.
- Every connected browser window shows the same state (the engine owns all state).

## Design

Decided 2026-11-28.

### v0.1 scope

v0.1 ([specs/0001](../../specs/0001-overview.md#milestones)) needs only:

- **Landing view:** **New backtest** only.
- **Backtest form:**
  - pick an instrument;
  - pick a time range from the data on disk. The form lists the stretches of data captured for the instrument (`ListDatasets`, [specs/0005](../../specs/0005-wire-protocol.md#v01)). Picking one fills in its start and end, which can then be narrowed. The engine replays exactly that range, from a minute up to at least a week ([specs/0008](../../specs/0008-data-management.md#replay));
  - pick the strategy;
  - adjust the simulated broker's latency and commission if wanted (both default to 0);
  - then start. One session at a time.
- **Run again:** when a backtest finishes or is stopped, **Run again** reopens the form with the same settings. Latency or commission can be adjusted and the strategy re-run straight away. The new run replaces the old one. Comparing runs side by side needs several sessions, which comes later.
- **Session view:** the running backtest, with play/pause, the speed selector, Stop and a **progress bar**. The bar shows how far the simulated time is through the range, and the current simulated time is shown next to it. The simulated time comes from the snapshot, then from each event's time, so the bar needs no events of its own.
- **After a reload, or in a new window,** the frontend lists the sessions (`ListSessions`, [specs/0005](../../specs/0005-wire-protocol.md#v01)) and shows the running one.
- **Price chart:** see the v0.1 scope under [Charts](#charts).
- **Times:** shown in US Eastern ([Time display](#time-display)).
- **Connection status and error boundary** ([specs/0009](../../specs/0009-observability.md#v01)): see [Alerts and status](#alerts-and-status).

Everything else in this spec is later work.

### Landing view

Shown when no session tab is active. It offers:

- **New backtest:** opens the backtest creation form.
- **View live data:** choose `watch` (market data only), `paper` (live data, simulated trading) or `live` (real trading, gated, see below).
- **Session history:** a list of saved sessions (from [0010](../../specs/0010-sessions.md)), which can be reopened as tabs.

### Session tabs

- One tab per open session. The tab label shows the name, kind and status (running / finished / stopped / failed).
- **The mode is always visible.** `paper` and `live` tabs are clearly distinguished, and `live` gets an unmistakable treatment.
- **Every open tab stays subscribed**, selected or not, so switching to it shows it already up to date ([0002](0002-state-and-data-flow.md#background-tabs-and-hidden-pages)).
- **Closing a tab never stops its session.** Stopping is always an explicit button:
  - tabs are per window ([Multiple windows](#multiple-windows)), so closing one must not stop a session another window is showing;
  - for a session with a broker, closing a tab can't say which of the three stops below was meant.

  The session can be reopened from the session history.
- **A closed tab stays subscribed for 10 seconds.** A hotkey reopens the last closed tab, and within those 10 seconds it carries on without a catch-up. The key is chosen when this is built, since browsers reserve `Ctrl+Shift+T` for themselves.
- **Open tabs are remembered across a reload**, separately for each window.
- **A tab's layout is fixed.**
- Each tab has explicit **Stop** (and **Pause**, if supported) controls. A session with a broker has three stop buttons: **Stop**, **Stop and cancel orders** and **Stop and close** ([specs/0006](../../specs/0006-trading-modes-and-risk.md#stopping-a-session)). v0.1 has only **Stop**.
- **Backtest playback controls:** play/pause and a playback speed selector (`max` and presets such as `1×`, `10×`, `60×`, `600×`, `3600×`; see [engine/backtest/0001](../../engine/backtest/specs/0001-backtest-methodology.md)), changeable while the backtest runs, plus the progress bar.

### Charts

These rules apply to **every** time-series chart in the app (price, P&L, equity curve, etc.). They are built on one shared chart component, so behavior is consistent.

**v0.1 scope.** v0.1 needs only the price chart:

- a line of the viewed instrument's price (the close of each candle), covering every market session: pre-market, regular, after-hours and overnight ([engine/core/0002](../../engine/core/specs/0002-domain-model.md));
- markers for strategy and broker events: signals, orders submitted, fills and cancellations. Order-submitted and fill markers are both shown, so the broker's latency is visible. (Rejections can't happen in v0.1: the broker accepts everything and the risk gate has no checks.)
  - **Every marker is drawn.** When zoomed out they can overlap, and zooming in separates them. Grouping them comes later.
- zoom and pan, which the chart library has built in ([0001](0001-stack-and-conventions.md#charts));
- **resolution that follows zoom**, in a simple form, so ranges up to a week stay readable:
  - the candle size is the finest from a fixed set (1 s, 5 s, 15 s, 1 min, 5 min, 15 min, 1 h) that gives at most one candle per pixel of the visible range;
  - when zooming or panning stops, the chart fetches that window at that size with `QueryCandles` ([specs/0005](../../specs/0005-wire-protocol.md#v01)). The engine merges its 1-second candles into the requested size;
  - markers stay at their exact time and price. When zoomed out, a marker can sit slightly off the line, because the line shows each candle's close. Zooming in lines them up.
- **the chart is always complete**, as if nothing had been missed ([0002](0002-state-and-data-flow.md#background-tabs-and-hidden-pages)):
  - if the server merged candles because the browser fell behind (`EventsDropped`), the chart re-fetches its visible range;
  - after a catch-up, it fetches the visible range's candles and markers (`QueryCandles`, `QueryMarkers`).

Everything else in this section is later work: candlesticks, a high–low band behind the line (so markers always sit inside it), preset ranges, follow mode, round-trip lines, risk and annotation markers, marker hover details and causal-chain highlighting, marker grouping, indicator overlays, the equity curve, and extended-hours shading.

- **Preset ranges (Robinhood-style):** a row of buttons: `1H`, `1D`, `1W`, `1M`, `3M`, `1Y`, `ALL`.
  - Live sessions: relative to now.
  - Backtests: relative to the current simulated time, or to the range's end once finished. `ALL` = the backtest's whole range.
  - Buttons that don't apply (a range longer than the available data) are disabled.
  - A preset's candle size comes from the same rule as free zoom, so presets have no sizes of their own.
- **Free zoom and pan:** scroll-wheel / pinch to zoom around the cursor, drag to pan, double-click (or a reset button) to go back to the active preset.
- **Resolution follows zoom:** the v0.1 rule (at most one candle per pixel), with larger candle sizes added once ranges go beyond a week, e.g. 4 h, 1 day and 1 week. It uses resolution-aware candle queries ([specs/0005](../../specs/0005-wire-protocol.md)). The chart never tries to draw more points than it has pixels.
- **Zoom state is per window**, like open tabs, and isn't remembered across a reload.
- **Follow mode:** while a session is running, the chart follows the latest data until the user zooms or pans away. A "jump to live" control brings it back.
- **Trade indicators:** price charts show markers for the session's activity, each drawn from an event in [specs/0011](../../specs/0011-events-and-commands.md) at its `event_time` and price:

  | Marker | From event | Default |
  |---|---|---|
  | Signal (buy / sell / flat intent) | `SignalGenerated` | on |
  | Order submitted (shown apart from its fill, so latency is visible) | `OrderSubmitted` | on |
  | Buy fill / sell fill (green ▲ / red ▼; partial fills visually distinct) | `Fill` | on |
  | Rejected (stage shown: risk / broker / venue) | `OrderRejected` | on |
  | Canceled / expired | `OrderCanceled` / `OrderExpired` | off |
  | Round trip: entry → exit line, colored by realized P&L | `PositionOpened` + `PositionClosed` | on |
  | Risk: breach, trading halted, kill switch | `RiskLimitBreached`, `TradingHalted`, `KillSwitchActivated` | on |
  | Strategy annotation | `Annotation` | on |

  - Hovering a marker shows its details (side, qty, price, client order ID, fees, the rejection reason or risk limit). It also **highlights the whole causal chain**: signal → order → fills → position, using `correlation_id`.
  - Toggles to show or hide each marker type (carried over from the old repo's buy/sell toggles).
  - Manual orders (if allowed, see open questions) are marked as manual.
  - Markers stay correct and readable at every zoom level. When they are dense, they are grouped into one marker with a count, and they split apart as the user zooms in. The old repo dropped every Nth marker instead, which hid trades.
  - They appear live as a session runs and are restored from the session's event log for finished sessions.
- **Indicator overlays:** series the strategy publishes with `IndicatorUpdated` (e.g. its SMA) are drawn as lines on the price chart or in a sub-pane, with toggles for each.
- **Equity curve:** from `EquitySnapshot`, with drawdown shading. It follows the same zoom rules.
- **Extended hours (stocks):** the extended-hours and overnight periods are shaded, using the market calendar ([engine/core/0002](../../engine/core/specs/0002-domain-model.md#calendars-and-the-trading-day)).

### Time display

- Every time shown in the UI (chart axes, tooltips, tables, toasts) uses one display time zone. The default is US Eastern Time (`America/New_York`), to match US market hours. It follows daylight saving time: EST in winter, EDT in summer.
- The display time zone will become a user setting ([specs/0007](../../specs/0007-configuration.md)). Until then it is fixed to the default.
- **Times are entered in the display time zone too**, e.g. a backtest's start and end. The session config stores the UTC times they resolve to ([specs/0007](../../specs/0007-configuration.md#session-config)).
- This is display only. The engine, the wire protocol and the event log stay in UTC microseconds ([specs/0005](../../specs/0005-wire-protocol.md)).

### Alerts and status

- **The connection to the engine is always shown** (v0.1, [0002](0002-state-and-data-flow.md#connection)): connecting, connected, or disconnected and retrying. If the engine refuses the connection, e.g. because the protocol versions differ ([specs/0005](../../specs/0005-wire-protocol.md#transport-and-encoding)), its error is shown.
- **An error boundary** (v0.1, carried over) catches a crash in the UI and shows the error's message and stack trace instead of a blank page. It also logs the error to the browser console. It wraps the whole app, outside the UI kit's provider, so it still shows if the UI kit itself fails.
- `Notification` events appear as toasts, with severity shown by color. A toast for a background session names the session and links to its tab.
- Risk and connectivity states (`TradingHalted`, `KillSwitchActivated`, `FeedDisconnected`, `StaleDataDetected`) show as a persistent banner on the affected tab until cleared, not just as a toast.
- **Sounds (later):** optional sounds for fills and other chosen events, set per event type, so activity is noticed while the user is looking elsewhere. They play for background tabs and hidden pages too, since those stay subscribed. Browsers block sound until the user has clicked or typed on the page, so after a reload, sounds start with the first click.

### Backtest creation form (later)

The fields come from the session config ([0007](../../specs/0007-configuration.md#session-config)): the strategy's parameters (built from its parameter schema, [engine/strategies/0001](../../engine/strategies/specs/0001-strategy-interface.md#parameters)), instruments, the time range, the broker and fill model, fees and risk limits. The engine validates the config (`ValidateSessionConfig`) before the session starts.

### Live session creation (later)

Venue, instruments and strategy (paper/live). Real trading requires the gates in [0006](../../specs/0006-trading-modes-and-risk.md): this UI asks for a typed confirmation and the session's max capital, and refuses if the engine does not have live trading enabled.

### Session tab contents

- **v0.1:** the backtest's controls, progress bar and price chart ([v0.1 scope](#v01-scope)).
- **Later, by kind:**
  - **backtest:** also orders and positions, then the report once finished ([engine/backtest/0001](../../engine/backtest/specs/0001-backtest-methodology.md#reports-after-v01));
  - **watch:** the chart;
  - **paper/live:** the chart, orders, positions, account, risk status, the kill switch, and a **Sync now** button ([engine/brokers/0001](../../engine/brokers/specs/0001-brokers.md#syncing-with-the-account)). A gap in the data after a feed reconnects (`DataGapDetected`, [engine/adapters/0001](../../engine/adapters/specs/0001-market-data-adapters.md#live-feeds-later)) is marked on the chart.
  - A stock's tab shows the current market session.

### Multiple windows

All windows connected to the engine see the same sessions and the same state. Opening and closing tabs is *per window* (it is a view concern), while session state (running, stopped) is shared.

## Open questions

- [x] Is a session's tab layout fixed, or can the user arrange panels? **Fixed** (2026-11-28).
- [x] Should the hide-vs-stop setting be global or per session? **Neither: closing a tab never stops a session, so there is no setting. A closed tab stays subscribed for 10 seconds, and a hotkey reopens it** (2026-11-28).
- [x] Should the set of open tabs per window be remembered across browser reloads? **Yes, per window** (2026-11-28).
- [x] Final preset range list and the resolution chosen for each. **`1H`, `1D`, `1W`, `1M`, `3M`, `1Y`, `ALL`. Each preset's candle size comes from the free-zoom rule** (2026-11-28).
- [x] Is a chart's zoom state per window, or shared across windows like session state? **Per window, not remembered across a reload** (2026-11-28).
- [x] Should stock charts mark the extended-hours and overnight periods (e.g. shading), and should a stock's tab show the current market session? **Yes to both, later, from the market calendar** (2026-11-28).
- [x] **Manual orders:** Robinhood-style buy/sell buttons on paper/live tabs? **Later**, through the same risk gate as strategy orders (2026-11-23, [specs/0011](../../specs/0011-events-and-commands.md#user-commands)).

## Changelog

- 2026-11-20: Created.
- 2026-11-20: Added backtest playback controls and chart zoom (presets, free zoom/pan, resolution that follows zoom, follow mode).
- 2026-11-20: Added trade indicators (buy/sell markers, tooltips, toggles, grouping when zoomed out).
- 2026-11-21: Marker types mapped to 0011 events, with causal-chain highlighting. Added indicator overlays, the equity curve, the downsampled indicator, toasts and banners.
- 2026-11-23: Added the v0.1 chart scope (a price line with strategy and broker markers, covering every trading session) and time display (US Eastern by default).
- 2026-11-23: Added the overall v0.1 scope (New backtest form, one session, playback controls). Order-submitted markers are on by default.
- 2026-11-23: Added "Run again" with adjustable latency and commission (default 0). Days follow the display time zone.
- 2026-11-23: Renamed "trading session" to "market session", to avoid a clash with engine sessions (glossary in specs/0001).
- 2026-11-23: Manual orders are later work (0011).
- 2026-11-23: Times are UTC microseconds (0005).
- 2026-11-25: The backtest form takes a time range (a start and an end, or a whole day), up to at least a week in v0.1.
- 2026-11-25: A simple form of resolution that follows zoom is in v0.1, so a week stays readable. Dropped the stale note that presets alone would do for v0.1.
- 2026-11-25: Every session with a broker has three stop buttons (v0.1 has only Stop). Live session creation asks for a typed confirmation and max capital (specs/0006).
- 2026-11-28: Owner review. The backtest form picks its range from the data on disk, replacing the whole-day shortcut and the definition of a day. A progress bar in v0.1. The chart is always complete: it re-fetches after `EventsDropped`, and fetches candles and markers (`QueryMarkers`) after a catch-up. Every marker is drawn in v0.1. Open tabs stay subscribed. Closing a tab never stops a session, and a closed tab stays subscribed for 10 seconds. Fixed tab layout, open tabs remembered per window, zoom per window, presets sized by the zoom rule, larger candle sizes later. Later: extended-hours shading, sounds, Sync now and data gaps on paper/live tabs. Replaced the downsampled indicator, and turned the TODO sections into later work.
- 2026-11-29: `ListSessions` finds the running session after a reload or in a new window (0005).
- 2026-11-29: Accepted by the owner.
- 2026-11-30: The v0.1 scope lists the connection status and the error boundary that specs/0009 already put in v0.1, described under Alerts and status (owner, during #7).
