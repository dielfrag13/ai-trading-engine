# The commands humans, agents and CI all run (specs/0004). Run them in the dev
# shell, or from outside it as `nix develop -c just <recipe>`.

# The scripts project's tools, run from the repo root.
scripts := "uv run --locked --project scripts"

# The engine's C++ files that git tracks, null-separated for xargs.
engine-sources := "git ls-files -z 'engine/*.cpp' 'engine/*.hpp'"

# List the recipes
default:
    @just --list

# Build everything
build: build-engine

# Configure and build the engine with a CMake preset, e.g. just build-engine clang-asan
build-engine preset="debug":
    cd engine && cmake --preset {{ preset }} && cmake --build --preset {{ preset }}

# Format all code
fmt: fmt-engine
    nix fmt
    {{ scripts }} ruff check --fix --select I scripts
    {{ scripts }} ruff format scripts

# Format the engine's C++
fmt-engine:
    {{ engine-sources }} | xargs -0 -r clang-format -i

# Check formatting and lint everything
lint: lint-specs lint-scripts lint-engine

# Check the specs' status lines and the spec index
lint-specs:
    {{ scripts }} spec-lint

# Lint the Python scripts and check their formatting
lint-scripts:
    {{ scripts }} ruff check scripts
    {{ scripts }} ruff format --check scripts

# Check the engine's formatting, and run clang-tidy on it with the Clang preset's flags
lint-engine:
    {{ engine-sources }} | xargs -0 -r clang-format --dry-run --Werror
    cd engine && cmake --preset clang-debug > /dev/null
    git ls-files -z 'engine/*.cpp' | xargs -0 -r -n 1 -P "$(nproc)" clang-tidy -p engine/build/clang-debug --quiet

# Check commit messages, e.g. this branch's: just lint-commits origin/dev..HEAD
lint-commits range="origin/dev..HEAD":
    {{ scripts }} commit-lint {{ range }}

# Run all tests
test: test-scripts test-engine

# Build the engine with a CMake preset and run its tests, e.g. just test-engine asan
test-engine preset="debug": (build-engine preset)
    cd engine && ctest --preset {{ preset }} -j

# Typecheck and test the Python scripts
test-scripts:
    uv run --locked --directory scripts mypy
    uv run --locked --directory scripts pytest

# Run the checks that build in the Nix sandbox
flake-check:
    nix flake check
