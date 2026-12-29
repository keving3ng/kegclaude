from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT_DIR))

from sloplib.guardregister import GuardRegisterError, parse_register
from sloplib.testoutcomes import Outcome, named_test_outcome

SLOP = KIT_DIR / "slop.py"
COMMAND = f"{sys.executable} -m unittest discover -v -s unit"
GUARD_TEXT = "    if amount < 0:\n        raise ValueError('negative amount')\n"
PAY = f"def pay(amount):\n{GUARD_TEXT}    return amount\n"
GUARD_TEST = "test_pay.PayTest.test_refuses_a_negative_amount"
OTHER_TEST = "test_pay.PayTest.test_pays_a_positive_amount"
PAY_TESTS = (
    "import unittest\nfrom pay import pay\n\n\nclass PayTest(unittest.TestCase):\n"
    "    def test_refuses_a_negative_amount(self):\n"
    "        with self.assertRaisesRegex(ValueError, 'negative amount'):\n            pay(-1)\n\n"
    "    def test_pays_a_positive_amount(self):\n        self.assertEqual(pay(2), 2)\n"
)
TOOTHLESS_TESTS = PAY_TESTS.replace(
    "        with self.assertRaisesRegex(ValueError, 'negative amount'):\n            pay(-1)\n", "        pay(1)\n"
)
SKIPPED_TESTS = PAY_TESTS.replace(
    "    def test_refuses_a_negative_amount", "    @unittest.skip('flaky')\n    def test_refuses_a_negative_amount"
)
BREAK_EVERYTHING = "    raise RuntimeError('broken')\n"


def removal_entry(**changes: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "id": "negative-pay", "file": "unit/pay.py", "find": GUARD_TEXT, "replace": "", "command": COMMAND,
        "test": GUARD_TEST,
    }
    return {**entry, **changes}


class GuardsCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name).resolve() / "repo"
        self.write("unit/pay.py", PAY)
        self.write("unit/test_pay.py", PAY_TESTS)

    def write(self, relative: str, text: str) -> None:
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def guards(self, *entries: dict[str, object], arguments: tuple[str, ...] = ()) -> tuple[int, str]:
        self.write("guards.json", json.dumps({"guards": list(entries)}))
        command = [sys.executable, str(SLOP), "guards", *arguments]
        done = subprocess.run(command, cwd=self.repo, capture_output=True, text=True, check=False)
        return done.returncode, done.stdout + done.stderr


class RemovedGuardTest(GuardsCase):
    def test_a_guard_whose_named_test_fails_without_it_reports_no_problem_and_the_repo_is_untouched(self) -> None:
        exit_code, printed = self.guards(removal_entry())
        self.assertEqual(exit_code, 0, printed)
        self.assertIn("guard negative-pay: OK", printed)
        self.assertIn("slop guards: PASS, 1 guard(s) checked, 0 problem(s)", printed)
        self.assertEqual((self.repo / "unit/pay.py").read_text(encoding="utf-8"), PAY)

    def test_a_guard_file_that_links_out_of_the_copy_is_refused_and_the_real_file_is_untouched(self) -> None:
        links = {"file": "linked.py", "folder": "linked/pay.py"}
        (self.repo / "linked.py").symlink_to(self.repo / "unit/pay.py")
        (self.repo / "linked").symlink_to(self.repo / "unit", target_is_directory=True)
        for name, file in links.items():
            with self.subTest(name):
                exit_code, printed = self.guards(removal_entry(file=file))
                self.assertEqual(exit_code, 1, printed)
                self.assertIn("leads outside the copy", printed)
                self.assertEqual((self.repo / "unit/pay.py").read_text(encoding="utf-8"), PAY)

    def test_guard_text_that_is_not_there_exactly_once_is_a_problem(self) -> None:
        cases = {"missing": "    if amount < 1:\n", "twice": "amount"}
        for name, find in cases.items():
            with self.subTest(name):
                exit_code, printed = self.guards(removal_entry(find=find))
                self.assertEqual(exit_code, 1, printed)
                self.assertRegex(printed, r"PROBLEM: the guard text is in unit/pay.py \d times, not exactly once")

    def test_a_command_that_passes_with_the_guard_removed_is_a_problem(self) -> None:
        self.write("unit/test_pay.py", TOOTHLESS_TESTS)
        exit_code, printed = self.guards(removal_entry())
        self.assertEqual(exit_code, 1, printed)
        self.assertIn("passes with the guard removed", printed)
        self.assertIn("DO INSTEAD:", printed)

    def test_a_failure_that_is_not_the_named_test_is_a_problem(self) -> None:
        exit_code, printed = self.guards(removal_entry(test=OTHER_TEST))
        self.assertEqual(exit_code, 1, printed)
        self.assertIn(f"but {OTHER_TEST} is not among the failures (passed)", printed)

    def test_a_named_test_that_is_skipped_is_a_problem_even_when_another_test_fails(self) -> None:
        self.write("unit/test_pay.py", SKIPPED_TESTS)
        exit_code, printed = self.guards(removal_entry(find="    return amount\n", replace=BREAK_EVERYTHING))
        self.assertEqual(exit_code, 1, printed)
        self.assertIn(f"{GUARD_TEST} was skipped", printed)

    def test_a_command_that_cannot_start_is_a_problem_not_a_proven_guard(self) -> None:
        exit_code, printed = self.guards(removal_entry(command="no-such-test-runner-here unit"))
        self.assertEqual(exit_code, 1, printed)
        self.assertIn("did not run to the end", printed)

    def test_only_checks_the_named_guard(self) -> None:
        broken = removal_entry(id="other", test=OTHER_TEST)
        exit_code, printed = self.guards(removal_entry(), broken, arguments=("--only", "negative-pay"))
        self.assertEqual(exit_code, 0, printed)
        self.assertNotIn("guard other", printed)


class RanOnlyTest(GuardsCase):
    def entry(self) -> dict[str, object]:
        return {"id": "negative-pay", "command": COMMAND, "test": GUARD_TEST}

    def test_an_entry_without_replacement_passes_when_the_test_ran(self) -> None:
        exit_code, printed = self.guards(self.entry())
        self.assertEqual(exit_code, 0, printed)

    def test_an_entry_without_replacement_reports_a_skipped_or_absent_test(self) -> None:
        self.write("unit/test_pay.py", SKIPPED_TESTS)
        exit_code, printed = self.guards(self.entry(), {**self.entry(), "id": "gone", "test": "PayTest.test_deleted"})
        self.assertEqual(exit_code, 1, printed)
        self.assertIn(f"guard negative-pay: PROBLEM: {GUARD_TEST} was skipped", printed)
        self.assertIn("guard gone: PROBLEM: PayTest.test_deleted did not run", printed)


class RegisterTest(unittest.TestCase):
    def test_a_register_the_command_cannot_trust_is_refused(self) -> None:
        cases = {
            "not json": "{",
            "no list": json.dumps({"guards": {}}),
            "path outside": json.dumps({"guards": [removal_entry(file="../pay.py")]}),
            "find without replace": json.dumps({"guards": [{"id": "a", "file": "f", "find": "x", "command": "c",
                                                           "test": "t"}]}),
            "same text": json.dumps({"guards": [removal_entry(replace=GUARD_TEXT)]}),
            "repeated id": json.dumps({"guards": [removal_entry(), removal_entry()]}),
            "unknown key": json.dumps({"guards": [removal_entry(skip=True)]}),
        }
        for name, text in cases.items():
            with self.subTest(name), self.assertRaises(GuardRegisterError):
                parse_register(text)

    def test_a_missing_register_exits_as_cannot_run(self) -> None:
        with tempfile.TemporaryDirectory() as empty:
            done = subprocess.run([sys.executable, str(SLOP), "guards"], cwd=empty, capture_output=True, text=True,
                                  check=False)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("cannot read guards.json", done.stderr)


class NamedTestOutcomeTest(unittest.TestCase):
    def test_outcome_of_one_named_test_in_each_runner_format(self) -> None:
        cases = [
            ("test_a (m.C.test_a) ... ok", "m.C.test_a", Outcome.PASSED),
            ("test_a (m.C.test_a) ... FAIL", "m.C.test_a", Outcome.FAILED),
            ("ERROR: test_a (m.C.test_a)", "m.C.test_a", Outcome.FAILED),
            ("test_a (m.C.test_a) ... skipped 'later'", "m.C.test_a", Outcome.SKIPPED),
            ("test_a (m.C.test_a) ... expected failure", "m.C.test_a", Outcome.SKIPPED),
            ("tests/test_m.py::test_a PASSED   [ 50%]", "test_a", Outcome.PASSED),
            ("FAILED tests/test_m.py::test_a - assert 1 == 2", "test_m.py::test_a", Outcome.FAILED),
            ("tests/test_m.py::test_a SKIPPED (later)", "test_a", Outcome.SKIPPED),
            ("not ok 2 - refuses a stranger", "refuses a stranger", Outcome.FAILED),
            ("ok 2 - refuses a stranger # SKIP", "refuses a stranger", Outcome.SKIPPED),
            ("\u2716 refuses a stranger (1.2ms)", "refuses a stranger", Outcome.FAILED),
            ("\u2714 refuses a stranger (1.2ms)", "refuses a stranger", Outcome.PASSED),
            ("\ufe63 refuses a stranger (0ms) # SKIP", "refuses a stranger", Outcome.SKIPPED),
            ("test_ab (m.C.test_ab) ... FAIL", "test_a", Outcome.NOT_SEEN),
            ("Ran 3 tests in 0.1s", "m.C.test_a", Outcome.NOT_SEEN),
        ]
        for line, name, expected in cases:
            with self.subTest(line):
                self.assertIs(named_test_outcome(f"noise\n{line}\nmore noise\n", name), expected)


if __name__ == "__main__":
    unittest.main()
