"""Which rules the kit enables, asked of the real eslint and ruff. Shared by the guidance and conventions tests."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from fixture_repo import KIT_DIR

sys.path.insert(0, str(KIT_DIR))

from sloplib import eslint_tool, ruff_tool

TS_PROJECT = KIT_DIR / "tests" / "fixtures" / "ts-project"
VERSIONS = json.loads((KIT_DIR / "versions.json").read_text(encoding="utf-8"))
ESLINT = KIT_DIR / "node_modules" / ".bin" / "eslint"
INSTALL_HINT = "kit dev dependencies are missing: run `npm ci` in slopkit/ first"


def eslint_rules() -> set[str]:
    """Rules kegConfig enables for the fixture project, through the real eslint, plus the runner's eslint ids."""
    command = [str(ESLINT), "--print-config", "src/probe.ts"]
    printed = subprocess.run(command, cwd=TS_PROJECT, capture_output=True, text=True, check=True)
    rules = json.loads(printed.stdout)["rules"]
    enabled = {rule for rule, setting in rules.items() if setting[0] not in (0, "off")}
    return enabled | set(eslint_tool.RUNNER_RULES)


def ruff_repo(repo: Path) -> Path:
    """A repo whose ruff.toml extends the kit's, with an empty package at pkg/."""
    (repo / "tools/slopkit").mkdir(parents=True)
    (repo / "pkg").mkdir()
    shutil.copyfile(KIT_DIR / "ruff.toml", repo / "tools/slopkit/ruff.toml")
    shutil.copyfile(KIT_DIR / "templates/repo-ruff.toml", repo / "ruff.toml")
    (repo / "pkg/module.py").write_text("", encoding="utf-8")
    return repo


def ruff_rules(repo: Path) -> set[str]:
    """Rules the kit's ruff.toml enables for a repo whose ruff.toml extends it, through the real ruff."""
    return ruff_tool.enabled_rules(ruff_repo(repo), ("pkg",), VERSIONS)
