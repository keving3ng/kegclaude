from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import worktree_cleanup as cleanup

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
GIT_IDENTITY = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "init.defaultBranch=main"]
NO_IDLE = ["--min-idle-hours", "0"]
WORKTREE_NAMES = ("merged", "unmerged", "uncommitted", "untracked", "locked", "squashed")
EXPECTED_REASON = {
    "unmerged": "not merged into origin/main (1 commit(s) not in it)",
    "uncommitted": "1 uncommitted change(s)",
    "untracked": "1 untracked file(s)",
    "locked": "locked: in use",
    "squashed": "not merged into origin/main (2 commit(s) not in it); "
    "its changes are already in origin/main, probably squash-merged",
}


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(["git", *GIT_IDENTITY, "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return result.stdout.strip()


def commit_file(cwd: Path, name: str, text: str) -> None:
    (cwd / name).write_text(text, encoding="utf-8")
    git(cwd, "add", name)
    git(cwd, "commit", "-q", "-m", f"add {name}")


def snapshot(root: Path) -> dict[str, tuple[int, int]]:
    files: dict[str, tuple[int, int]] = {}
    for directory, _, names in os.walk(root):
        for name in names:
            path = Path(directory) / name
            stat = path.lstat()
            files[str(path.relative_to(root))] = (stat.st_mtime_ns, stat.st_size)
    return files


def run(*args: str) -> tuple[int, str]:
    output = io.StringIO()
    with redirect_stdout(output):
        code = cleanup.main(list(args))
    return code, output.getvalue()


class Fixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.origin = root / "origin.git"
        self.repo = root / "repo"
        self.seed = root / "seed"
        git(root, "init", "-q", "--bare", str(self.origin))
        git(root, "clone", "-q", str(self.origin), str(self.seed))
        commit_file(self.seed, "README.md", "base\n")
        git(self.seed, "push", "-q", "origin", "main")
        git(root, "clone", "-q", str(self.origin), str(self.repo))
        self.build_worktrees()

    def path(self, name: str) -> Path:
        return self.root / name

    def add_worktree(self, name: str) -> Path:
        git(self.repo, "worktree", "add", "-q", "-b", name, str(self.path(name)), "origin/main")
        return self.path(name)

    def merge_into_origin(self, worktree: Path) -> None:
        git(worktree, "push", "-q", "origin", "HEAD:main")
        git(self.repo, "fetch", "-q", "origin")

    def build_worktrees(self) -> None:
        commit_file(self.add_worktree("merged"), "merged.txt", "merged\n")
        self.merge_into_origin(self.path("merged"))
        commit_file(self.add_worktree("unmerged"), "unmerged.txt", "unmerged\n")
        self.add_worktree("uncommitted")
        (self.path("uncommitted") / "README.md").write_text("edited\n", encoding="utf-8")
        self.add_worktree("untracked")
        (self.path("untracked") / "new.txt").write_text("new\n", encoding="utf-8")
        self.add_worktree("locked")
        git(self.repo, "worktree", "lock", "--reason", "in use", str(self.path("locked")))
        self.build_squashed()

    def build_squashed(self) -> None:
        squashed = self.add_worktree("squashed")
        commit_file(squashed, "one.txt", "one\n")
        commit_file(squashed, "two.txt", "two\n")
        git(self.seed, "pull", "-q", "origin", "main")
        (self.seed / "one.txt").write_text("one\n", encoding="utf-8")
        (self.seed / "two.txt").write_text("two\n", encoding="utf-8")
        git(self.seed, "add", "one.txt", "two.txt")
        git(self.seed, "commit", "-q", "-m", "squash of the squashed branch")
        git(self.seed, "push", "-q", "origin", "main")
        git(self.repo, "fetch", "-q", "origin")


class WorktreeCleanupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.fixture = Fixture(Path(self.temp.name).resolve())

    def tearDown(self) -> None:
        self.temp.cleanup()

    def line_for(self, output: str, name: str) -> str:
        marker = f"{self.fixture.path(name)}  [{name}]"
        return next(line for line in output.splitlines() if marker in line)

    def test_verdicts(self) -> None:
        code, output = run(str(self.fixture.repo), *NO_IDLE)
        self.assertEqual(code, cleanup.EXIT_OK)
        self.assertTrue(self.line_for(output, "merged").startswith("removable"))
        for name, reason in EXPECTED_REASON.items():
            with self.subTest(name=name):
                line = self.line_for(output, name)
                self.assertTrue(line.startswith("kept"), line)
                self.assertTrue(line.endswith(reason), line)
        self.assertIn(f"kept       {self.fixture.repo}  [main]  main worktree", output)
        self.assertIn("1 removable, 6 kept", output)

    def test_default_run_changes_nothing(self) -> None:
        before = snapshot(self.fixture.root)
        run(str(self.fixture.repo), *NO_IDLE)
        self.assertEqual(snapshot(self.fixture.root), before)

    def test_remove_takes_only_the_removable_worktree_and_keeps_its_branch(self) -> None:
        code, output = run(str(self.fixture.repo), "--remove", *NO_IDLE)
        self.assertEqual(code, cleanup.EXIT_OK)
        self.assertIn(f"removed {self.fixture.path('merged')}", output)
        self.assertFalse(self.fixture.path("merged").exists())
        for name in WORKTREE_NAMES[1:]:
            self.assertTrue(self.fixture.path(name).exists(), name)
        self.assertIn("merged", git(self.fixture.repo, "branch", "--list", "merged"))
        self.assertEqual((self.fixture.path("untracked") / "new.txt").read_text(encoding="utf-8"), "new\n")

    def test_recent_activity_is_kept_by_default(self) -> None:
        _, output = run(str(self.fixture.repo))
        self.assertIn("may be in use", self.line_for(output, "merged"))
        self.assertTrue(self.line_for(output, "merged").startswith("kept"))

    def test_missing_origin_head_keeps_everything(self) -> None:
        git(self.fixture.repo, "remote", "set-head", "origin", "--delete")
        code, output = run(str(self.fixture.repo), "--remove", *NO_IDLE)
        self.assertEqual(code, cleanup.EXIT_FAILED)
        self.assertIn("origin/HEAD is not set", output)
        self.assertTrue(self.fixture.path("merged").exists())

    def exclude(self, *patterns: str) -> None:
        exclude_file = self.fixture.repo / ".git" / "info" / "exclude"
        exclude_file.write_text("".join(f"{pattern}\n" for pattern in patterns), encoding="utf-8")

    def merged_line(self, *args: str) -> str:
        _, output = run(str(self.fixture.repo), *NO_IDLE, *args)
        return self.line_for(output, "merged")

    def test_ignored_files_that_may_not_be_rebuildable_are_kept(self) -> None:
        self.exclude(".env", "*.db", "output/", "vendored/", "node_modules")
        merged = self.fixture.path("merged")
        for name in (".env", "app.db", "output/result.txt", "vendored/inner/file", "node_modules"):
            with self.subTest(name=name):
                path = merged / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("only copy\n", encoding="utf-8")
                if name.startswith("vendored/"):
                    git(path.parent, "init", "-q")
                line = self.merged_line("--remove")
                self.assertTrue(line.startswith("kept"), line)
                self.assertIn("may not be rebuildable", line)
                self.assertTrue(path.exists())
                shutil.rmtree(merged / Path(name).parts[0]) if "/" in name else path.unlink()

    def test_ignored_caches_and_dependencies_do_not_keep_a_worktree(self) -> None:
        self.exclude("node_modules/", ".venv/", "*.pyc")
        merged = self.fixture.path("merged")
        for name in ("node_modules/a/index.js", ".venv/bin/python", "pkg/__pycache__/m.pyc"):
            path = merged / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("cache\n", encoding="utf-8")
        line = self.merged_line()
        self.assertTrue(line.startswith("removable"), line)

    def test_hidden_index_entries_are_kept(self) -> None:
        merged = self.fixture.path("merged")
        for flag in ("skip-worktree", "assume-unchanged"):
            with self.subTest(flag=flag):
                git(merged, "update-index", f"--{flag}", "README.md")
                (merged / "README.md").write_text("local only\n", encoding="utf-8")
                line = self.merged_line("--remove")
                self.assertTrue(line.startswith("kept"), line)
                self.assertIn("skip-worktree or assume-unchanged", line)
                self.assertTrue(merged.exists())
                git(merged, "update-index", f"--no-{flag}", "README.md")
                git(merged, "checkout", "-q", "README.md")

    def test_a_worktree_holding_a_process_working_directory_is_kept(self) -> None:
        merged = self.fixture.path("merged")
        sleeper = subprocess.Popen([sys.executable, "-c", "input()"], cwd=merged, stdin=subprocess.PIPE)
        try:
            line = self.merged_line("--remove")
        finally:
            sleeper.communicate(b"\n")
        self.assertIn("running process", line)
        self.assertTrue(merged.exists())

    def test_unreadable_process_list_keeps_the_worktree(self) -> None:
        with mock.patch.object(cleanup, "PROCESS_CWD_COMMAND", ("no-such-lsof",)):
            line = self.merged_line("--remove")
        self.assertIn("cannot list process working directories", line)
        self.assertTrue(self.fixture.path("merged").exists())

    def test_script_has_no_force_flag(self) -> None:
        source = (SCRIPTS_DIR / "worktree_cleanup.py").read_text(encoding="utf-8")
        self.assertNotIn("force", source.lower())
        self.assertNotIn('"-f"', source)
        self.assertNotIn('"-D"', source)


if __name__ == "__main__":
    unittest.main()
