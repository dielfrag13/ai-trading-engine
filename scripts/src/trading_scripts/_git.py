"""Running git for the repo checks."""

import subprocess
from pathlib import Path


class GitError(Exception):
    """A git command failed."""


def git(*args: str, cwd: Path) -> str:
    """Run git and return its standard output."""
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def is_folder(cwd: Path, rev: str, path: str) -> bool:
    """Whether `path` is a folder in the tree of commit `rev`."""
    result = subprocess.run(
        ["git", "cat-file", "-t", f"{rev}:{path}"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "tree"


def repo_root(cwd: Path) -> Path:
    """The top folder of the git repo that contains `cwd`."""
    return Path(git("rev-parse", "--show-toplevel", cwd=cwd).strip())
