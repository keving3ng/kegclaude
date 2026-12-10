#!/usr/bin/env python3
"""PostToolUse hook for Write|Edit: format JS/TS with biome, lint shell scripts with shellcheck.

Reads the hook JSON on stdin. For a shell script (*.sh, *.bash, or a sh/bash shebang) it runs
`shellcheck -f gcc` and, when there are findings, prints PostToolUse additionalContext telling the
agent to fix them. For a JS/TS file it runs `biome format --write`, as the previous inline hook did,
and ignores its errors. A clean file, a missing tool or an unreadable payload print nothing and exit 0.

Install (Kevin's step, not done by this repo): in ~/.claude/settings.json set the PostToolUse
Write|Edit command to `python3 /Users/kevingeng/code/kegclaude/hooks/lint_on_write.py`.
Standard library only.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

SHELL_EXTENSIONS = frozenset({".sh", ".bash"})
BIOME_EXTENSIONS = frozenset({".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs"})
SHELL_SHEBANG_NAMES = ("sh", "bash")
TOOL_TIMEOUT_SECONDS = 20
SHEBANG_READ_BYTES = 200
GUIDANCE = "Fix these shellcheck findings before presenting the script:"


def has_shell_shebang(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            first_line = handle.read(SHEBANG_READ_BYTES).split(b"\n", 1)[0].decode("utf-8", "replace")
    except OSError:
        return False
    if not first_line.startswith("#!"):
        return False
    words = first_line[2:].split()
    interpreter = words[1] if words and words[0].endswith("/env") and len(words) > 1 else (words[0] if words else "")
    return interpreter.rsplit("/", 1)[-1] in SHELL_SHEBANG_NAMES


def is_shell_script(path: Path) -> bool:
    return path.suffix in SHELL_EXTENSIONS or (path.suffix == "" and has_shell_shebang(path))


def shellcheck_findings(path: Path) -> str:
    binary = shutil.which("shellcheck")
    if binary is None:
        return ""
    try:
        result = subprocess.run(
            [binary, "-f", "gcc", str(path)],
            capture_output=True,
            text=True,
            timeout=TOOL_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip()


def format_with_biome(path: Path) -> None:
    binary = shutil.which("biome")
    if binary is None:
        return
    try:
        subprocess.run(
            [binary, "format", "--write", str(path)],
            capture_output=True,
            timeout=TOOL_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return


def file_path_from_payload(raw: str) -> Path | None:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    tool_input = payload.get("tool_input") if isinstance(payload, dict) else None
    file_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(file_path, str) or not file_path:
        return None
    path = Path(file_path)
    return path if path.is_file() else None


def main() -> int:
    path = file_path_from_payload(sys.stdin.read())
    if path is None:
        return 0
    if path.suffix in BIOME_EXTENSIONS:
        format_with_biome(path)
        return 0
    if not is_shell_script(path):
        return 0
    findings = shellcheck_findings(path)
    if findings:
        context = f"{GUIDANCE}\n{findings}"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
