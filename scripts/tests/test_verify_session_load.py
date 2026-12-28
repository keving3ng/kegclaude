"""verify_session_load.sh with a fake claude binary: pass, missing headings named, one call, list matches the files."""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = REPO_ROOT / "scripts" / "verify_session_load.sh"
EXPECTED = REPO_ROOT / "scripts" / "expected_headings.txt"
TRACKED_FILES = ("conventions.md", "tools.md")
# The ~/code router lives in the wiki repo (~/code/wiki/workspace-router.md); its headings stay in the
# expected list so a live session is still checked for them, but this repo cannot read the file in CI.
EXTERNAL_FILES = ("workspace-router.md",)


def expected_lines() -> list[str]:
    return [line for line in EXPECTED.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]


def fake_claude(directory: Path, answer: str, call_log: Path) -> Path:
    envelope = {"result": answer, "usage": {"input_tokens": 10, "cache_creation_input_tokens": 20, "cache_read_input_tokens": 30}}
    binary = directory / "claude"
    binary.write_text(
        f"#!/usr/bin/env bash\necho call >> '{call_log}'\ncat <<'JSON'\n{json.dumps(envelope)}\nJSON\n", encoding="utf-8"
    )
    binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
    return binary


class VerifySessionLoadTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.call_log = self.dir / "calls.log"

    def run_script(self, answer: str) -> subprocess.CompletedProcess[str]:
        return self.run_binary(fake_claude(self.dir, answer, self.call_log))

    def run_binary(self, binary: Path) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "CLAUDE_BIN": str(binary), "PROOF_DIR": str(self.dir / "proofs"), "CODE_DIR": str(self.dir)}
        return subprocess.run([str(SCRIPT)], capture_output=True, text=True, check=False, env=env)

    def test_all_headings_present_passes_with_one_call(self) -> None:
        result = self.run_script("\n".join(expected_lines()) + "\nTOKENS_FIRST_CALL=unknown")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.call_log.read_text(encoding="utf-8").count("call"), 1)
        self.assertEqual(len(list((self.dir / "proofs").glob("session-load-*.json"))), 1)
        self.assertIn("first-call input tokens", result.stderr)
        self.assertIn(" 60", result.stderr)

    def test_missing_heading_fails_and_names_the_file(self) -> None:
        kept = [line for line in expected_lines() if line != "conventions.md|## Judgment"]
        result = self.run_script("\n".join(kept))
        self.assertEqual(result.returncode, 1)
        self.assertIn("MISSING in conventions.md: ## Judgment", result.stderr)
        self.assertNotIn("MISSING in tools.md", result.stderr)
        self.assertIn("do not pull for him", result.stderr)

    def test_stale_live_copy_reports_every_missing_section(self) -> None:
        result = self.run_script("conventions.md|## TypeScript\nconventions.md|## Agent-Friendly Patterns")
        self.assertEqual(result.returncode, 1)
        self.assertIn("MISSING in conventions.md: ## Python", result.stderr)
        self.assertIn("MISSING in workspace-router.md: ## Scope and safety", result.stderr)

    def test_router_headings_may_be_listed_under_the_symlink_name(self) -> None:
        listed = [line.replace("workspace-router.md|", "CLAUDE.md|") for line in expected_lines()]
        result = self.run_script("\n".join(listed))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_failed_model_call_is_not_reported_as_missing_headings(self) -> None:
        cases = {
            "no output": "exit 1",
            "error envelope": """echo '{"is_error": true, "result": "Not logged in"}'; exit 1""",
            "error envelope with exit 0": """echo '{"is_error": true, "result": "Usage limit reached"}'""",
            "no output with exit 0": "exit 0",
        }
        for name, body in cases.items():
            with self.subTest(name):
                binary = self.dir / "claude"
                binary.write_text(f"#!/usr/bin/env bash\n{body}\n", encoding="utf-8")
                binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
                result = self.run_binary(binary)
                self.assertNotIn("MISSING in", result.stderr)
                self.assertEqual(result.returncode, 2, result.stderr)

    def test_from_file_mode_makes_no_model_call(self) -> None:
        answer = self.dir / "answer.txt"
        answer.write_text("\n".join(expected_lines()), encoding="utf-8")
        result = subprocess.run([str(SCRIPT), "--from-file", str(answer)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.call_log.exists())


class ExpectedHeadingsMatchFilesTest(unittest.TestCase):
    def test_expected_list_equals_the_h2_headings_of_the_tracked_files(self) -> None:
        actual: list[str] = []
        for name in TRACKED_FILES:
            for line in (REPO_ROOT / name).read_text(encoding="utf-8").splitlines():
                if re.match(r"^## ", line):
                    actual.append(f"{name}|{line}")
        tracked = [line for line in expected_lines() if line.split("|", 1)[0] not in EXTERNAL_FILES]
        self.assertEqual(tracked, actual)


if __name__ == "__main__":
    unittest.main()
