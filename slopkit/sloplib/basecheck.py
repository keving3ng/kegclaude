"""`check --base <ref>`: the committed baseline may not be looser than the one on the base branch.

This catches hand edits. Without it an agent could raise a count instead of fixing the code.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path, PurePosixPath

from sloplib import config as config_module
from sloplib.baseline import BASELINE_NAME, Baseline, BaselineError, count_at, keys_of, parse_baseline
from sloplib.config import CONFIG_NAME, LintScope, RepoConfig

VENDORED_VERSIONS = "tools/slopkit/versions.json"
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
    return [
        f"rule {rule} was removed from the rules list in {BASELINE_NAME} without a kit upgrade"
        for rule in missing
    ]


def _is_covered(path: str, by_paths: tuple[str, ...]) -> bool:
    """Whether a lint path is still linted: one of by_paths is the same directory or a parent of it."""
    target = PurePosixPath(path)
    return any(PurePosixPath(candidate) in (target, *target.parents) for candidate in by_paths)


def _language_scope_problems(language: str, base: LintScope, head: LintScope) -> list[str]:
    if language not in head.paths:
        return [f"{language} section removed from {CONFIG_NAME}, so {language} files are no longer linted"]
    uncovered = [path for path in base.paths[language] if not _is_covered(path, head.paths[language])]
    return [f"{path} is no longer linted ({language}.paths in {CONFIG_NAME} was narrowed)" for path in uncovered]


def scope_problems(base: LintScope, head: LintScope) -> list[str]:
    """Ways the head config lints less than the base config did. Linting more is always allowed."""
    problems = []
    for language in base.paths:
        problems.extend(_language_scope_problems(language, base, head))
    if base.tsconfig is not None and head.tsconfig is not None and base.tsconfig != head.tsconfig:
        problems.append(f"ts.tsconfig changed from {base.tsconfig} to {head.tsconfig}, which moves the strict check")
    return problems


def _config_problems(base_config: str, head_config: RepoConfig) -> list[str]:
    problems = []
    if config_module.is_retired_text(base_config) and not head_config.baseline_retired:
        problems.append(f'the "baseline": "retired" marker was removed from {CONFIG_NAME}')
    base_scope = config_module.scope_of_text(base_config)
    if base_scope is not None:
        problems.extend(scope_problems(base_scope, config_module.scope_of(head_config)))
    return problems


def _kit_upgraded(root: Path, commit: str, head_kit_version: str) -> bool:
    """Whether the vendored kit changed version since the base commit; only then may a rule leave the baseline."""
    base_versions = file_at(root, commit, VENDORED_VERSIONS)
    if base_versions is None:
        return False
    try:
        return str(json.loads(base_versions).get("kit_version")) != head_kit_version
    except (json.JSONDecodeError, AttributeError):
        return False


def base_problems(root: Path, ref: str, head: Baseline | None, head_config: RepoConfig, kit_version: str) -> list[str]:
    """Reasons the working tree's baseline or lint scope is looser than the base branch's. Empty means fine."""
    commit = comparison_commit(root, ref)
    base_config = file_at(root, commit, CONFIG_NAME)
    if base_config is None:
        return []
    problems = _config_problems(base_config, head_config)
    return problems + _baseline_problems(root, commit, head, kit_version)


def _baseline_problems(root: Path, commit: str, head: Baseline | None, kit_version: str) -> list[str]:
    base_text = file_at(root, commit, BASELINE_NAME)
    if head is None:
        return []
    if base_text is None:
        return [
            f"the base branch has {CONFIG_NAME} but no {BASELINE_NAME}, so a new baseline is refused "
            "(when adopting the kit, the config and the baseline land in the same change)"
        ]
    try:
        base = parse_baseline(base_text)
    except BaselineError as error:
        raise BaseError(f"baseline on the base branch is unreadable: {error}") from error
    dropped = [] if _kit_upgraded(root, commit, kit_version) else dropped_rules(base, head)
    return dropped + raised_entries(base, head, renames_since(root, commit))
