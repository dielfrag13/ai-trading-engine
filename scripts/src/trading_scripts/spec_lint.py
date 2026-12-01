"""Check the specs' status lines and the spec index (specs/0004).

Every spec needs a valid status line, and the index in specs/README.md must
list it once, with the same status. Draft specs stay local (specs/README.md):
the index may link to a missing spec only when its row says Draft, and a spec
tracked by git must not be a Draft.
"""

import argparse
import logging
import posixpath
import re
import sys
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from trading_scripts._git import GitError, git, repo_root

log = logging.getLogger("spec-lint")

INDEX_FILE = "specs/README.md"
SPEC_FILE = re.compile(r"(?:^|/)specs/\d{4}-[^/]+\.md$")
STATUS_LINE = re.compile(r"^- \*\*Status:\*\* (?P<status>.*?)\s*$")
VALID_STATUS = re.compile(r"^(?:Draft|Accepted|Implemented|Superseded by \S.*)$")
INDEX_ROW = re.compile(
    r"^\|\s*\[[^\]]+\]\((?P<link>[^)\s]+)\)\s*\|[^|]*\|\s*(?P<status>[^|]*?)\s*\|\s*$"
)
TABLE_HEADER = re.compile(r"^\|\s*Spec\s*\|")
TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|\s*$")


@dataclass(frozen=True)
class IndexRow:
    line: int
    path: str
    status: str


def read_status(text: str) -> str | None:
    """The status from a spec's header, which ends at its first section."""
    for line in text.splitlines():
        if line.startswith("## "):
            break
        match = STATUS_LINE.match(line)
        if match:
            return match["status"]
    return None


def parse_index(text: str) -> tuple[list[IndexRow], list[str]]:
    """The rows of the index's tables, and any rows that can't be read."""
    rows = []
    problems = []
    in_index = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## "):
            in_index = line.strip() == "## Index"
            continue
        if not in_index or not line.startswith("|"):
            continue
        if TABLE_HEADER.match(line) or TABLE_SEPARATOR.match(line):
            continue
        match = INDEX_ROW.match(line)
        if match is None:
            problems.append(f"{INDEX_FILE}:{number}: can't read this index row")
            continue
        # Links are relative to the index's own folder.
        path = posixpath.normpath(posixpath.join("specs", match["link"]))
        rows.append(IndexRow(number, path, match["status"]))
    return rows, problems


def _git_files(root: Path, *args: str) -> set[str]:
    return {f for f in git("ls-files", "-z", *args, cwd=root).split("\0") if f}


def lint(root: Path) -> list[str]:
    """Return the problems found under `root`, or an empty list."""
    problems = []
    tracked = _git_files(root, "--cached")
    # Untracked files count too, so local drafts are checked against the index.
    present = _git_files(root, "--cached", "--others", "--exclude-standard")
    spec_paths = sorted(
        p for p in present if SPEC_FILE.search(p) and (root / p).is_file()
    )

    statuses = {}
    for path in spec_paths:
        status = read_status((root / path).read_text(encoding="utf-8"))
        if status is None:
            problems.append(
                f"{path}: no status line ('- **Status:** ...') before the first section"
            )
        elif not VALID_STATUS.match(status):
            problems.append(f"{path}: unknown status '{status}'")
        else:
            statuses[path] = status
            if status == "Draft" and path in tracked:
                problems.append(
                    f"{path}: a Draft spec is tracked by git; drafts stay local"
                    " until they are accepted"
                )

    rows, row_problems = parse_index((root / INDEX_FILE).read_text(encoding="utf-8"))
    problems.extend(row_problems)
    rows_by_path = defaultdict(list)
    for row in rows:
        rows_by_path[row.path].append(row)
        if not VALID_STATUS.match(row.status):
            problems.append(f"{INDEX_FILE}:{row.line}: unknown status '{row.status}'")
        elif row.status != "Draft" and not (root / row.path).is_file():
            problems.append(
                f"{INDEX_FILE}:{row.line}: links to {row.path}, which doesn't exist"
            )

    for path in spec_paths:
        listed = rows_by_path.get(path, [])
        if not listed:
            problems.append(f"{path}: missing from the index in {INDEX_FILE}")
        elif len(listed) > 1:
            lines = ", ".join(str(row.line) for row in listed)
            problems.append(
                f"{path}: listed more than once in the index (lines {lines})"
            )
        elif path in statuses and listed[0].status != statuses[path]:
            problems.append(
                f"{INDEX_FILE}:{listed[0].line}: says '{listed[0].status}',"
                f" but {path} says '{statuses[path]}'"
            )
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    parser = argparse.ArgumentParser(
        prog="spec-lint",
        description="Check the specs' status lines and the spec index (specs/0004).",
    )
    parser.add_argument(
        "--root",
        type=Path,
        help="the repo to check (default: the git repo of the current folder)",
    )
    args = parser.parse_args(argv)

    try:
        root = args.root or repo_root(Path.cwd())
        problems = lint(root)
    except GitError as error:
        log.error("%s", error)
        return 2
    for problem in problems:
        print(problem)
    if problems:
        log.error("%d problem(s)", len(problems))
        return 1
    log.info("specs and index are consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
