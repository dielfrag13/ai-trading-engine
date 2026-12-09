# AGENTS.md

Rules for AI coding agents (Claude Code, Codex, and others) working in this repo. These apply to every task unless the repo owner explicitly says otherwise for that task.

## Project at a glance

A C++ trading and backtesting engine (`engine/`) with a React/TypeScript frontend (`frontend/`) and helper scripts (`scripts/`). Start with [`specs/0001-overview.md`](specs/0001-overview.md) and [`specs/0002-architecture.md`](specs/0002-architecture.md).

## Specs are the source of truth

This repo uses spec-driven development. The process is described in [`specs/README.md`](specs/README.md).

- **Read the relevant specs before changing code.** Repo-wide specs live in `specs/`. Component specs live in `<component>/specs/` (e.g. `engine/brokers/specs/`).
- **Only implement against `Accepted` specs.** If the relevant spec is `Draft`, or no spec covers the work, stop and ask.
- **If the code and a spec disagree, stop and report it.** Do not silently "fix" either one.
- **If a change alters specified behavior, update the spec in the same change.**
- **Never change a spec's status.** Only the repo owner accepts or supersedes specs.
- Requirements come from specs and the owner, not from what existing code happens to do.

## Working rules

1. **Never guess or assume.** Base every conclusion on reading the code, the specs, or command output. If the answer isn't there, say so and ask.
2. **Fix what was asked.** If you notice other problems, mention them in chat and ask before fixing them.
3. **Break ticket work into steps.** Split an issue into separate steps that can each be committed on its own. Present the plan before starting, ensuring you receive approval before beginning.
4. **Verify before calling work finished.** Run formatting, linting and tests for every component you touched, and make sure they pass. Report failures honestly, with the output. If a check could not be run, say so.
5. **Keep code comments short.** Explain *why*, not *what*. No commented-out code.
6. **Don't weaken checks to make them pass.** Never delete, skip or loosen a test, lint rule or risk check to get green without asking first.
7. **Verify frontend changes in the running app.** Passing the type checker isn't enough. Run the frontend against a live engine, using data from `testdata/`, and check the UI and the WebSocket traffic (e.g. with Playwright). Report what you saw.
8. **File out-of-scope findings as issues.** When rule 2 turns something up, offer to open a GitHub issue for it (see [GitHub issues](#github-issues)). Reference related issues in commits.
9. **No new top-level docs.** Documentation goes in specs or in component READMEs. If neither fits, ask before creating a new file.

## Git and safety

- **Never commit or push without asking.** Always leave the change for the owner to review first.
- **Draft specs stay local.** A spec is committed and pushed only after the owner accepts it. Until then it lives in the working tree uncommitted, and that file may be the only copy. Never stage a `Draft` spec. Never delete, move or overwrite an untracked spec file you didn't create in the current task, and never run anything that could remove one (e.g. `git clean`, `git stash -u`).
- **Branch from `dev`, and merge back into `dev` through a PR.** Start work branches from an up-to-date `dev`, and name them `<type>/<issue#>-<slug>` (e.g. `feat/12-fill-model`). Open the PR against `dev`. It lands with rebase-merge once CI passes. `master` only moves in formal merges from `dev`: a PR from `dev`, merged with a merge commit. Never open or merge one unless the owner asks ([`specs/0003-environment.md`](specs/0003-environment.md#git-conventions)). A PR references its issue and any spec it implements.
- **Delete a work branch once its merge into `dev` is confirmed.** Check with `gh pr view` that the PR is merged and that its head commit is the branch's tip, so nothing unmerged is lost. Then delete the local branch, and the remote one if GitHub hasn't already. Rebase-merge gives the commits new IDs, so `git branch -d` refuses and `git branch -D` is needed. Deleting any other branch still needs approval.
- **Releases only when the owner asks.** Never open a release PR, push a tag or publish a GitHub Release unless the owner asks. The steps are in [`specs/0003-environment.md`](specs/0003-environment.md#git-conventions).
- **Label each PR with its issue's type label** (`bug`, `enhancement` or `documentation`), so the release notes can group it.
- **Every PR has a How to verify section:** a numbered list of steps that let the owner, or an agent checking the work, see the change working. Each step is a command to run or something to look at (e.g. a screen in the UI, or a page on GitHub), with the result to expect. CI passing isn't a step: the PR already shows it.
- **Use [Conventional Commits](https://www.conventionalcommits.org/)**, e.g. `feat(engine/brokers): add fee model`, `fix(frontend): ...`, `docs(specs): ...`. Use the component path as the scope. Reference the spec or issue in the body (`Implements engine/brokers/specs/0001`, `Fixes #12`).
- **Stage files by name** (`git add <paths>`). Never use `git add -A`, `git add .` or wildcards: that is how data and logs end up committed.
- **No destructive commands without approval.** This includes `rm -rf`, `git reset --hard`, `git push --force`, `git clean`, rewriting history, deleting branches (except merged work branches, above), and dropping or overwriting data files and databases.
- **Never commit secrets or credentials.** That covers API keys, tokens, `.env` files and exchange credentials. Secrets come from environment variables only (see [`specs/0007-configuration.md`](specs/0007-configuration.md)). If you find a secret in the tree, stop and report it.
- **Never commit market data, databases or build output** (see [`specs/0008-data-management.md`](specs/0008-data-management.md)). Small test fixtures in `testdata/` are the exception: synthetic data, or short slices of real data stripped to a neutral format.
- **Multiple agents share this repo.** Check `git status` before starting, and don't overwrite or revert changes you didn't make.
- **Keep temporary files out of the repo.** Demo data, logs and scratch databases go in a temp or scratch directory outside the tree. Stop any servers or background processes you started before finishing.
- **Agents can't run `sudo`** (there is no interactive terminal). When something needs elevated privileges, give the owner the exact command to run in their own terminal, and wait.

## GitHub issues

Agents may create issues with `gh issue create`, but only for a ticket the owner has discussed with you in the current conversation. The owner reviews it afterwards and asks for changes if needed. The repo is public, so issues are public. Never put secrets, credentials, account details or personal information in an issue, and redact logs before pasting them. Don't `@`-mention anyone unless the owner asks you to.

- **Title:** Conventional Commits style, matching the commit it will lead to, e.g. `feat(engine/brokers): v0.1 fill model` or `fix(frontend): fill markers vanish after zooming out`.
- **Labels and milestone:** one type label (`bug`, `enhancement` or `documentation`) and at least one component label (`engine`, `engine/<subfolder>`, `frontend`, `scripts`, `specs` or `infra`). Add the milestone when the work belongs to one (e.g. `v0.1`). Ask before creating new labels or milestones.
- **Body:** the sections below, in this order. Leave out optional sections that would be empty.

| Section | Required | Contents |
|---|---|---|
| Summary | yes | One or two sentences: what this delivers or fixes. |
| Why | yes | A paragraph on the problem and why we care: what goes wrong, or stays out of reach, without this, and what it makes possible. |
| Context | yes | Background for the implementing agent. Link related specs and issues. For bugs: steps to reproduce, expected vs. actual behavior, and the environment (commit, OS, session config, relevant log lines). |
| Acceptance criteria | yes | A checklist of testable statements. For bugs: the expected behavior holds and a regression test covers it. |
| Proposed approach | no | A high-level starting point for the implementing agent. Not a step plan. |
| Out of scope | no | What is deliberately excluded, with links to follow-up issues where they exist. |
| Dependencies | no | Blocked by / blocks, as issue links. Also record each one as a GitHub dependency (`gh issue create --blocked-by`, or `gh issue edit --add-blocked-by`), which `just lanes` reads. |
| Open questions | no | Anything unresolved. |
| Notes | no | Anything else. |

**Picking up an issue:** the implementing agent works out which specs apply and presents its step plan for approval (working rule 3). It derives verification from the acceptance criteria (rules 4 and 7). Commits reference the issue (`Fixes #12`).

## Trading-specific rules

- **No real-money actions.** Never run the engine in `live` mode, place orders against a real venue, or use real exchange credentials unless the owner explicitly asks in the current task. Default to backtest or paper (see [`specs/0006-trading-modes-and-risk.md`](specs/0006-trading-modes-and-risk.md)).
- **Respect external APIs.** Ask before running anything that calls exchange or data-provider APIs (e.g. data capture scripts). Respect rate limits.
- **No network access in tests.** Tests use recorded or synthetic fixtures.
- **Keep backtests deterministic.** Strategy, broker and backtest code must read time from the engine clock, never from wall-clock time, and must not use randomness without a seed. The same inputs must produce the same report and the same event-log hash ([`specs/0011-events-and-commands.md`](specs/0011-events-and-commands.md)).
- **IDs inside a session must be deterministic.** Sequence numbers, client order IDs, fill IDs and position IDs are counters scoped to the session. Never use random UUIDs, wall-clock timestamps, pointer addresses or hash-map iteration order to generate or order them. Any of these silently breaks the determinism hash.
- **No lookahead.** Code must never let a strategy see data timestamped after the current simulated time.
- **Be careful with numbers.** Use the price, quantity and money types defined in [`engine/core/specs/0002-domain-model.md`](engine/core/specs/0002-domain-model.md). Never compare floating-point prices with `==`.
- **Generated code is not hand-edited.** To change the wire protocol, change the schema ([`specs/0005-wire-protocol.md`](specs/0005-wire-protocol.md)), regenerate, and update both the engine and the frontend in the same change.
- **Report backtest results neutrally.** State what the numbers are. Don't present a backtest as evidence that a strategy will make money.

## Known issues

Active traps to know about before working in an area. Each entry links to its issue. Remove the entry when the issue is fixed.

- None yet.

## Commands

Run these in the Nix dev shell, which direnv loads, or prefix them with `nix develop -c`. CI runs the same recipes ([`specs/0004-build-and-test.md`](specs/0004-build-and-test.md)). `just` lists them all.

- `just fmt`: format all code.
- `just lint`: check formatting and lint everything, including the specs.
- `just test`: run all tests.
- `just build`: build everything.
- `just lint-commits`: check this branch's commit messages against `origin/dev`.
- `just flake-check`: run the checks that build in the Nix sandbox (`nix flake check`).
- `just ci`: run every check CI runs, to check a branch before pushing it.
- `just lanes`: show the open issues as lanes, chains of tickets one agent can take in order, from their blocked-by links. Claude Code's `/show-lanes` runs it.

So far they cover the specs, the scripts, the frontend and the Nix files. The engine adds its recipes when its code lands. Each component also has its own recipes, such as `just test-frontend`. How to run the frontend's dev server is in [`frontend/README.md`](frontend/README.md).
