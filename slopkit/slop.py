#!/usr/bin/env python3
"""The one lint entry point in every repo that vendors the kit.

Run from the repo root: python3 tools/slopkit/slop.py <command>
Python 3.11+, standard library only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sloplib import commands, manifest
from sloplib.basecheck import BaseError
from sloplib.baseline import BaselineError
from sloplib.config import ConfigError
from sloplib.runner import Context, load_context
from sloplib.toolrun import ToolError

KIT_DIR = Path(__file__).resolve().parent
KIT_SOURCE_MARKERS = ("sync.py", "templates")
EXIT_OK = 0
EXIT_PROBLEMS = 1
EXIT_CANNOT_RUN = 2
CANNOT_RUN_ERRORS = (ConfigError, ToolError, BaselineError, BaseError)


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


def repo_context() -> Context:
    return load_context(Path.cwd().resolve(), KIT_DIR)


def run_check(args: argparse.Namespace) -> int:
    return commands.run_check(repo_context(), args.base)


def run_baseline(args: argparse.Namespace) -> int:
    if args.init:
        return commands.run_baseline_init(repo_context())
    if args.tighten:
        return commands.run_baseline_tighten(repo_context())
    if args.drop_rule:
        return commands.run_baseline_drop_rule(repo_context(), args.drop_rule)
    if args.rename:
        return commands.run_baseline_rename(repo_context(), args.rename[0], args.rename[1])
    return commands.run_baseline_add_rules(repo_context(), args.add_rule)


def run_report(args: argparse.Namespace) -> int:
    return commands.run_report(repo_context(), args.json)


def run_fix(_args: argparse.Namespace) -> int:
    return commands.run_fix(repo_context())


def add_baseline_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    baseline = subparsers.add_parser("baseline", help="create or shrink slop-baseline.json")
    action = baseline.add_mutually_exclusive_group(required=True)
    action.add_argument("--init", action="store_true", help="record current findings; only when no baseline exists")
    action.add_argument("--tighten", action="store_true", help="lower counts to the current findings; never raises")
    action.add_argument("--add-rule", action="append", metavar="RULE", help="record counts for a newly enabled rule")
    action.add_argument("--drop-rule", metavar="RULE", help="forget a rule that a kit upgrade removed")
    action.add_argument("--rename", nargs=2, metavar=("OLD", "NEW"), help="move a renamed file's entries; never raises")
    baseline.set_defaults(handler=run_baseline)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="slop.py", description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    self_check = subparsers.add_parser("self-check", help="verify the vendored kit against MANIFEST.json")
    self_check.set_defaults(handler=run_self_check)
    check = subparsers.add_parser("check", help="lint, and fail unless findings equal the baseline exactly")
    check.add_argument("--base", metavar="REF", help="also fail if the baseline is looser than on this git ref")
    check.set_defaults(handler=run_check)
    add_baseline_parser(subparsers)
    report = subparsers.add_parser("report", help="finding totals for cleanup tickets")
    report.add_argument("--by-rule", action="store_true", help="group totals by rule (the default and only grouping)")
    report.add_argument("--json", action="store_true", help="print JSON instead of a table")
    report.set_defaults(handler=run_report)
    fix = subparsers.add_parser("fix", help="run eslint and ruff autofix, tighten the baseline, then check")
    fix.set_defaults(handler=run_fix)
    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.handler(args))
    except CANNOT_RUN_ERRORS as error:
        print(f"slop.py: {error}", file=sys.stderr)
        return EXIT_CANNOT_RUN


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
