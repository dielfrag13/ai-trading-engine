"""Check commit messages against Conventional Commits (specs/0003).

A header looks like `type(scope): description` or `type: description`. The scope
is optional. When given, it must be a folder in the repo, e.g. `engine/brokers`.
"""

import argparse
import logging
import re
import sys
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path

from trading_scripts._git import GitError, git, is_folder, repo_root

log = logging.getLogger("commit-lint")

TYPES = frozenset(
    {
        "build",
        "chore",
        "ci",
        "docs",
        "feat",
        "fix",
        "perf",
        "refactor",
        "revert",
        "style",
        "test",
    }
)
HEADER = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[^()]*)\))?!?: (?P<description>.*)$"
)
SCOPE = re.compile(r"^[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*$")


def check_message(message: str, folder_exists: Callable[[str], bool]) -> list[str]:
    """Return the problems with one commit message, or an empty list."""
    lines = message.splitlines()
    if not lines or not lines[0].strip():
        return ["the message is empty"]

    problems = []
    match = HEADER.match(lines[0])
    if match is None:
        problems.append(
            "the header must look like 'type(scope): description'"
            " or 'type: description'"
        )
    else:
        if match["type"] not in TYPES:
            problems.append(
                f"unknown type '{match['type']}'; use one of: {', '.join(sorted(TYPES))}"
            )
        scope = match["scope"]
        if scope is not None:
            parts = scope.split("/")
            if not SCOPE.match(scope) or "." in parts or ".." in parts:
                problems.append(
                    f"scope '{scope}' must be a folder path, e.g. 'engine/brokers'"
                )
            elif not folder_exists(scope):
                problems.append(f"scope '{scope}' isn't a folder in the repo")
        description = match["description"]
        if not description or description[0].isspace():
            problems.append("a description must follow ': '")

    if len(lines) > 1 and lines[1].strip():
        problems.append("leave a blank line between the header and the body")
    return problems


def _folder_in_commit(root: Path, sha: str, scope: str) -> bool:
    # The parent counts too, so a commit that removes a folder can name it.
    return is_folder(root, sha, scope) or is_folder(root, f"{sha}^", scope)


def lint_range(rev_range: str, root: Path) -> tuple[int, list[str]]:
    """Check every commit in `rev_range`. Returns the count and the problems."""
    shas = git("rev-list", "--reverse", rev_range, cwd=root).split()
    problems = []
    for sha in shas:
        message = git("log", "-1", "--format=%B", sha, cwd=root)
        header = message.splitlines()[0] if message.strip() else ""
        for problem in check_message(message, partial(_folder_in_commit, root, sha)):
            problems.append(f"{sha[:12]} {header!r}: {problem}")
    return len(shas), problems


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    parser = argparse.ArgumentParser(
        prog="commit-lint",
        description="Check commit messages against Conventional Commits (specs/0003).",
    )
    parser.add_argument(
        "range",
        nargs="?",
        default="origin/master..HEAD",
        help="the commits to check, as a git range (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    try:
        count, problems = lint_range(args.range, repo_root(Path.cwd()))
    except GitError as error:
        log.error("%s", error)
        return 2
    for problem in problems:
        print(problem)
    if problems:
        log.error("%d problem(s) in %d commit(s)", len(problems), count)
        return 1
    log.info("%d commit(s) checked, no problems", count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
