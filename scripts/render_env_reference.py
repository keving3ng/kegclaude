#!/usr/bin/env python3
"""Generate the environment reference in README.md from ~/.claude, or check that it is current.

Reads ~/.claude/settings.json (enabledPlugins, hooks, statusLine, scalar settings, mcpServers names)
and ~/.claude/skills/*/SKILL.md frontmatter (name, description). Writes the result between
<!-- generated:env:start --> and <!-- generated:env:end --> in README.md.

It never prints anything from the settings `env` or `permissions` blocks, or any setting whose name
looks like a secret. Standard library only.

  python3 scripts/render_env_reference.py          rewrite the generated block
  python3 scripts/render_env_reference.py --check  exit 1 and print a diff when README is stale
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

START_MARKER = "<!-- generated:env:start -->"
END_MARKER = "<!-- generated:env:end -->"
STALE_MESSAGE = "README is stale: run python3 scripts/render_env_reference.py and commit"

# Top-level settings that are never rendered as scalars: structured blocks, or blocks that hold secrets.
NEVER_RENDERED_KEYS = frozenset({"env", "permissions"})
SECRET_LOOKING_KEY = re.compile(r"key|token|secret|password|credential|helper", re.IGNORECASE)
MAX_COMMAND_CHARS = 140
MAX_DESCRIPTION_CHARS = 220

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_settings(path: Path) -> dict[str, object]:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} is not a JSON object")
    return loaded


def table_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def code_cell(text: str) -> str:
    return "`" + table_cell(shorten(text, MAX_COMMAND_CHARS)).replace("`", "'") + "`"


def render_scalar_settings(settings: dict[str, object]) -> list[str]:
    rows: list[str] = []
    for key in sorted(settings):
        value = settings[key]
        if key.startswith("$") or key in NEVER_RENDERED_KEYS or SECRET_LOOKING_KEY.search(key):
            continue
        if isinstance(value, (bool, int, float, str)):
            rows.append(f"| `{key}` | `{json.dumps(value)}` |")
    return ["### Settings", "", "| Setting | Value |", "|---|---|", *rows, ""]


def render_status_line(settings: dict[str, object]) -> list[str]:
    status_line = settings.get("statusLine")
    command = status_line.get("command") if isinstance(status_line, dict) else None
    if not isinstance(command, str):
        return ["### Status line", "", "Not configured.", ""]
    return ["### Status line", "", f"Command: {code_cell(command)}", ""]


def render_plugins(settings: dict[str, object]) -> list[str]:
    plugins = settings.get("enabledPlugins")
    rows: list[str] = []
    if isinstance(plugins, dict):
        for name in sorted(plugins):
            state = "enabled" if plugins[name] is True else "disabled"
            rows.append(f"| `{name}` | {state} |")
    return ["### Plugins", "", "| Plugin | State |", "|---|---|", *rows, ""]


def render_hooks(settings: dict[str, object]) -> list[str]:
    hooks = settings.get("hooks")
    rows: list[str] = []
    if isinstance(hooks, dict):
        for event in sorted(hooks):
            for entry in hooks[event] if isinstance(hooks[event], list) else []:
                rows.extend(render_hook_entry(event, entry))
    return ["### Hooks", "", "| Event | Matcher | Command |", "|---|---|---|", *rows, ""]


def render_hook_entry(event: str, entry: object) -> list[str]:
    if not isinstance(entry, dict):
        return []
    matcher = entry.get("matcher")
    matcher_text = f"`{table_cell(matcher)}`" if isinstance(matcher, str) and matcher else "any"
    rows: list[str] = []
    for hook in entry.get("hooks", []):
        command = hook.get("command") if isinstance(hook, dict) else None
        if isinstance(command, str):
            rows.append(f"| {event} | {matcher_text} | {code_cell(command)} |")
    return rows


def render_mcp_servers(settings: dict[str, object]) -> list[str]:
    servers = settings.get("mcpServers")
    names = sorted(servers) if isinstance(servers, dict) else []
    listing = ", ".join(f"`{name}`" for name in names) if names else "none configured in settings.json"
    return ["### MCP servers in settings.json", "", listing, ""]


def parse_frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    values: dict[str, str] = {}
    last_key = ""
    for line in lines[1:]:
        if line.strip() == "---":
            break
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if match:
            last_key = match.group(1)
            values[last_key] = match.group(2).strip().strip("\"'")
        elif last_key and line.startswith((" ", "\t")):
            values[last_key] = (values[last_key] + " " + line.strip()).strip()
    return values


def render_skills(skills_dir: Path) -> list[str]:
    rows: list[str] = []
    for skill_file in sorted(skills_dir.glob("*/SKILL.md")):
        meta = parse_frontmatter(skill_file.read_text(encoding="utf-8"))
        name = meta.get("name") or skill_file.parent.name
        description = shorten(meta.get("description", ""), MAX_DESCRIPTION_CHARS)
        rows.append(f"| `{name}` | {table_cell(description)} |")
    return ["### Skills (`~/.claude/skills/`)", "", "| Skill | Description |", "|---|---|", *rows, ""]


def render_block(settings: dict[str, object], skills_dir: Path) -> str:
    parts: list[str] = [
        "## Environment reference (generated)",
        "",
        "Generated from `~/.claude/settings.json` and `~/.claude/skills/*/SKILL.md` by",
        "`python3 scripts/render_env_reference.py`. Do not edit between the markers; change the",
        "environment, then regenerate. `--check` fails when this block is stale.",
        "",
        *render_scalar_settings(settings),
        *render_status_line(settings),
        *render_plugins(settings),
        *render_hooks(settings),
        *render_mcp_servers(settings),
        *render_skills(skills_dir),
    ]
    return "\n".join(parts).rstrip() + "\n"


def replace_block(readme: str, block: str) -> str:
    start = readme.find(START_MARKER)
    end = readme.find(END_MARKER)
    if start == -1 or end == -1 or end < start:
        raise ValueError(f"README.md needs {START_MARKER} and {END_MARKER} markers, in that order")
    before = readme[: start + len(START_MARKER)]
    after = readme[end:]
    return f"{before}\n{block}{after}"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 with a diff if README is stale")
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--readme", type=Path, default=REPO_ROOT / "README.md")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    claude_dir = args.home / ".claude"
    try:
        settings = load_settings(claude_dir / "settings.json")
        current = args.readme.read_text(encoding="utf-8")
        expected = replace_block(current, render_block(settings, claude_dir / "skills"))
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    if expected == current:
        print("README environment reference is current.")
        return 0
    if args.check:
        diff = difflib.unified_diff(
            current.splitlines(keepends=True),
            expected.splitlines(keepends=True),
            fromfile="README.md (committed)",
            tofile="README.md (generated)",
        )
        sys.stdout.writelines(diff)
        print(f"\n{STALE_MESSAGE}")
        return 1
    args.readme.write_text(expected, encoding="utf-8")
    print(f"Updated {args.readme}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
