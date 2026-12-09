"""SLOP010: the repo's tsconfig must have strict mode on, directly or through `extends`."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from sloplib.findings import Finding

RULE = "SLOP010"
RUNNER_RULES = (RULE,)
TRAILING_COMMA = re.compile(r",(\s*[}\]])")
MAX_EXTENDS_DEPTH = 10


def _string_end(text: str, start: int) -> int:
    """Index just past the JSON string that opens at start."""
    index = start + 1
    while index < len(text) and text[index] != '"':
        index += 2 if text[index] == "\\" else 1
    return index + 1


def _comment_end(text: str, start: int) -> int:
    if text.startswith("//", start):
        newline = text.find("\n", start)
        return len(text) if newline == -1 else newline
    closing = text.find("*/", start)
    return len(text) if closing == -1 else closing + 2


def strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments and trailing commas, leaving string contents alone."""
    pieces: list[str] = []
    plain: list[str] = []
    index = 0
    while index < len(text):
        if text[index] == '"':
            end = _string_end(text, index)
            pieces.append(TRAILING_COMMA.sub(r"\1", "".join(plain)))
            pieces.append(text[index:end])
            plain = []
            index = end
        elif text.startswith(("//", "/*"), index):
            index = _comment_end(text, index)
        else:
            plain.append(text[index])
            index += 1
    pieces.append(TRAILING_COMMA.sub(r"\1", "".join(plain)))
    return "".join(pieces)


def _read(path: Path) -> dict[str, Any] | None:
    try:
        loaded = json.loads(strip_jsonc(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        return None
    return loaded if isinstance(loaded, dict) else None


def _extended_path(spec: str, from_file: Path, root: Path) -> Path:
    is_relative = spec.startswith(".") or Path(spec).is_absolute()
    target = (from_file.parent / spec) if is_relative else (root / "node_modules" / spec)
    if target.is_dir():
        return target / "tsconfig.json"
    return target if target.suffix == ".json" else target.with_name(target.name + ".json")


def _extends_list(config: dict[str, Any]) -> list[str]:
    extends = config.get("extends", [])
    specs = [extends] if isinstance(extends, str) else extends
    return [spec for spec in specs if isinstance(spec, str)]


def strict_setting(path: Path, root: Path, depth: int = 0) -> bool | None:
    """The effective compilerOptions.strict, or None when no readable config sets it."""
    config = _read(path)
    if config is None or depth > MAX_EXTENDS_DEPTH:
        return None
    own = (config.get("compilerOptions") or {}).get("strict")
    if isinstance(own, bool):
        return own
    for spec in reversed(_extends_list(config)):
        inherited = strict_setting(_extended_path(spec, path, root), root, depth + 1)
        if inherited is not None:
            return inherited
    return None


def strict_findings(root: Path, tsconfig_name: str) -> list[Finding]:
    path = root / tsconfig_name
    if not path.is_file():
        return [Finding(tsconfig_name, 1, RULE, f"{tsconfig_name} not found, so strict mode cannot be confirmed")]
    setting = strict_setting(path, root)
    if setting is True:
        return []
    state = "is false" if setting is False else "is not set in this file or a readable config it extends"
    return [Finding(tsconfig_name, 1, RULE, f"compilerOptions.strict {state}")]
