#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "jonas-guard"))

from bash_guard import SHELLS, basename, heads, segments, split_heredocs, split_options, strip_prefixes, substitutions
from jonas_agent_block import is_jonas

SSH_PROGRAMS = frozenset({"ssh", "scp", "sftp", "rsync", "sshpass", "ssh-copy-id", "docker"})
ROOT_TARGET = re.compile(r"^(?:(?:DOCKER_HOST=|--host=|-H)?ssh://|)root@(\[[^\]]+\]|[A-Za-z0-9._-]+)(?:[:/]|$)")
OVERRIDE = re.compile(r"^-[A-Za-z0-9]*[FJ]|ProxyCommand|ProxyJump|HostName", re.IGNORECASE)
KEYWORDS = frozenset({"if", "then", "elif", "else", "while", "until", "do", "!", "coproc"})
REFUSAL = "Refused: agents never SSH to Jonas as root, directly or around the block. Use the Manta tools, or ask Kevin."


def targets_jonas(words: list[str]) -> bool:
    matches = (ROOT_TARGET.match(word) for word in words)
    return any(match is not None and is_jonas(match.group(1)) for match in matches)


def flatten(text: str) -> str:
    out: list[str] = []
    quote = ""
    previous = " "
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and quote != "'":
            pair = text[index : index + 2]
            out.append("" if pair == "\\\n" else pair)
            previous = previous if pair == "\\\n" else "x"
            index += 2
            continue
        if quote:
            quote = "" if char == quote else quote
        elif char in "'\"":
            quote = char
        elif char == "#" and previous in " \t\n;&|()<>":
            end = text.find("\n", index)
            index = len(text) if end == -1 else end
            continue
        out.append(" ; " if char == "\n" and not quote else char)
        previous = char
        index += 1
    return "".join(out)


def tokenize(text: str) -> list[str]:
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def logs_in_as_root_to_jonas(words: list[str]) -> bool:
    if not any("root" in word for word in words):
        return False
    return any(part and is_jonas(part) for word in words for part in re.split(r"[@=:/]", word))


def check_words(words: list[str]) -> bool:
    while words and words[0] in KEYWORDS:
        words = words[1:]
    argv = strip_prefixes(words)
    if not argv:
        return False
    head, rest = basename(argv[0]), argv[1:]
    if head == "tailscale" and "ssh" in rest:
        return True
    if head in SHELLS:
        options, inner = split_options(rest, frozenset({"-o", "-O"}))
        return bool(inner) and any("c" in option for option in options) and check(inner[0])
    if head == "find":
        return any(check_words(rest[index + 1 :]) for index, word in enumerate(rest) if word in {"-exec", "-execdir"})
    if head == "eval":
        return check(" ".join(rest))
    if head not in SSH_PROGRAMS:
        return False
    if targets_jonas(words):
        return True
    return any(OVERRIDE.search(word) for word in rest) and logs_in_as_root_to_jonas(rest)


def check(command: str) -> bool:
    raw, bodies = split_heredocs(command)
    if "$'" in raw and targets_jonas(command.split()):
        return True
    text = flatten(raw)
    try:
        argvs = segments(tokenize(text))
    except ValueError:
        return targets_jonas(command.split())
    fed = [body for intro, body in bodies if heads(intro) & (SHELLS | {"ssh"})]
    return any(check_words(argv) for argv in argvs) or any(check(inner) for inner in substitutions(text) + fed)


def main() -> int:
    try:
        command = json.load(sys.stdin)["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 0
    if not isinstance(command, str) or not check(command):
        return 0
    decision = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": REFUSAL}
    print(json.dumps({"hookSpecificOutput": decision}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
