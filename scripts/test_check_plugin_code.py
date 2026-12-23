#!/usr/bin/env python3
"""Tests for scripts/check-plugin-code.py. A stand-in answers for the `claude`
CLI, so these run everywhere; CI runs the check itself with the real one."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_HERE = Path(__file__).resolve().parent

try:
    import yaml  # noqa: F401
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False


def _load():
    spec = importlib.util.spec_from_file_location("check_plugin_code", _HERE / "check-plugin-code.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


check = _load()
FIXTURES = check.SOURCES[0]


class Claude:
    """Answers `claude plugin validate|test` and notes what each one saw."""

    def __init__(self, failing: str = ""):
        self.failing = failing
        self.calls: list[tuple[str, list[str]]] = []

    def __call__(self, args, scratch):
        plugin = Path(args[1])
        self.calls.append((args[0], sorted(p.name for p in plugin.rglob("*.test.ts*"))))
        return (1, "the reason") if args[0] == self.failing else (0, "fine")


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestCheckPluginCode(unittest.TestCase):
    def test_validates_the_plugin_as_built_then_adds_its_tests(self):
        claude = Claude()
        self.assertEqual(check.check_source(FIXTURES, claude), (["sample"], []))
        self.assertEqual(claude.calls, [("validate", []), ("test", ["register.test.ts"])])

    def test_a_failure_is_reported_with_its_output(self):
        for step in ("validate", "test"):
            with self.subTest(step):
                checked, problems = check.check_source(FIXTURES, Claude(failing=step))
                self.assertEqual(checked, ["sample"])
                self.assertEqual(len(problems), 1)
                self.assertIn(f"claude plugin {step} failed\nthe reason", problems[0])

    def test_code_without_tests_is_a_problem(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            shutil.copytree(FIXTURES, src, ignore=shutil.ignore_patterns("*.test.ts"))
            _, problems = check.check_source(src, Claude())
        self.assertEqual(problems, ["sample: hook 'code' has code and no tests"])

    def test_a_missing_cli_skips_unless_required(self):
        with mock.patch.object(check.shutil, "which", return_value=None):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(check.main([]), 0)
                self.assertEqual(check.main(["--require-cli"]), 1)
        self.assertIn("skipped", out.getvalue())


if __name__ == "__main__":
    unittest.main()
