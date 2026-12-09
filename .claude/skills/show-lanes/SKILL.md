---
name: show-lanes
description: Show the open GitHub issues as lanes, chains of tickets one agent can take in order, with what is ready to start and what can run in parallel. Use when the owner asks to see the lanes, what to work on or assign next, or what can run in parallel.
argument-hint: "[milestone, e.g. v0.1]"
allowed-tools: Bash(just lanes:*), Bash(nix develop -c just lanes:*), Bash(/nix/var/nix/profiles/default/bin/nix develop -c just lanes:*)
---

# Show lanes

`just lanes` reads the open issues and their "blocked by" links from GitHub (scripts/specs/0001) and prints:

- the tickets ready to start;
- the lanes: chains of tickets one agent can take in order, longest first;
- the waves: which tickets can run at the same time;
- the dependency tree.

`▶` is in progress (board status In progress or In review, an open PR, or an assignee), `●` is ready, and `○` is blocked.

1. From the repo root, run `just lanes`. If a milestone was given (`$ARGUMENTS`), add `--milestone <milestone>`. If `just` isn't on the PATH, run it through the dev shell with `nix develop -c just lanes`, or `/nix/var/nix/profiles/default/bin/nix develop -c just lanes` if `nix` isn't on the PATH either.
2. Show the output unchanged, in a fenced code block, so the columns line up.
3. Below it, add at most three short bullets, each based only on the output:
   - the lanes an agent could start now: those whose first ticket is ready (`●`);
   - the first lane, the longest chain, which sets how soon everything can finish;
   - any ticket in progress (`▶`) whose blockers are still open.
4. If the command fails, show its error. A missing `project` scope is fixed by the owner running `gh auth refresh -s project` in their own terminal.
