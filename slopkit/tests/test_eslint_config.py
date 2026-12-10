"""kegConfig under the pinned eslint: fixture verdicts and one real run through slop.py."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent.parent
FIXTURE = KIT_DIR / "tests" / "fixtures" / "ts-project"
NODE_MODULES = KIT_DIR / "node_modules"
ESLINT = NODE_MODULES / ".bin" / "eslint"
IGNORED_INLINE_CONFIG = "eslint/ignored-inline-config"
MAX_SHOWN_OUTPUT = 4000
INSTALL_HINT = "kit dev dependencies are missing: run `npm ci` in slopkit/ first"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def eslint_json(*args: str) -> tuple[object, str]:
    done = subprocess.run([str(ESLINT), *args], cwd=FIXTURE, capture_output=True, text=True, check=False)
    return json.loads(done.stdout), done.stderr


class KitNodeCase(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(ESLINT.is_file(), INSTALL_HINT)


class FixtureVerdictTest(KitNodeCase):
    def test_each_violation_file_reports_exactly_its_rule_and_clean_files_report_nothing(self) -> None:
        results, stderr = eslint_json("--format", "json", "src")
        self.assertEqual(stderr, "", "the config must load without warnings")
        expected = load_json(FIXTURE / "expected-violations.json")
        reported = {}
        for result in results:
            rules = {message["ruleId"] or IGNORED_INLINE_CONFIG for message in result["messages"]}
            reported[Path(result["filePath"]).relative_to(FIXTURE).as_posix()] = sorted(rules)
        wanted = {path: [] for path in reported} | expected
        self.assertEqual(reported, wanted)

    def test_every_rule_the_kit_sets_has_a_violation_fixture(self) -> None:
        script = "import('./eslint/convention-rules.js').then((m) => console.log(JSON.stringify(m.conventionRules)))"
        printed = subprocess.run(["node", "-e", script], cwd=KIT_DIR, capture_output=True, text=True, check=True)
        configured = {rule for rule, setting in json.loads(printed.stdout).items() if setting != "off"}
        covered = {rule for rules in load_json(FIXTURE / "expected-violations.json").values() for rule in rules}
        self.assertEqual(configured - covered, set())


class KegRuleTest(KitNodeCase):
    def test_rule_tester_suites_for_the_keg_rules_pass(self) -> None:
        suites = sorted(str(path) for path in (KIT_DIR / "tests" / "js").glob("*.test.mjs"))
        self.assertGreater(len(suites), 0)
        done = subprocess.run(["node", "--test", *suites], cwd=KIT_DIR, capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 0, done.stdout[-MAX_SHOWN_OUTPUT:])


class PinnedVersionsTest(unittest.TestCase):
    def test_package_files_pin_the_versions_in_versions_json(self) -> None:
        versions = load_json(KIT_DIR / "versions.json")
        dev = load_json(KIT_DIR / "package.json")["devDependencies"]
        package = load_json(KIT_DIR / "eslint" / "package.json")
        for tool, version in versions["tools"].items():
            if tool == "ruff":
                continue
            with self.subTest(tool):
                self.assertEqual(dev[tool], version)
                self.assertEqual(package["peerDependencies"][tool], version)
        self.assertEqual(package["version"], versions["kit_version"])


class RealEslintThroughRunnerTest(KitNodeCase):
    """The vendored kit in a copy of the fixture repo, with the real eslint: sync, check, baseline."""

    def setUp(self) -> None:
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name).resolve() / "repo"
        shutil.copytree(FIXTURE, self.repo)
        (self.repo / "eslint.config.js").unlink()
        (self.repo / "node_modules").symlink_to(NODE_MODULES)
        synced = subprocess.run([sys.executable, str(KIT_DIR / "sync.py"), "sync", str(self.repo), "--ts"],
                                capture_output=True, text=True, check=False)
        self.assertEqual(synced.returncode, 0, synced.stderr)

    def slop(self, *args: str) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, str(self.repo / "tools/slopkit/slop.py"), *args]
        return subprocess.run(command, cwd=self.repo, capture_output=True, text=True, check=False)

    def test_check_reports_real_findings_ignores_disable_comments_and_passes_after_init(self) -> None:
        suppressed = "export function both(left: number, right: number): number {\n" \
                     "  // eslint-disable-next-line no-bitwise\n  return left & right;\n}\n"
        (self.repo / "src/suppressed.ts").write_text(suppressed, encoding="utf-8")
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1, checked.stderr)
        self.assertIn("src/violations/bitwise.ts:2 no-bitwise", checked.stdout)
        self.assertIn("src/suppressed.ts:3 no-bitwise", checked.stdout)
        self.assertEqual(self.slop("baseline", "--init").returncode, 0)
        recorded = load_json(self.repo / "slop-baseline.json")
        self.assertIn("@typescript-eslint/no-explicit-any", recorded["rules"])
        self.assertIn("SLOP010", recorded["rules"])
        passed = self.slop("check")
        self.assertEqual(passed.returncode, 0, passed.stdout)


if __name__ == "__main__":
    unittest.main()
