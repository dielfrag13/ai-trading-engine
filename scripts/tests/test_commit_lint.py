from pathlib import Path

import pytest
from conftest import Git

from trading_scripts.commit_lint import check_message, lint_range, main


def check(message: str) -> list[str]:
    return check_message(message, lambda scope: scope in {"engine/core", "specs"})


@pytest.mark.parametrize(
    "message",
    [
        "feat(engine/core): add the event bus",
        "docs: fix a typo in the README",
        "docs(specs)!: rename the session states",
        (
            "fix(engine/core): handle an empty queue\n\nThe bus crashed when idle.\n\n"
            "Fixes #12\nCo-Authored-By: Someone <someone@example.invalid>\n"
        ),
        "ci: add the first workflow\n",
    ],
)
def test_accepts_valid_messages(message: str) -> None:
    assert check(message) == []


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("", "empty"),
        ("\n\nbody only", "empty"),
        ("Add the event bus", "header must look like"),
        ("feat:add the event bus", "header must look like"),
        ("Feat: add the event bus", "header must look like"),
        ("feature: add the event bus", "unknown type 'feature'"),
        ("feat(): add the event bus", "must be a folder path"),
        ("feat(engine/): add the event bus", "must be a folder path"),
        ("feat(../engine): add the event bus", "must be a folder path"),
        ("feat(engine core): add the event bus", "must be a folder path"),
        ("feat(engine/brokers): add a broker", "isn't a folder in the repo"),
        ("feat: ", "description must follow"),
        ("feat:  add the event bus", "description must follow"),
        ("feat: add the event bus\nwith a body", "blank line"),
    ],
)
def test_rejects_invalid_messages(message: str, expected: str) -> None:
    problems = check(message)
    assert len(problems) == 1, problems
    assert expected in problems[0]


def test_reports_every_problem_in_a_message() -> None:
    problems = check("feature(nowhere): x\nbody")
    assert len(problems) == 3, problems


def commit(repo: Path, git: Git, message: str, files: dict[str, str]) -> str:
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git("add", "--all")
    git("commit", "--quiet", "--allow-empty", "-m", message)
    return git("rev-parse", "HEAD").strip()


def test_scope_is_checked_against_the_commits_tree(repo: Path, git: Git) -> None:
    base = commit(repo, git, "build: start", {"README.md": "x"})
    commit(repo, git, "feat(engine/core): add the bus", {"engine/core/bus.cpp": "x"})
    commit(repo, git, "feat(engine/brokers): add a broker", {"engine/core/a.cpp": "x"})

    count, problems = lint_range(f"{base}..HEAD", repo)

    assert count == 2
    assert len(problems) == 1
    assert "'engine/brokers' isn't a folder" in problems[0]
    assert "feat(engine/brokers): add a broker" in problems[0]


def test_a_commit_may_name_the_folder_it_removes(repo: Path, git: Git) -> None:
    base = commit(repo, git, "build: start", {"old/file.txt": "x"})
    git("rm", "--quiet", "-r", "old")
    git("commit", "--quiet", "-m", "refactor(old): remove the old folder")

    assert lint_range(f"{base}..HEAD", repo) == (1, [])


def test_main_exit_codes(repo: Path, git: Git, monkeypatch: pytest.MonkeyPatch) -> None:
    base = commit(repo, git, "build: start", {"README.md": "x"})
    good = commit(repo, git, "docs: explain", {"README.md": "y"})
    commit(repo, git, "explain more", {"README.md": "z"})
    monkeypatch.chdir(repo)

    assert main([f"{base}..{good}"]) == 0
    assert main([f"{base}..HEAD"]) == 1
    assert main(["no-such-branch..HEAD"]) == 2
