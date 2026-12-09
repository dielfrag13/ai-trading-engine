# ai-trading-engine

yet another stock bot

A C++ trading and backtesting engine (`engine/`), a React/TypeScript frontend (`frontend/`) and Python helper scripts (`scripts/`). It is built spec-first: start with the [spec index](specs/README.md), then the [overview](specs/0001-overview.md) and the [architecture](specs/0002-architecture.md). The rules for AI coding agents are in [AGENTS.md](AGENTS.md).

So far the repo has its specs, the development environment, CI, the scripts' repo checks and a placeholder frontend page. The engine, the data captures and the frontend's UI come next.

## Setup

These steps are done once per machine. Everything else (compilers, libraries, Node.js, Python) comes from the Nix flake, pinned by `flake.lock` ([specs/0003](specs/0003-environment.md)).

1. **WSL2 only: turn on systemd.** Add this to `/etc/wsl.conf`:

   ```ini
   [boot]
   systemd=true
   ```

   Then run `wsl --shutdown` from Windows and reopen the terminal.

2. **Install Nix** with the Determinate Systems installer, which also turns on flakes:

   ```sh
   curl --proto '=https' --tlsv1.2 -sSf -L https://install.determinate.systems/nix | sh -s -- install
   ```

   `/nix/nix-installer uninstall` removes it again.

3. **Install direnv and nix-direnv.** They load the dev shell whenever you `cd` into the repo:

   ```sh
   nix profile add github:NixOS/nixpkgs/nixos-26.05#direnv github:NixOS/nixpkgs/nixos-26.05#nix-direnv
   echo 'eval "$(direnv hook bash)"' >> ~/.bashrc
   mkdir -p ~/.config/direnv
   echo 'source $HOME/.nix-profile/share/nix-direnv/direnvrc' >> ~/.config/direnv/direnvrc
   ```

   Then open a new terminal.

4. **In the repo, run `direnv allow` once.** The first time, the dev shell downloads the toolchain. After that it loads straight away.

5. **Secrets (optional):** copy `.env.example` to `.env` and fill in the values. `.env` is git-ignored, and direnv loads it.

Without direnv, `nix develop` opens the same shell, but secrets then have to be exported by hand.

**VS Code:** install the recommended extensions when it offers them (`.vscode/extensions.json`). The direnv extension makes the editor use the dev shell's tools.

## Checks

The [`justfile`](justfile) holds the commands that you, agents and CI all run ([specs/0004](specs/0004-build-and-test.md)). `just` lists them. The main ones:

- `just fmt` formats all code.
- `just lint` checks formatting and lints everything, including the specs.
- `just test` runs all tests.
- `just build` builds everything.
- `just flake-check` runs the checks that build in the Nix sandbox.

CI runs the same recipes on every branch pushed to GitHub ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)). `just ci` runs all of them locally, to check a branch before pushing it.
