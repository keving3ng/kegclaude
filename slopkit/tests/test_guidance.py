"""guidance.json: a "do instead" entry for every rule the kit enables, and none that points at hiding a finding."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fixture_repo import DEFAULT_CONFIG, KIT_DIR, FixtureRepoCase

sys.path.insert(0, str(KIT_DIR))

from sloplib import eslint_tool, pychecks, ruff_tool, tsconfig
from sloplib.guidance import FAMILY_MARK, entry_for, guidance_for, suggests_suppression

TS_PROJECT = KIT_DIR / "tests" / "fixtures" / "ts-project"
VERSIONS = json.loads((KIT_DIR / "versions.json").read_text(encoding="utf-8"))
TABLE = json.loads((KIT_DIR / "guidance.json").read_text(encoding="utf-8"))
ESLINT = KIT_DIR / "node_modules" / ".bin" / "eslint"
INSTALL_HINT = "kit dev dependencies are missing: run `npm ci` in slopkit/ first"
RUNNER_RULES = {*tsconfig.RUNNER_RULES, *pychecks.PYTHON_RULES}
EXIT_CANNOT_RUN = 2


def eslint_rules() -> set[str]:
    """Rules kegConfig enables for the fixture project, through the real eslint, plus the runner's eslint ids."""
    command = [str(ESLINT), "--print-config", "src/probe.ts"]
    printed = subprocess.run(command, cwd=TS_PROJECT, capture_output=True, text=True, check=True)
    rules = json.loads(printed.stdout)["rules"]
    enabled = {rule for rule, setting in rules.items() if setting[0] not in (0, "off")}
    return enabled | set(eslint_tool.RUNNER_RULES)


def ruff_rules(repo: Path) -> set[str]:
    """Rules the kit's ruff.toml enables for a repo whose ruff.toml extends it, through the real ruff."""
    (repo / "tools/slopkit").mkdir(parents=True)
    (repo / "pkg").mkdir()
    shutil.copyfile(KIT_DIR / "ruff.toml", repo / "tools/slopkit/ruff.toml")
    shutil.copyfile(KIT_DIR / "templates/repo-ruff.toml", repo / "ruff.toml")
    (repo / "pkg/module.py").write_text("", encoding="utf-8")
    return ruff_tool.enabled_rules(repo, ("pkg",), VERSIONS)


class EveryRuleHasGuidanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not ESLINT.is_file():
            raise RuntimeError(INSTALL_HINT)
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.eslint = eslint_rules()
        cls.ruff = ruff_rules(Path(temporary.name).resolve())

    def test_the_tools_report_a_plausible_rule_set(self) -> None:
        self.assertIn("@typescript-eslint/no-explicit-any", self.eslint)
        self.assertIn("keg/import-boundary", self.eslint)
        self.assertLessEqual({"F401", "ANN001", "PLR1702", "TRY400", "ERA001"}, self.ruff)

    def test_every_enabled_rule_has_an_entry(self) -> None:
        enabled = self.eslint | self.ruff | RUNNER_RULES
        missing = sorted(rule for rule in enabled if entry_for(TABLE, rule) is None)
        self.assertEqual(missing, [])

    def test_every_exact_entry_is_for_a_rule_the_kit_enables(self) -> None:
        enabled = self.eslint | self.ruff | RUNNER_RULES
        exact = {rule for rule in TABLE if not rule.endswith(FAMILY_MARK)}
        self.assertEqual(sorted(exact - enabled), [])

    def test_every_family_covers_an_enabled_rule(self) -> None:
        families = [rule[: -len(FAMILY_MARK)] for rule in TABLE if rule.endswith(FAMILY_MARK)]
        unused = [family for family in families if not any(rule.startswith(family) for rule in self.ruff)]
        self.assertEqual(unused, [])


class GuidanceTextTest(unittest.TestCase):
    def test_no_entry_points_at_hiding_the_finding(self) -> None:
        for rule, text in TABLE.items():
            with self.subTest(rule):
                self.assertFalse(suggests_suppression(text), text)

    def test_every_entry_is_a_sentence_or_two(self) -> None:
        for rule, text in TABLE.items():
            with self.subTest(rule):
                self.assertTrue(text.endswith((".", ")")), text)
                self.assertLessEqual(len(text), 330)

    def test_suppression_advice_is_recognised(self) -> None:
        cases = {
            "Add `# noqa: E501` at the end of the line.": True,
            "Use an eslint-disable-next-line comment with a reason.": True,
            "Put a `# type: ignore[arg-type]` on the call.": True,
            "Write @ts-expect-error above the line.": True,
            "Disable the rule for this file.": True,
            "You can ignore this warning in tests.": True,
            "Turn off the check in eslint.config.js.": True,
            "Raise the baseline for this file.": True,
            "Add it to the baseline and move on.": True,
            "List the file under per-file-ignores.": True,
            "Do not add a noqa comment.": True,
            "Delete the `noqa` comment and fix the finding it hid.": False,
            "If doing nothing is correct, write `with contextlib.suppress(KeyError):`.": False,
            "Give the number a named constant at the top of the file.": False,
            "Await the promise, or return it.": False,
        }
        for text, expected in cases.items():
            with self.subTest(text):
                self.assertEqual(suggests_suppression(text), expected)

    def test_an_exact_entry_wins_then_the_longest_family_then_the_fallback(self) -> None:
        table = {"UP031": "exact.", "UP*": "family.", "U*": "short family.", "E501": "line."}
        self.assertEqual(guidance_for(table, "UP031"), "exact.")
        self.assertEqual(guidance_for(table, "UP007"), "family.")
        self.assertEqual(guidance_for(table, "UX1"), "short family.")
        self.assertIn("no specific guidance for E999", guidance_for(table, "E999"))
        self.assertIsNone(entry_for(table, "keg/unknown"))


class RepoGuidanceTest(FixtureRepoCase):
    def test_repo_guidance_is_printed_and_suppression_advice_is_refused(self) -> None:
        own = {"fake/any": "Use the Invoice type from src/billing/types.ts."}
        self.write("slop.config.json", json.dumps({**DEFAULT_CONFIG, "guidance": own}))
        self.assertIn("DO INSTEAD: Use the Invoice type from src/billing/types.ts.", self.slop("check").stdout)
        hidden = {"fake/any": "Add an eslint-disable-next-line comment."}
        self.write("slop.config.json", json.dumps({**DEFAULT_CONFIG, "guidance": hidden}))
        refused = self.slop("check")
        self.assertEqual(refused.returncode, EXIT_CANNOT_RUN)
        self.assertIn("guidance for fake/any tells the reader to hide the finding", refused.stderr)


if __name__ == "__main__":
    unittest.main()
