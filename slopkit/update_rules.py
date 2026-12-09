#!/usr/bin/env python3
"""Regenerate rules.json, the list of rule ids this kit version enables.

`check --base` reads it from the vendored kit at the base commit and in the working tree: a rule may leave a
repo's baseline only when the kit itself stopped enabling it. Run after changing the eslint config:
  python3 slopkit/update_rules.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sloplib import eslint_tool, ruff_tool, tsconfig

KIT_DIR = Path(__file__).resolve().parent
RULES_FILE = KIT_DIR / "rules.json"
FIXTURE = KIT_DIR / "tests" / "fixtures" / "ts-project"
ESLINT = KIT_DIR / "node_modules" / ".bin" / "eslint"
PROBE = "src/probe.ts"
SEVERITY_OFF = (0, "off")


def eslint_rules() -> list[str]:
    command = [str(ESLINT), "--print-config", PROBE]
    printed = subprocess.run(command, cwd=FIXTURE, capture_output=True, text=True, check=True)
    rules = json.loads(printed.stdout)["rules"]
    return sorted(rule for rule, setting in rules.items() if setting[0] not in SEVERITY_OFF)


def build_rules() -> dict[str, list[str]]:
    runner = sorted({*eslint_tool.RUNNER_RULES, *ruff_tool.RUNNER_RULES, *tsconfig.RUNNER_RULES})
    return {"eslint": eslint_rules(), "ruff": [], "runner": runner}


def main() -> int:
    RULES_FILE.write_text(json.dumps(build_rules(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {RULES_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
