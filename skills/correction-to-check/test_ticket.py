from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("ticket", Path(__file__).resolve().parent / "ticket.py")
ticket = importlib.util.module_from_spec(SPEC)
sys.modules["ticket"] = ticket
SPEC.loader.exec_module(ticket)

EXAMPLES = [
    ("Don't use git branch -D; -d is the cleanup command.", "hook", "kegclaude", "never-use-git-branch-d", "agentconfig", "correction-agentconfig-never-use-git-branch-d"),
    ("Backlog means no agent first pass; filed work starts ready.", "test", "bench", "backlog-means-no-first-pass", "bench", "correction-bench-backlog-means-no-first-pass"),
    ("No code comments in any repo.", "lint", "agentconfig", "no-code-comments", "agentconfig", "correction-agentconfig-no-code-comments"),
]


class TicketExamples(unittest.TestCase):
    def test_each_example_targets_the_expected_repo_and_key(self) -> None:
        for rule, kind, repo, slug, expected_repo, expected_key in EXAMPLES:
            with self.subTest(rule=rule):
                payload = ticket.ticket_payload(rule, kind, repo, slug, "Kevin said so")
                self.assertEqual(payload["project"], expected_repo)
                self.assertEqual(payload["idempotency_key"], expected_key)

    def test_same_correction_gives_same_key(self) -> None:
        first = ticket.ticket_payload("Rule", "lint", "bench", "Same Slug", "text")
        second = ticket.ticket_payload("Rule", "lint", "bench", "same-slug", "text")
        self.assertEqual(first["idempotency_key"], second["idempotency_key"])


class TicketRefusals(unittest.TestCase):
    def test_judgment_rules_never_become_tickets(self) -> None:
        with self.assertRaisesRegex(ValueError, "memory"):
            ticket.ticket_payload("Rule", "judgment", "bench", "slug", "text")

    def test_a_correction_must_be_given(self) -> None:
        with self.assertRaisesRegex(ValueError, "correction"):
            ticket.ticket_payload("Rule", "lint", "bench", "slug", "  ")

    def test_unknown_kind_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "kind"):
            ticket.ticket_payload("Rule", "style", "bench", "slug", "text")


if __name__ == "__main__":
    unittest.main()
