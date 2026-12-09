# 0003: Development Environment

- **Status:** Accepted
- **Scope:** repo-wide
- **Related:** [0004-build-and-test](0004-build-and-test.md)

## Summary

This spec covers how a developer (human or agent) gets a working, reproducible environment: the Nix flake, toolchain pinning, editor integration, and repo hygiene (`.gitignore`, git conventions, data and secrets).

## Goals

- From a fresh clone, one command gives the exact pinned toolchain.
- The local, CI and Docker environments all come from the same definition.
- Nothing installed system-wide is needed beyond Nix (and Docker for running container images).

## Toolchain pinning

**Decision (2026-11-22): a plain Nix flake.** `flake.nix` and `flake.lock` at the repo root are the single definition of the toolchain. devenv is not used. It can be added on top later if writing plain Nix becomes a burden.

- **nixpkgs branch:** the current **stable** release branch (decided 2026-11-23). Lock updates within a release bring fixes without surprise version jumps. Moving to each new stable release (twice a year) is a deliberate change in its own PR.
- Today's host is Ubuntu 20.04 with GCC 9.4 and CMake 3.16, too old for C++20 and CMake presets. The flake provides a modern toolchain without upgrading the OS.
- `flake.lock` pins one nixpkgs revision, and local shells, CI and Docker images all use it. Updating the toolchain means updating the lock file, in its own PR ([0004](0004-build-and-test.md) has a scheduled job for this).
- The flake must also work with upstream Nix: no features specific to Determinate Nix (see [Host prerequisites](#host-prerequisites)).

### Flake outputs

| Output | Command | Provides |
|---|---|---|
| `devShells.default` | `nix develop` | GCC and Clang, CMake, Ninja, clang-format, clang-tidy, clangd, gdb, ccache, the engine's C++ libraries, Node.js + pnpm, Python + uv, ruff, `just`, `process-compose` |
| `packages` | `nix build .#<name>` | The engine binary, the frontend production bundle, and Docker images ([0004](0004-build-and-test.md)) |
| `checks` | `nix flake check` | The checks that can run hermetically ([0004](0004-build-and-test.md)) |
| `apps` | `nix run .#up`, `nix run .#down` | The launcher ([0004](0004-build-and-test.md)) |
| `formatter` | `nix fmt` | Formatting for the Nix files |

### Where dependencies come from

- **C++ libraries come from nixpkgs**, and CMake finds them with plain `find_package`. The CMake files contain nothing Nix-specific: no vcpkg, CPM or `FetchContent`. Which libraries to use is decided in [engine/0001](../engine/specs/0001-stack-and-conventions.md).
- **Frontend packages come from pnpm** and `pnpm-lock.yaml`. Nix provides only Node.js and pnpm.
- **Python packages come from uv** and `uv.lock`. Nix provides Python and uv, and uv is set up to use the dev shell's Python instead of downloading its own.

### Shell activation

- A committed `.envrc` makes `direnv` + `nix-direnv` load the dev shell automatically on `cd` (`use flake`). It also loads a git-ignored `.env` if one exists (`dotenv_if_exists`), which is how secrets reach the shell (see [Data and secrets](#data-and-secrets)).
- `nix develop` gives the same shell without direnv. Secrets then have to be exported by hand.
- direnv and nix-direnv are installed once per machine, alongside Nix.

### Host prerequisites

- **Nix with flakes enabled.** The supported installer is the Determinate Systems installer. It installs Determinate Nix with flakes enabled, and `/nix/nix-installer uninstall` removes it.
- **On WSL2, enable systemd first** (`[boot]` / `systemd=true` in `/etc/wsl.conf`). The installer strongly recommends this, and without systemd, Nix can only be used as root.
- **Docker** is only needed to run the container images.
- The per-machine setup steps go in the root `README.md`.
- **Without Nix:** Nix is the supported path. A non-Nix build is possible because CMake stays Nix-agnostic, but CI does not test it. There is no devcontainer for now.

## Software stacks

> Decision: the toolchain *pins* live here, through `flake.lock`, so versions are updated in one place. The *usage* of each stack (libraries, conventions) belongs in the component specs: `engine/specs/`, `frontend/specs/`, `scripts/specs/`.

## Editor integration

Decided 2026-11-23. Both files are committed. Agents that don't use VS Code ignore them.

- **`.vscode/extensions.json`** recommends: direnv (loads the dev shell, so the editor's terminal and language servers use the pinned tools), clangd, ESLint, Prettier, Python, Ruff and Mypy.
- **`.vscode/settings.json`** stays minimal. It turns off the Microsoft C/C++ extension's IntelliSense, which conflicts with clangd, and points clangd at the `compile_commands.json` the CMake presets export ([0004](0004-build-and-test.md)).
- Personal editor settings stay out of the repo.

## Repo hygiene

### `.gitignore`

Decided 2026-11-23. It ignores:

- build outputs, `node_modules/` and `frontend/dist/`;
- Nix `result` links and `.direnv/`;
- local data captures (`*.jsonl.gz`), databases (`*.db`) and logs;
- secrets (`.env`, but not `.env.example`);
- editor folders, except the shared `.vscode/extensions.json` and `.vscode/settings.json`.

### Git conventions

Decided 2026-11-23. Agent rules are in [`AGENTS.md`](../AGENTS.md).

- **Commit messages:** [Conventional Commits](https://www.conventionalcommits.org/), with the component path as the scope (decided 2026-11-20). The types are `feat`, `fix`, `docs`, `chore`, `build`, `ci`, `refactor`, `test`, `perf`, `style` and `revert`. The scope is optional, since some changes span the repo. When given, it must be an existing folder, e.g. `engine/brokers` (decided 2026-11-30). A CI check (`just lint-commits`) enforces this. There is no local commit-msg hook, because hooks need setup on every machine and are easy to skip.
- **Branches** (decided 2026-11-30):
  - **`dev` is where work comes together.** Work branches start from `dev`, are named `<type>/<issue#>-<slug>` (e.g. `feat/12-fill-model`), and merge back into `dev` through a PR.
  - **`master` only moves in formal merges from `dev`:** a PR from `dev` into `master`, when the owner decides.
  - **Merged work branches are deleted** (decided 2026-12-09). GitHub deletes the remote branch when its PR merges. The agent deletes its local copy once it confirms that the PR merged and that the PR's head commit is the branch's tip.
- **`dev` and `master` are protected.** Changes land only through a PR with passing CI ([0004](0004-build-and-test.md)). A PR references its issue (`Fixes #12`) and any spec it implements.
- **Merging:**
  - **Into `dev`: rebase-merge**, which keeps history linear and keeps each step's commit. Squashing would collapse the separately committable steps that working rule 3 asks for.
  - **`dev` into `master`: a merge commit** (decided 2026-11-30). Rebase-merging would copy `dev`'s commits onto `master` under new IDs, and the next merge from `dev` would carry them again.
- **Releases** (decided 2026-12-09):
  - **A release is a tagged merge of `dev` into `master`**, so `master` always holds the latest release.
  - **Versions are `v0.MINOR.PATCH`** until the owner declares 1.0 ([0001](0001-overview.md)). Each milestone ships as a minor version (milestone v0.1 is `v0.1.0`), and fixes after it are patch versions (`v0.1.1`).
  - **When:** once a milestone's issues are closed, or whenever the owner wants a checkpoint. Every PR into `dev` passes CI, so `dev` is always ready to release, with no release branches or code freezes.
  - **How,** only when the owner asks for a release:
    1. An agent opens a `dev` → `master` PR titled `chore: release vX.Y.Z`. The owner merges it, and the merge commit takes the PR's title.
    2. The agent tags the merge commit `vX.Y.Z`.
    3. The agent publishes a GitHub Release with the notes GitHub generates from the merged PRs, grouped by their type labels (`.github/release.yml`).
    4. The agent closes the milestone.
  - **No CHANGELOG file and no hotfix branches.** A fix goes into `dev` like any other change and ships in a patch release.
  - **Tags are protected:** a ruleset stops `v*` tags from being moved or deleted, so a version always names the same code.
  - **Spec statuses:** a release is a natural point for the owner to mark the specs whose work shipped as `Implemented`.
- **Formatting:** no pre-commit hook. Agents run `just fmt` before calling work finished (working rule 4), and CI's format check catches anything missed.
- **Draft specs stay local** until accepted ([`specs/README.md`](README.md)).

### Data and secrets

Decided 2026-11-23.

- **Market data** lives outside git, under `$DATA_DIR` ([0008](0008-data-management.md)). No Git LFS. Only small test fixtures in `testdata/` are committed: synthetic data, or short slices of real data ([0008](0008-data-management.md#test-fixtures)).
- **Secrets** (e.g. the Alpaca API keys, [scripts/0003](../scripts/specs/0003-alpaca-day-capture.md)) come from environment variables only ([0007](0007-configuration.md)). Locally, they live in a git-ignored `.env` that direnv loads. A committed `.env.example` lists the variable names with no values.

## Open questions

- [x] Flake only, devenv, or both? **Flake only** (2026-11-22).
- [x] Require Nix for contributors, or also support a non-Nix path? **Nix is the supported path. Non-Nix builds are best effort, with no devcontainer** (2026-11-22).
- [x] Package manager for the frontend: npm, pnpm, or bun? **pnpm** (2026-11-22).
- [x] C++ dependencies from Nix, or from vcpkg/CPM inside CMake? **Nix** (2026-11-22).
- [x] Which nixpkgs branch: the current stable release or `nixos-unstable`? **Stable** (2026-11-23).

## Changelog

- 2026-11-20: Skeleton created.
- 2026-11-22: Decided on a plain Nix flake (no devenv), C++ libraries from nixpkgs, pnpm, uv and direnv. Added the flake outputs, dependency sources, host prerequisites (systemd on WSL) and editor integration.
- 2026-11-23: Owner review. Stable nixpkgs. Secrets come from a git-ignored `.env` loaded by direnv. Decided the `.gitignore` contents, the git workflow (branches, protected `master`, rebase-merge, a CI check for commit messages, no hooks), the committed VS Code files, and data outside git.
- 2026-11-23: Accepted by the owner.
- 2026-11-25: Test fixtures may include short slices of real data (0008).
- 2026-11-29: The Mypy extension is recommended (scripts/0001).
- 2026-11-30: Listed the commit types. The scope is optional, and when given must be an existing folder. `just lint-commits` checks both.
- 2026-11-30: Added the `dev` branch. Work branches start from `dev` and are rebase-merged into it. `master` only moves in merges from `dev`, with a merge commit.
- 2026-12-09: Merged work branches are deleted, locally and on GitHub.
- 2026-12-09: Added releases: a tagged merge of `dev` into `master`, with generated release notes.
