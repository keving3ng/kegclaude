from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath

YAML_SUFFIXES = (".yml", ".yaml")
DOCKERFILE = "dockerfile"
SHEBANG = "#!"
DOCKER_DIRECTIVE = re.compile(r"^#\s*(?:syntax|escape|check)\s*=")
HEREDOC = re.compile(r"<<(?!<)-?\s*\\?(['\"]?)([A-Za-z_]\w*)\1")
QUOTES = "'\""
SHELL_COMMENT_AFTER = " \t;&|()"
YAML_QUOTE_AFTER = " \t:[{,-"


@dataclass
class Scan:
    is_yaml: bool
    quote: str = ""
    heredocs: list[str] = field(default_factory=list)


def _opens_quote(line: str, index: int, scan: Scan) -> bool:
    if line[index] not in QUOTES:
        return False
    return not scan.is_yaml or index == 0 or line[index - 1] in YAML_QUOTE_AFTER


def _starts_comment(line: str, index: int, scan: Scan) -> bool:
    if line[index] != "#":
        return False
    before = " \t" if scan.is_yaml else SHELL_COMMENT_AFTER
    return index == 0 or line[index - 1] in before


def _read_heredoc(line: str, index: int, scan: Scan) -> int:
    found = None if scan.is_yaml else HEREDOC.match(line, index)
    if found is None or line[index - 1 : index] == "<":
        return index + 1
    scan.heredocs.append(found.group(2))
    return found.end()


def _step(line: str, index: int, scan: Scan) -> int:
    char = line[index]
    if char == "\\" and scan.quote != "'":
        return index + 2
    if scan.quote:
        scan.quote = "" if char == scan.quote else scan.quote
        return index + 1
    if _opens_quote(line, index, scan):
        scan.quote = char
        return index + 1
    return _read_heredoc(line, index, scan)


def _comment_in(line: str, scan: Scan) -> str | None:
    index = 0
    while index < len(line):
        if not scan.quote and _starts_comment(line, index, scan):
            return line[index:]
        index = _step(line, index, scan)
    return None


def comments(path: str, text: str) -> list[tuple[int, str]]:
    name = PurePosixPath(path).name.lower()
    scan = Scan(is_yaml=name.endswith(YAML_SUFFIXES))
    is_dockerfile = name.startswith(DOCKERFILE) or name.endswith(f".{DOCKERFILE}")
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        if scan.heredocs:
            if line.strip() == scan.heredocs[0]:
                scan.heredocs.pop(0)
            continue
        if number == 1 and line.startswith(SHEBANG):
            continue
        if is_dockerfile and DOCKER_DIRECTIVE.match(line):
            continue
        comment = _comment_in(line, scan)
        if scan.is_yaml:
            scan.quote = ""
        if comment is not None:
            found.append((number, comment))
    return found
