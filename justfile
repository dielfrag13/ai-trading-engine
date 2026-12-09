# The commands humans, agents and CI all run (specs/0004). Run them in the dev
# shell, or from outside it as `nix develop -c just <recipe>`.

# The scripts project's tools, run from the repo root.
scripts := "uv run --locked --project scripts"

# List the recipes
default:
    @just --list

# Format all code
fmt:
    nix fmt
    {{ scripts }} ruff check --fix --select I scripts
    {{ scripts }} ruff format scripts

# Check formatting and lint everything
lint: lint-specs lint-scripts

# Check the specs' status lines and the spec index
lint-specs:
    {{ scripts }} spec-lint

# Lint the Python scripts and check their formatting
lint-scripts:
    {{ scripts }} ruff check scripts
    {{ scripts }} ruff format --check scripts

# Check commit messages, e.g. this branch's: just lint-commits origin/dev..HEAD
lint-commits range="origin/dev..HEAD":
    {{ scripts }} commit-lint {{ range }}

# Run all tests
test: test-scripts

# Typecheck and test the Python scripts
test-scripts:
    uv run --locked --directory scripts mypy
    uv run --locked --directory scripts pytest

# Run the checks that build in the Nix sandbox
flake-check:
    nix flake check

# Run every check CI runs, to check a branch before pushing it
ci: lint-commits lint test flake-check
