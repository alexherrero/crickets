#!/usr/bin/env python3
"""Tests for src/development-lifecycle/scripts/review_mode.py: plan frontmatter beats project.json
beats the per-step default; a bad value never raises and never wins. stdlib only."""
from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parent.parent / "src" / "development-lifecycle" / "scripts" / "review_mode.py"
_spec = importlib.util.spec_from_file_location("review_mode", _SCRIPT)
rm = importlib.util.module_from_spec(_spec)
sys.modules["review_mode"] = rm
_spec.loader.exec_module(rm)


class ReviewModeTests(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.root = Path(self._d.name)
        (self.root / ".harness").mkdir()
        self.plan = self.root / "plan.md"

    def tearDown(self):
        self._d.cleanup()

    def project(self, mode):
        (self.root / ".harness" / "project.json").write_text(json.dumps({"review": {"mode": mode}}))

    def test_default_is_per_step(self):
        self.assertEqual(rm.read_mode(str(self.plan), str(self.root)), "per-step")

    def test_project_json_sets_the_default(self):
        self.project("per-plan")
        self.assertEqual(rm.read_mode(str(self.plan), str(self.root)), "per-plan")

    def test_plan_frontmatter_beats_project_json(self):
        self.project("per-plan")
        self.plan.write_text("---\nparent_design_doc: x.md\nreview: per-step\n---\n# Plan\n")
        self.assertEqual(rm.read_mode(str(self.plan), str(self.root)), "per-step")
        self.project("per-step")
        self.plan.write_text("---\nreview: \"per-plan\"\n---\n# Plan\n")
        self.assertEqual(rm.read_mode(str(self.plan), str(self.root)), "per-plan")

    def test_a_review_line_in_the_body_is_not_frontmatter(self):
        self.plan.write_text("# Plan\nreview: per-plan\n")
        self.assertEqual(rm.read_mode(str(self.plan), str(self.root)), "per-step")

    def test_a_bad_value_falls_through_and_says_so(self):
        self.project("per-plan")
        self.plan.write_text("---\nreview: sometimes\n---\n")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(rm.read_mode(str(self.plan), str(self.root)), "per-plan")
        self.assertIn("ignoring review 'sometimes'", err.getvalue())

    def test_broken_json_and_missing_files_never_raise(self):
        (self.root / ".harness" / "project.json").write_text("{nope")
        self.assertEqual(rm.read_mode("/no/such/plan.md", str(self.root)), "per-step")
        self.assertEqual(rm.read_mode(None, "/no/such/root"), "per-step")

    def test_cli_prints_the_mode(self):
        self.project("per-plan")
        out = io.StringIO()
        from contextlib import redirect_stdout
        with redirect_stdout(out):
            self.assertEqual(rm.main(["read", "--plan", str(self.plan), "--project-root", str(self.root)]), 0)
        self.assertEqual(out.getvalue().strip(), "per-plan")


if __name__ == "__main__":
    unittest.main()
