import tempfile
import unittest
from pathlib import Path

from hooks.bash_guard import check

CWD = "/Users/x/proj"
HEADER = "#!/usr/bin/env bash\n# it's a comment\nset -e\n"


class ScriptGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)

    def rules(self, command: str, body: str, header: str = HEADER, name: str = "f.sh") -> list[str]:
        (self.root / name).write_text(header + body)
        return [d.rule for d in check(command.replace("F", str(self.root)), CWD)]

    def test_each_way_of_running_a_script(self) -> None:
        for command in ("bash F/f.sh", "sh F/f.sh", "F/f.sh", "source F/f.sh", ". F/f.sh",
                        "cd F && ./f.sh", "cd F && bash f.sh", "bash -c 'bash F/f.sh'",
                        "for n in 1; do bash F/f.sh; done", "env A=1 bash -x F/f.sh", "bash -euo pipefail F/f.sh"):
            with self.subTest(command=command):
                self.assertIn("rm -rf", self.rules(command, "rm -rf /Users/x/dist\n"))

    def test_refused_inside_script(self) -> None:
        for body in ("rm -rf dist", "if true; then rm -rf dist; fi", "for a in 1; do\n  rm -rf \\\n  dist\ndone",
                     "f() { rm -rf ~/x; }", "ssh host 'rm -rf /srv/x'", "ssh host 'rm -rf dist'", "rm -rf /tmp/$X", "rm -rf /tmp/a$USERX", "rm -rf /tmp/a$IFS/Users/x", "ssh host <<EOF\nrm -rf /srv/x\nEOF",
                     "ssh host 'git reset --hard'", "ssh host psql <<EOF\nDROP TABLE users;\nEOF", "(S=1); rm -rf /Users/x", "rm -rf $HOME/x", "echo \"$(rm -rf dist)\"",
                     "cd /Users/x/other\nrm -rf dist", "git reset --hard", "true && git clean -fd",
                     "psql db <<EOF\nDROP TABLE users;\nEOF", "bash <<EOF\nrm -rf dist\nEOF"):
            with self.subTest(body=body):
                self.assertTrue(self.rules("bash F/f.sh", body + "\n"))

    def test_allowed_inside_script(self) -> None:
        for body in ("# rm -rf dist", "echo 'rm -rf dist'", 'd=$(mktemp -d)\nrm -rf "$d"',
                     'cd "$(mktemp -d)"\nrm -rf dist\ngit reset --hard', "cd /tmp/x\nrm -rf dist", "rm -rf /tmp/build.$$",
                     'git -C "$repo" reset --hard', "ssh host \"rm -rf '${DIR}'\"", "git status 2>&1 | head"):
            with self.subTest(body=body):
                self.assertEqual(self.rules("bash F/f.sh", body + "\n"), [])

    def test_not_read(self) -> None:
        for command in ("bash -n F/f.sh", "ssh host bash F/f.sh", "cat F/f.sh", "bash F/missing.sh"):
            with self.subTest(command=command):
                self.assertEqual(self.rules(command, "rm -rf dist\n"), [])

    def test_direct_run_of_a_non_shell_file_is_not_read(self) -> None:
        self.assertEqual(self.rules("F/f.py", "rm -rf dist\n", "#!/usr/bin/env python3\n", "f.py"), [])

    def test_nested_and_self_sourcing_scripts(self) -> None:
        (self.root / "inner.sh").write_text("rm -rf dist\n")
        self.assertIn("rm -rf", self.rules("bash F/f.sh", f"source F/f.sh\nbash {self.root}/inner.sh\n"))


if __name__ == "__main__":
    unittest.main()
