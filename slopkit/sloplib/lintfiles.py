"""`check --base`: files that configure the linters may not change, because any of them can switch a rule
off or exclude a file for part of the repo (an override block, per-file-ignores, extend-exclude).

Their content is code or free-form config, so it cannot be compared for "looser"; any change counts.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

import tomllib

from sloplib.findings import VENDORED_KIT_PREFIX
from sloplib.gitread import changed_paths, file_at

LINT_CONFIG_NAME = re.compile(r"^(eslint\.config\.(js|mjs|cjs|ts|mts|cts)|\.eslintignore|\.?ruff\.toml)$")
PYPROJECT_NAME = "pyproject.toml"
UNREADABLE = "unreadable"


def _ruff_table(text: str | None) -> object:
    """The [tool.ruff] part of a pyproject.toml text; the rest of that file is free to change."""
    if text is None:
        return None
    try:
        return tomllib.loads(text).get("tool", {}).get("ruff")
    except tomllib.TOMLDecodeError:
        return UNREADABLE


def _read_text(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.is_file() else None


def _pyproject_changed(root: Path, commit: str, path: str) -> bool:
    before = _ruff_table(file_at(root, commit, path))
    after = _ruff_table(_read_text(root / path))
    return before != after or UNREADABLE in (before, after)


def _is_lint_config_change(root: Path, commit: str, path: str) -> bool:
    name = PurePosixPath(path).name
    if path.startswith(VENDORED_KIT_PREFIX):
        return False
    if name == PYPROJECT_NAME:
        return _pyproject_changed(root, commit, path)
    return LINT_CONFIG_NAME.match(name) is not None


def lint_config_problems(root: Path, commit: str) -> list[str]:
    changed = [path for path in changed_paths(root, commit) if _is_lint_config_change(root, commit, path)]
    return [
        f"lint config {path} changed (a lint config change is merged on its own by Kevin, not inside other work)"
        for path in changed
    ]
