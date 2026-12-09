# scripts/0001: Stack & Conventions

- **Status:** Accepted
- **Scope:** `scripts/`
- **Related:** [specs/0003-environment](../../specs/0003-environment.md), [specs/0004-build-and-test](../../specs/0004-build-and-test.md), [specs/0008-data-management](../../specs/0008-data-management.md)

## Summary

The language, packaging and conventions for the helper scripts. For now these are the market data captures, two repo checks that CI runs, and a view of the open issues for planning parallel work. Later tools include a runner for parameter sweeps.

## Design

Decided 2026-11-29.

### Language and packaging

- **Python** (carried over). The interpreter comes from the Nix dev shell, pinned through `flake.lock` ([specs/0003](../../specs/0003-environment.md)). The project's minimum Python version (`requires-python`) matches it: 3.13.
- **One Python project in `scripts/`**, with its own `pyproject.toml` and `uv.lock`, managed with uv ([specs/0003](../../specs/0003-environment.md#where-dependencies-come-from)). The frontend has its own `package.json` the same way.
- **One package (`trading_scripts`), with each tool as a command**, e.g. `uv run kraken-capture ...`. Tests live in `scripts/tests/`.
- **Shared code is written once.** The two captures share their inputs, day rules and output layout ([0003](0003-alpaca-day-capture.md)). So the time-range parsing, the `DATA_DIR` file layout and safe file writing ([specs/0008](../../specs/0008-data-management.md#captured-market-data)) live in one shared module.

### Libraries

| Need | Library | Notes |
|---|---|---|
| Command line | argparse | Built into Python, so no CLI library is needed |
| HTTP | httpx | It times out by default. requests, which the old repo used, waits forever unless a timeout is set, so a stuck connection would hang a capture. Tests replay recorded responses through httpx's built-in mock transport |
| Lint and format | ruff | Its default rules, plus import sorting (`I`), likely-bug checks (`B`) and modern-syntax checks (`UP`) |
| Type checking | mypy, in strict mode | Installed through uv and pinned in `uv.lock`, so CI needs nothing else. VS Code shows its errors through the Mypy extension ([specs/0003](../../specs/0003-environment.md#editor-integration)). pyright was the alternative: faster, and what VS Code uses for its own hints, but it runs on Node, so it couldn't come from uv |
| Tests | pytest | [specs/0004](../../specs/0004-build-and-test.md#test) |

### Conventions

- **Every tool has `--help`.**
- **Data:** a tool writes only under `DATA_DIR` ([specs/0008](../../specs/0008-data-management.md)).
- **Secrets:** from environment variables only ([specs/0007](../../specs/0007-configuration.md#secrets)).
- **Numbers:** prices, quantities and times are kept as text or `Decimal`, never as floats, as in the engine ([engine/core/0002](../../engine/core/specs/0002-domain-model.md#prices-quantities-and-money)). The old Kraken capture read `time` through a float.
- **Time:** inputs are given in a chosen time zone (default US Eastern) and converted to UTC ([0002](0002-kraken-day-capture.md)). Files and their data stay in UTC.
- **Output:** logs and progress go to stderr, through Python's standard `logging`. A failure exits with a non-zero code.
- **External APIs:** a tool stays within the provider's rate limits ([AGENTS.md](../../AGENTS.md#trading-specific-rules)).
- **Tests:** every tool's logic is tested with pytest against recorded fixtures, with no network access ([specs/0004](../../specs/0004-build-and-test.md#test)). All checks run through uv ([specs/0004](../../specs/0004-build-and-test.md#scripts)).

### Scripts

| Script | From the old repo | Spec |
|---|---|---|
| Kraken capture | Rewritten from `kraken_day_capture.py`, capture only. Its replay, Parquet and 1-second-bar code is the engine's job now | [0002](0002-kraken-day-capture.md) |
| Alpaca capture | New | [0003](0003-alpaca-day-capture.md) |
| Spec lint (`spec-lint`) | New. Checks each spec's status line and the spec index | [specs/0004](../../specs/0004-build-and-test.md#ci-github-actions) |
| Commit check (`commit-lint`) | New. Checks commit messages | [specs/0003](../../specs/0003-environment.md#git-conventions) |
| Issue lanes (`lanes`) | New. Shows the open issues as lanes: chains of tickets one agent can take in order, from GitHub's blocked-by links | [AGENTS.md](../../AGENTS.md#github-issues) |
| Backtest runner (later) | Replaces `backtest/orchestrator.py`. It drives headless mode or the session RPCs for multi-day runs and parameter sweeps, and never implements backtest logic itself ([engine/backtest/0001](../../engine/backtest/specs/0001-backtest-methodology.md#running-and-finishing)) | Not written yet |

Not ported:

- `polygon_flat_file.py`: Alpaca was chosen for stock data instead ([0003](0003-alpaca-day-capture.md)).
- `ws_price_viewer.py`: it charted the old engine's WebSocket feed, which the frontend does now.

## Open questions

- [x] `uv` vs Nix-provided Python packages? **uv**, with Python from Nix (2026-11-22, [0003](../../specs/0003-environment.md)).
- [x] mypy or pyright? **mypy, in strict mode** (2026-11-29).
- [x] Is each script a CLI entry point? **Yes: one package, with each tool as a command** (2026-11-29).
- [x] Which old scripts are ported? **Only the Kraken capture, rewritten. A backtest runner replaces the orchestrator later** (2026-11-29).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-22: uv manages the Python packages, and the interpreter comes from Nix.
- 2026-11-23: Added the new Alpaca day capture.
- 2026-11-29: Owner review. One Python project in `scripts/`, with each tool as a command and the capture code shared. argparse, httpx, mypy in strict mode, and extra ruff rules. Numbers are never floats. Only the Kraken capture is ported, rewritten. A backtest runner replaces the orchestrator later.
- 2026-11-29: Accepted by the owner.
- 2026-11-30: Added the spec lint and the commit-message check, which CI runs. The package is `trading_scripts`, and `requires-python` is 3.13.
- 2026-12-09: Added `lanes`, which shows the open issues as lanes for parallel work.
