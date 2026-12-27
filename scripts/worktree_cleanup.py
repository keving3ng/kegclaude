#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

GIT_TIMEOUT_SECONDS = 120
SECONDS_PER_HOUR = 3600
DEFAULT_MIN_IDLE_HOURS = 24
EXIT_OK = 0
EXIT_FAILED = 1
UNTRACKED_PREFIX = "??"
ACTIVITY_FILES = ("HEAD", "index", "logs/HEAD")
IGNORED_PREFIX = "!! "
SKIP_WORKTREE_TAG = "S"
PROCESS_CWD_COMMAND = ("lsof", "-w", "-d", "cwd", "-F", "n")
REBUILDABLE_NAMES = frozenset(
    {"node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".DS_Store"}
)
NAMED_IN_REASON = 3


@dataclass
class Worktree:
    path: Path
    head: str = ""
    branch: str = ""
    is_bare: bool = False
    is_locked: bool = False
    lock_reason: str = ""
    is_prunable: bool = False


@dataclass
class Verdict:
    worktree: Worktree
    reasons: list[str] = field(default_factory=list)

    @property
    def is_removable(self) -> bool:
        return not self.reasons


class GitError(Exception):
    pass


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=GIT_TIMEOUT_SECONDS,
    )


def git_output(cwd: Path, *args: str) -> str:
    result = git(cwd, *args)
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed in {cwd}: {result.stderr.strip()}")
    return result.stdout


def apply_porcelain_line(worktree: Worktree, line: str) -> None:
    key, _, value = line.partition(" ")
    if key == "HEAD":
        worktree.head = value
    elif key == "branch":
        worktree.branch = value.removeprefix("refs/heads/")
    elif key == "bare":
        worktree.is_bare = True
    elif key == "locked":
        worktree.is_locked = True
        worktree.lock_reason = value
    elif key == "prunable":
        worktree.is_prunable = True


def parse_worktrees(porcelain: str) -> list[Worktree]:
    worktrees: list[Worktree] = []
    for block in porcelain.strip().split("\n\n"):
        lines = block.splitlines()
        if not lines:
            continue
        worktree = Worktree(path=Path(lines[0].removeprefix("worktree ")))
        for line in lines[1:]:
            apply_porcelain_line(worktree, line)
        worktrees.append(worktree)
    return worktrees


def default_branch(repo: Path) -> str:
    result = git(repo, "rev-parse", "--abbrev-ref", "origin/HEAD")
    name = result.stdout.strip()
    if result.returncode != 0 or name in ("", "origin/HEAD"):
        raise GitError(
            f"{repo}: origin/HEAD is not set, so the remote default branch is unknown. "
            "Fix: git remote set-head origin --auto"
        )
    return name


def status_reasons(worktree: Worktree) -> list[str]:
    result = git(worktree.path, "status", "--porcelain=v1", "--untracked-files=all")
    if result.returncode != 0:
        return [f"git status failed: {result.stderr.strip()}"]
    lines = result.stdout.splitlines()
    untracked = [line for line in lines if line.startswith(UNTRACKED_PREFIX)]
    changed = [line for line in lines if not line.startswith(UNTRACKED_PREFIX)]
    reasons: list[str] = []
    if changed:
        reasons.append(f"{len(changed)} uncommitted change(s)")
    if untracked:
        reasons.append(f"{len(untracked)} untracked file(s)")
    return reasons


def is_rebuildable(root: Path, entry: str) -> bool:
    parts = Path(entry).parts
    if REBUILDABLE_NAMES.intersection(parts[:-1]):
        return True
    if parts[-1] not in REBUILDABLE_NAMES:
        return False
    path = root / entry
    return parts[-1] == ".DS_Store" or path.is_dir() or path.is_symlink()


def ignored_reasons(worktree: Worktree) -> list[str]:
    output = git_output(worktree.path, "status", "--porcelain=v1", "-z", "--ignored=matching", "--untracked-files=all")
    ignored = [item.removeprefix(IGNORED_PREFIX) for item in output.split("\0") if item.startswith(IGNORED_PREFIX)]
    kept = [entry for entry in ignored if not is_rebuildable(worktree.path, entry)]
    if not kept:
        return []
    return [f"{len(kept)} ignored path(s) that may not be rebuildable: {', '.join(kept[:NAMED_IN_REASON])}"]


def hidden_entry_reasons(worktree: Worktree) -> list[str]:
    entries = git_output(worktree.path, "ls-files", "-v", "-z").split("\0")
    hidden = [entry for entry in entries if entry and (entry[0].islower() or entry[0] == SKIP_WORKTREE_TAG)]
    if not hidden:
        return []
    return [f"{len(hidden)} skip-worktree or assume-unchanged file(s), whose edits git status does not show"]


def process_directories() -> list[Path]:
    try:
        result = subprocess.run(
            list(PROCESS_CWD_COMMAND), capture_output=True, text=True, check=False, timeout=GIT_TIMEOUT_SECONDS
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitError(f"cannot list process working directories: {error}") from error
    directories = [Path(line[1:]).resolve() for line in result.stdout.splitlines() if line.startswith("n/")]
    if not directories:
        raise GitError(f"cannot list process working directories: {result.stderr.strip() or 'lsof listed none'}")
    return directories


def process_reasons(worktree: Worktree) -> list[str]:
    root = worktree.path.resolve()
    if any(directory.is_relative_to(root) for directory in process_directories()):
        return ["a running process has its working directory here"]
    return []


def patch_ids(repo: Path, patch_text: str) -> set[str]:
    result = subprocess.run(
        ["git", "-C", str(repo), "patch-id", "--stable"],
        input=patch_text,
        capture_output=True,
        text=True,
        check=False,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    return {line.split()[0] for line in result.stdout.splitlines() if line.strip()}


def changes_already_in(repo: Path, head: str, base: str) -> bool:
    fork_point = git_output(repo, "merge-base", base, head).strip()
    branch_ids = patch_ids(repo, git_output(repo, "diff", "--no-color", "--no-ext-diff", fork_point, head))
    if not branch_ids:
        return False
    base_log = git_output(repo, "log", "-p", "--no-color", "--no-ext-diff", "--no-merges", f"{fork_point}..{base}")
    return branch_ids <= patch_ids(repo, base_log)


def merge_reasons(repo: Path, worktree: Worktree, base: str) -> list[str]:
    if git(repo, "merge-base", "--is-ancestor", worktree.head, base).returncode == 0:
        return []
    ahead = git_output(repo, "rev-list", "--count", f"{base}..{worktree.head}").strip()
    reason = f"not merged into {base} ({ahead} commit(s) not in it)"
    if changes_already_in(repo, worktree.head, base):
        reason += f"; its changes are already in {base}, probably squash-merged"
    return [reason]


def hours_since_activity(worktree: Worktree, now: float) -> float | None:
    gitdir = Path(git_output(worktree.path, "rev-parse", "--absolute-git-dir").strip())
    times = [(gitdir / name).stat().st_mtime for name in ACTIVITY_FILES if (gitdir / name).exists()]
    if not times:
        return None
    return (now - max(times)) / SECONDS_PER_HOUR


def activity_reasons(worktree: Worktree, min_idle_hours: float, now: float) -> list[str]:
    idle = hours_since_activity(worktree, now)
    if idle is None or idle >= min_idle_hours:
        return []
    return [f"git activity {idle:.1f} hour(s) ago, under {min_idle_hours:g}; may be in use"]


def shape_reasons(worktree: Worktree, is_main: bool) -> list[str]:
    if is_main:
        return ["main worktree"]
    if worktree.is_bare:
        return ["bare"]
    if worktree.is_prunable:
        return ["directory is missing (prunable)"]
    reasons: list[str] = []
    if worktree.is_locked:
        reasons.append(f"locked: {worktree.lock_reason}" if worktree.lock_reason else "locked")
    if not worktree.head:
        reasons.append("no commit checked out")
    return reasons


def judge(repo: Path, worktree: Worktree, is_main: bool, base: str, min_idle_hours: float) -> Verdict:
    verdict = Verdict(worktree=worktree, reasons=shape_reasons(worktree, is_main))
    if is_main or worktree.is_bare or worktree.is_prunable or not worktree.head:
        return verdict
    try:
        verdict.reasons += merge_reasons(repo, worktree, base)
        verdict.reasons += status_reasons(worktree)
        verdict.reasons += ignored_reasons(worktree)
        verdict.reasons += hidden_entry_reasons(worktree)
        verdict.reasons += process_reasons(worktree)
        verdict.reasons += activity_reasons(worktree, min_idle_hours, time.time())
    except GitError as error:
        verdict.reasons.append(str(error))
    return verdict


def judge_repo(repo: Path, min_idle_hours: float) -> list[Verdict]:
    base = default_branch(repo)
    worktrees = parse_worktrees(git_output(repo, "worktree", "list", "--porcelain"))
    return [judge(repo, worktree, index == 0, base, min_idle_hours) for index, worktree in enumerate(worktrees)]


def describe(verdict: Verdict) -> str:
    worktree = verdict.worktree
    branch = worktree.branch or f"detached at {worktree.head[:12]}"
    if verdict.is_removable:
        return f"removable  {worktree.path}  [{branch}]"
    return f"kept       {worktree.path}  [{branch}]  {'; '.join(verdict.reasons)}"


def remove(repo: Path, verdict: Verdict) -> bool:
    result = git(repo, "worktree", "remove", str(verdict.worktree.path))
    if result.returncode != 0:
        print(f"  not removed: {result.stderr.strip()}")
        return False
    print(f"  removed {verdict.worktree.path}")
    return True


def run_repo(repo: Path, should_remove: bool, min_idle_hours: float) -> bool:
    print(f"== {repo}")
    try:
        verdicts = judge_repo(repo, min_idle_hours)
    except GitError as error:
        print(f"  error: {error}")
        return False
    all_ok = True
    for verdict in verdicts:
        print(describe(verdict))
        if should_remove and verdict.is_removable:
            all_ok = remove(repo, verdict) and all_ok
    removable = sum(verdict.is_removable for verdict in verdicts)
    print(f"  {removable} removable, {len(verdicts) - removable} kept")
    return all_ok


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="List git worktrees that are merged into the remote default branch and clean; "
        "with --remove, remove those with plain `git worktree remove`."
    )
    parser.add_argument("repos", nargs="+", type=Path, help="repository paths")
    parser.add_argument("--remove", action="store_true", help="remove the removable worktrees")
    parser.add_argument(
        "--min-idle-hours",
        type=float,
        default=DEFAULT_MIN_IDLE_HOURS,
        help=f"keep worktrees with git activity more recent than this (default {DEFAULT_MIN_IDLE_HOURS})",
    )
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    results = [run_repo(repo.expanduser().resolve(), args.remove, args.min_idle_hours) for repo in args.repos]
    return EXIT_OK if all(results) else EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
