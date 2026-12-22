from __future__ import annotations

import importlib.util
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "detect_correction.py"
SPEC = importlib.util.spec_from_file_location("detect_correction", HOOK)
hook = importlib.util.module_from_spec(SPEC)
sys.modules["detect_correction"] = hook
SPEC.loader.exec_module(hook)

CORRECTIONS = [
    "Why would you delete the whole folder?",
    "Why did you rename the function without asking?",
    "I told you to use the staging database, not prod.",
    "I said keep the old migration file.",
    "That's wrong, the test should assert the exit code.",
    "that is wrong, the port is 8500",
    "Not what I asked for. Revert it.",
    "Stop doing the extra refactors.",
    "Stop using sed for this, use the edit tool.",
    "Never do a force push to main.",
    "Never use git branch -D on a worktree.",
    "Don't ever commit the .env file.",
    "You shouldn't have touched the settings file.",
    "No, that's the wrong ticket.",
    "No. Put it back.",
    "no - the dates are in UTC",
    "NO, do not run the migration",
    "why would you skip the tests",
    "I told you already, the branch is main.",
    "Stop doing that and read the file first.",
]

ORDINARY = [
    "Add a test for the empty cart case.",
    "Please summarise this log file.",
    "Don't forget to update the README after the change.",
    "Make the submit button not disabled when the form is valid.",
    "Rename getUser to fetchUser across the repo.",
    "Can you explain how the lease sweeper works?",
    "Never mind the old script, write a new one in scripts/report.py.",
    "Know what, the table needs an index on created_at.",
    "What does this function return when the list is empty?",
    "Note: the staging URL changed to staging.example.com.",
    "Find every call to the old parser and list the files.",
    "Stop the dev server on port 3000 and restart it.",
    "Add a comment-free helper that formats the currency.",
    "Nothing is broken in the build, just run the tests.",
    "Please use the ready queue to pick the next ticket.",
    "Write a changelog entry for version 2.1.",
    "I need the diff reviewed before I merge.",
    "Notice that the sidebar is misaligned on mobile.",
    "Know the difference between a lease and a claim? Explain it.",
    "I said nothing about the color; keep the default.",
]


def run_hook(prompt: str) -> str:
    buffer = io.StringIO()
    stdin = sys.stdin
    sys.stdin = io.StringIO(json.dumps({"prompt": prompt}))
    try:
        with redirect_stdout(buffer):
            hook.main()
    finally:
        sys.stdin = stdin
    return buffer.getvalue()


class CorrectionDetection(unittest.TestCase):
    def test_real_corrections_are_detected(self) -> None:
        for prompt in CORRECTIONS:
            with self.subTest(prompt=prompt):
                self.assertTrue(hook.is_correction(prompt))

    def test_ordinary_task_requests_never_fire(self) -> None:
        for prompt in ORDINARY:
            with self.subTest(prompt=prompt):
                self.assertFalse(hook.is_correction(prompt))


class HookOutput(unittest.TestCase):
    def test_a_correction_adds_context_and_does_not_block(self) -> None:
        output = json.loads(run_hook("Why would you delete that?"))
        specific = output["hookSpecificOutput"]
        self.assertEqual(specific["hookEventName"], "UserPromptSubmit")
        self.assertIn("correction-to-check", specific["additionalContext"])
        self.assertNotIn("decision", output)

    def test_an_ordinary_request_prints_nothing(self) -> None:
        self.assertEqual(run_hook("Add a test for the empty cart case."), "")

    def test_bad_input_exits_quietly(self) -> None:
        stdin = sys.stdin
        sys.stdin = io.StringIO("not json")
        try:
            self.assertEqual(hook.main(), 0)
        finally:
            sys.stdin = stdin


if __name__ == "__main__":
    unittest.main()
