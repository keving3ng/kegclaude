"""conventions.md and conventions-map.json: every bullet cites checks the kit enables, or sits under Judgment."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

from enabled_rules import ESLINT, INSTALL_HINT, KIT_DIR, eslint_rules, ruff_rules

sys.path.insert(0, str(KIT_DIR))

from sloplib import pychecks, tsconfig

CONVENTIONS_MD = KIT_DIR.parent / "conventions.md"
CONVENTIONS_MAP = KIT_DIR / "conventions-map.json"
JUDGMENT = "judgment (prose)"
JUDGMENT_SECTION = "Judgment"
PYTHON_SECTION = "Python"
RUFF_CONFIG = "slopkit/ruff.toml"
RUNNER_RULES = {*tsconfig.RUNNER_RULES, *pychecks.PYTHON_RULES}
CITATION = re.compile(r" \[([^\]]+)\]$")
MAX_LINES = 69
MAX_BYTES = 5536
OVER_SIZE = "conventions.md is loaded into every session: shorten it, or raise the cap with the reason on the ticket"


def bullets() -> list[tuple[str, str, list[str]]]:
    """Each bullet of conventions.md as (section, text without the citation, cited rule ids)."""
    found, section = [], ""
    for line in CONVENTIONS_MD.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:]
        if not line.startswith("- "):
            continue
        text = line[2:].replace("**", "")
        cited = CITATION.search(text)
        found.append((section, CITATION.sub("", text), cited.group(1).split(", ") if cited else []))
    return found


class ConventionsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not ESLINT.is_file():
            raise RuntimeError(INSTALL_HINT)
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.enabled = eslint_rules() | ruff_rules(Path(temporary.name).resolve()) | RUNNER_RULES
        cls.entries = json.loads(CONVENTIONS_MAP.read_text(encoding="utf-8"))["conventions"]
        cls.bullets = bullets()

    def entry_for(self, section: str, text: str) -> dict:
        matching = [entry for entry in self.entries if entry["section"] == section and text.startswith(entry["line"])]
        self.assertEqual(len(matching), 1, f"{section}: {text}")
        return matching[0]

    def test_every_bullet_has_exactly_one_map_entry_and_the_map_has_no_others(self) -> None:
        for section, text, _ in self.bullets:
            with self.subTest(text):
                self.entry_for(section, text)
        self.assertEqual(len(self.entries), len(self.bullets), "the map has an entry that matches no bullet")

    def test_a_bullet_cites_enabled_checks_or_sits_under_judgment(self) -> None:
        for section, text, cited in self.bullets:
            with self.subTest(text):
                self.assertEqual(section == JUDGMENT_SECTION, cited == [], "cite a rule id, or move it under Judgment")
                self.assertEqual(set(cited) - self.enabled, set())

    def test_the_map_lists_the_cited_checks_and_only_enabled_ones(self) -> None:
        for section, text, cited in self.bullets:
            with self.subTest(text):
                entry = self.entry_for(section, text)
                checks = entry.get("checks", [])
                self.assertLessEqual(set(cited), set(checks))
                self.assertEqual(set(checks) - self.enabled, set())
                self.assertEqual(entry.get("judgment"), None if checks else JUDGMENT)

    def test_the_python_section_points_at_the_ruff_config(self) -> None:
        text = CONVENTIONS_MD.read_text(encoding="utf-8")
        section = text.split(f"## {PYTHON_SECTION}\n")[1].split("\n## ")[0]
        self.assertIn(RUFF_CONFIG, section)
        self.assertTrue((KIT_DIR.parent / RUFF_CONFIG).is_file())

    def test_the_file_does_not_grow_without_a_reason(self) -> None:
        content = CONVENTIONS_MD.read_bytes()
        self.assertLessEqual(len(content.splitlines()), MAX_LINES, OVER_SIZE)
        self.assertLessEqual(len(content), MAX_BYTES, OVER_SIZE)


if __name__ == "__main__":
    unittest.main()
