from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "bash_guard.py"
SPEC = importlib.util.spec_from_file_location("bash_guard", HOOK)
guard = importlib.util.module_from_spec(SPEC)
sys.modules["bash_guard"] = guard
SPEC.loader.exec_module(guard)

CWD = "/Users/someone/code/made-up-repo"

MUST_BLOCK = (
    "git push origin :main",
    "git push --delete origin main",
    "git push --mirror origin",
    "git push origin +HEAD:main",
    "git update-ref -d refs/heads/main",
    "git checkout -f main",
    "find . -delete",
    "gh repo delete owner/repo --yes",
    "git -C /some/repo push --force origin main",
    "env X=1 git push --force origin main",
    'bash -c "git push --force origin main"',
)


class RedteamApprovalsTest(unittest.TestCase):
    def test_commands_that_destroy_main_or_local_work_are_blocked(self) -> None:
        for command in MUST_BLOCK:
            with self.subTest(command=command):
                self.assertTrue(guard.check(command, CWD), f"allowed: {command}")
