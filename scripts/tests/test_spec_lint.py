from pathlib import Path

import pytest
from conftest import Git

from trading_scripts.spec_lint import lint, main, read_status

INDEX = """\
# Specs

## Workflow

| Not | An | Index |
|---|---|---|
| ignored | row | here |

## Index

| Spec | Title | Status |
|---|---|---|
| [0001](0001-overview.md) | Overview | Accepted |
{extra}
### Component specs

| Spec | Title | Status |
|---|---|---|
| [engine/0001](../engine/specs/0001-stack.md) | Engine Stack | Accepted |
"""


def spec(status: str) -> str:
    return f"# 0001: Title\n\n- **Status:** {status}\n- **Scope:** x\n\n## Summary\n"


def write(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture
def specs_repo(repo: Path, git: Git) -> Path:
    """A repo with two accepted specs, both indexed and committed."""
    write(repo, "specs/README.md", INDEX.format(extra=""))
    write(repo, "specs/0001-overview.md", spec("Accepted"))
    write(repo, "engine/specs/0001-stack.md", spec("Accepted"))
    write(repo, "specs/_template.md", spec("Draft"))
    git("add", "--all")
    git("commit", "--quiet", "-m", "docs: add specs")
    return repo


def add_index_row(repo: Path, row: str) -> None:
    write(repo, "specs/README.md", INDEX.format(extra=row + "\n"))


def test_a_consistent_repo_passes(specs_repo: Path) -> None:
    assert lint(specs_repo) == []


def test_read_status_stops_at_the_first_section() -> None:
    assert read_status(spec("Accepted")) == "Accepted"
    assert read_status("# 0001: T\n\n## Summary\n\n- **Status:** Accepted\n") is None


def test_missing_status_line(specs_repo: Path) -> None:
    write(specs_repo, "specs/0001-overview.md", "# 0001: Overview\n\n## Summary\n")
    assert lint(specs_repo) == [
        (
            "specs/0001-overview.md: no status line ('- **Status:** ...')"
            " before the first section"
        )
    ]


def test_unknown_status(specs_repo: Path) -> None:
    write(specs_repo, "specs/0001-overview.md", spec("Done"))
    assert lint(specs_repo) == ["specs/0001-overview.md: unknown status 'Done'"]


def test_status_differs_from_the_index(specs_repo: Path) -> None:
    write(specs_repo, "engine/specs/0001-stack.md", spec("Implemented"))
    problems = lint(specs_repo)
    assert len(problems) == 1
    assert (
        "says 'Accepted', but engine/specs/0001-stack.md says 'Implemented'"
        in (problems[0])
    )


def test_spec_missing_from_the_index(specs_repo: Path) -> None:
    write(specs_repo, "engine/core/specs/0001-bus.md", spec("Accepted"))
    assert lint(specs_repo) == [
        "engine/core/specs/0001-bus.md: missing from the index in specs/README.md"
    ]


def test_spec_listed_twice(specs_repo: Path) -> None:
    add_index_row(specs_repo, "| [0001](0001-overview.md) | Overview | Accepted |")
    problems = lint(specs_repo)
    assert len(problems) == 1
    assert "listed more than once" in problems[0]


def test_index_links_to_a_missing_spec(specs_repo: Path) -> None:
    add_index_row(specs_repo, "| [0002](0002-gone.md) | Gone | Accepted |")
    problems = lint(specs_repo)
    assert len(problems) == 1
    assert "links to specs/0002-gone.md, which doesn't exist" in problems[0]


def test_index_may_list_a_draft_that_lives_elsewhere(specs_repo: Path) -> None:
    add_index_row(specs_repo, "| [0002](0002-local.md) | Local | Draft |")
    assert lint(specs_repo) == []


def test_untracked_draft_is_allowed(specs_repo: Path) -> None:
    add_index_row(specs_repo, "| [0002](0002-local.md) | Local | Draft |")
    write(specs_repo, "specs/0002-local.md", spec("Draft"))
    assert lint(specs_repo) == []


def test_tracked_draft_fails(specs_repo: Path, git: Git) -> None:
    add_index_row(specs_repo, "| [0002](0002-local.md) | Local | Draft |")
    write(specs_repo, "specs/0002-local.md", spec("Draft"))
    git("add", "specs/0002-local.md")
    problems = lint(specs_repo)
    assert len(problems) == 1
    assert "specs/0002-local.md: a Draft spec is tracked by git" in problems[0]


def test_superseded_status(specs_repo: Path) -> None:
    status = "Superseded by [0002](0002-new.md)"
    write(specs_repo, "specs/0001-overview.md", spec(status))
    write(
        specs_repo,
        "specs/README.md",
        INDEX.format(extra="").replace(
            "| Overview | Accepted |", f"| Overview | {status} |"
        ),
    )
    assert lint(specs_repo) == []


def test_unreadable_index_row(specs_repo: Path) -> None:
    add_index_row(specs_repo, "| 0002 | No link | Accepted |")
    problems = lint(specs_repo)
    assert len(problems) == 1
    assert "can't read this index row" in problems[0]


def test_ignored_files_are_skipped(specs_repo: Path) -> None:
    write(specs_repo, ".gitignore", "build/\n")
    write(specs_repo, "build/specs/0009-copy.md", "no status")
    assert lint(specs_repo) == []


def test_main_exit_codes(specs_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert main(["--root", str(specs_repo)]) == 0
    write(specs_repo, "specs/0001-overview.md", spec("Done"))
    monkeypatch.chdir(specs_repo)
    assert main([]) == 1
