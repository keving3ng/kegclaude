"""`check --base <ref>`: the committed baseline may not be looser than the one on the base branch.

This catches hand edits. Without it an agent could raise a count instead of fixing the code.
"""

from __future__ import annotations

import json
from pathlib import Path

from sloplib import config as config_module
from sloplib.baseline import (
    BASELINE_NAME,
    Baseline,
    BaselineError,
    count_at,
    keys_of,
    parse_baseline,
)
from sloplib.config import CONFIG_NAME, LintScope, RepoConfig
from sloplib.gitread import BaseError, comparison_commit, file_at, renames_since
from sloplib.lintfiles import lint_config_problems

VENDORED_RULES = "tools/slopkit/rules.json"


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


def dropped_rules(base: Baseline, head: Baseline, removed_by_kit: set[str]) -> list[str]:
    missing = sorted(set(base.rules) - set(head.rules) - removed_by_kit)
    return [
        f"rule {rule} was removed from the rules list in {BASELINE_NAME}, but the kit still enables it"
        for rule in missing
    ]


def _is_covered(root: Path, path: str, by_paths: tuple[str, ...]) -> bool:
    """Whether a lint path is still linted: one of by_paths is, on disk, the same directory or a parent of it."""
    target = (root / path).resolve()
    return any((root / candidate).resolve() in (target, *target.parents) for candidate in by_paths)


def _language_scope_problems(root: Path, language: str, base: LintScope, head: LintScope) -> list[str]:
    if language not in head.paths:
        return [f"{language} section removed from {CONFIG_NAME}, so {language} files are no longer linted"]
    uncovered = [path for path in base.paths[language] if not _is_covered(root, path, head.paths[language])]
    return [f"{path} is no longer linted ({language}.paths in {CONFIG_NAME} was narrowed)" for path in uncovered]


def scope_problems(root: Path, base: LintScope, head: LintScope) -> list[str]:
    """Ways the head config lints less than the base config did. Linting more is always allowed."""
    problems = []
    for language in base.paths:
        problems.extend(_language_scope_problems(root, language, base, head))
    if base.tsconfig is not None and head.tsconfig is not None and base.tsconfig != head.tsconfig:
        problems.append(f"ts.tsconfig changed from {base.tsconfig} to {head.tsconfig}, which moves the strict check")
    return problems


def _config_problems(base_config: str, head_config: RepoConfig) -> list[str]:
    problems = []
    if config_module.is_retired_text(base_config) and not head_config.baseline_retired:
        problems.append(f'the "baseline": "retired" marker was removed from {CONFIG_NAME}')
    base_scope = config_module.scope_of_text(base_config)
    if base_scope is not None:
        problems.extend(scope_problems(head_config.root, base_scope, config_module.scope_of(head_config)))
    return problems


def _kit_rules(text: str | None) -> set[str]:
    """Every rule id in a kit rules.json text; an absent or unreadable file lists nothing."""
    try:
        groups = json.loads(text or "{}")
    except json.JSONDecodeError:
        return set()
    if not isinstance(groups, dict):
        return set()
    return {str(rule) for rules in groups.values() if isinstance(rules, list) for rule in rules}


def rules_the_kit_removed(root: Path, commit: str) -> set[str]:
    """Rules the vendored kit enabled at the base commit and no longer enables. Only these may leave a baseline."""
    vendored = root / VENDORED_RULES
    head_text = vendored.read_text(encoding="utf-8") if vendored.is_file() else None
    return _kit_rules(file_at(root, commit, VENDORED_RULES)) - _kit_rules(head_text)


def base_problems(root: Path, ref: str, head: Baseline | None, head_config: RepoConfig) -> list[str]:
    """Reasons the working tree's baseline, lint scope or lint config is looser than the base branch's."""
    commit = comparison_commit(root, ref)
    base_config = file_at(root, commit, CONFIG_NAME)
    if base_config is None:
        return []
    problems = _config_problems(base_config, head_config) + lint_config_problems(root, commit)
    return problems + _baseline_problems(root, commit, head)


def _baseline_problems(root: Path, commit: str, head: Baseline | None) -> list[str]:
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
    dropped = dropped_rules(base, head, rules_the_kit_removed(root, commit))
    return dropped + raised_entries(base, head, renames_since(root, commit))
