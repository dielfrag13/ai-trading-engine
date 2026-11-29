# Specs

This repo follows **spec-driven development**: a spec describes what we are building and why. Code gets written after its spec is accepted. When the implementation and its spec disagree, one of them must be changed to match the other.

## Layout

```
specs/                    # repo-wide specs (this folder)
  README.md               # this file: the process
  _template.md            # copy this to start a new spec
  0001-overview.md
  0002-architecture.md
  ...
<component>/specs/        # component-scoped specs (e.g. engine/specs/, frontend/specs/)
```

- **Repo-wide specs** live here and cover things that affect more than one component, such as goals, architecture, environment, the build pipeline and cross-component contracts.
- **Component specs** live in a `specs/` folder inside the component they describe, such as `engine/specs/` or `engine/brokers/specs/`. Add one only when a component needs it.
- A component spec may refine a repo-wide spec but must not contradict it. If it needs to, update the repo-wide spec first.

## Naming and IDs

- Files are named `NNNN-short-slug.md`, numbered in order *within their folder*.
- A spec is referenced by its path, for example `specs/0002-architecture.md` or `engine/specs/0001-event-bus.md`.
- Numbers are never reused. A superseded spec keeps its number and gets the status `Superseded by <path>`.

## Status lifecycle

| Status | Meaning |
|---|---|
| `Draft` | Under discussion. Do not implement against it. |
| `Accepted` | Agreed on. Implementation may begin. |
| `Implemented` | The code matches the spec. |
| `Superseded` | Replaced. The header points to the replacement. |

Only the repo owner moves a spec from `Draft` to `Accepted`.

## Workflow

1. Copy `_template.md`, give it the next number, and set the status to `Draft`. Drafts stay local: they are not committed or pushed ([`AGENTS.md`](../AGENTS.md)).
2. Discuss and revise until there are no open questions that block implementation.
3. The owner marks it `Accepted`. It is then committed and pushed.
4. Implement it. PRs should reference the spec they implement.
5. When the work is done, set the status to `Implemented`. Later changes to the behavior must update the spec in the same PR.

## Working with multiple agents

Both Claude Code and Codex work in this repo. An accepted spec is the shared contract between them: either agent implements against the spec, not against the other agent's assumptions. Agent-specific conventions belong in `AGENTS.md` / `CLAUDE.md`, not in specs.

## Index

The index lists every spec, including local drafts. Links to drafts don't resolve on GitHub until those specs are accepted and committed.

| Spec | Title | Status |
|---|---|---|
| [0001](0001-overview.md) | Overview | Accepted |
| [0002](0002-architecture.md) | Architecture | Accepted |
| [0003](0003-environment.md) | Development Environment | Accepted |
| [0004](0004-build-and-test.md) | Build & Test Pipelines | Accepted |
| [0005](0005-wire-protocol.md) | Wire Protocol & Event Schema | Accepted |
| [0006](0006-trading-modes-and-risk.md) | Trading Modes & Risk Controls | Accepted |
| [0007](0007-configuration.md) | Configuration | Accepted |
| [0008](0008-data-management.md) | Data Management | Accepted |
| [0009](0009-observability.md) | Observability | Accepted |
| [0010](0010-sessions.md) | Sessions | Accepted |
| [0011](0011-events-and-commands.md) | Events & Commands | Accepted |

### Component specs

| Spec | Title | Status |
|---|---|---|
| [engine/0001](../engine/specs/0001-stack-and-conventions.md) | Engine Stack & Conventions | Accepted |
| [engine/core/0001](../engine/core/specs/0001-event-bus.md) | Event Bus | Accepted |
| [engine/core/0002](../engine/core/specs/0002-domain-model.md) | Domain Model | Accepted |
| [engine/adapters/0001](../engine/adapters/specs/0001-market-data-adapters.md) | Market Data Adapters | Accepted |
| [engine/brokers/0001](../engine/brokers/specs/0001-brokers.md) | Brokers | Accepted |
| [engine/strategies/0001](../engine/strategies/specs/0001-strategy-interface.md) | Strategy Interface | Accepted |
| [engine/backtest/0001](../engine/backtest/specs/0001-backtest-methodology.md) | Backtest Methodology | Accepted |
| [engine/server/0001](../engine/server/specs/0001-frontend-bridge.md) | Frontend Bridge | Accepted |
| [engine/plugins/0001](../engine/plugins/specs/0001-plugin-loading.md) | Plugin Loading | Accepted |
| [frontend/0001](../frontend/specs/0001-stack-and-conventions.md) | Frontend Stack & Conventions | Accepted |
| [frontend/0002](../frontend/specs/0002-state-and-data-flow.md) | Frontend State & Data Flow | Accepted |
| [frontend/0003](../frontend/specs/0003-ui-workflow.md) | UI Workflow | Accepted |
| [scripts/0001](../scripts/specs/0001-stack-and-conventions.md) | Scripts Stack & Conventions | Accepted |
| [scripts/0002](../scripts/specs/0002-kraken-day-capture.md) | Kraken Day Capture | Accepted |
| [scripts/0003](../scripts/specs/0003-alpaca-day-capture.md) | Alpaca Day Capture | Accepted |
