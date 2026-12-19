# Proposal: list merged, clean worktrees and remove them on request

AGENTCONFIG-45, 2026-12-18. This proposal is for Kevin's review. The script and its tests are in the diff below. The diff is not committed, because this run may change documentation only. No worktree in any repository was listed or removed by this run.

Re-checked 2026-12-19 on current `main`: the diff below still applies with `git apply --check`, and `python3 -m unittest scripts/tests/test_worktree_cleanup.py` ran 6 tests, OK (Python 3.11.2, git 2.39.5). The diff was then reverted; nothing was committed except this note. Still not done: committing the two files, and the listings for Workbench, jonas-config and Bullpen (see below).

## Why

Finished work leaves worktrees behind: about 24 for Workbench, 24 for jonas-config and more than 20 for Bullpen on 15 December (figures from the ticket). Kevin has given standing permission to remove merged, clean ones, but there is no safe tool for it.

## What the script does

`scripts/worktree_cleanup.py` takes one or more repository paths. For each repository it reads `git worktree list --porcelain` and prints one line per worktree:

```text
== /path/to/repo
kept       /path/to/repo  [main]  main worktree
kept       /path/to/locked  [locked]  locked: in use
removable  /path/to/merged  [merged]
kept       /path/to/squashed  [squashed]  not merged into origin/main (2 commit(s) not in it); its changes are already in origin/main, probably squash-merged
kept       /path/to/uncommitted  [uncommitted]  1 uncommitted change(s)
kept       /path/to/unmerged  [unmerged]  not merged into origin/main (1 commit(s) not in it)
kept       /path/to/untracked  [untracked]  1 untracked file(s)
  1 removable, 6 kept
```

This is the output of the test fixture, with the temporary directory replaced by `/path/to`.

A worktree is **removable** only when all of these hold:

- It is not the main worktree, not bare, and its directory exists (a missing one is reported as prunable and kept).
- It is not locked (`git worktree lock`).
- Its checked-out commit is an ancestor of the remote default branch, which is read from `origin/HEAD` (for example `origin/main`). A detached HEAD is judged on its commit; the line shows `detached at <commit>`.
- `git status --porcelain --untracked-files=all` in it is empty: nothing uncommitted and no untracked file.
- It has had no git activity for 24 hours (see "Extra safety rule" below).

Every other worktree is **kept**, and the line names every reason.

**Squash-merged branches are kept.** Their commits are not ancestors of the default branch, so they fail the merge rule. The script adds "probably squash-merged" when the branch's whole change since its fork point has the same `git patch-id` as a commit on the default branch. That check only reads.

**`--remove`** runs plain `git worktree remove <path>` for each removable worktree and prints `removed <path>` or git's refusal. Plain `git worktree remove` itself refuses a worktree with changes, untracked files or a lock, so a worktree that changes between the check and the removal is still not lost. The script never deletes a branch. It contains no force flag, and a test checks that the word does not appear in it.

**The default run changes nothing.** All git calls run with `--no-optional-locks`, so `git status` does not rewrite a worktree's index. The script does not fetch. A test takes the size and modification time of every file under the temporary repositories before and after a default run and checks they are equal. An earlier version used `git merge-tree --write-tree` for the squash check, and this test caught it touching an object file, so it was replaced by the patch-id check.

Exit code: 0 when every repository was read and every removal worked, 1 otherwise (for example when `origin/HEAD` is not set; the script then keeps every worktree of that repository and prints the fix, `git remote set-head origin --auto`).

### Extra safety rule (not in the ticket)

A Bullpen run creates a fresh worktree from `origin/main` and works in it. Until it commits or edits a file, that worktree is merged and clean, so the ticket's rules alone would call it removable while an agent is using it. The script therefore keeps a worktree whose `HEAD`, `index` or `logs/HEAD` in its git directory changed in the last 24 hours, with the reason "may be in use". `--min-idle-hours N` changes the limit; `--min-idle-hours 0` turns the rule off. Kevin to decide whether 24 hours is right.

### Tests

`scripts/tests/test_worktree_cleanup.py` uses `unittest` and the standard library only, like the other tests in `scripts/tests/`. Each test builds a bare "origin", a clone and these worktrees in a temporary directory:

| Worktree | Set up as | Expected |
|---|---|---|
| merged | One commit, pushed to `origin/main` | removable |
| unmerged | One commit, not pushed | kept, not merged |
| uncommitted | At `origin/main`, tracked file edited | kept, 1 uncommitted change |
| untracked | At `origin/main`, new file | kept, 1 untracked file |
| locked | At `origin/main`, `git worktree lock --reason "in use"` | kept, locked |
| squashed | Two commits; `origin/main` gets one commit with the same change | kept, not merged, probably squash-merged |

The tests:

- check every verdict line above, and the main worktree line;
- check that a default run leaves every file's size and modification time unchanged;
- run `--remove` and check that only the merged worktree is gone, its branch is still there, and the untracked file in the untracked worktree is still there;
- check that without `--min-idle-hours 0` the fresh merged worktree is kept as "may be in use";
- delete `origin/HEAD` and check that `--remove` removes nothing and exits 1;
- check that the script's source has no "force", `-f` or `-D`.

Result in this run (Python 3.11.2, git 2.39.5, Linux): `python3 -m unittest scripts/tests/test_worktree_cleanup.py`, 6 tests, OK. `ruff` is not installed in this container, so the slopkit ruff rules were not run on the two files. The files have no comments or docstrings, per `conventions.md`.

## Not done: the listings for Workbench, jonas-config and Bullpen

The ticket asks for the listing of those three repositories. This run may only work inside the kegclaude worktree, so it did not run the script on them. Once the script is in the repository, the listing is:

```sh
python3 scripts/worktree_cleanup.py <Workbench checkout> <jonas-config checkout> <Bullpen checkout>
```

The paths of those checkouts are not recorded in this repository. Fetch first (`git -C <repo> fetch origin`) so that the merge check uses the current default branch; the script itself never fetches. Read the listing, then run the same command with `--remove`.

## Limits and open questions

- **Merged is judged against the local `origin/<default>` ref.** A repository not fetched recently shows recently merged work as unmerged (kept, so nothing is lost).
- **Squash-merge detection is a hint.** It matches when the default branch has one commit with exactly the branch's change. A squash commit edited during merge, or a branch merged in parts, is reported only as "not merged". Either way the worktree is kept, as the ticket asks.
- **Branches are left in place.** Removing a worktree keeps its branch. Deleting merged branches (`git branch -d`, never `-D`) would be a separate change. Kevin to decide.
- **Ignored files** (for example `node_modules`) do not keep a worktree, and plain `git worktree remove` deletes them with the directory. They can be rebuilt; say if that is not wanted.
- **Worktrees with submodules** are refused by plain `git worktree remove`; the script reports git's message and moves on.
- **24 hours of idle time** is a guess, not a measured figure.

## Install (Kevin)

The diff below adds two new files to this repository. Apply it from the repository root, for example by copying the block into `cleanup.diff` and running `git apply cleanup.diff`. Then run `python3 -m unittest scripts/tests/test_worktree_cleanup.py`. Nothing in `~/.claude/` changes.

## The diff

```diff
diff --git a/scripts/tests/test_worktree_cleanup.py b/scripts/tests/test_worktree_cleanup.py
new file mode 100644
index 0000000..f453520
--- /dev/null
+++ b/scripts/tests/test_worktree_cleanup.py
@@ -0,0 +1,166 @@
+from __future__ import annotations
+
+import io
+import os
+import subprocess
+import sys
+import tempfile
+import unittest
+from contextlib import redirect_stdout
+from pathlib import Path
+
+SCRIPTS_DIR = Path(__file__).resolve().parent.parent
+sys.path.insert(0, str(SCRIPTS_DIR))
+
+import worktree_cleanup as cleanup
+
+GIT_IDENTITY = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "init.defaultBranch=main"]
+NO_IDLE = ["--min-idle-hours", "0"]
+WORKTREE_NAMES = ("merged", "unmerged", "uncommitted", "untracked", "locked", "squashed")
+EXPECTED_REASON = {
+    "unmerged": "not merged into origin/main (1 commit(s) not in it)",
+    "uncommitted": "1 uncommitted change(s)",
+    "untracked": "1 untracked file(s)",
+    "locked": "locked: in use",
+    "squashed": "not merged into origin/main (2 commit(s) not in it); "
+    "its changes are already in origin/main, probably squash-merged",
+}
+
+
+def git(cwd: Path, *args: str) -> str:
+    result = subprocess.run(["git", *GIT_IDENTITY, "-C", str(cwd), *args], capture_output=True, text=True, check=True)
+    return result.stdout.strip()
+
+
+def commit_file(cwd: Path, name: str, text: str) -> None:
+    (cwd / name).write_text(text, encoding="utf-8")
+    git(cwd, "add", name)
+    git(cwd, "commit", "-q", "-m", f"add {name}")
+
+
+def snapshot(root: Path) -> dict[str, tuple[int, int]]:
+    files: dict[str, tuple[int, int]] = {}
+    for directory, _, names in os.walk(root):
+        for name in names:
+            path = Path(directory) / name
+            stat = path.lstat()
+            files[str(path.relative_to(root))] = (stat.st_mtime_ns, stat.st_size)
+    return files
+
+
+def run(*args: str) -> tuple[int, str]:
+    output = io.StringIO()
+    with redirect_stdout(output):
+        code = cleanup.main(list(args))
+    return code, output.getvalue()
+
+
+class Fixture:
+    def __init__(self, root: Path) -> None:
+        self.root = root
+        self.origin = root / "origin.git"
+        self.repo = root / "repo"
+        self.seed = root / "seed"
+        git(root, "init", "-q", "--bare", str(self.origin))
+        git(root, "clone", "-q", str(self.origin), str(self.seed))
+        commit_file(self.seed, "README.md", "base\n")
+        git(self.seed, "push", "-q", "origin", "main")
+        git(root, "clone", "-q", str(self.origin), str(self.repo))
+        self.build_worktrees()
+
+    def path(self, name: str) -> Path:
+        return self.root / name
+
+    def add_worktree(self, name: str) -> Path:
+        git(self.repo, "worktree", "add", "-q", "-b", name, str(self.path(name)), "origin/main")
+        return self.path(name)
+
+    def merge_into_origin(self, worktree: Path) -> None:
+        git(worktree, "push", "-q", "origin", "HEAD:main")
+        git(self.repo, "fetch", "-q", "origin")
+
+    def build_worktrees(self) -> None:
+        commit_file(self.add_worktree("merged"), "merged.txt", "merged\n")
+        self.merge_into_origin(self.path("merged"))
+        commit_file(self.add_worktree("unmerged"), "unmerged.txt", "unmerged\n")
+        self.add_worktree("uncommitted")
+        (self.path("uncommitted") / "README.md").write_text("edited\n", encoding="utf-8")
+        self.add_worktree("untracked")
+        (self.path("untracked") / "new.txt").write_text("new\n", encoding="utf-8")
+        self.add_worktree("locked")
+        git(self.repo, "worktree", "lock", "--reason", "in use", str(self.path("locked")))
+        self.build_squashed()
+
+    def build_squashed(self) -> None:
+        squashed = self.add_worktree("squashed")
+        commit_file(squashed, "one.txt", "one\n")
+        commit_file(squashed, "two.txt", "two\n")
+        git(self.seed, "pull", "-q", "origin", "main")
+        (self.seed / "one.txt").write_text("one\n", encoding="utf-8")
+        (self.seed / "two.txt").write_text("two\n", encoding="utf-8")
+        git(self.seed, "add", "one.txt", "two.txt")
+        git(self.seed, "commit", "-q", "-m", "squash of the squashed branch")
+        git(self.seed, "push", "-q", "origin", "main")
+        git(self.repo, "fetch", "-q", "origin")
+
+
+class WorktreeCleanupTest(unittest.TestCase):
+    def setUp(self) -> None:
+        self.temp = tempfile.TemporaryDirectory()
+        self.fixture = Fixture(Path(self.temp.name).resolve())
+
+    def tearDown(self) -> None:
+        self.temp.cleanup()
+
+    def line_for(self, output: str, name: str) -> str:
+        marker = f"{self.fixture.path(name)}  [{name}]"
+        return next(line for line in output.splitlines() if marker in line)
+
+    def test_verdicts(self) -> None:
+        code, output = run(str(self.fixture.repo), *NO_IDLE)
+        self.assertEqual(code, cleanup.EXIT_OK)
+        self.assertTrue(self.line_for(output, "merged").startswith("removable"))
+        for name, reason in EXPECTED_REASON.items():
+            with self.subTest(name=name):
+                line = self.line_for(output, name)
+                self.assertTrue(line.startswith("kept"), line)
+                self.assertTrue(line.endswith(reason), line)
+        self.assertIn(f"kept       {self.fixture.repo}  [main]  main worktree", output)
+        self.assertIn("1 removable, 6 kept", output)
+
+    def test_default_run_changes_nothing(self) -> None:
+        before = snapshot(self.fixture.root)
+        run(str(self.fixture.repo), *NO_IDLE)
+        self.assertEqual(snapshot(self.fixture.root), before)
+
+    def test_remove_takes_only_the_removable_worktree_and_keeps_its_branch(self) -> None:
+        code, output = run(str(self.fixture.repo), "--remove", *NO_IDLE)
+        self.assertEqual(code, cleanup.EXIT_OK)
+        self.assertIn(f"removed {self.fixture.path('merged')}", output)
+        self.assertFalse(self.fixture.path("merged").exists())
+        for name in WORKTREE_NAMES[1:]:
+            self.assertTrue(self.fixture.path(name).exists(), name)
+        self.assertIn("merged", git(self.fixture.repo, "branch", "--list", "merged"))
+        self.assertEqual((self.fixture.path("untracked") / "new.txt").read_text(encoding="utf-8"), "new\n")
+
+    def test_recent_activity_is_kept_by_default(self) -> None:
+        _, output = run(str(self.fixture.repo))
+        self.assertIn("may be in use", self.line_for(output, "merged"))
+        self.assertTrue(self.line_for(output, "merged").startswith("kept"))
+
+    def test_missing_origin_head_keeps_everything(self) -> None:
+        git(self.fixture.repo, "remote", "set-head", "origin", "--delete")
+        code, output = run(str(self.fixture.repo), "--remove", *NO_IDLE)
+        self.assertEqual(code, cleanup.EXIT_FAILED)
+        self.assertIn("origin/HEAD is not set", output)
+        self.assertTrue(self.fixture.path("merged").exists())
+
+    def test_script_has_no_force_flag(self) -> None:
+        source = (SCRIPTS_DIR / "worktree_cleanup.py").read_text(encoding="utf-8")
+        self.assertNotIn("force", source.lower())
+        self.assertNotIn('"-f"', source)
+        self.assertNotIn('"-D"', source)
+
+
+if __name__ == "__main__":
+    unittest.main()
diff --git a/scripts/worktree_cleanup.py b/scripts/worktree_cleanup.py
new file mode 100644
index 0000000..634781f
--- /dev/null
+++ b/scripts/worktree_cleanup.py
@@ -0,0 +1,253 @@
+#!/usr/bin/env python3
+from __future__ import annotations
+
+import argparse
+import subprocess
+import sys
+import time
+from dataclasses import dataclass, field
+from pathlib import Path
+
+GIT_TIMEOUT_SECONDS = 120
+SECONDS_PER_HOUR = 3600
+DEFAULT_MIN_IDLE_HOURS = 24
+EXIT_OK = 0
+EXIT_FAILED = 1
+UNTRACKED_PREFIX = "??"
+ACTIVITY_FILES = ("HEAD", "index", "logs/HEAD")
+
+
+@dataclass
+class Worktree:
+    path: Path
+    head: str = ""
+    branch: str = ""
+    is_bare: bool = False
+    is_locked: bool = False
+    lock_reason: str = ""
+    is_prunable: bool = False
+
+
+@dataclass
+class Verdict:
+    worktree: Worktree
+    reasons: list[str] = field(default_factory=list)
+
+    @property
+    def is_removable(self) -> bool:
+        return not self.reasons
+
+
+class GitError(Exception):
+    pass
+
+
+def git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
+    return subprocess.run(
+        ["git", "--no-optional-locks", "-C", str(cwd), *args],
+        capture_output=True,
+        text=True,
+        check=False,
+        timeout=GIT_TIMEOUT_SECONDS,
+    )
+
+
+def git_output(cwd: Path, *args: str) -> str:
+    result = git(cwd, *args)
+    if result.returncode != 0:
+        raise GitError(f"git {' '.join(args)} failed in {cwd}: {result.stderr.strip()}")
+    return result.stdout
+
+
+def apply_porcelain_line(worktree: Worktree, line: str) -> None:
+    key, _, value = line.partition(" ")
+    if key == "HEAD":
+        worktree.head = value
+    elif key == "branch":
+        worktree.branch = value.removeprefix("refs/heads/")
+    elif key == "bare":
+        worktree.is_bare = True
+    elif key == "locked":
+        worktree.is_locked = True
+        worktree.lock_reason = value
+    elif key == "prunable":
+        worktree.is_prunable = True
+
+
+def parse_worktrees(porcelain: str) -> list[Worktree]:
+    worktrees: list[Worktree] = []
+    for block in porcelain.strip().split("\n\n"):
+        lines = block.splitlines()
+        if not lines:
+            continue
+        worktree = Worktree(path=Path(lines[0].removeprefix("worktree ")))
+        for line in lines[1:]:
+            apply_porcelain_line(worktree, line)
+        worktrees.append(worktree)
+    return worktrees
+
+
+def default_branch(repo: Path) -> str:
+    result = git(repo, "rev-parse", "--abbrev-ref", "origin/HEAD")
+    name = result.stdout.strip()
+    if result.returncode != 0 or name in ("", "origin/HEAD"):
+        raise GitError(
+            f"{repo}: origin/HEAD is not set, so the remote default branch is unknown. "
+            "Fix: git remote set-head origin --auto"
+        )
+    return name
+
+
+def status_reasons(worktree: Worktree) -> list[str]:
+    result = git(worktree.path, "status", "--porcelain=v1", "--untracked-files=all")
+    if result.returncode != 0:
+        return [f"git status failed: {result.stderr.strip()}"]
+    lines = result.stdout.splitlines()
+    untracked = [line for line in lines if line.startswith(UNTRACKED_PREFIX)]
+    changed = [line for line in lines if not line.startswith(UNTRACKED_PREFIX)]
+    reasons: list[str] = []
+    if changed:
+        reasons.append(f"{len(changed)} uncommitted change(s)")
+    if untracked:
+        reasons.append(f"{len(untracked)} untracked file(s)")
+    return reasons
+
+
+def patch_ids(repo: Path, patch_text: str) -> set[str]:
+    result = subprocess.run(
+        ["git", "-C", str(repo), "patch-id", "--stable"],
+        input=patch_text,
+        capture_output=True,
+        text=True,
+        check=False,
+        timeout=GIT_TIMEOUT_SECONDS,
+    )
+    return {line.split()[0] for line in result.stdout.splitlines() if line.strip()}
+
+
+def changes_already_in(repo: Path, head: str, base: str) -> bool:
+    fork_point = git_output(repo, "merge-base", base, head).strip()
+    branch_ids = patch_ids(repo, git_output(repo, "diff", "--no-color", "--no-ext-diff", fork_point, head))
+    if not branch_ids:
+        return False
+    base_log = git_output(repo, "log", "-p", "--no-color", "--no-ext-diff", "--no-merges", f"{fork_point}..{base}")
+    return branch_ids <= patch_ids(repo, base_log)
+
+
+def merge_reasons(repo: Path, worktree: Worktree, base: str) -> list[str]:
+    if git(repo, "merge-base", "--is-ancestor", worktree.head, base).returncode == 0:
+        return []
+    ahead = git_output(repo, "rev-list", "--count", f"{base}..{worktree.head}").strip()
+    reason = f"not merged into {base} ({ahead} commit(s) not in it)"
+    if changes_already_in(repo, worktree.head, base):
+        reason += f"; its changes are already in {base}, probably squash-merged"
+    return [reason]
+
+
+def hours_since_activity(worktree: Worktree, now: float) -> float | None:
+    gitdir = Path(git_output(worktree.path, "rev-parse", "--absolute-git-dir").strip())
+    times = [(gitdir / name).stat().st_mtime for name in ACTIVITY_FILES if (gitdir / name).exists()]
+    if not times:
+        return None
+    return (now - max(times)) / SECONDS_PER_HOUR
+
+
+def activity_reasons(worktree: Worktree, min_idle_hours: float, now: float) -> list[str]:
+    idle = hours_since_activity(worktree, now)
+    if idle is None or idle >= min_idle_hours:
+        return []
+    return [f"git activity {idle:.1f} hour(s) ago, under {min_idle_hours:g}; may be in use"]
+
+
+def shape_reasons(worktree: Worktree, is_main: bool) -> list[str]:
+    if is_main:
+        return ["main worktree"]
+    if worktree.is_bare:
+        return ["bare"]
+    if worktree.is_prunable:
+        return ["directory is missing (prunable)"]
+    reasons: list[str] = []
+    if worktree.is_locked:
+        reasons.append(f"locked: {worktree.lock_reason}" if worktree.lock_reason else "locked")
+    if not worktree.head:
+        reasons.append("no commit checked out")
+    return reasons
+
+
+def judge(repo: Path, worktree: Worktree, is_main: bool, base: str, min_idle_hours: float) -> Verdict:
+    verdict = Verdict(worktree=worktree, reasons=shape_reasons(worktree, is_main))
+    if is_main or worktree.is_bare or worktree.is_prunable or not worktree.head:
+        return verdict
+    try:
+        verdict.reasons += merge_reasons(repo, worktree, base)
+        verdict.reasons += status_reasons(worktree)
+        verdict.reasons += activity_reasons(worktree, min_idle_hours, time.time())
+    except GitError as error:
+        verdict.reasons.append(str(error))
+    return verdict
+
+
+def judge_repo(repo: Path, min_idle_hours: float) -> list[Verdict]:
+    base = default_branch(repo)
+    worktrees = parse_worktrees(git_output(repo, "worktree", "list", "--porcelain"))
+    return [judge(repo, worktree, index == 0, base, min_idle_hours) for index, worktree in enumerate(worktrees)]
+
+
+def describe(verdict: Verdict) -> str:
+    worktree = verdict.worktree
+    branch = worktree.branch or f"detached at {worktree.head[:12]}"
+    if verdict.is_removable:
+        return f"removable  {worktree.path}  [{branch}]"
+    return f"kept       {worktree.path}  [{branch}]  {'; '.join(verdict.reasons)}"
+
+
+def remove(repo: Path, verdict: Verdict) -> bool:
+    result = git(repo, "worktree", "remove", str(verdict.worktree.path))
+    if result.returncode != 0:
+        print(f"  not removed: {result.stderr.strip()}")
+        return False
+    print(f"  removed {verdict.worktree.path}")
+    return True
+
+
+def run_repo(repo: Path, should_remove: bool, min_idle_hours: float) -> bool:
+    print(f"== {repo}")
+    try:
+        verdicts = judge_repo(repo, min_idle_hours)
+    except GitError as error:
+        print(f"  error: {error}")
+        return False
+    all_ok = True
+    for verdict in verdicts:
+        print(describe(verdict))
+        if should_remove and verdict.is_removable:
+            all_ok = remove(repo, verdict) and all_ok
+    removable = sum(verdict.is_removable for verdict in verdicts)
+    print(f"  {removable} removable, {len(verdicts) - removable} kept")
+    return all_ok
+
+
+def parse_args(argv: list[str]) -> argparse.Namespace:
+    parser = argparse.ArgumentParser(
+        description="List git worktrees that are merged into the remote default branch and clean; "
+        "with --remove, remove those with plain `git worktree remove`."
+    )
+    parser.add_argument("repos", nargs="+", type=Path, help="repository paths")
+    parser.add_argument("--remove", action="store_true", help="remove the removable worktrees")
+    parser.add_argument(
+        "--min-idle-hours",
+        type=float,
+        default=DEFAULT_MIN_IDLE_HOURS,
+        help=f"keep worktrees with git activity more recent than this (default {DEFAULT_MIN_IDLE_HOURS})",
+    )
+    return parser.parse_args(argv)
+
+
+def main(argv: list[str]) -> int:
+    args = parse_args(argv)
+    results = [run_repo(repo.expanduser().resolve(), args.remove, args.min_idle_hours) for repo in args.repos]
+    return EXIT_OK if all(results) else EXIT_FAILED
+
+
+if __name__ == "__main__":
+    sys.exit(main(sys.argv[1:]))
```
