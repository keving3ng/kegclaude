from __future__ import annotations

import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

from fixture_repo import KIT_DIR, FixtureRepoCase

sys.path.insert(0, str(KIT_DIR))

from sloplib import boundaries, linecheck, linecomments, pychecks
from sloplib.globmatch import matches_any_glob
from sloplib.markers import find_marker
from sloplib.pymodules import ModuleResolver
from sloplib.rulesettings import RuleSettings

FIXTURES = KIT_DIR / "tests" / "fixtures"
LAYERS = (
    {"name": "shared", "files": "app/shared/**", "may_import": []},
    {"name": "web", "files": "app/web/**", "may_import": ["shared"]},
    {"name": "store", "files": "app/store/**", "may_import": ["shared"]},
)
SUBPROCESS_ENTRY = {
    "id": "raw-subprocess", "match": "subprocess", "only_in": ["app/proc/**"],
    "use_instead": "run_command() in app/proc/run.py", "ticket": "TEST-7",
}
SYSTEM_ENTRY = {
    "id": "raw-system", "match": "os.system", "only_in": [], "use_instead": "run_command()", "ticket": "TEST-8",
}
SETTINGS = RuleSettings(
    ticket_prefixes=("TEST",),
    timers_allow=("app/scheduler/**",),
    timers_use_instead="retry_later() in app/scheduler",
    layers=LAYERS,
    unassigned_files="error",
    restricted_apis=(SUBPROCESS_ENTRY, SYSTEM_ENTRY),
)
WEB_FILE = "app/web/page.py"
REPO_FILES = ("app/shared/types.py", "app/store/db.py", "app/store/__init__.py", "app/web/nav.py", "app/loose.py",
              "app/proc/run.py", "app/scheduler/retry.py")


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class SharedFixtureTest(unittest.TestCase):

    def test_globs(self) -> None:
        for case in fixture("glob-cases.json")["cases"]:
            with self.subTest(case):
                self.assertEqual(matches_any_glob(case["path"], [case["glob"]]), case["matches"])

    def test_markers(self) -> None:
        for case in fixture("marker-cases.json")["cases"]:
            with self.subTest(case["text"]):
                self.assertEqual(find_marker(case["text"]), case["marker"])

    def test_layers_and_import_verdicts(self) -> None:
        cases = fixture("boundary-cases.json")
        layers = tuple(cases["layers"])
        for case in cases["layer_of"]:
            with self.subTest(case):
                found = boundaries.layer_of(case["path"], layers)
                self.assertEqual(found["name"] if found else None, case["layer"])
        for case in cases["import_verdicts"]:
            with self.subTest(case):
                target = None if case["target"] is None else boundaries.layer_of_import(case["target"], layers)
                verdict = boundaries.import_verdict(boundaries.layer_of(case["from"], layers), target)
                self.assertEqual(verdict, case["verdict"])

    def test_restricted_modules_and_only_in(self) -> None:
        cases = fixture("boundary-cases.json")
        entries = {entry["id"]: entry for entry in cases["restricted_apis"]}
        for case in cases["module_matches"]:
            with self.subTest(case):
                self.assertEqual(boundaries.module_matches(case["match"], case["source"]), case["matches"])
        for case in cases["allowed_here"]:
            with self.subTest(case):
                self.assertEqual(boundaries.is_allowed_here(entries[case["id"]], case["file"]), case["allowed"])


class CheckSourceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        root = Path(temporary.name)
        for name in REPO_FILES:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text("", encoding="utf-8")
        cls.resolver = ModuleResolver(root, ("app",))

    def found(self, source: str, path: str = WEB_FILE, settings: RuleSettings = SETTINGS) -> list[tuple[int, str]]:
        findings = pychecks.check_source(path, source, settings, self.resolver)
        return sorted((finding.line, finding.rule) for finding in findings if finding.rule != pychecks.NO_COMMENT)

    def assert_cases(self, cases: dict[str, list[tuple[int, str]]], path: str = WEB_FILE) -> None:
        for source, expected in cases.items():
            with self.subTest(source):
                self.assertEqual(self.found(source, path), expected)

    def test_slop001_markers_in_comments_and_docstrings_need_a_ticket(self) -> None:
        self.assert_cases({
            "# Parses the header.\nvalue = 1\n": [],
            "# TODO(TEST-12): remove after the migration\n": [],
            '"""Encodes as UTF-8."""\n': [],
            '"""Prune old transcripts, scratch files, and temporary outputs."""\n': [],
            "# switched off temporarily\n": [(1, "SLOP001")],
            'text = "TODO: this is data, not a comment"\n': [],
            "# TODO: handle UTF-8\n": [(1, "SLOP001")],
            "value = 1  # good enough for now\n": [(1, "SLOP001")],
            '"""Module.\n\nTODO: split this file.\n"""\n': [(1, "SLOP001")],
            'def run() -> None:\n    """A quick fix for the queue."""\n': [(2, "SLOP001")],
            'class Job:\n    """Stopgap job, see OTHER-5."""\n': [(2, "SLOP001")],
            "def broken(:\n    pass  # FIXME\n": [(2, "SLOP001")],
        })

    def test_slop006_every_comment_and_docstring_except_the_shebang(self) -> None:
        cases = {
            "#!/usr/bin/env python3\nvalue = 1\n": [],
            'text = "# data, not a comment"\n': [],
            "# Parses the header.\nvalue = 1\n": [1],
            "value = 1  # why\n": [1],
            '"""Module."""\n': [1],
            'def run() -> None:\n    """Run."""\n': [2],
        }
        for source, lines in cases.items():
            with self.subTest(source):
                findings = pychecks.check_source(WEB_FILE, source, SETTINGS, self.resolver)
                banned = [finding.line for finding in findings if finding.rule == pychecks.NO_COMMENT]
                self.assertEqual(banned, lines)

    def test_slop006_reads_comments_in_shell_yaml_and_dockerfiles_but_not_strings(self) -> None:
        cases = (
            ("a.sh", "#!/bin/sh\necho '# no' \"# no\" $# ${#list} a#b\n", []),
            ("a.sh", "true # why\n# why\n", [1, 2]),
            ("a.sh", "echo \"two\n# still a string\n\"\n# why\n", [4]),
            ("a.sh", "cat <<'END'\n# data\nEND\n# why\n", [4]),
            ("a.sh", "echo \\\"  # why\n", [1]),
            ("ci.yml", "name: Kevin's build # why\nrun: echo '# no'\n", [1]),
            ("ci.yml", "run: |\n  # why\n", [2]),
            ("a.sh", "[[ $l =~ ^(#|$) ]]\n", []),
            ("a.sh", 'x="$(grep -c "a # b" f)"\n# why\n', [2]),
            ("a.sh", "cat <<'END-DOC'\n# t\nEND-DOC\n# why\n", [4]),
            ("a.sh", "key=${line%% #*}\n# why\n", [2]),
            ("a.sh", "echo $((1 << n))\n# why\n", [2]),
            ("a.sh", "y=$'it\\'s'\n# why\n", [2]),
            ("ci.yml", "run: |\n  cat <<EOF\n  # Title\n  EOF\n  # why\nbody: |\n  # Title\n# why\n", [5, 8]),
            ("Dockerfile", "# syntax=docker/dockerfile:1\n# why\nFROM x\n", [2]),
        )
        for path, text, lines in cases:
            with self.subTest(text):
                self.assertEqual([line for line, _ in linecomments.comments(path, text)], lines)

    def test_slop002_every_suppression_comment_fails_even_with_reason_and_ticket(self) -> None:
        self.assert_cases({
            "# the noqa handling is described in the README\nvalue = 1\n": [],
            'text = "# noqa"\n': [],
            "import os  # noqa\n": [(1, "SLOP002")],
            "import os  # noqa: F401 -- re-exported for callers (TEST-3)\n": [(1, "SLOP002")],
            "value = call()  # type: ignore\n": [(1, "SLOP002")],
            "value = call()  # type: ignore[arg-type]  # stub is wrong (TEST-3)\n": [(1, "SLOP002")],
            "value = call()  # pyright: ignore[reportGeneralTypeIssues]\n": [(1, "SLOP002")],
            "# ruff: noqa: E501 -- generated file (TEST-3)\n": [(1, "SLOP002")],
            "# ruff: noqa\n": [(1, "SLOP002")],
            "# flake8: noqa\n": [(1, "SLOP002")],
            "import b  # isort: skip\n": [(1, "SLOP002")],
            "# mypy: ignore-errors\n": [(1, "SLOP002")],
            "value = 1  # explained  # NOQA:E501\n": [(1, "SLOP002")],
        })

    def test_slop003_timers_including_import_aliases(self) -> None:
        self.assert_cases({
            "import time\nstarted = time.monotonic()\n": [],
            "import asyncio\nasyncio.run(main())\n": [],
            "def sleep() -> None:\n    return None\n\n\nsleep()\n": [],
            "import time\ntime.sleep(1)\n": [(2, "SLOP003")],
            "import time as clock\nclock.sleep(1)\n": [(2, "SLOP003")],
            "from time import sleep as nap\nnap(1)\n": [(1, "SLOP003")],
            "from time import sleep\nsleep(1)\nsleep(2)\n": [(1, "SLOP003")],
            "from time import *\n": [(1, "SLOP003")],
            "import asyncio\nawait asyncio.sleep(0)\n": [(2, "SLOP003")],
            "import threading\nthreading.Timer(1, run).start()\n": [(2, "SLOP003")],
            "import signal\nsignal.alarm(5)\n": [(2, "SLOP003")],
            "import sched\n": [(1, "SLOP003")],
            "from sched import scheduler\n": [(1, "SLOP003")],
            "import time\npause = time.sleep\n": [(2, "SLOP003")],
            "import time\nwait(time)\n": [(2, "SLOP003")],
        })

    def test_slop003_is_allowed_under_timers_allow(self) -> None:
        self.assertEqual(self.found("import time\ntime.sleep(1)\n", "app/scheduler/retry.py",
                                    RuleSettings(timers_allow=("app/scheduler/**",))), [])

    def test_slop004_layers_follow_absolute_and_relative_imports(self) -> None:
        self.assert_cases({
            "from app.shared import types\n": [],
            "import app.shared.types\n": [],
            "from app.web import nav\nfrom . import nav\nfrom .nav import render\n": [],
            "import json\nfrom pathlib import Path\n": [],
            "from app.store import db\n": [(1, "SLOP004")],
            "import app.store.db\n": [(1, "SLOP004")],
            "from app import store\n": [(1, "SLOP004")],
            "from ..store import db\n": [(1, "SLOP004")],
            "from ..store.db import connect\n": [(1, "SLOP004")],
            "from shared import types\nfrom store import db\n": [(2, "SLOP004")],
            "def late() -> None:\n    from app.store import db\n": [(2, "SLOP004")],
            "from app import loose\n": [(1, "SLOP004")],
        })

    def test_slop004_files_in_no_layer(self) -> None:
        loose = "app/loose.py"
        relaxed = RuleSettings(layers=LAYERS, unassigned_files="off")
        self.assertEqual(self.found("value = 1\n", loose), [(1, "SLOP004")])
        self.assertEqual(self.found("value = 1\n", loose, relaxed), [])
        self.assertEqual(self.found("from app import loose\n", WEB_FILE, relaxed), [])
        self.assertEqual(self.found("from app.store import db\n", WEB_FILE, RuleSettings()), [])

    def test_slop005_restricted_modules_and_members(self) -> None:
        self.assert_cases({
            "import os\nhere = os.getcwd()\n": [],
            "from os import path\n": [],
            "import subprocess\nsubprocess.run(['ls'])\nsubprocess.run(['ls'])\n": [(1, "SLOP005")],
            "import subprocess as sp\n": [(1, "SLOP005")],
            "from subprocess import run\n": [(1, "SLOP005")],
            "import os\nos.system('ls')\n": [(2, "SLOP005")],
            "import os as operating\noperating.system('ls')\n": [(2, "SLOP005")],
            "from os import system as shell\n": [(1, "SLOP005")],
            "from os import *\n": [(1, "SLOP005")],
            "import os\nrun = os.system\n": [(2, "SLOP005")],
            "import os\nhandle(os)\n": [(2, "SLOP005")],
            "import importlib\nloaded = importlib.import_module(name)\n": [(2, "SLOP005")],
            "from importlib import import_module\n": [(1, "SLOP005")],
            "loaded = __import__('subprocess')\n": [(1, "SLOP005")],
        })

    def test_slop005_is_allowed_under_only_in_and_quiet_without_entries(self) -> None:
        only_subprocess = RuleSettings(restricted_apis=(SUBPROCESS_ENTRY,))
        self.assertEqual(self.found("import subprocess\n", "app/proc/run.py", only_subprocess), [])
        self.assertEqual(self.found("loaded = __import__(name)\n", "app/proc/run.py", only_subprocess), [])
        self.assertEqual(self.found("import subprocess\nloaded = __import__(name)\n", WEB_FILE, RuleSettings()), [])

    def test_messages_name_the_replacement(self) -> None:
        timer = pychecks.check_source(WEB_FILE, "import time\ntime.sleep(1)\n", SETTINGS, self.resolver)
        restricted = pychecks.check_source("app/shared/types.py", "import subprocess\n", SETTINGS, self.resolver)
        self.assertIn("retry_later() in app/scheduler", timer[0].message)
        self.assertIn("run_command() in app/proc/run.py", restricted[0].message)
        self.assertIn("TEST-7", restricted[0].message)


class LineCheckTest(unittest.TestCase):
    def test_which_files_get_the_line_check(self) -> None:
        cases = {"scripts/deploy.sh": True, ".github/workflows/ci.yml": True, "compose.yaml": True,
                 "Dockerfile": True, "docker/Dockerfile.worker": True, "api.dockerfile": True,
                 "README.md": False, "src/main.py": False, "notes.txt": False}
        for path, expected in cases.items():
            with self.subTest(path):
                self.assertEqual(linecheck.is_line_checked(path), expected)

    def test_markers_in_hash_comments_need_a_ticket(self) -> None:
        text = (
            "#!/bin/bash\n"
            "# TODO: pin the version\n"
            "run --flag  # workaround for the proxy (TEST-4)\n"
            'echo "TODO#later"\n'
            "url=http://host/#temporary\n"
            "sleep 1 # for now\n"
        )
        self.assertEqual(linecheck.unticketed_markers(text, ("TEST",)), [(2, "TODO"), (6, "for now")])


class StdlibOnlyTest(unittest.TestCase):
    def test_the_runner_imports_only_the_standard_library_and_itself(self) -> None:
        entries = [KIT_DIR / name for name in ("slop.py", "slop_cli.py", "sync.py")]
        sources = [*entries, *sorted((KIT_DIR / "sloplib").glob("*.py"))]
        allowed = set(sys.stdlib_module_names) | {"sloplib"}
        for source in sources:
            imported = set()
            for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    imported.add((node.module or "").split(".")[0])
            with self.subTest(source.name):
                self.assertEqual(imported - allowed, set())


class RunnerTest(FixtureRepoCase):
    def test_check_reports_slop_findings_in_python_and_shell_files_and_records_the_rules(self) -> None:
        self.write("py/wait.py", "import time\n\ntime.sleep(1)  # noqa\n")
        self.write("deploy.sh", "#!/bin/sh\n# TODO: pin the image\n")
        self.write("tools/slopkit/extra.sh", "# TODO: the vendored kit is not checked\n")
        checked = self.slop("check")
        self.assertEqual(checked.returncode, 1)
        for expected in ("py/wait.py:3 SLOP002", "py/wait.py:3 SLOP003", "deploy.sh:2 SLOP001"):
            self.assertIn(expected, checked.stdout)
        self.assertNotIn("extra.sh", checked.stdout)
        self.assertIn("DO INSTEAD: Delete the comment and fix the code it was hiding.", checked.stdout)
        self.assertTrue((self.repo / "tools/slopkit/ruff.toml").is_file())
        (self.repo / "tools/slopkit/extra.sh").unlink()
        self.assertEqual(self.slop("baseline", "--init").returncode, 0)
        self.assertLessEqual({"SLOP001", "SLOP002", "SLOP003", "SLOP004", "SLOP005", "SLOP006"}, set(self.baseline()["rules"]))
        self.assertEqual(self.slop("check").returncode, 0)


if __name__ == "__main__":
    unittest.main()
