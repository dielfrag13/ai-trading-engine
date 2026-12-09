# 0004: Build & Test Pipelines

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0003-environment](0003-environment.md), [0002-architecture](0002-architecture.md)

## Summary

This spec covers how each component is built and tested, locally, in Docker and in CI (GitHub Actions), and what has to pass before a change can merge.

## Goals

- The same commands build and test locally, inside Docker, and in CI.
- Every component has automated tests that run on every PR.
- Build containers are throwaway today and can be hosted later without changing them.

## Build

All builds run inside the Nix dev shell ([0003](0003-environment.md)).

### Engine (C++)

Decided 2026-11-23.

- **CMake + Ninja, driven by CMake presets.** The build types are `debug`, `release` and `asan`. `asan` is a debug build with AddressSanitizer and UndefinedBehaviorSanitizer, which catch memory errors and undefined behavior at runtime.
- **Compilers:** each build type can be built with GCC or Clang. GCC is the default.
- **No fast-math or floating-point contraction** (fused multiply-add) in any build, so both compilers compute the same `double` results ([engine/core/0002](../engine/core/specs/0002-domain-model.md#prices-quantities-and-money)).
- **Every preset exports `compile_commands.json`** for clangd ([0003](0003-environment.md#editor-integration)).
- Libraries come from the dev shell through `find_package` ([0003](0003-environment.md)).
- **The build embeds its git commit** and whether the tree had uncommitted changes, for reports ([engine/plugins/0001](../engine/plugins/specs/0001-plugin-loading.md#build-identity)). A Nix build has no `.git` directory, so there the flake passes the commit in.

### Frontend

Vite builds the production bundle. `tsc` typechecks, ESLint lints, and Prettier formats. Packages are installed with pnpm ([0003](0003-environment.md)).

### Scripts

ruff (lint + format), mypy in strict mode ([scripts/0001](../scripts/specs/0001-stack-and-conventions.md)) and pytest, all run through uv.

### Single entry point

**Decision (2026-11-22): `just`.** A root `justfile` holds the commands that humans, agents and CI all run: `just fmt`, `just lint`, `just build`, `just test`, `just e2e`, `just up`, `just down`, and so on. The dev shell provides `just`. Outside it, use `nix develop -c just <recipe>`.

- CI calls `just` recipes. It never keeps its own copies of the commands.
- `just ci` runs every check CI runs, so a branch can be checked before it is pushed.
- **`nix flake check`** covers the checks that build hermetically in the Nix sandbox: the engine build, its tests and the format check (decided 2026-11-23). The frontend and scripts checks run through `just`, locally and in CI.
- **The frontend is not a Nix package yet.** Building it in the Nix sandbox means updating a dependency hash on every `pnpm-lock.yaml` change. v0.1 needs no Docker images, so that choice is deferred until images are built.

### Launcher (`up` / `down`)

**Decision (2026-11-22): process-compose.** A committed `process-compose.yaml` lists the processes (engine, frontend) and their dependencies, much like a docker-compose file. `just up` / `just down` and `nix run .#up` / `nix run .#down` start and stop it ([0002](0002-architecture.md)).

- **Dev variant:** a debug engine build and the Vite dev server with hot reload.
- **Built variant:** a release engine build, which also serves the production frontend bundle ([0002](0002-architecture.md)).
- Real docker-compose can come later, if the system is hosted from the images below.

## Test

Decided 2026-11-23.

- **C++ unit tests:** GoogleTest (including gmock), run through CTest. Tests live next to the code they test, in `engine/<folder>/tests/`. Each folder's tests link only that folder's dependencies, which also checks the layering ([0002](0002-architecture.md)).
- **Frontend unit tests:** Vitest.
- **Scripts:** pytest, against recorded fixtures with no network.
- **End-to-end:** Playwright against a running engine + frontend (`just up`), replaying a small dataset from `testdata/` ([0008](0008-data-management.md#test-fixtures)).
- **Determinism regression:** a fixed dataset plus a fixed test strategy ([engine/strategies/0001](../engine/strategies/specs/0001-strategy-interface.md#test-strategies)) must produce an identical event-log hash ([0011](0011-events-and-commands.md)) on every run, in headless mode, and the same hash from GCC and Clang builds ([engine/core/0002](../engine/core/specs/0002-domain-model.md#prices-quantities-and-money)). Once reports exist, the report must be identical too. A mismatch fails the build.
- **Playback speed:** the same backtest run at different speeds, with pauses and speed changes, must produce the same hash.
- **Order state machine:** tests drive every legal transition and assert that illegal ones fail ([engine/core/0002](../engine/core/specs/0002-domain-model.md)).
- **Session isolation** (after v0.1, once several sessions can run at once): running several backtests together must give the same hashes as running each one alone.
- **Sanitizers:** the `asan` builds run the unit tests in CI.
- **Coverage:** reports come later, with no required threshold. A threshold tends to produce tests written to hit a number rather than to catch bugs.

## Containers

**Decision (2026-11-22): Nix builds the images** (`dockerTools`) from the same flake packages. There is no hand-written `Dockerfile`. `nix build` produces an image archive that `docker load` imports, so building images doesn't need a Docker daemon.

- Today: throwaway local containers for clean-room runs.
- Later: the same images could run on a hosted runner or a deployment target, or be pushed to GitHub's container registry (GHCR).
- Images aren't part of v0.1. Whether there's also an engine-only runtime image is decided when they're built.

## CI (GitHub Actions)

**Decision (2026-11-22): GitHub Actions, using Nix directly on the runner** rather than inside our Docker image. Every job installs Nix, restores the cache and runs `nix develop -c just <recipe>`, so CI runs exactly what a developer runs locally.

| Workflow | Trigger | Jobs | When |
|---|---|---|---|
| `ci.yml` | Pushes to any branch | Conventional Commits check on the branch's commits that aren't on `dev`; format and lint (C++, TS, Python, plus a spec lint: status header present, index up to date, no `Draft` spec committed); engine build + unit tests, matrix {GCC, Clang} × {debug, asan}; frontend typecheck, Vitest and build; scripts tests; headless determinism regression | v0.1 |
| `e2e.yml` | PRs that touch `frontend/` or `engine/server/` | Playwright against `just up`, replaying the `testdata/` dataset | v0.1 |
| `nightly.yml` | Schedule | Longer backtest regressions; e2e on `dev`; a PR into `dev` that updates `flake.lock` | later, low priority |
| `release.yml` | Version tag | Build the Docker images with Nix and push them to GHCR | later |

- **Scheduled runs happen on GitHub's runners, not on the owner's machine**, so they don't depend on local infrastructure being up. This is a side project with irregular activity, and GitHub disables scheduled workflows in a public repo after 60 days without activity. `nightly.yml` is a convenience, never something correctness depends on.
- **Caching:** the Nix store, ccache, and the pnpm store. CI works without them, just more slowly.
  - **Nix is installed with `DeterminateSystems/determinate-nix-action`**, at the version the README installs locally, and **the Nix store is cached with `nix-community/cache-nix-action`** (decided 2026-11-30). It keeps the store in GitHub's Actions cache, so it needs no account and no secret. Only pushes to `dev` and `master` save a cache, which other branches then restore, so they don't fill GitHub's 10 GB limit.
  - Ruled out: Magic Nix Cache, which now needs a FlakeHub account, and Cachix, whose uploads need a secret token.
- **Actions are pinned to a commit SHA**, with the version in a comment.
- **Artifacts:** each run uploads its test reports and backtest reports (including the determinism hash).
- **Every pushed branch is checked** (decided 2026-12-09), so its results are known before a PR is opened. A PR shows the checks of its head commit. There is no separate PR trigger, which would run everything twice.
  - CI tests the branch itself, not the branch merged into its target. `dev` requires a branch to be up to date before it merges, so the two are the same code.
  - PRs from forks get no CI for now. A fork-only PR trigger can be added if outside contributors turn up.
- **Public repo:** CI logs and artifacts are public. No job uses secrets, and tests make no network calls ([AGENTS.md](../AGENTS.md)).

## Merge requirements

Decided 2026-11-23.

- `dev` and `master` are protected and require a PR ([0003](0003-environment.md)).
- **Every `ci.yml` job is a required check**, including the commit-message check.
- **`e2e.yml` is advisory** until it is stable, then becomes required.
- An agent sets up the branch protection with `gh`, after asking the owner, once the first workflow has landed.

## Open questions

- [x] GitHub Actions confirmed as the CI host? **Yes, with Nix on the runner** (2026-11-22).
- [x] Docker images: generated by Nix or a `Dockerfile`? **Nix** (2026-11-22).
- [x] Task runner: `just`, `make`, or Nix apps? **`just`**, with Nix apps for `up`/`down` (2026-11-22).
- [x] C++ test framework: GoogleTest or Catch2? **GoogleTest**, with tests in `engine/<folder>/tests/` (2026-11-23).
- [x] Coverage reporting: wanted? Threshold? **Later, with no threshold** (2026-11-23).
- [x] What does `nix flake check` cover, and is the frontend a Nix package? **Engine build, tests and formatting. The frontend's Nix packaging is deferred until images are built** (2026-11-23).
- [x] Merge requirements? **All `ci.yml` jobs required, `e2e.yml` advisory at first** (2026-11-23).
- [x] Which Nix cache for CI? **`nix-community/cache-nix-action`**, on GitHub's Actions cache (2026-11-30).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-20: Added the launcher, headless regression and session isolation tests.
- 2026-11-21: Determinism tests compare event-log hashes. Added order state machine tests.
- 2026-11-22: Decided on `just`, process-compose for the launcher, Nix-built Docker images, and GitHub Actions with Nix on the runner. Added the workflow layout and a merge-requirements proposal.
- 2026-11-23: The built variant's frontend bundle is served by the engine.
- 2026-11-23: `master` requires a PR. The commit-message check is part of `ci.yml` (0003).
- 2026-11-23: Owner review. Decided CMake presets (debug/release/asan, GCC or Clang), GoogleTest with tests next to the code, the scope of `nix flake check`, the v0.1 workflows (`ci.yml`, `e2e.yml`) and the merge requirements. `nightly.yml` is low priority and runs on GitHub's runners. Coverage is later, with no threshold.
- 2026-11-23: Accepted by the owner.
- 2026-11-25: e2e replays the `testdata/` dataset (0008).
- 2026-11-27: No fast-math or floating-point contraction. The determinism regression compares GCC and Clang builds (engine/core/0002).
- 2026-11-28: The determinism regression uses the fixed test strategies (engine/strategies/0001).
- 2026-11-28: The build embeds its git commit and whether the tree had uncommitted changes (engine/plugins/0001).
- 2026-11-29: The scripts' type checker is mypy, in strict mode (scripts/0001).
- 2026-11-30: The spec lint also fails if a committed spec is a `Draft`.
- 2026-11-30: Chose the Nix installer and cache for CI. Actions are pinned to a commit SHA.
- 2026-11-30: CI runs on `dev` as well as `master`, and both are protected (0003).
- 2026-12-09: Added `just ci`, which runs every check CI runs.
- 2026-12-09: CI runs on a push to any branch, with no separate PR trigger.
