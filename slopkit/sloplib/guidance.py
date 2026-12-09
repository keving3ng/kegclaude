"""Rule id to "what to do instead". The kit table, with repo entries from slop.config.json on top."""

from __future__ import annotations

import json
from pathlib import Path

GUIDANCE_NAME = "guidance.json"
MISSING_GUIDANCE = (
    "Fix the root cause in the code; do not suppress the rule or raise the baseline. "
    "(The kit has no specific guidance for {rule} yet.)"
)


def load_guidance(kit_dir: Path, repo_guidance: dict[str, str]) -> dict[str, str]:
    kit_table = json.loads((kit_dir / GUIDANCE_NAME).read_text(encoding="utf-8"))
    return {**{str(rule): str(text) for rule, text in kit_table.items()}, **repo_guidance}


def guidance_for(table: dict[str, str], rule: str) -> str:
    return table.get(rule) or MISSING_GUIDANCE.format(rule=rule)
