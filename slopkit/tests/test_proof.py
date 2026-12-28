"""`slop.py proof`: the generated block against real test runs, red/green on a seeded bug, and the validator."""

from __future__ import annotations

import json
import sys
import unittest

from fixture_repo import DEFAULT_CONFIG, KIT_DIR, FixtureRepoCase, write_executable

sys.path.insert(0, str(KIT_DIR))

from sloplib.testcounts import TestCounts, parse_counts

UNIT_COMMAND = f"{sys.executable} -m unittest discover -s unit"
BUGGY_ADD = "def add(left, right):\n    return left - right\n"
FIXED_ADD = "def add(left, right):\n    return left + right\n"
ADD_TEST = (
    "import unittest\nfrom add import add\n\n\nclass AddTest(unittest.TestCase):\n"
    "    def test_adds(self):\n        self.assertEqual(add(2, 3), 5)\n"
)
THREE_TESTS = (
    "import unittest\n\n\nclass SampleTest(unittest.TestCase):\n"
    "    def test_one(self):\n        pass\n\n    def test_two(self):\n        pass\n\n"
    "    @unittest.skip('not today')\n    def test_three(self):\n        pass\n"
)
NA_FLAGS = ("--ui", "n/a: no UI change", "--live", "n/a: no runtime change", "--not-verified", "nothing")
COMPLETE_BLOCK = (
    "## Proof\nchange: abc1234 on work, pushed to origin/work\nslop: kit 0.4.0, check PASS, baseline 3\n"
    "tests: `run` exit 0, 2 passed, 0 failed, 0 skipped\nred/green: n/a: not a fix\nui: n/a: no UI change\n"
    "live: n/a: no runtime change\nnot verified: nothing\n"
)


class ProofRepoCase(FixtureRepoCase):
    def setUp(self) -> None:
        super().setUp()
        config = {**DEFAULT_CONFIG, "proof": {"tests": [{"name": "unit", "command": UNIT_COMMAND}]}}
        self.write("slop.config.json", json.dumps(config))
        self.write("unit/test_sample.py", THREE_TESTS)
        self.out = self.repo.parent / "proof-out"
        self.init_baseline_on_main()

    def proof(self, *args: str) -> tuple[int, str]:
        done = self.slop("proof", "--ticket", "TEST-1", "--out", str(self.out), *NA_FLAGS, *args)
        return done.returncode, done.stdout


class ProofBlockTest(ProofRepoCase):
    def test_counts_and_exit_codes_come_from_the_real_runs_and_the_block_validates(self) -> None:
        exit_code, printed = self.proof()
        self.assertEqual(exit_code, 0, printed)
        tests_line = f"tests: `{UNIT_COMMAND}` exit 0, 2 passed, 0 failed, 1 skipped (artifact: tests-unit.txt)"
        self.assertIn(tests_line, printed)
        self.assertRegex(printed, r"slop: kit [\d.]+, check PASS, baseline 3 \(artifact: slop-check.txt\)")
        self.assertRegex(printed, r"change: [0-9a-f]{7,} on main, NOT pushed")
        self.assertIn("Ran 3 tests", (self.out / "tests-unit.txt").read_text(encoding="utf-8"))
        validated = self.slop("proof", "--validate", str(self.out / "proof.md"), "--type", "code")
        self.assertEqual(validated.returncode, 0, validated.stdout)

    def test_a_failing_test_run_makes_proof_exit_non_zero_and_shows_the_failure_count(self) -> None:
        self.write("unit/test_broken.py", ADD_TEST.replace("add(2, 3), 5", "add(2, 3), 6").replace(
            "from add import add", "def add(left, right):\n    return left + right"))
        exit_code, printed = self.proof()
        self.assertEqual(exit_code, 1)
        self.assertRegex(printed, r"tests: .* exit 1, 2 passed, 1 failed, 1 skipped")

    def test_a_failing_slop_check_makes_proof_exit_non_zero(self) -> None:
        self.write("src/new.ts", "// VIOLATION fake/any\n")
        exit_code, printed = self.proof()
        self.assertEqual(exit_code, 1)
        self.assertIn("check FAIL (exit 1)", printed)

    def test_the_ui_live_and_not_verified_lines_must_be_supplied(self) -> None:
        refused = self.slop("proof", "--ticket", "TEST-1")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("--not-verified", refused.stdout)


class RedGreenTest(ProofRepoCase):
    def setUp(self) -> None:
        super().setUp()
        self.write("unit/add.py", BUGGY_ADD)
        self.commit("seeded bug")
        self.write("unit/add.py", FIXED_ADD)
        self.write("unit/test_add.py", ADD_TEST)
        self.commit("fix with a regression test")

    def red_green(self, parent: str) -> tuple[int, str]:
        keep = ("--red-green-keep", "unit/test_add.py")
        return self.proof("--red-green", parent, "--red-green-command", UNIT_COMMAND, *keep)

    def test_the_new_test_fails_on_the_parent_commit_and_passes_now(self) -> None:
        exit_code, printed = self.red_green("HEAD~1")
        self.assertEqual(exit_code, 0, printed)
        self.assertRegex(printed, r"red/green: `.*` fails at HEAD~1 \(exit 1\), passes at [0-9a-f]+ \(exit 0\)")
        self.assertIn("AssertionError: -1 != 5", (self.out / "red.txt").read_text(encoding="utf-8"))
        self.assertEqual(self.git("worktree", "list").count("\n"), 1, "the temporary worktree is removed")

    def test_a_test_that_already_passed_on_the_parent_is_not_a_proof(self) -> None:
        exit_code, printed = self.red_green("HEAD")
        self.assertEqual(exit_code, 1)
        self.assertIn("red/green: NOT PROVEN", printed)


class RedCommandNotStartedTest(ProofRepoCase):
    def test_a_command_that_cannot_start_at_the_parent_is_not_a_proof(self) -> None:
        self.write(".gitignore", "node_modules/\n__pycache__/\n.venv/\n")
        self.commit("ignore the virtualenv")
        write_executable(self.repo / ".venv/bin/run-tests", "#!/bin/sh\nexit 0\n")
        exit_code, printed = self.proof("--red-green", "HEAD", "--red-green-command", ".venv/bin/run-tests")
        self.assertIn("could not start", (self.out / "red.txt").read_text(encoding="utf-8"))
        self.assertNotIn("fails at HEAD (exit 127), passes at", printed)
        self.assertNotEqual(exit_code, 0, printed)


class ValidateTest(FixtureRepoCase):
    def validate(self, block: str, *types: str) -> tuple[int, str]:
        self.write("block.md", block)
        flags = [flag for kind in types for flag in ("--type", kind)]
        done = self.slop("proof", "--validate", "block.md", *flags)
        return done.returncode, done.stdout

    def test_a_complete_block_passes(self) -> None:
        self.assertEqual(self.validate("Result text.\n\n" + COMPLETE_BLOCK, "code")[0], 0)

    def test_incomplete_blocks_fail_naming_the_line(self) -> None:
        cases = {
            "missing line `live:`": (COMPLETE_BLOCK.replace("live: n/a: no runtime change\n", ""), []),
            "`not verified:` is empty": (COMPLETE_BLOCK.replace("not verified: nothing", "not verified:"), []),
            "`red/green:` may not be n/a": (COMPLETE_BLOCK, ["fix"]),
            "`ui:` may not be n/a": (COMPLETE_BLOCK, ["ui"]),
            "no `## Proof` header": ("tests passed, trust me\n", []),
        }
        for expected, (block, types) in cases.items():
            with self.subTest(expected):
                exit_code, printed = self.validate(block, *types)
                self.assertEqual(exit_code, 1)
                self.assertIn(expected, printed)


class TestCountsTest(unittest.TestCase):
    def test_counts_are_read_from_each_supported_runner(self) -> None:
        outputs = {
            "unittest": ("Ran 5 tests in 0.1s\n\nFAILED (failures=1, errors=1, skipped=1)\n", TestCounts(2, 2, 1)),
            "pytest": ("==== 1 failed, 3 passed, 2 skipped in 0.12s ====\n", TestCounts(3, 1, 2)),
            "node:test": ("# tests 4\n# pass 3\n# fail 1\n# skipped 0\n", TestCounts(3, 1, 0)),
            "vitest": (" Test Files  1 passed (1)\n Tests  1 failed | 6 passed | 2 skipped (9)\n", TestCounts(6, 1, 2)),
            "jest": ("Tests:       1 failed, 2 skipped, 3 passed, 6 total\n", TestCounts(3, 1, 2)),
        }
        for runner, (output, expected) in outputs.items():
            with self.subTest(runner):
                self.assertEqual(parse_counts(output), expected)
        self.assertIsNone(parse_counts("all good\n"))


if __name__ == "__main__":
    unittest.main()
