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
        self.calls.append((args[0], sorted(p.name for p in plugin.rglob("*") if ".test." in p.name)))
        return (1, "the reason") if args[0] == self.failing else (0, "fine")


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestCheckPluginCode(unittest.TestCase):
    def test_validates_the_plugin_as_built_then_adds_its_tests(self):
        claude = Claude()
        self.assertEqual(check.check_source(FIXTURES, claude), (["sample"], []))
        self.assertEqual(claude.calls, [("validate", []), ("test", ["register.test.ts"])])

    def test_a_failure_is_reported_with_its_output(self):
        for step, ran in (("validate", ["validate"]), ("test", ["validate", "test"])):
            with self.subTest(step):
                claude = Claude(failing=step)
                checked, problems = check.check_source(FIXTURES, claude)
                self.assertEqual(checked, ["sample"])
                self.assertEqual([name for name, _ in claude.calls], ran)
                self.assertEqual(len(problems), 1)
                self.assertIn(f"claude plugin {step} failed\nthe reason", problems[0])

    def test_code_without_tests_is_a_problem(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            shutil.copytree(FIXTURES, src, ignore=shutil.ignore_patterns("*.test.ts"))
            claude = Claude()
            _, problems = check.check_source(src, claude)
        self.assertEqual(problems, ["sample: hook 'code' has code and no tests"])
        self.assertEqual(claude.calls, [])

    def test_only_the_hooks_test_files_are_added(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            shutil.copytree(FIXTURES, src)
            code = src / "sample" / "hooks" / "code"
            (code / "panel.test.tsx").write_text("export {}\n", encoding="utf-8")
            (code / "old.test.ts.bak").write_text("stale\n", encoding="utf-8")
            (code / "folder.test.ts").mkdir()
            (code / "parts").mkdir()
            (code / "parts" / "part.test.ts").write_text("export {}\n", encoding="utf-8")
            (code / ".harness").mkdir()
            (code / ".harness" / "scratch.test.ts").write_text("export {}\n", encoding="utf-8")
            claude = Claude()
            _, problems = check.check_source(src, claude)
        self.assertEqual(problems, [])
        (_, built), (_, tested) = claude.calls
        self.assertEqual(tested, sorted([*built, "panel.test.tsx", "part.test.ts", "register.test.ts"]))

    def _main(self, args, cli="/bin/claude", check_source=None):
        out = io.StringIO()
        with mock.patch.object(check.shutil, "which", return_value=cli), \
             mock.patch.object(check, "check_source", check_source), contextlib.redirect_stdout(out):
            return check.main(args), out.getvalue()

    def test_a_missing_cli_skips_unless_required(self):
        for args, code, said in (([], 0, "skipped"), (["--require-cli"], 1, "needed here")):
            with self.subTest(args):
                got, out = self._main(args, cli=None)
                self.assertEqual(got, code)
                self.assertIn(said, out)

    def test_main_reports_what_it_found(self):
        for found, code, said in ((["sample"], []), 0, "2 plugin(s) validated and tested"), \
                                 ((["sample"], ["sample: broken"]), 1, "sample: broken"), \
                                 (([], []), 1, "found no plugin with code"):
            with self.subTest(said):
                got, out = self._main([], check_source=lambda src, run, found=found: found)
                self.assertEqual(got, code)
                self.assertIn(said, out)

    def test_claude_runs_in_a_fixed_zone_and_a_scratch_config(self):
        done = mock.Mock(returncode=3, stdout="out ", stderr="err")
        with mock.patch.object(check.subprocess, "run", return_value=done) as run:
            self.assertEqual(check.run_claude("/bin/claude", ["test", "x"], Path("scratch")), (3, "out err"))
        self.assertEqual(run.call_args.args[0], ["/bin/claude", "plugin", "test", "x"])
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["TZ"], check.TIME_ZONE)
        self.assertEqual(env["CLAUDE_CONFIG_DIR"], str(Path("scratch") / "config"))


if __name__ == "__main__":
    unittest.main()
