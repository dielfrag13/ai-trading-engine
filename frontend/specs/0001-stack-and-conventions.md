# frontend/0001: Stack & Conventions

- **Status:** Accepted
- **Scope:** `frontend/`
- **Related:** [specs/0003-environment](../../specs/0003-environment.md), [specs/0004-build-and-test](../../specs/0004-build-and-test.md)

## Summary

The framework, libraries and conventions for the frontend. Node and package manager versions are pinned in [0003](../../specs/0003-environment.md).

## Design

Decided 2026-11-28.

- **Framework:** React 19 + TypeScript + Vite (carried over), using the standard Vite package. The old repo had swapped it for an experimental build (`rolldown-vite`).
- **Package manager:** pnpm, with `pnpm-lock.yaml` committed (decided in [0003](../../specs/0003-environment.md)).
- **State:** Zustand (carried over, [0002](0002-state-and-data-flow.md)).
- **UI kit: Chakra UI v3** (carried over; the old repo was already on v3). It covers session tabs, dialogs (e.g. the typed confirmation for live trading), toasts for `Notification`s, forms and tables.
- **Charts:** TradingView `lightweight-charts` for all time-series charts. See [Charts](#charts) below.
- **Routing:** none in v0.1, which is one page: the backtest form and the session view ([0003](0003-ui-workflow.md#v01-scope)). react-router (carried over) comes when saved sessions need their own links.
- **Tests:** Vitest + Testing Library (unit), Playwright (e2e).

### Conventions

- **Time:** every conversion goes through one module, using date-fns (carried over) and its time-zone add-on. Times are shown in the display time zone ([0003](0003-ui-workflow.md#time-display)), never the browser's own. A date picker returns times in the browser's zone, which may not be the display zone, so that module reinterprets them.
- **Prices and quantities stay decimal strings** ([specs/0005](../../specs/0005-wire-protocol.md#numbers-and-time)). Text shows them exactly as received. They become JavaScript numbers only for drawing on the chart, where the rounding can't be seen. The frontend computes nothing financial ([0002](0002-state-and-data-flow.md)).
- **Wire types** are only ever generated from the schema ([specs/0005](../../specs/0005-wire-protocol.md)), never hand-written.
- **TypeScript** in strict mode. **ESLint** (typescript-eslint and the React hooks rules) and **Prettier** (carried over).
- **Folders:** `api/`, `hooks/`, `store/`, `components/` (carried over).
- **WebSocket:** the browser's own. The old `isomorphic-ws` package, needed only outside a browser, is dropped.

### Charts

**Decision (2026-11-23): TradingView [`lightweight-charts`](https://github.com/tradingview/lightweight-charts) v5** for every time-series chart: price, indicators, P&L and equity. It was at 5.3.0 when this was written, and `pnpm-lock.yaml` pins the exact version.

**Why.** Lessons from the old repo, which used Recharts:

- Recharts draws SVG, so every point and every marker is a DOM node that React has to reconcile. This was a suspected cause of the UI falling behind during fast backtests (old repo issue #3).
- It has no zoom or pan, so the old repo wrote them by hand (`useChartZoom`).
- When markers got dense, the old repo dropped every Nth one, which hides trades (old repo issue #6).
- It only ever drew a line of close prices, never real candlesticks.

`lightweight-charts` draws on a canvas and is built for financial time series. Natively, it has:

- candlestick, bar, line, area, baseline and histogram series;
- mouse-wheel zoom, drag pan and pinch zoom;
- an API to read, set and watch the visible time range;
- `series.update()` for appending live bars;
- multiple panes, and a markers plugin;
- a plugin API (primitives and custom series) for drawing anything else on the canvas.

**How each chart requirement from [0003](0003-ui-workflow.md) is met:**

| Requirement | Provided by |
|---|---|
| Candles, lines, equity curve | Library: built-in series types |
| Preset ranges (`1H` … `ALL`) | Library: setting the visible time range. Our code: computing each range from the session's current time and the data's extent |
| Free zoom, pan, pinch | Library, built in |
| Resolution follows zoom | Our code: when the visible range changes (debounced), pick the resolution that keeps the bar count below the chart's pixel width, fetch with `QueryCandles` ([0002](0002-state-and-data-flow.md)), and replace the series data |
| Follow mode, "jump to live" | Our code: stop following when the user zooms or pans away from the latest bar, and scroll back on "jump to live" |
| Live updates | Library: `series.update()`, called from the once-per-frame batch ([0002](0002-state-and-data-flow.md)) |
| Simple markers: signal, fill, rejection, risk, annotation | Library: markers plugin (circle, square, arrow up/down, with text, size and color). Partial fills get a different size or shape |
| Marker hover details and causal-chain highlighting | Our code. The docs describe no hover events for built-in markers, and the crosshair callback gives only a time and a pixel point. Either hit-test markers ourselves from the crosshair position, or draw markers with a series primitive and use its hit testing. Prototype both before choosing |
| Marker grouping when zoomed out | Our code: group markers that fall in the same pixel column, regrouped when the visible range changes. Each group is drawn as one badge with a count (a primitive) |
| Round-trip lines (entry → exit, colored by P&L) | Our code: a series primitive |
| Indicator overlays | Library: line series on the price pane or in their own pane |
| Drawdown shading for the equity curve | Our code: a drawdown series in its own pane, or a primitive |
| Complete after dropped events | Our code: after `EventsDropped`, re-fetch the visible range ([0002](0002-state-and-data-flow.md#background-tabs-and-hidden-pages)) |

**Rules:**

- **One chart module.** Only `src/components/chart/` imports `lightweight-charts`. The rest of the app uses our chart component and passes it data and marker settings. This keeps the 0003 behavior identical on every chart, and the library can be replaced in one place.
- **Create the chart once, then update it imperatively.** Use `update` for live bars, and `setData` only when the resolution or range changes. A React re-render never recreates the chart.
- **Convert time inside the chart module.** The wire uses UTC microseconds ([specs/0005](../../specs/0005-wire-protocol.md#numbers-and-time)). The library takes UNIX seconds and documents nothing finer, so the smallest chart resolution is 1 second, which is enough for now.
- **Time zones are our job.** The library doesn't support time zones. Its docs recommend shifting each timestamp into the display time zone ([0003](0003-ui-workflow.md#time-display)) before passing it in. When the clocks go back for daylight saving, an hour of shifted times repeats. The library needs times in ascending order, so the chart module must drop or merge those points (the docs' guidance).
- **Keep logic out of the drawing code.** Resolution choice, marker grouping and mapping events to markers are pure functions with Vitest tests. The drawing itself is checked in the running app with Playwright ([AGENTS.md](../../AGENTS.md) rule 7), because jsdom can't render a canvas.
- **Credit TradingView.** The library's Apache-2.0 license requires it. Keep the built-in attribution logo on (`layout.attributionLogo`, on by default). The library's docs say this meets the requirement.

**Charts that aren't time series**, such as a histogram of trade P&L in a report, are later work and not part of v0.1. `lightweight-charts` doesn't draw them. When we get there, start with small hand-written SVG components, and move to Apache ECharts (canvas-based, every chart type) if those aren't enough.

v0.1 needs only a price line and markers ([0003](0003-ui-workflow.md#charts)). The library's built-in line series and markers plugin cover that, so v0.1 needs no primitives.

## Open questions

- [x] UI kit. **Chakra UI v3, carried over** (2026-11-28).
- [x] Routing and pages? **One page in v0.1, no router** (2026-11-28).
- [x] Charting library? **`lightweight-charts`** for time-series charts (2026-11-23).
- [x] Report charts that aren't time series: hand-written SVG first, or ECharts from the start? **Later work, not part of v0.1** (2026-11-23).
- [x] Do we need chart resolutions below 1 second? **Not for now.** 1 second is the minimum, to be revisited if needed (2026-11-23).
- [x] Time zone for axes and tooltips? **US Eastern (`America/New_York`) by default, configurable later** (2026-11-23, [0003](0003-ui-workflow.md#time-display)).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Native zoom/pan is now a requirement for the charting library.
- 2026-11-22: The package manager is pnpm.
- 2026-11-23: Chose `lightweight-charts` for time-series charts. Added the Charts section: the reasons, how each 0003 chart requirement is met, and rules for the chart module.
- 2026-11-23: v0.1 needs only the built-in line series and markers. Report charts are later work. 1 second is the minimum resolution. Added time zone handling.
- 2026-11-23: The wire uses microseconds (0005).
- 2026-11-28: Owner review. Kept React 19, TypeScript, standard Vite, Zustand and Chakra UI v3. No router in v0.1. Conventions for time zones, decimal strings, generated types, linting and folders.
- 2026-11-28: Accepted by the owner.
- 2026-11-28: The chart re-fetches after `EventsDropped`, replacing the downsampled indicator (frontend/0003).
