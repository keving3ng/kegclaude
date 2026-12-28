#!/usr/bin/env python3
"""Report what a Mac Claude session actually loads, and fail when that is broken.

Starts from ~/.claude/CLAUDE.md and ~/code/CLAUDE.md / AGENTS.md, follows every
@import and symlink, then checks:

1. every import and symlink resolves, inside kegclaude or ~/.claude, or to
   ~/code/wiki/workspace-router.md;
2. which origin/main commits touching a loaded file the checkout has not pulled
   (reported only; this script never pulls, merges or checks out anything);
3. the total size loaded, against a byte budget.

Standard library only. Exit 0 when clean, 1 when a check fails, 2 on bad usage.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Rough estimate used across the Claude tooling: one token is about four bytes.
BYTES_PER_TOKEN = 4

# Size of everything loaded on 2026-12-10 (13,136 bytes) plus 10%.
BUDGET_BYTES = 14_450

# Unreviewed origin commits that are blocked on Kevin's review, by commit.
BLOCKING_TICKETS_BY_COMMIT = {
    "547826f": "AGENTCONFIG-3",
    "d3ff2f6": "AGENTCONFIG-4",
    "6d17680": "AGENTCONFIG-5",
}

IMPORT_LINE = re.compile(r"^@(\S+)\s*$")
TICKET_IN_SUBJECT = re.compile(r"\b[A-Z]+-\d+\b")
GIT_TIMEOUT_SECONDS = 60


@dataclass
class Layout:
    """Where the instruction files live. Tests point these at a temp HOME."""

    home: Path
    code_dir: Path
    kegclaude: Path

    @property
    def claude_dir(self) -> Path:
        return self.home / ".claude"

    @property
    def workspace_router(self) -> Path:
        return self.code_dir.resolve() / "wiki" / "workspace-router.md"

    @property
    def entry_files(self) -> list[Path]:
        return [
            self.claude_dir / "CLAUDE.md",
            self.code_dir / "CLAUDE.md",
            self.code_dir / "AGENTS.md",
        ]


@dataclass
class OriginCommit:
    sha: str
    subject: str
    files: list[str]
    ticket: str


@dataclass
class Report:
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    loaded: dict[Path, int] = field(default_factory=dict)

    @property
    def total_bytes(self) -> int:
        return sum(self.loaded.values())


def is_inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def read_imports(text: str) -> list[str]:
    imports: list[str] = []
    for line in text.splitlines():
        match = IMPORT_LINE.match(line)
        if match:
            imports.append(match.group(1))
    return imports


def check_file(path: Path, layout: Layout, report: Report) -> Path | None:
    """Resolve one file. Records a failure and returns None when it is unusable."""
    if path.is_symlink() and not path.exists():
        target = os.readlink(path)
        report.failures.append(
            f"BROKEN SYMLINK: {path} points to {target}, which does not exist. "
            f"Fix: recreate the link (ln -sfn <real file> {path}) or remove it."
        )
        return None
    if not path.exists():
        return None
    real = path.resolve()
    allowed_roots = [layout.kegclaude.resolve(), layout.claude_dir.resolve()]
    if real != layout.workspace_router and not any(is_inside(real, root) for root in allowed_roots):
        report.failures.append(
            f"OUTSIDE ALLOWED DIRECTORIES: {path} resolves to {real}. "
            f"Fix: only kegclaude ({layout.kegclaude}) and {layout.claude_dir} may supply "
            f"always-loaded instructions, plus the one file {layout.workspace_router}; "
            f"move the file into kegclaude and link to it."
        )
        return None
    if not real.is_file():
        report.failures.append(f"NOT A FILE: {path} resolves to {real}. Fix: point it at a Markdown file.")
        return None
    return real


def walk_imports(entry: Path, layout: Layout, report: Report) -> None:
    pending: list[Path] = [entry]
    seen: set[Path] = set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        real = check_file(current, layout, report)
        if real is None:
            continue
        report.loaded[real] = real.stat().st_size
        for name in read_imports(real.read_text(encoding="utf-8")):
            target = (current.parent / name).expanduser()
            if not target.exists() and not target.is_symlink():
                report.failures.append(
                    f"MISSING @IMPORT: {current} imports @{name}, but {target} does not exist. "
                    f"Fix: create that file, or delete the @{name} line from {current}."
                )
                continue
            pending.append(target)


def run_git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        timeout=GIT_TIMEOUT_SECONDS,
        check=False,
    )


def ticket_for(commit_sha: str, subject: str) -> str:
    for known_sha, ticket in BLOCKING_TICKETS_BY_COMMIT.items():
        if commit_sha.startswith(known_sha):
            return ticket
    found = TICKET_IN_SUBJECT.search(subject)
    return found.group(0) if found else ""


def commits_behind_origin(
    repo: Path, loaded_relative: list[str], fetch: bool, report: Report
) -> list[OriginCommit]:
    if not (repo / ".git").exists():
        report.warnings.append(f"{repo} is not a git checkout, so the gap to origin was not checked.")
        return []
    if fetch:
        fetched = run_git(repo, "fetch", "--quiet", "origin")
        if fetched.returncode != 0:
            report.warnings.append(
                f"git fetch failed in {repo} ({fetched.stderr.strip()}); the gap to origin below may be stale. "
                f"Fix: check network access and the origin remote."
            )
    log = run_git(
        repo, "log", "HEAD..origin/main", "--format=%x00%h%x09%s", "--name-only", "--", *loaded_relative
    )
    if log.returncode != 0:
        report.warnings.append(
            f"Could not read origin/main in {repo}: {log.stderr.strip()}. Fix: run git fetch origin there."
        )
        return []
    return parse_origin_log(log.stdout)


def parse_origin_log(output: str) -> list[OriginCommit]:
    commits: list[OriginCommit] = []
    for block in output.split("\x00")[1:]:
        lines = [line for line in block.splitlines() if line.strip()]
        sha, _, subject = lines[0].partition("\t")
        commits.append(OriginCommit(sha, subject, lines[1:], ticket_for(sha, subject)))
    return commits


def describe_gap(commits: list[OriginCommit], layout: Layout) -> list[str]:
    if not commits:
        return []
    by_file: dict[str, list[OriginCommit]] = {}
    for commit in commits:
        for name in commit.files:
            by_file.setdefault(name, []).append(commit)
    messages: list[str] = []
    for name, file_commits in sorted(by_file.items()):
        listing = "; ".join(
            f"{c.sha} {c.subject}" + (f" [{c.ticket}]" if c.ticket else "")
            for c in file_commits
        )
        messages.append(
            f"{name} on origin has {len(file_commits)} unreviewed commit(s): {listing}. "
            f"Kevin reviews them, then pulls {layout.kegclaude}; do not pull for him."
        )
    return messages


def relative_to_repo(paths: list[Path], repo: Path) -> list[str]:
    root = repo.resolve()
    return sorted(str(p.relative_to(root)) for p in paths if is_inside(p, root))


def build_report(layout: Layout, fetch: bool, budget_bytes: int) -> tuple[Report, list[OriginCommit]]:
    report = Report()
    for entry in layout.entry_files:
        walk_imports(entry, layout, report)
    if not report.loaded and not report.failures:
        report.failures.append(
            f"NOTHING LOADED: none of {[str(p) for p in layout.entry_files]} exists. "
            f"Fix: check --home and --code-dir, or restore ~/.claude/CLAUDE.md."
        )
    loaded_relative = relative_to_repo(list(report.loaded), layout.kegclaude)
    commits = commits_behind_origin(layout.kegclaude, loaded_relative, fetch, report) if loaded_relative else []
    if report.total_bytes > budget_bytes:
        report.failures.append(
            f"OVER BUDGET: {report.total_bytes} bytes (about {report.total_bytes // BYTES_PER_TOKEN} tokens) "
            f"load at every session start; the budget is {budget_bytes}. Fix: trim always-loaded prose "
            f"(AGENTCONFIG-5 tracks this) or, if the growth is deliberate, raise BUDGET_BYTES in this "
            f"script in a reviewed commit."
        )
    return report, commits


def print_report(report: Report, commits: list[OriginCommit], layout: Layout, budget_bytes: int) -> None:
    print("Loaded instruction files:")
    for path, size in sorted(report.loaded.items()):
        print(f"  {size:>6} bytes  {path}")
    print(
        f"Total: {report.total_bytes} bytes, about {report.total_bytes // BYTES_PER_TOKEN} tokens "
        f"(budget {budget_bytes} bytes)."
    )
    for message in describe_gap(commits, layout):
        print(f"BEHIND ORIGIN: {message}")
    for warning in report.warnings:
        print(f"WARNING: {warning}")
    for failure in report.failures:
        print(f"FAIL: {failure}")
    print("RESULT: FAIL" if report.failures else "RESULT: OK")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--code-dir", type=Path, default=None, help="default: <home>/code")
    parser.add_argument("--kegclaude", type=Path, default=None, help="default: <code-dir>/kegclaude")
    parser.add_argument("--budget-bytes", type=int, default=BUDGET_BYTES)
    parser.add_argument("--no-fetch", action="store_true", help="skip git fetch (offline, tests)")
    parser.add_argument(
        "--fail-on-behind",
        action="store_true",
        help="exit 1 when origin has unreviewed commits touching loaded files",
    )
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    code_dir = args.code_dir or args.home / "code"
    layout = Layout(args.home, code_dir, args.kegclaude or code_dir / "kegclaude")
    report, commits = build_report(layout, fetch=not args.no_fetch, budget_bytes=args.budget_bytes)
    if args.fail_on_behind and commits:
        report.failures.append("ORIGIN GAP: see BEHIND ORIGIN lines above; --fail-on-behind is set.")
    print_report(report, commits, layout, args.budget_bytes)
    return 1 if report.failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
