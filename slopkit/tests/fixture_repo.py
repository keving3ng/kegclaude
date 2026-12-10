"""A throwaway git repo with the kit vendored in and fake eslint and ruff, for runner tests.

The fakes report one finding per `VIOLATION <rule>` marker in a comment, so tests
state exactly which findings exist without installing the real tools.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sloplib import manifest

KIT_DIR = Path(__file__).resolve().parent.parent

SYNC = KIT_DIR / "sync.py"
PINNED_RUFF = json.loads((KIT_DIR / "versions.json").read_text(encoding="utf-8"))["tools"]["ruff"]
MAIN_BRANCH = "main"

FAKE_ESLINT = '''#!{python}
import json, pathlib, sys
args = sys.argv[1:]
if "--print-config" not in args and "--" not in args:
    sys.exit("fake eslint: paths must come after --")
paths = args[args.index("--") + 1:] if "--" in args else []
rules_file = pathlib.Path("fake-eslint-rules.json")
enabled = json.loads(rules_file.read_text()) if rules_file.exists() else ["fake/any", "fake/bang"]
if "--print-config" in args:
    rules = {{rule: [2] for rule in enabled}}
    rules["fake/off"] = [0]
    print(json.dumps({{"rules": rules}}))
    sys.exit(0)
results = []
for path in paths:
    for file in sorted(pathlib.Path(path).rglob("*.ts")):
        lines = file.read_text().splitlines()
        if "--fix" in args:
            lines = [line for line in lines if "FIXABLE" not in line]
            file.write_text("\\n".join(lines) + "\\n")
        messages = []
        for number, line in enumerate(lines, start=1):
            suppressed = "eslint-disable-line" in line and "--no-inline-config" not in args
            rule = line.split("VIOLATION ")[1].split()[0] if "VIOLATION " in line else None
            if rule in enabled and not suppressed:
                messages.append({{"ruleId": rule, "line": number, "message": "fake " + rule, "severity": 2}})
        results.append({{"filePath": str(file.resolve()), "messages": messages}})
print(json.dumps(results))
sys.exit(1 if any(result["messages"] for result in results) else 0)
'''

FAKE_RUFF = '''#!{python}
import json, pathlib, sys
args = sys.argv[1:]
if args == ["--version"]:
    print("ruff {version}")
    sys.exit(0)
if "--" not in args:
    sys.exit("fake ruff: paths must come after --")
paths = args[args.index("--") + 1:]
if "--show-settings" in args:
    print("linter.rules.enabled = [\\n\\tunused-import (F401),\\n\\tbare-except (E722),\\n]")
    sys.exit(0)
findings = []
for path in paths:
    for file in sorted(pathlib.Path(path).rglob("*.py")):
        for number, line in enumerate(file.read_text().splitlines(), start=1):
            suppressed = "# noqa" in line and "--ignore-noqa" not in args
            if "VIOLATION " in line and not suppressed:
                code = line.split("VIOLATION ")[1].split()[0]
                findings.append({{"code": code, "filename": str(file.resolve()),
                                 "location": {{"row": number, "column": 1}}, "message": "fake " + code}})
print(json.dumps(findings))
sys.exit(1 if findings else 0)
'''

DEFAULT_CONFIG = {"ticket_prefixes": ["TEST"], "ts": {"paths": ["src"]}, "py": {"paths": ["py"]}}


def write_executable(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


class FixtureRepoCase(unittest.TestCase):
    """setUp builds: src/a.ts with two findings, py/a.py with one, strict tsconfig, kit vendored, one commit."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name).resolve() / "repo"
        self.fake_bin = Path(temporary.name).resolve() / "bin"
        self.repo.mkdir()
        self.write("slop.config.json", json.dumps(DEFAULT_CONFIG))
        self.write("tsconfig.json", '{ "compilerOptions": { "strict": true } }')
        self.write("src/a.ts", "// VIOLATION fake/any\n// VIOLATION fake/any\nexport {};\n")
        self.write("py/a.py", "# VIOLATION F401\n")
        write_executable(self.repo / "node_modules/.bin/eslint", FAKE_ESLINT.format(python=sys.executable))
        write_executable(self.fake_bin / "ruff", FAKE_RUFF.format(python=sys.executable, version=PINNED_RUFF))
        self.env = {**os.environ, "PATH": f"{self.fake_bin}{os.pathsep}{os.environ['PATH']}"}
        synced = subprocess.run([sys.executable, str(SYNC), "sync", str(self.repo)], capture_output=True, text=True)
        self.assertEqual(synced.returncode, 0, synced.stderr)
        self.git("init", "-q", "-b", MAIN_BRANCH)
        self.write(".gitignore", "node_modules/\n__pycache__/\n")
        self.commit("fixture")

    def write(self, relative: str, text: str) -> None:
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def git(self, *args: str) -> str:
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]
        done = subprocess.run(["git", *identity, *args], cwd=self.repo, capture_output=True, text=True, check=True)
        return done.stdout

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def slop(self, *args: str) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, str(self.repo / "tools/slopkit/slop.py"), *args]
        return subprocess.run(command, cwd=self.repo, env=self.env, capture_output=True, text=True, check=False)

    def baseline(self) -> dict[str, object]:
        return json.loads((self.repo / "slop-baseline.json").read_text(encoding="utf-8"))

    def init_baseline_on_main(self) -> None:
        self.assertEqual(self.slop("baseline", "--init").returncode, 0)
        self.commit("baseline")

    def sync_kit(self) -> None:
        synced = subprocess.run([sys.executable, str(SYNC), "sync", str(self.repo)], capture_output=True, text=True)
        self.assertEqual(synced.returncode, 0, synced.stderr)

    def edit_vendored_json(self, name: str, change: Callable[[dict], None]) -> None:
        """Change a vendored kit file and re-hash the manifest, as an agent hiding its tracks would."""
        path = self.repo / "tools/slopkit" / name
        document = json.loads(path.read_text(encoding="utf-8"))
        change(document)
        path.write_text(json.dumps(document), encoding="utf-8")
        manifest.write_manifest(self.repo / "tools/slopkit")

    def path_without(self, *tools: str) -> str:
        """A PATH that has git but none of the named tools, to prove a missing tool is an error."""
        only_git = self.fake_bin.parent / "only-git"
        only_git.mkdir(exist_ok=True)
        git = shutil.which("git")
        assert git is not None
        (only_git / "git").symlink_to(git)
        assert all(shutil.which(tool, path=str(only_git)) is None for tool in tools)
        return str(only_git)
