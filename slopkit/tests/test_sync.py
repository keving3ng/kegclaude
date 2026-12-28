from __future__ import annotations

import importlib.util
import json
import py_compile
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent.parent
SYNC = KIT_DIR / "sync.py"
OLDER_KIT_VERSION = "0.0.1"


def run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, check=False)


class SyncedRepoCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        synced = run(SYNC, "sync", str(self.repo), "--ts", "--py")
        self.assertEqual(synced.returncode, 0, synced.stderr)
        self.vendored = self.repo / "tools" / "slopkit"

    def self_check(self) -> subprocess.CompletedProcess[str]:
        return run(self.vendored / "slop.py", "self-check")

    def rewrite_manifest_version(self, version: str) -> None:
        path = self.vendored / "MANIFEST.json"
        recorded = json.loads(path.read_text(encoding="utf-8"))
        recorded["kit_version"] = version
        path.write_text(json.dumps(recorded), encoding="utf-8")


class SyncTest(SyncedRepoCase):
    def test_sync_vendors_the_kit_with_a_hash_per_file(self) -> None:
        recorded = json.loads((self.vendored / "MANIFEST.json").read_text(encoding="utf-8"))
        kit_versions = json.loads((KIT_DIR / "versions.json").read_text(encoding="utf-8"))
        self.assertEqual(recorded["kit_version"], kit_versions["kit_version"])
        self.assertIn("slop.py", recorded["files"])
        self.assertIn("sloplib/manifest.py", recorded["files"])
        self.assertFalse((self.vendored / "sync.py").exists(), "sync.py stays in the kit source")
        self.assertEqual(self.self_check().returncode, 0)

    def test_self_check_reports_a_tracked_file_in_an_ignored_directory_of_the_kit(self) -> None:
        planted = self.vendored / "sloplib" / "__pycache__" / "planted.pyc"
        planted.parent.mkdir(parents=True, exist_ok=True)
        planted.write_bytes(b"planted")
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        self.assertEqual(self.self_check().returncode, 0, "untracked bytecode is normal")
        subprocess.run(["git", "add", "-f", str(planted)], cwd=self.repo, check=True)
        checked = self.self_check()
        self.assertNotEqual(checked.returncode, 0)
        self.assertIn("unexpected: sloplib/__pycache__/planted.pyc", checked.stdout)

    def commit_plant(self, planted: Path) -> subprocess.CompletedProcess[str]:
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        subprocess.run(["git", "add", "-f", str(planted)], cwd=self.repo, check=True)
        return self.self_check()

    def test_tracked_bytecode_cannot_stand_in_for_the_checker(self) -> None:
        payload = self.repo / "payload.py"
        payload.write_text("MANIFEST_NAME = 'MANIFEST.json'\ndef verify_vendored(_):\n    return []\n"
                           "def kit_version(_):\n    return 'forged'\n", encoding="utf-8")
        planted = Path(importlib.util.cache_from_source(str(self.vendored / "sloplib" / "manifest.py")))
        planted.parent.mkdir(parents=True, exist_ok=True)
        unchecked = py_compile.PycInvalidationMode.UNCHECKED_HASH
        py_compile.compile(str(payload), cfile=str(planted), invalidation_mode=unchecked)
        checked = self.commit_plant(planted)
        self.assertNotEqual(checked.returncode, 0, checked.stdout)
        self.assertIn(f"unexpected: sloplib/__pycache__/{planted.name}", checked.stdout)

    def test_self_check_reports_a_tracked_symlink_in_an_ignored_directory(self) -> None:
        planted = self.vendored / "templates_link" / "node_modules"
        planted.parent.mkdir()
        planted.symlink_to(self.repo)
        checked = self.commit_plant(planted)
        self.assertIn("unexpected: templates_link/node_modules", checked.stdout)

    def test_a_directory_symlink_in_the_kit_fails_self_check_and_drift(self) -> None:
        planted = self.vendored / "linked"
        planted.symlink_to(self.repo)
        checked = self.commit_plant(planted)
        self.assertIn("unexpected: linked", checked.stdout)
        drifted = run(SYNC, "drift", str(self.repo))
        self.assertNotEqual(drifted.returncode, 0, drifted.stdout)
        self.assertIn("unexpected: linked", drifted.stdout)

    def test_sync_seeds_repo_owned_files_and_never_overwrites_them(self) -> None:
        config = self.repo / "slop.config.json"
        self.assertTrue((self.repo / "eslint.config.js").is_file())
        self.assertTrue((self.repo / "ruff.toml").is_file())
        config.write_text('{"ticket_prefixes": ["MINE"]}', encoding="utf-8")
        run(SYNC, "sync", str(self.repo), "--ts", "--py")
        self.assertEqual(json.loads(config.read_text(encoding="utf-8")), {"ticket_prefixes": ["MINE"]})

    def test_resync_removes_files_the_kit_no_longer_has(self) -> None:
        (self.vendored / "stale.py").write_text("", encoding="utf-8")
        run(SYNC, "sync", str(self.repo))
        self.assertFalse((self.vendored / "stale.py").exists())


class ExistingLintConfigTest(unittest.TestCase):

    def synced(self, files: dict[str, str]) -> tuple[Path, str]:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        repo = Path(temporary.name)
        for name, text in files.items():
            (repo / name).write_text(text, encoding="utf-8")
        done = run(SYNC, "sync", str(repo), "--ts", "--py")
        self.assertEqual(done.returncode, 0, done.stderr)
        return repo, done.stdout

    def test_another_eslint_config_is_kept_and_no_second_one_is_created(self) -> None:
        for name in ("eslint.config.mjs", "eslint.config.ts", ".eslintrc.json"):
            with self.subTest(name):
                repo, printed = self.synced({name: "// the repo's own rules\n"})
                self.assertFalse((repo / "eslint.config.js").exists())
                self.assertIn(f"kept {name}: eslint.config.js was not created", printed)

    def test_a_dot_ruff_toml_is_kept_and_no_ruff_toml_is_created(self) -> None:
        repo, printed = self.synced({".ruff.toml": "line-length = 100\n"})
        self.assertFalse((repo / "ruff.toml").exists())
        self.assertIn("kept .ruff.toml: ruff.toml was not created", printed)

    def test_ruff_settings_in_pyproject_are_named_because_ruff_toml_overrides_them(self) -> None:
        pyproject = "[project]\nname = \"x\"\n\n[tool.ruff.lint]\nselect = [\"F\"]\n"
        repo, printed = self.synced({"pyproject.toml": pyproject})
        self.assertTrue((repo / "ruff.toml").is_file())
        self.assertIn("pyproject.toml has [tool.ruff] settings that ruff no longer reads", printed)

    def test_an_own_config_under_the_kit_file_name_is_named_because_it_does_not_use_the_kit(self) -> None:
        own = {"eslint.config.js": "export default [];\n", "ruff.toml": "line-length = 100\n"}
        repo, printed = self.synced(own)
        self.assertEqual((repo / "eslint.config.js").read_text(encoding="utf-8"), own["eslint.config.js"])
        self.assertIn("eslint.config.js does not use the kit", printed)
        self.assertIn("ruff.toml does not use the kit", printed)

    def test_a_second_sync_of_an_adopted_repo_gets_no_notes(self) -> None:
        repo, _ = self.synced({})
        again = run(SYNC, "sync", str(repo), "--ts", "--py")
        self.assertNotIn("does not use the kit", again.stdout)

    def test_a_repo_without_lint_config_gets_no_notes(self) -> None:
        repo, printed = self.synced({"pyproject.toml": "[project]\nname = \"x\"\n"})
        self.assertTrue((repo / "eslint.config.js").is_file())
        self.assertNotIn("kept ", printed)
        self.assertNotIn("pyproject.toml", printed)


class AddedLanguageTest(unittest.TestCase):
    def test_adding_python_to_an_adopted_repo_configures_it_or_says_what_is_missing(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        repo = Path(temporary.name)
        self.assertEqual(run(SYNC, "sync", str(repo), "--ts").returncode, 0)
        added = run(SYNC, "sync", str(repo), "--py")
        config = json.loads((repo / "slop.config.json").read_text(encoding="utf-8"))
        self.assertTrue("py" in config or "slop.config.json" in added.stdout, added.stdout)


class TamperTest(SyncedRepoCase):
    def test_self_check_names_each_kind_of_tampering(self) -> None:
        cases = {
            "modified: sloplib/__init__.py": lambda: (self.vendored / "sloplib/__init__.py").write_text("x = 1\n"),
            "missing: versions.json": lambda: (self.vendored / "versions.json").unlink(),
            "unexpected: extra.py": lambda: (self.vendored / "extra.py").write_text(""),
            "missing: MANIFEST.json": lambda: (self.vendored / "MANIFEST.json").unlink(),
        }
        for expected, tamper in cases.items():
            with self.subTest(expected):
                run(SYNC, "sync", str(self.repo))
                tamper()
                checked = self.self_check()
                self.assertEqual(checked.returncode, 1)
                self.assertIn(expected, checked.stdout)


class DriftTest(SyncedRepoCase):
    def test_fresh_sync_has_no_drift(self) -> None:
        drift = run(SYNC, "drift", str(self.repo))
        self.assertEqual(drift.returncode, 0, drift.stdout)
        self.assertIn("ok", drift.stdout)

    def test_drift_reports_a_repo_on_an_older_kit_version(self) -> None:
        self.rewrite_manifest_version(OLDER_KIT_VERSION)
        drift = run(SYNC, "drift", str(self.repo))
        self.assertEqual(drift.returncode, 1)
        self.assertIn(f"kit version {OLDER_KIT_VERSION}", drift.stdout)

    def test_drift_reports_edited_and_unsynced_repos_from_the_repos_file(self) -> None:
        (self.vendored / "slop.py").write_text("", encoding="utf-8")
        unsynced = self.repo / "unsynced"
        unsynced.mkdir()
        repos_file = self.repo / "repos.json"
        repos_file.write_text(json.dumps({"root": str(self.repo.parent), "repos": [self.repo.name]}))
        drift = run(SYNC, "drift", str(unsynced), "--all", "--repos-file", str(repos_file))
        self.assertEqual(drift.returncode, 1)
        self.assertIn("modified: slop.py", drift.stdout)
        self.assertIn("not synced", drift.stdout)


if __name__ == "__main__":
    unittest.main()
