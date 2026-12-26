#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "jonas-guard"))

from bash_guard import SHELLS, basename, heads, segments, split_heredocs, split_options, strip_prefixes, substitutions, tokenize
from jonas_agent_block import is_jonas

SSH_PROGRAMS = frozenset({"ssh", "scp", "sftp", "rsync", "sshpass", "ssh-copy-id", "docker"})
ROOT_TARGET = re.compile(r"^(?:(?:DOCKER_HOST=|--host=|-H)?ssh://|)root@(\[[^\]]+\]|[A-Za-z0-9._-]+)(?:[:/]|$)")
OVERRIDE = re.compile(r"^-F|ProxyCommand|ProxyJump|^-J", re.IGNORECASE)
ROOT_LOGIN = re.compile(r"(?:^| )(?:-l ?|-o ?User=)root(?: |$)")
REFUSAL = "Refused: agents never SSH to Jonas as root, directly or around the block. Use the Manta tools, or ask Kevin."


def targets_jonas(words: list[str]) -> bool:
    matches = (ROOT_TARGET.match(word) for word in words)
    return any(match is not None and is_jonas(match.group(1)) for match in matches)


def logs_in_as_root_to_jonas(words: list[str]) -> bool:
    if not ROOT_LOGIN.search(" ".join(words)):
        return False
    return any(("." in word or word in {"jonas", "tower"}) and is_jonas(word) for word in words)


def check_words(words: list[str]) -> bool:
    argv = strip_prefixes(words)
    if not argv:
        return False
    head, rest = basename(argv[0]), argv[1:]
    if head == "tailscale" and "ssh" in rest:
        return True
    if head in SHELLS:
        options, inner = split_options(rest, frozenset({"-o", "-O"}))
        return bool(inner) and any("c" in option for option in options) and check(inner[0])
    if head == "eval":
        return check(" ".join(rest))
    if head not in SSH_PROGRAMS:
        return False
    if targets_jonas(words):
        return True
    return any(OVERRIDE.search(word) for word in rest) and logs_in_as_root_to_jonas(rest)


def check(command: str) -> bool:
    text, bodies = split_heredocs(command)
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
