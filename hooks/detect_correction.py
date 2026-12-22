#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys

CONTEXT = (
    "This looks like a correction. After addressing it, run the correction-to-check skill "
    "so it becomes a check ticket, not only a memory."
)
CORRECTION_PATTERNS = (
    re.compile(r"\bwhy would you\b", re.IGNORECASE),
    re.compile(r"\bwhy did you\b", re.IGNORECASE),
    re.compile(r"\bi told you\b", re.IGNORECASE),
    re.compile(r"\bi said (to |not |keep |use |do |don'?t )", re.IGNORECASE),
    re.compile(r"\bthat'?s wrong\b", re.IGNORECASE),
    re.compile(r"\bthat is wrong\b", re.IGNORECASE),
    re.compile(r"\bnot what i (asked|meant|wanted)\b", re.IGNORECASE),
    re.compile(r"\bstop doing\b", re.IGNORECASE),
    re.compile(r"\bstop using\b", re.IGNORECASE),
    re.compile(r"\bnever do\b", re.IGNORECASE),
    re.compile(r"\bnever use\b", re.IGNORECASE),
    re.compile(r"\bdon'?t ever\b", re.IGNORECASE),
    re.compile(r"\byou shouldn'?t have\b", re.IGNORECASE),
)
LEADING_NO = re.compile(r"^\s*no\s*[,.!-]", re.IGNORECASE)


def is_correction(prompt: str) -> bool:
    if LEADING_NO.match(prompt):
        return True
    return any(pattern.search(prompt) for pattern in CORRECTION_PATTERNS)


def hook_output() -> str:
    return json.dumps(
        {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": CONTEXT}}
    )


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    prompt = payload.get("prompt") if isinstance(payload, dict) else None
    if isinstance(prompt, str) and is_correction(prompt):
        print(hook_output())
    return 0


if __name__ == "__main__":
    sys.exit(main())
