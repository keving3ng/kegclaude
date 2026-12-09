"""Read-only git queries used by `check --base`."""

from __future__ import annotations

import subprocess
from pathlib import Path

RENAME_STATUS_PREFIX = "R"
RENAME_FIELD_COUNT = 3


class BaseError(Exception):
    """The base ref could not be read from git."""


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)


def comparison_commit(root: Path, ref: str) -> str:
    """The commit this branch forked from, so a base branch that moved on does not cause false failures."""
    merged = _git(root, "merge-base", "--end-of-options", ref, "HEAD")
    if merged.returncode != 0:
        raise BaseError(f"no common commit with {ref}: {merged.stderr.strip()} (fetch it, with full history)")
    return merged.stdout.strip()


def file_at(root: Path, commit: str, name: str) -> str | None:
    shown = _git(root, "show", f"{commit}:./{name}")
    return shown.stdout if shown.returncode == 0 else None


def renames_since(root: Path, commit: str) -> dict[str, str]:
    """New path to old path for every rename git detects between the commit and the working tree."""
    diff = _git(root, "diff", "-M", "--name-status", "--relative", commit)
    renames = {}
    for line in diff.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) == RENAME_FIELD_COUNT and fields[0].startswith(RENAME_STATUS_PREFIX):
            renames[fields[2]] = fields[1]
    return renames


def changed_paths(root: Path, commit: str) -> list[str]:
    """Paths under root that differ from the commit: modified, added, deleted, or new and untracked."""
    tracked = _git(root, "diff", "--name-only", "--no-renames", "--relative", commit)
    untracked = _git(root, "ls-files", "--others", "--exclude-standard")
    return sorted(set(tracked.stdout.splitlines()) | set(untracked.stdout.splitlines()))
