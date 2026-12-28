"""check_live_instructions.py against a temp HOME: clean, broken symlink, missing import, behind origin, over budget."""

from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import check_live_instructions as check

GIT_IDENTITY = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *GIT_IDENTITY, "-C", str(repo), *args], capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


class FixtureHome:
    """A temp HOME with ~/.claude, ~/code and a kegclaude checkout that has an origin."""

    def __init__(self, root: Path) -> None:
        self.home = root / "home"
        self.code = self.home / "code"
        self.kegclaude = self.code / "kegclaude"
        self.origin = root / "origin.git"
        (self.home / ".claude").mkdir(parents=True)
        self.kegclaude.mkdir(parents=True)
        subprocess.run(["git", "init", "--quiet", "--bare", "-b", "main", str(self.origin)], check=True)
        subprocess.run(["git", "init", "--quiet", "-b", "main", str(self.kegclaude)], check=True)
        git(self.kegclaude, "remote", "add", "origin", str(self.origin))
        (self.kegclaude / "conventions.md").write_text("# Conventions\n", encoding="utf-8")
        (self.kegclaude / "tools.md").write_text("# Tools\n", encoding="utf-8")
        (self.kegclaude / "workspace-router.md").write_text("# Router\n", encoding="utf-8")
        git(self.kegclaude, "add", ".")
        git(self.kegclaude, "commit", "--quiet", "-m", "initial")
        git(self.kegclaude, "push", "--quiet", "origin", "main")
        (self.home / ".claude" / "CLAUDE.md").write_text("@tools.md\n@conventions.md\n", encoding="utf-8")
        (self.home / ".claude" / "conventions.md").symlink_to(self.kegclaude / "conventions.md")
        (self.home / ".claude" / "tools.md").symlink_to(self.kegclaude / "tools.md")
        (self.code / "CLAUDE.md").symlink_to("kegclaude/workspace-router.md")
        (self.code / "AGENTS.md").symlink_to("kegclaude/workspace-router.md")

    def push_origin_commit(self, filename: str, subject: str) -> None:
        other = self.origin.parent / "other"
        if not other.exists():
            subprocess.run(["git", "clone", "--quiet", str(self.origin), str(other)], check=True)
        (other / filename).write_text(subject + "\n", encoding="utf-8")
        git(other, "add", ".")
        git(other, "commit", "--quiet", "-m", subject)
        git(other, "push", "--quiet", "origin", "main")

    def run(self, *extra: str) -> tuple[int, str]:
        argv = ["--home", str(self.home), *extra]
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = check.main(argv)
        return code, buffer.getvalue()


class CheckLiveInstructionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fixture = FixtureHome(Path(self.tmp.name).resolve())

    def test_clean_fixture_passes(self) -> None:
        code, output = self.fixture.run()
        self.assertEqual(code, 0, output)
        self.assertIn("RESULT: OK", output)
        self.assertIn("bytes, about", output)

    def test_router_in_the_wiki_repo_passes(self) -> None:
        wiki = self.fixture.code / "wiki"
        wiki.mkdir()
        (wiki / "workspace-router.md").write_text("# Router\n", encoding="utf-8")
        for name in ("CLAUDE.md", "AGENTS.md"):
            link = self.fixture.code / name
            link.unlink()
            link.symlink_to("wiki/workspace-router.md")
        code, output = self.fixture.run("--no-fetch")
        self.assertEqual(code, 0, output)
        self.assertIn(str(wiki / "workspace-router.md"), output)

    def test_another_file_in_the_wiki_repo_still_fails(self) -> None:
        wiki = self.fixture.code / "wiki"
        wiki.mkdir()
        (wiki / "other.md").write_text("# Other\n", encoding="utf-8")
        link = self.fixture.code / "CLAUDE.md"
        link.unlink()
        link.symlink_to("wiki/other.md")
        code, output = self.fixture.run("--no-fetch")
        self.assertEqual(code, 1, output)
        self.assertIn("OUTSIDE ALLOWED DIRECTORIES", output)

    def test_broken_symlink_fails_with_guidance(self) -> None:
        (self.fixture.kegclaude / "tools.md").unlink()
        code, output = self.fixture.run("--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("BROKEN SYMLINK", output)
        self.assertIn("Fix:", output)

    def test_missing_import_fails_with_guidance(self) -> None:
        claude_md = self.fixture.home / ".claude" / "CLAUDE.md"
        claude_md.write_text("@tools.md\n@conventions.md\n@workbench.md\n", encoding="utf-8")
        code, output = self.fixture.run("--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("MISSING @IMPORT", output)
        self.assertIn("@workbench.md", output)

    def test_symlink_outside_allowed_directories_fails(self) -> None:
        stray = Path(self.tmp.name) / "stray.md"
        stray.write_text("# Stray\n", encoding="utf-8")
        link = self.fixture.home / ".claude" / "tools.md"
        link.unlink()
        link.symlink_to(stray)
        code, output = self.fixture.run("--no-fetch")
        self.assertEqual(code, 1)
        self.assertIn("OUTSIDE ALLOWED DIRECTORIES", output)

    def test_over_budget_fails_with_guidance(self) -> None:
        code, output = self.fixture.run("--no-fetch", "--budget-bytes", "10")
        self.assertEqual(code, 1)
        self.assertIn("OVER BUDGET", output)
        self.assertIn("BUDGET_BYTES", output)

    def test_behind_origin_is_reported_not_pulled(self) -> None:
        head_before = git(self.fixture.kegclaude, "rev-parse", "HEAD")
        self.fixture.push_origin_commit("conventions.md", "add testing rules (AGENTCONFIG-3)")
        self.fixture.push_origin_commit("unrelated.md", "not a loaded file")
        code, output = self.fixture.run()
        self.assertEqual(code, 0, output)
        self.assertIn("conventions.md on origin has 1 unreviewed commit(s)", output)
        self.assertIn("AGENTCONFIG-3" , output)
        self.assertIn("do not pull for him", output)
        self.assertNotIn("unrelated.md on origin", output)
        self.assertEqual(git(self.fixture.kegclaude, "rev-parse", "HEAD"), head_before)

    def test_fail_on_behind_flag_exits_nonzero(self) -> None:
        self.fixture.push_origin_commit("tools.md", "new tools")
        code, output = self.fixture.run("--fail-on-behind")
        self.assertEqual(code, 1)
        self.assertIn("ORIGIN GAP", output)


if __name__ == "__main__":
    unittest.main()
