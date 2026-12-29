from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import cast

REGISTER_NAME = "guards.json"
GUARD_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
DEFAULT_TIMEOUT_SECONDS = 1800
ENTRY_KEYS = frozenset({"id", "file", "find", "replace", "command", "test", "timeout_seconds"})
REGISTER_KEYS = frozenset({"guards", "leave_out"})


class GuardRegisterError(Exception):
    pass


@dataclass(frozen=True)
class Removal:
    file: str
    find: str
    replace: str


@dataclass(frozen=True)
class Guard:
    guard_id: str
    command: str
    test: str
    timeout_seconds: int
    removal: Removal | None


@dataclass(frozen=True)
class Register:
    guards: tuple[Guard, ...]
    leave_out: tuple[str, ...]


def _inside_repository(relative: str) -> bool:
    path = PurePosixPath(relative)
    return bool(relative) and not path.is_absolute() and ".." not in path.parts


def _required_text(entry: dict[str, object], key: str, where: str) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not value.strip():
        raise GuardRegisterError(f"{where}: \"{key}\" must be a non-empty string")
    return value


def _removal(entry: dict[str, object], where: str) -> Removal | None:
    replace = entry.get("replace")
    if replace is None:
        if "file" in entry or "find" in entry:
            raise GuardRegisterError(
                f"{where}: \"file\" and \"find\" need \"replace\" (use \"\" to delete the text); "
                "an entry without all three only checks that the test ran"
            )
        return None
    if not isinstance(replace, str):
        raise GuardRegisterError(f"{where}: \"replace\" must be a string")
    file, find = _required_text(entry, "file", where), _required_text(entry, "find", where)
    if not _inside_repository(file):
        raise GuardRegisterError(f"{where}: \"file\" must be a path inside the repository, not {file}")
    if find == replace:
        raise GuardRegisterError(f"{where}: \"replace\" equals \"find\", so nothing would be removed")
    return Removal(file, find, replace)


def _timeout(entry: dict[str, object], where: str) -> int:
    value = entry.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise GuardRegisterError(f"{where}: \"timeout_seconds\" must be a whole number above 0")
    return value


def _guard(raw: object, position: int) -> Guard:
    where = f"{REGISTER_NAME} entry {position}"
    if not isinstance(raw, dict):
        raise GuardRegisterError(f"{where}: must be an object")
    entry = cast("dict[str, object]", raw)
    unknown = sorted(set(entry) - ENTRY_KEYS)
    if unknown:
        raise GuardRegisterError(f"{where}: unknown key(s) {', '.join(unknown)}")
    guard_id = _required_text(entry, "id", where)
    if not GUARD_ID.fullmatch(guard_id):
        raise GuardRegisterError(f"{where}: \"id\" may hold letters, digits, - _ and . only")
    where = f"{REGISTER_NAME} guard {guard_id}"
    return Guard(
        guard_id=guard_id,
        command=_required_text(entry, "command", where),
        test=_required_text(entry, "test", where),
        timeout_seconds=_timeout(entry, where),
        removal=_removal(entry, where),
    )


def _leave_out(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, list) or not all(isinstance(path, str) and _inside_repository(path) for path in raw):
        raise GuardRegisterError(f"{REGISTER_NAME}: \"leave_out\" must be a list of paths inside the repository")
    return tuple(cast("list[str]", raw))


def parse_register(text: str) -> Register:
    try:
        document = json.loads(text)
    except json.JSONDecodeError as error:
        raise GuardRegisterError(f"{REGISTER_NAME} is not valid JSON: {error}") from error
    if not isinstance(document, dict) or not isinstance(document.get("guards"), list):
        raise GuardRegisterError(f"{REGISTER_NAME} must be an object with a \"guards\" list")
    unknown = sorted(set(document) - REGISTER_KEYS)
    if unknown:
        raise GuardRegisterError(f"{REGISTER_NAME}: unknown key(s) {', '.join(unknown)}")
    guards = tuple(_guard(raw, position) for position, raw in enumerate(document["guards"], start=1))
    ids = [guard.guard_id for guard in guards]
    repeated = sorted({guard_id for guard_id in ids if ids.count(guard_id) > 1})
    if repeated:
        raise GuardRegisterError(f"{REGISTER_NAME}: id(s) used more than once: {', '.join(repeated)}")
    return Register(guards, _leave_out(document.get("leave_out", [])))


def read_register(root: Path) -> Register:
    path = root / REGISTER_NAME
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise GuardRegisterError(f"cannot read {REGISTER_NAME} at the repository root: {error}") from error
    return parse_register(text)
