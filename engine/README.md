# engine

The C++ trading and backtesting engine. See [`specs/0002-architecture.md`](../specs/0002-architecture.md) for how it fits into the repo and what each folder may and may not do, and [`specs/`](specs/) for engine-wide specs.

| Folder | Purpose | Specs |
|---|---|---|
| [`core/`](core/) | Event bus, message envelope, domain types, instrument registry, clock | [`core/specs/`](core/specs/) |
| `sessions/` | Session runtime and session manager | not yet ([specs/0010](../specs/0010-sessions.md)) |
| [`adapters/`](adapters/) | Market data adapters (`IMarketData`) | [`adapters/specs/`](adapters/specs/) |
| [`strategies/`](strategies/) | Trading logic (`IStrategy`) | [`strategies/specs/`](strategies/specs/) |
| `risk/` | Risk gate | not yet ([specs/0006](../specs/0006-trading-modes-and-risk.md)) |
| [`brokers/`](brokers/) | Order execution (`IBroker`), including the simulated broker | [`brokers/specs/`](brokers/specs/) |
| `portfolio/` | Positions, P&L, equity (after v0.1) | not yet |
| [`backtest/`](backtest/) | Replay clock, playback pacing, end of run, reports | [`backtest/specs/`](backtest/specs/) |
| [`server/`](server/) | Frontend bridge (WebSocket / RPC) | [`server/specs/`](server/specs/) |
| [`plugins/`](plugins/) | Registry of strategies, brokers and adapters | [`plugins/specs/`](plugins/specs/) |
| [`app/`](app/) | Executable entry point(s) | n/a |

No code yet. Implementation starts once the relevant specs are `Accepted`.
