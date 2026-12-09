"""`check --base <ref>`: the committed baseline may not be looser than the one on the base branch.

This catches hand edits. Without it an agent could raise a count instead of fixing the code.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from sloplib import config as config_module
from sloplib.baseline import BASELINE_NAME, Baseline, BaselineError, count_at, keys_of, parse_baseline

RENAME_STATUS_PREFIX = "R"
RENAME_FIELD_COUNT = 3


class BaseError(Exception):
    """The base ref could not be read from git."""


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)


def comparison_commit(root: Path, ref: str) -> str:
    """The commit this branch forked from, so a base branch that moved on does not cause false failures."""
    merged = _git(root, "merge-base", ref, "HEAD")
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


def _allowed_at_base(base: Baseline, renames: dict[str, str], path: str, rule: str) -> int:
    allowed = count_at(base.counts, path, rule)
    if path in renames:
        allowed += count_at(base.counts, renames[path], rule)
    return allowed


def raised_entries(base: Baseline, head: Baseline, renames: dict[str, str]) -> list[str]:
    problems = []
    for path, rule in sorted(keys_of(head.counts)):
        allowed = _allowed_at_base(base, renames, path, rule)
        found = count_at(head.counts, path, rule)
        if rule in base.rules and found > allowed:
            problems.append(f"{path}: {rule} is {found} in {BASELINE_NAME} but {allowed} on the base branch")
    return problems


def dropped_rules(base: Baseline, head: Baseline) -> list[str]:
    missing = sorted(set(base.rules) - set(head.rules))
    return [f"rule {rule} was removed from the rules list in {BASELINE_NAME}" for rule in missing]


def base_problems(root: Path, ref: str, head: Baseline | None, head_retired: bool) -> list[str]:
    """Reasons the working tree's baseline is looser than the base branch's. Empty means fine."""
    commit = comparison_commit(root, ref)
    base_config = file_at(root, commit, config_module.CONFIG_NAME)
    if base_config is None:
        return []
    if config_module.is_retired_text(base_config) and not head_retired:
        return [f'the "baseline": "retired" marker was removed from {config_module.CONFIG_NAME}']
    base_text = file_at(root, commit, BASELINE_NAME)
    if head is None:
        return []
    if base_text is None:
        return [
            f"the base branch has {config_module.CONFIG_NAME} but no {BASELINE_NAME}, so a new baseline is refused "
            "(when adopting the kit, the config and the baseline land in the same change)"
        ]
    try:
        base = parse_baseline(base_text)
    except BaselineError as error:
        raise BaseError(f"baseline on the base branch is unreadable: {error}") from error
    return dropped_rules(base, head) + raised_entries(base, head, renames_since(root, commit))
