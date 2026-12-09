#!/usr/bin/env python3
"""Copy the kit into a repo at tools/slopkit, and report repos whose copy has drifted.

Usage:
  python3 slopkit/sync.py sync <repo> [--ts] [--py]
  python3 slopkit/sync.py drift <repo>... | --all [--repos-file FILE]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from sloplib import manifest

KIT_DIR = Path(__file__).resolve().parent
VENDORED_PATHS = ("slop.py", "sloplib", "versions.json", "guidance.json", "rules.json", "eslint")
VENDORED_DESTINATION = Path("tools") / "slopkit"
TEMPLATES_DIR = KIT_DIR / "templates"
DEFAULT_REPOS_FILE = KIT_DIR / "repos.json"
CONFIG_NAME = "slop.config.json"
ESLINT_CONFIG_NAME = "eslint.config.js"
RUFF_CONFIG_NAME = "ruff.toml"
RUFF_TEMPLATE_NAME = "repo-ruff.toml"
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


def seed_template(repo: Path, template_name: str, name: str) -> str | None:
    target = repo / name
    if target.exists():
        return None
    shutil.copyfile(TEMPLATES_DIR / template_name, target)
    return name


def seed_repo_files(repo: Path, want_ts: bool, want_py: bool) -> list[str]:
    """Create repo-owned files that do not exist yet. Existing files are never overwritten."""
    created = [seed_config(repo, want_ts, want_py)]
    if want_ts:
        created.append(seed_template(repo, ESLINT_CONFIG_NAME, ESLINT_CONFIG_NAME))
    if want_py:
        created.append(seed_template(repo, RUFF_TEMPLATE_NAME, RUFF_CONFIG_NAME))
    return [name for name in created if name is not None]


def sync_repo(repo: Path, want_ts: bool, want_py: bool) -> list[str]:
    if not repo.is_dir():
        raise SyncError(f"{repo} is not a directory")
    destination = repo / VENDORED_DESTINATION
    copy_kit(destination)
    written = manifest.write_manifest(destination)
    created = seed_repo_files(repo, want_ts, want_py)
    lines = [f"synced kit {written['kit_version']} to {destination} ({len(written['files'])} files)"]
    lines.extend(f"created {name} (repo-owned, edit it)" for name in created)
    return lines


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
