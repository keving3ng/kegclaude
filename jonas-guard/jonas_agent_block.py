#!/usr/bin/env python3
from __future__ import annotations

import os
import posixpath
import re
import socket
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

JONAS_NAMES = frozenset({"jonas", "jonas.local", "jonas.lan", "tower", "tower.local", "jonas.mooneye-piano.ts.net"})
JONAS_ADDRESSES = frozenset({"192.168.0.126", "100.95.89.116", "fd7a:115c:a1e0::b401:5978"})
JONAS_DOMAIN = "keglab.dev"
AGENT_VARIABLES = ("CLAUDECODE", "AI_AGENT", "CODEX_THREAD_ID", "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED")
AGENT_PROGRAMS = frozenset({"claude", "codex"})
BRIDGE_ARGUMENTS = (
    "-T -o BatchMode=yes -o ConnectTimeout=10 root@192.168.0.126 "
    "docker exec -i keg-config python -m keg_config.bridge"
)
MANTA_SERVER = re.compile(r" -m keg_config\.client mcp$")
MAX_ANCESTORS = 64


@dataclass(frozen=True)
class Process:
    program: str
    command: str


def resolve(host: str) -> set[str]:
    try:
        return {str(entry[4][0]).split("%")[0] for entry in socket.getaddrinfo(host, None)}
    except (OSError, UnicodeError):
        return set()


def is_jonas(host: str) -> bool:
    name = host.strip("[]").rstrip(".").lower()
    if name in JONAS_NAMES or name in JONAS_ADDRESSES:
        return True
    if name == JONAS_DOMAIN or name.endswith("." + JONAS_DOMAIN):
        return True
    return bool(resolve(name) & JONAS_ADDRESSES)


def process_table(column: str) -> dict[int, tuple[int, str]]:
    listing = subprocess.run(
        ["/bin/ps", "-A", "-o", f"pid=,ppid=,{column}="], capture_output=True, text=True, errors="replace", check=True, timeout=10
    ).stdout
    table: dict[int, tuple[int, str]] = {}
    for line in listing.splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3:
            table[int(parts[0])] = (int(parts[1]), parts[2])
    return table


def ancestors(pid: int) -> list[Process]:
    try:
        programs = process_table("comm")
        commands = process_table("command")
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    found: list[Process] = []
    while pid > 1 and pid in programs and len(found) < MAX_ANCESTORS:
        parent, program = programs[pid]
        found.append(Process(program, commands.get(pid, (0, ""))[1]))
        pid = parent
    return found


def is_agent(environment: Mapping[str, str], chain: Sequence[Process]) -> bool:
    if any(environment.get(name) for name in AGENT_VARIABLES):
        return True
    return any(posixpath.basename(process.program) in AGENT_PROGRAMS for process in chain)


def is_manta_server(process: Process) -> bool:
    python = posixpath.basename(process.program).lower().startswith("python")
    return python and bool(MANTA_SERVER.search(process.command))


def is_manta_bridge(chain: Sequence[Process]) -> bool:
    for index, process in enumerate(chain[:-1]):
        if posixpath.basename(process.program) == "ssh":
            words = process.command.split(" ", 1)
            arguments = words[1] if len(words) == 2 else ""
            return arguments == BRIDGE_ARGUMENTS and is_manta_server(chain[index + 1])
    return False


def should_block(host: str, environment: Mapping[str, str], chain: Sequence[Process]) -> bool:
    return is_jonas(host) and is_agent(environment, chain) and not is_manta_bridge(chain)


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2:
        return 1
    return 0 if should_block(argv[1], os.environ, ancestors(os.getppid())) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
