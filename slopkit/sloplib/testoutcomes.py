from __future__ import annotations

import re
from enum import Enum

SKIP_GLYPHS = "\ufe63\u2193\u25cb"
FAIL_GLYPHS = "\u2716\u2715\u00d7\u2717"
PASS_GLYPHS = "\u2714\u2713"
SKIPPED_LINE = re.compile(
    r"\.\.\. (?:skipped|expected failure)\b|\b(?:SKIPPED|XFAIL|XPASS)\b|# (?:SKIP|TODO)\b|\[skipped\]"
    rf"|^\s*[{SKIP_GLYPHS}]",
    re.IGNORECASE,
)
FAILED_LINE = re.compile(
    r"\.\.\. (?:FAIL|ERROR|unexpected success)\b|^(?:FAIL|ERROR): |\b(?:FAILED|ERROR)\b|^\s*not ok\b"
    rf"|^\s*[{FAIL_GLYPHS}]"
)
PASSED_LINE = re.compile(rf"\.\.\. ok\b|\bPASSED\b|^\s*ok\b|^\s*[{PASS_GLYPHS}]")


class Outcome(Enum):
    NOT_SEEN = "not seen"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


def _line_outcome(line: str) -> Outcome:
    if SKIPPED_LINE.search(line):
        return Outcome.SKIPPED
    if FAILED_LINE.search(line):
        return Outcome.FAILED
    if PASSED_LINE.search(line):
        return Outcome.PASSED
    return Outcome.NOT_SEEN


def named_test_outcome(output: str, test_name: str) -> Outcome:
    whole_name = re.compile(rf"(?<!\w){re.escape(test_name)}(?!\w)")
    seen = {_line_outcome(line) for line in output.splitlines() if whole_name.search(line)}
    for outcome in (Outcome.SKIPPED, Outcome.FAILED, Outcome.PASSED):
        if outcome in seen:
            return outcome
    return Outcome.NOT_SEEN
