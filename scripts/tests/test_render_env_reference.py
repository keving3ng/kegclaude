"""render_env_reference.py against fixture settings: rendering, drift check, regenerate, secret safety."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import render_env_reference as render

SECRET_ENV_VALUE = "sk-live-do-not-print"
SECRET_PERMISSION = "Bash(curl https://secret.example:*)"

FIXTURE_SETTINGS = {
    "$schema": "https://example.invalid/schema.json",
    "model": "sonnet",
    "voiceEnabled": True,
    "apiKeyHelper": "print-my-key",
    "env": {"API_TOKEN": SECRET_ENV_VALUE},
    "permissions": {"allow": [SECRET_PERMISSION]},
    "statusLine": {"type": "command", "command": "bash ~/.claude/statusline.sh"},
    "enabledPlugins": {"alpha@market": True, "beta@market": False},
    "hooks": {
        "Stop": [{"hooks": [{"type": "command", "command": "afplay -v 0.5 Purr.aiff"}]}],
        "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo a | b"}]}],
        "PostToolUse": [{"matcher": "Write|Edit", "hooks": [{"type": "command", "command": "true"}]}],
    },
}

README_TEMPLATE = f"# Title\n\nHand-written why.\n\n{render.START_MARKER}\nstale\n{render.END_MARKER}\n\nTail prose.\n"


class RenderEnvReferenceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "home"
        (self.home / ".claude" / "skills" / "standup").mkdir(parents=True)
        (self.home / ".claude" / "skills" / "no-frontmatter-dir").mkdir()
        self.settings_path = self.home / ".claude" / "settings.json"
        self.write_settings(FIXTURE_SETTINGS)
        (self.home / ".claude" / "skills" / "standup" / "SKILL.md").write_text(
            "---\nname: standup\ndescription: Summarize | recent work\n---\n# Body\n", encoding="utf-8"
        )
        self.readme = Path(self.tmp.name) / "README.md"
        self.readme.write_text(README_TEMPLATE, encoding="utf-8")

    def write_settings(self, settings: dict[str, object]) -> None:
        self.settings_path.write_text(json.dumps(settings), encoding="utf-8")

    def run_script(self, *extra: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = render.main(["--home", str(self.home), "--readme", str(self.readme), *extra])
        return code, buffer.getvalue()

    def test_check_fails_on_stale_readme_and_names_the_rows(self) -> None:
        code, output = self.run_script("--check")
        self.assertEqual(code, 1)
        self.assertIn("+| `beta@market` | disabled |", output)
        self.assertIn(render.STALE_MESSAGE, output)

    def test_regenerate_then_check_passes(self) -> None:
        self.assertEqual(self.run_script()[0], 0)
        code, output = self.run_script("--check")
        self.assertEqual(code, 0, output)

    def test_hand_written_prose_outside_markers_is_kept(self) -> None:
        self.run_script()
        text = self.readme.read_text(encoding="utf-8")
        self.assertIn("Hand-written why.", text)
        self.assertIn("Tail prose.", text)
        self.assertNotIn("\nstale\n", text)

    def test_changing_a_plugin_makes_check_fail_again(self) -> None:
        self.run_script()
        changed = {**FIXTURE_SETTINGS, "enabledPlugins": {"alpha@market": False, "beta@market": False}}
        self.write_settings(changed)
        code, output = self.run_script("--check")
        self.assertEqual(code, 1)
        self.assertIn("alpha@market", output)

    def test_generated_text_has_no_env_permissions_or_secret_named_settings(self) -> None:
        self.run_script()
        text = self.readme.read_text(encoding="utf-8")
        for forbidden in (SECRET_ENV_VALUE, "API_TOKEN", SECRET_PERMISSION, "apiKeyHelper", "print-my-key"):
            self.assertNotIn(forbidden, text)

    def test_rendered_content(self) -> None:
        self.run_script()
        text = self.readme.read_text(encoding="utf-8")
        cases = [
            "| `model` | `\"sonnet\"` |",
            "| `voiceEnabled` | `true` |",
            "Command: `bash ~/.claude/statusline.sh`",
            "| `alpha@market` | enabled |",
            "| PreToolUse | `Bash` | `echo a \\| b` |",
            "| PostToolUse | `Write\\|Edit` | `true` |",
            "| Stop | any | `afplay -v 0.5 Purr.aiff` |",
            "| `standup` | Summarize \\| recent work |",
        ]
        for expected in cases:
            with self.subTest(expected=expected):
                self.assertIn(expected, text)
        self.assertNotIn("no-frontmatter-dir", text)

    def test_missing_markers_is_an_error(self) -> None:
        self.readme.write_text("# no markers\n", encoding="utf-8")
        code, _ = self.run_script("--check")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
