# frontend

The JS/TS UI for watching and controlling the engine. Specs are in [`specs/`](specs/). The wire contract with the engine is in [`specs/0005-wire-protocol.md`](../specs/0005-wire-protocol.md).

React 19, TypeScript and Vite, with Chakra UI v3 ([frontend/0001](specs/0001-stack-and-conventions.md)). Node.js and pnpm come from the Nix dev shell, and the packages from `pnpm-lock.yaml` ([specs/0003](../specs/0003-environment.md#where-dependencies-come-from)). So far it shows a placeholder page, with no engine connection.

## Run

In the dev shell, from `frontend/`:

```sh
pnpm install
pnpm dev
```

The Vite dev server serves the app at <http://localhost:5173>, on localhost only, and reloads it on every change.

## Check and build

From the repo root ([specs/0004](../specs/0004-build-and-test.md)):

- `just fmt-frontend`: format the code with Prettier.
- `just lint-frontend`: run ESLint and Prettier's check.
- `just test-frontend`: typecheck with `tsc`, then run the Vitest tests.
- `just build-frontend`: build the production bundle into `frontend/dist/`.

`just fmt`, `just lint`, `just test` and `just build` include them. Each one first installs the packages with `just install-frontend`, which fails if `pnpm-lock.yaml` is out of date.

Inside `frontend/`, the same commands are package scripts: `pnpm format`, `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test` and `pnpm build`. `pnpm exec vitest` runs the tests in watch mode.

## Versions

- **TypeScript stays on 6.0** until typescript-eslint supports TypeScript 7. typescript-eslint 8.74 supports TypeScript below 6.1.
- **`package.json` has no `packageManager` field.** pnpm would download and run the version named there instead of the dev shell's.
