# scripts

Helper tools that sit outside the engine: market data capture (e.g. Kraken day capture), analysis, and dev tooling. Specs are in [`specs/`](specs/).

One Python project, managed with uv, using the dev shell's Python ([scripts/0001](specs/0001-stack-and-conventions.md)). Each tool is a command:

| Command | What it does |
|---|---|
| `spec-lint` | Checks each spec's status line and the spec index (`just lint-specs`) |
| `commit-lint` | Checks commit messages against Conventional Commits (`just lint-commits`) |
| `lanes` | Shows the open issues as lanes for parallel work, from their blocked-by links (`just lanes`) |

From the repo root, run a tool with `uv run --project scripts <command>`, e.g. `uv run --project scripts spec-lint --help`. `just lint-scripts` and `just test-scripts` run the project's own checks.
