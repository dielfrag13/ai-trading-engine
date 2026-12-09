# The commands humans, agents and CI all run (specs/0004). Run them in the dev
# shell, or from outside it as `nix develop -c just <recipe>`.

# The scripts project's tools, run from the repo root.
scripts := "uv run --locked --project scripts"

# The frontend's package.json scripts, run from the repo root.
frontend := "pnpm --dir frontend"

# List the recipes
default:
    @just --list

# Format all code
fmt: fmt-frontend
    nix fmt
    {{ scripts }} ruff check --fix --select I scripts
    {{ scripts }} ruff format scripts

# Format the frontend
fmt-frontend: install-frontend
    {{ frontend }} format

# Check formatting and lint everything
lint: lint-specs lint-scripts lint-frontend

# Check the specs' status lines and the spec index
lint-specs:
    {{ scripts }} spec-lint

# Lint the Python scripts and check their formatting
lint-scripts:
    {{ scripts }} ruff check scripts
    {{ scripts }} ruff format --check scripts

# Lint the frontend and check its formatting
lint-frontend: install-frontend
    {{ frontend }} lint
    {{ frontend }} format:check

# Check commit messages, e.g. this branch's: just lint-commits origin/dev..HEAD
lint-commits range="origin/dev..HEAD":
    {{ scripts }} commit-lint {{ range }}

# Show the open issues as lanes for parallel work, e.g. just lanes --milestone v0.1
lanes *args:
    {{ scripts }} lanes {{ args }}

# Run all tests
test: test-scripts test-frontend

# Typecheck and test the Python scripts
test-scripts:
    uv run --locked --directory scripts mypy
    uv run --locked --directory scripts pytest

# Typecheck and test the frontend
test-frontend: install-frontend
    {{ frontend }} typecheck
    {{ frontend }} test

# Build everything
build: build-frontend

# Build the frontend's production bundle, into frontend/dist
build-frontend: install-frontend
    {{ frontend }} build

# Install the frontend's packages from pnpm-lock.yaml, failing if it's out of date
install-frontend:
    {{ frontend }} install --frozen-lockfile

# Run the checks that build in the Nix sandbox
flake-check:
    nix flake check

# Run every check CI runs, to check a branch before pushing it
ci: lint-commits lint test build flake-check
