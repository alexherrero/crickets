#!/usr/bin/env python3
"""Tests for the session-start advisor line.

The hook says that a stronger advisor model is available when the project's
`.harness/project.json` sets `advisorModel`, and says nothing otherwise. It no
longer compares the session's model with a plan's tier hint: `/plan` stopped
writing that hint in task 104, so the comparison had nothing to read.

stdlib only — no pytest.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
_PLUGIN = _ROOT / "src" / "development-lifecycle"
_SCRIPTS = _PLUGIN / "scripts"
_HOOK = _PLUGIN / "hooks" / "harness-context-session-start" / "harness-context-session-start"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


ssn = _load("session_start_nudge")

# A plan as /plan wrote them before task 104, with a hint that differs from the
# session's model: the case the old comparison spoke up on.
_PLAN_WITH_HINT = """\
# Plan: fixture

### 1. Next up
- **Tier hint (auto, only present when Work-type is set):** T1-Execute · opusplan · medium
- **Status:** [ ]
"""


class TestAdvisorLine(unittest.TestCase):
    def test_line_names_the_configured_advisor(self):
        line = ssn.session_start_nudge("opus")
        self.assertIn("Advisor available: opus", line)
        self.assertIn("never auto-switches", line)

    def test_silent_when_no_advisor_is_configured(self):
        self.assertEqual(ssn.session_start_nudge(None), "")
        self.assertEqual(ssn.session_start_nudge(), "")


class _RealHook:
    """Runs the shipped hook over a project that has an old hinted plan."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="advisor-line-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.harness = self.tmp / "project" / ".harness"
        self.harness.mkdir(parents=True)
        (self.harness / "PLAN.md").write_text(_PLAN_WITH_HINT, encoding="utf-8")
        (self.harness / "progress.md").write_text("started\n", encoding="utf-8")

    def run_hook(self) -> str:
        cwd = self.harness.parent
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(_PLUGIN), "HOME": str(self.tmp),
               "USERPROFILE": str(self.tmp), "AGENTM_STATE_DIR": str(self.tmp / "state")}
        payload = json.dumps({"cwd": str(cwd), "model": {"id": "claude-sonnet-5-6"}})
        r = subprocess.run(self.command, input=payload, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=cwd, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PLAN.md", r.stdout, "the hook found no plan, so silence would prove nothing")
        self.assertNotIn("tier-hinted", r.stdout)
        return r.stdout

    def test_says_the_advisor_when_the_project_sets_one(self):
        (self.harness / "project.json").write_text('{"advisorModel": "opus"}', encoding="utf-8")
        out = self.run_hook()
        self.assertEqual(out.count("[development-lifecycle] Advisor available: opus"), 1, out)

    def test_says_nothing_about_models_when_it_does_not(self):
        out = self.run_hook()
        self.assertNotIn("Advisor available", out)


class TestSessionStartLabel(unittest.TestCase):
    """Both twins print the plugin's name on each of the four lines that had
    the old label. Read from the source, so it holds where pwsh is missing."""

    def test_both_twins_label_every_line(self):
        for suffix, nudge in ((".sh", "$NUDGE"), (".ps1", "Advisor available")):
            with self.subTest(suffix=suffix):
                text = Path(str(_HOOK) + suffix).read_text(encoding="utf-8")
                self.assertNotIn("[developer-workflows]", text)
                for line in ("This project uses the phase-gated loop", "Governing designs (launched)",
                             "Living designs (vault)", nudge):
                    self.assertIn("[development-lifecycle] " + line, text)
                self.assertEqual(text.count("[development-lifecycle] "), 4)


@unittest.skipIf(sys.platform == "win32" or not shutil.which("bash"), "needs bash")
class TestBashHook(_RealHook, unittest.TestCase):
    command = ["bash", str(_HOOK) + ".sh"]


@unittest.skipUnless(shutil.which("pwsh"), "needs pwsh")
class TestPowerShellHook(_RealHook, unittest.TestCase):
    command = ["pwsh", "-NoProfile", "-File", str(_HOOK) + ".ps1"]


if __name__ == "__main__":
    unittest.main()
