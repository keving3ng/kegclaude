"""sync.py and `slop.py self-check`, driven through their command lines."""

from __future__ import annotations

import json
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
