"""Rule settings semantics that the Python side shares with the ESLint rules, through the same fixtures."""

from __future__ import annotations

import json
import sys
import unittest

from fixture_repo import KIT_DIR

sys.path.insert(0, str(KIT_DIR))

from sloplib import rulesettings

TICKET_CASES = KIT_DIR / "tests" / "fixtures" / "ticket-cases.json"


class TicketIdTest(unittest.TestCase):
    def test_ticket_ids_give_the_verdicts_in_the_shared_fixture(self) -> None:
        cases = json.loads(TICKET_CASES.read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(text=case["text"], prefixes=case["prefixes"]):
                found = rulesettings.has_ticket(case["text"], tuple(case["prefixes"]))
                self.assertEqual(found, case["has_ticket"])


if __name__ == "__main__":
    unittest.main()
