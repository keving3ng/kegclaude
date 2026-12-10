"""lint_on_write.py: stdin JSON in, additionalContext out, for clean, bad, shebang-only and ignored files."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "lint_on_write.py"
BAD_SCRIPT = '#!/usr/bin/env bash\nname=$1\necho $name\n'
CLEAN_SCRIPT = '#!/usr/bin/env bash\nname="$1"\necho "$name"\n'


def run_hook(file_path: str, path_env: str | None = None) -> subprocess.CompletedProcess[str]:
    payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": file_path}})
    env = {**os.environ, "PATH": path_env} if path_env is not None else None
    return subprocess.run(
        [sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, check=False, env=env
    )


@unittest.skipUnless(shutil.which("shellcheck"), "shellcheck is not installed")
class LintOnWriteTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, name: str, text: str) -> str:
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def test_unquoted_variable_returns_sc2086_to_the_agent(self) -> None:
        result = run_hook(self.write("bad.sh", BAD_SCRIPT))
        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PostToolUse")
        self.assertIn("SC2086", output["additionalContext"])
        self.assertIn("Fix these shellcheck findings before presenting the script", output["additionalContext"])

    def test_clean_script_returns_nothing(self) -> None:
        result = run_hook(self.write("clean.sh", CLEAN_SCRIPT))
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_script_found_by_shebang_without_extension(self) -> None:
        self.assertIn("SC2086", run_hook(self.write("deploy", BAD_SCRIPT)).stdout)

    def test_bash_extension_is_linted(self) -> None:
        self.assertIn("SC2086", run_hook(self.write("tool.bash", BAD_SCRIPT)).stdout)

    def test_non_shell_files_are_ignored(self) -> None:
        for name, text in (("notes.md", BAD_SCRIPT), ("data.txt", BAD_SCRIPT), ("script.py", "#!/usr/bin/env python3\n")):
            with self.subTest(name=name):
                self.assertEqual(run_hook(self.write(name, text)).stdout, "")

    def test_missing_file_and_bad_payload_exit_quietly(self) -> None:
        self.assertEqual(run_hook(str(self.dir / "nope.sh")).returncode, 0)
        result = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True, check=False)
        self.assertEqual((result.returncode, result.stdout), (0, ""))


class MissingShellcheckTest(unittest.TestCase):
    def test_missing_shellcheck_exits_quietly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "bad.sh"
            script.write_text(BAD_SCRIPT, encoding="utf-8")
            empty_bin = Path(tmp) / "bin"
            empty_bin.mkdir()
            result = run_hook(str(script), path_env=str(empty_bin))
            self.assertEqual((result.returncode, result.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
