#!/usr/bin/env python3
"""Copy the kit into a repo at tools/slopkit, and report repos whose copy has drifted.

Usage:
  python3 slopkit/sync.py sync <repo> [--ts] [--py]
  python3 slopkit/sync.py drift <repo>... | --all [--repos-file FILE]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from sloplib import manifest

KIT_DIR = Path(__file__).resolve().parent
VENDORED_PATHS = ("slop.py", "sloplib", "versions.json", "guidance.json", "eslint", "ruff.toml")
VENDORED_DESTINATION = Path("tools") / "slopkit"
TEMPLATES_DIR = KIT_DIR / "templates"
DEFAULT_REPOS_FILE = KIT_DIR / "repos.json"
CONFIG_NAME = "slop.config.json"
ESLINT_CONFIG_NAME = "eslint.config.js"
RUFF_CONFIG_NAME = "ruff.toml"
RUFF_TEMPLATE_NAME = "repo-ruff.toml"
DOT_RUFF_CONFIG_NAME = ".ruff.toml"
PYPROJECT_NAME = "pyproject.toml"
PYPROJECT_RUFF_TABLE = re.compile(r"^\[tool\.ruff[.\]]", re.MULTILINE)
OTHER_ESLINT_CONFIG = re.compile(r"eslint\.config\.(mjs|cjs|ts|mts|cts)|\.eslintrc(\..+)?")
KIT_ESLINT_IMPORT = "tools/slopkit/eslint"
KIT_RUFF_EXTEND = "tools/slopkit/ruff.toml"
OWN_ESLINT_NOTE = (
    "eslint.config.js does not use the kit: it was left as it is. Make it export kegConfig "
    "(see slopkit/templates/eslint.config.js); rules the kit does not have go in a block after it."
)
OWN_RUFF_NOTE = (
    'ruff.toml does not use the kit: it was left as it is. Make its first line: extend = "tools/slopkit/ruff.toml"'
)
KEPT_ESLINT_NOTE = (
    "kept {name}: eslint.config.js was not created, because ESLint reads one config file. "
    "Rename {name} to eslint.config.js and make it export kegConfig (see tools/slopkit/eslint/index.js); "
    "rules the kit does not have go in a block after it."
)
KEPT_RUFF_NOTE = (
    "kept .ruff.toml: ruff.toml was not created, because ruff reads one config file. "
    'Rename it to ruff.toml and make its first line: extend = "tools/slopkit/ruff.toml"'
)
PYPROJECT_RUFF_NOTE = (
    "pyproject.toml has [tool.ruff] settings that ruff no longer reads, because ruff.toml comes first. "
    "Move the ones the repo still needs into ruff.toml below the extend line, then delete that section."
)
MISSING_SECTION_NOTE = (
    'slop.config.json has no "{language}" section, so slop check does not lint that language. '
    'It was left as it is. Add "{language}": {example} with the repo\'s own paths, then run slop.py check.'
)
EXIT_OK = 0
EXIT_PROBLEMS = 1


class SyncError(Exception):
    """A problem the person running sync.py can act on."""


def kit_source_files() -> list[str]:
    """Relative paths of every file that gets vendored."""
    files: list[str] = []
    for entry in VENDORED_PATHS:
        source = KIT_DIR / entry
        if source.is_file():
            files.append(entry)
        elif source.is_dir():
            files.extend(f"{entry}/{name}" for name in manifest.list_files(source))
        else:
            raise SyncError(f"kit is incomplete: {source} does not exist")
    return sorted(files)


def copy_kit(destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    for relative in kit_source_files():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(KIT_DIR / relative, target)


def seed_config(repo: Path, want_ts: bool, want_py: bool) -> str | None:
    target = repo / CONFIG_NAME
    if target.exists():
        return None
    config = json.loads((TEMPLATES_DIR / CONFIG_NAME).read_text(encoding="utf-8"))
    if not want_ts:
        config.pop("ts", None)
    if not want_py:
        config.pop("py", None)
    target.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return CONFIG_NAME


def missing_language_notes(repo: Path, want_ts: bool, want_py: bool) -> list[str]:
    target = repo / CONFIG_NAME
    try:
        config = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SyncError(f"{target} is not valid JSON: {error}") from error
    template = json.loads((TEMPLATES_DIR / CONFIG_NAME).read_text(encoding="utf-8"))
    wanted = [language for language, want in (("ts", want_ts), ("py", want_py)) if want]
    return [
        MISSING_SECTION_NOTE.format(language=language, example=json.dumps(template[language]))
        for language in wanted
        if language not in config
    ]


def seed_template(repo: Path, template_name: str, name: str) -> str | None:
    target = repo / name
    if target.exists():
        return None
    shutil.copyfile(TEMPLATES_DIR / template_name, target)
    return name


def uses_kit(config: Path, marker: str) -> bool:
    """Whether a repo-owned lint config points at the vendored kit."""
    return marker in config.read_text(encoding="utf-8")


def other_eslint_config(repo: Path) -> str | None:
    """The repo's own ESLint config under another name, if it has one. ESLint reads a single config file."""
    names = sorted(entry.name for entry in repo.iterdir() if OTHER_ESLINT_CONFIG.fullmatch(entry.name))
    return names[0] if names else None


def seed_eslint_config(repo: Path) -> tuple[str | None, str | None]:
    """(file created, note for the person). An existing config under another name is never shadowed."""
    other = other_eslint_config(repo)
    if other is not None:
        return None, KEPT_ESLINT_NOTE.format(name=other)
    created = seed_template(repo, ESLINT_CONFIG_NAME, ESLINT_CONFIG_NAME)
    return created, None if uses_kit(repo / ESLINT_CONFIG_NAME, KIT_ESLINT_IMPORT) else OWN_ESLINT_NOTE


def has_pyproject_ruff_settings(repo: Path) -> bool:
    pyproject = repo / PYPROJECT_NAME
    return pyproject.is_file() and PYPROJECT_RUFF_TABLE.search(pyproject.read_text(encoding="utf-8")) is not None


def seed_ruff_config(repo: Path) -> tuple[str | None, str | None]:
    """(file created, note for the person). Ruff reads .ruff.toml, then ruff.toml, then pyproject.toml: one only."""
    if (repo / DOT_RUFF_CONFIG_NAME).exists():
        return None, KEPT_RUFF_NOTE
    created = seed_template(repo, RUFF_TEMPLATE_NAME, RUFF_CONFIG_NAME)
    if not uses_kit(repo / RUFF_CONFIG_NAME, KIT_RUFF_EXTEND):
        return created, OWN_RUFF_NOTE
    return created, PYPROJECT_RUFF_NOTE if has_pyproject_ruff_settings(repo) else None


def seed_repo_files(repo: Path, want_ts: bool, want_py: bool) -> tuple[list[str], list[str]]:
    """Create repo-owned files that do not exist yet; never overwrite one. Returns (created files, notes)."""
    seeded = [(seed_config(repo, want_ts, want_py), None)]
    if want_ts:
        seeded.append(seed_eslint_config(repo))
    if want_py:
        seeded.append(seed_ruff_config(repo))
    created = [name for name, _ in seeded if name is not None]
    notes = [note for _, note in seeded if note is not None]
    notes.extend(missing_language_notes(repo, want_ts, want_py))
    return created, notes


def sync_repo(repo: Path, want_ts: bool, want_py: bool) -> list[str]:
    if not repo.is_dir():
        raise SyncError(f"{repo} is not a directory")
    destination = repo / VENDORED_DESTINATION
    copy_kit(destination)
    written = manifest.write_manifest(destination)
    created, notes = seed_repo_files(repo, want_ts, want_py)
    lines = [f"synced kit {written['kit_version']} to {destination} ({len(written['files'])} files)"]
    lines.extend(f"created {name} (repo-owned, edit it)" for name in created)
    return lines + notes


def drift_status(repo: Path) -> str | None:
    """None when the repo's copy matches this kit, otherwise one line saying what differs."""
    vendored = repo / VENDORED_DESTINATION
    try:
        recorded = manifest.read_manifest(vendored)
    except ValueError as error:
        return f"unreadable manifest: {error}"
    if recorded is None:
        return "not synced: no tools/slopkit/MANIFEST.json"
    current_version = manifest.kit_version(KIT_DIR)
    if recorded["kit_version"] != current_version:
        return f"kit version {recorded['kit_version']}, current kit is {current_version}"
    expected = manifest.hash_files(KIT_DIR, kit_source_files())
    actual = manifest.hash_files(vendored, manifest.list_files(vendored))
    problems = manifest.compare_files(expected, actual)
    if problems:
        return "content differs from kit: " + ", ".join(problems)
    return None


def listed_repos(repos_file: Path) -> list[Path]:
    listing = json.loads(repos_file.read_text(encoding="utf-8"))
    root = Path(str(listing["root"])).expanduser()
    return [root / str(name) for name in listing["repos"]]


def run_sync(args: argparse.Namespace) -> int:
    for line in sync_repo(Path(args.repo).resolve(), args.ts, args.py):
        print(line)
    return EXIT_OK


def run_drift(args: argparse.Namespace) -> int:
    repos = [Path(repo).resolve() for repo in args.repos]
    if args.all:
        repos.extend(listed_repos(Path(args.repos_file)))
    if not repos:
        raise SyncError("no repos to check: name a repo, or list repos in repos.json and pass --all")
    drifted = 0
    for repo in repos:
        status = drift_status(repo)
        drifted += status is not None
        print(f"{repo}: {status or 'ok'}")
    if drifted:
        print(f"{drifted} repo(s) drifted. Run: python3 {Path(__file__).name} sync <repo>, then commit.")
        return EXIT_PROBLEMS
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    sync = commands.add_parser("sync", help="copy the kit into <repo>/tools/slopkit and write MANIFEST.json")
    sync.add_argument("repo")
    sync.add_argument("--ts", action="store_true", help="also create eslint.config.js if missing")
    sync.add_argument("--py", action="store_true", help="also create ruff.toml if missing")
    sync.set_defaults(handler=run_sync)
    drift = commands.add_parser("drift", help="report repos whose vendored copy differs from this kit")
    drift.add_argument("repos", nargs="*")
    drift.add_argument("--all", action="store_true", help="also check every repo in repos.json")
    drift.add_argument("--repos-file", default=str(DEFAULT_REPOS_FILE))
    drift.set_defaults(handler=run_drift)
    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.handler(args))
    except SyncError as error:
        print(f"sync.py: {error}", file=sys.stderr)
        return EXIT_PROBLEMS


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
