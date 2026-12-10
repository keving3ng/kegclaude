"""The kit's ruff.toml under the real ruff: code it must accept, and code it must still report."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from enabled_rules import VERSIONS, ruff_repo
from fixture_repo import KIT_DIR

sys.path.insert(0, str(KIT_DIR))

from sloplib import ruff_tool

HTTP_HANDLER = '''"""A handler."""

from http.server import BaseHTTPRequestHandler


class Handler(BaseHTTPRequestHandler):
    """http.server finds a method by the name do_<HTTP METHOD>."""

    def handle_request(self) -> None:
        self.send_response(204)

    do_GET = do_POST = handle_request
'''
TYPOGRAPHY = '''"""Priorities run P0–P3."""

RANGE = "P0–P3"
'''
LOG_WITHOUT_TRACEBACK = '''"""Logging."""

import logging

LOG = logging.getLogger(__name__)


def read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError as error:
        LOG.error("could not read a file: %s", type(error).__name__)
        raise
'''
MIXED_CASE_ATTRIBUTE = '''"""A class."""


class Row:
    """A row."""

    rowCount = 0
'''
BARE_EXCEPT = '''"""Reading."""


def read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except:
        return ""
'''
CASES = {
    "http_handler.py": (HTTP_HANDLER, set()),
    "typography.py": (TYPOGRAPHY, set()),
    "log_without_traceback.py": (LOG_WITHOUT_TRACEBACK, set()),
    "mixed_case_attribute.py": (MIXED_CASE_ATTRIBUTE, {"N815"}),
    "bare_except.py": (BARE_EXCEPT, {"E722"}),
}


class RuffConfigVerdictTest(unittest.TestCase):
    def test_each_file_reports_exactly_its_rules(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            repo = ruff_repo(Path(temporary).resolve())
            for name, (source, _) in CASES.items():
                (repo / "pkg" / name).write_text(source, encoding="utf-8")
            findings = ruff_tool.lint(repo, ("pkg",), VERSIONS)
        reported = {name: {finding.rule for finding in findings if finding.path == f"pkg/{name}"} for name in CASES}
        self.assertEqual(reported, {name: rules for name, (_, rules) in CASES.items()})


if __name__ == "__main__":
    unittest.main()
