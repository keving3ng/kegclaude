#!/usr/bin/env python3
"""The one lint entry point in every repo that vendors the kit.

Run from the repo root: python3 tools/slopkit/slop.py <command>
Python 3.11+, standard library only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sloplib import manifest

KIT_DIR = Path(__file__).resolve().parent
KIT_SOURCE_MARKERS = ("sync.py", "templates")
EXIT_OK = 0
EXIT_PROBLEMS = 1


def is_kit_source(kit_dir: Path) -> bool:
    return all((kit_dir / marker).exists() for marker in KIT_SOURCE_MARKERS)


def run_self_check(_args: argparse.Namespace) -> int:
    if is_kit_source(KIT_DIR) and manifest.read_manifest(KIT_DIR) is None:
        print("self-check: this is the kit source, not a vendored copy; nothing to verify")
        return EXIT_OK
    problems = manifest.verify_vendored(KIT_DIR)
    if not problems:
        print(f"self-check: PASS, kit {manifest.kit_version(KIT_DIR)} matches MANIFEST.json")
        return EXIT_OK
    for problem in problems:
        print(f"self-check: {problem}")
    print("DO INSTEAD: never edit tools/slopkit by hand. Change the kit in kegclaude/slopkit,")
    print("  then run `python3 slopkit/sync.py sync <this repo>` and commit the result.")
    return EXIT_PROBLEMS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="slop.py", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    self_check = commands.add_parser("self-check", help="verify the vendored kit against MANIFEST.json")
    self_check.set_defaults(handler=run_self_check)
    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
