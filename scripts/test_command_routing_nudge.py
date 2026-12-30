#!/usr/bin/env python3
"""Tests for the recommended-model line in the phase commands.

Command frontmatter cannot change the model of a turn, so each command says in
prose which model to use (`> **Recommended model...:**`). These tests take the
expected model from `classify_work_type` + `routing_table.py` and check that
the line names its family. The line carries no version, so a model release does
not touch the command files.

stdlib only — no pytest.
"""
from __future__ import annotations

import importlib.util
import re
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
_COMMANDS = _ROOT / "src" / "development-lifecycle" / "commands"
# design.md re-homed to the design plugin (PLAN-wave-a-renames-2 task 4).
_DESIGN_COMMANDS = _ROOT / "src" / "design" / "commands"
_TA_SCRIPTS = _ROOT / "src" / "tokens" / "scripts"

_ROUTING_NUDGE_MARKER = "Recommended model for this phase:"
_VERSIONED_MODEL = re.compile(r"(opus|sonnet)-5-[0-9]|(Opus|Sonnet) 5\.[0-9]")


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, _TA_SCRIPTS / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


cwt = _load("classify_work_type")

# command name -> what classify_work_type resolves it to; the test asserts
# the nudge text contains THAT resolution, not a value typed here twice.
# /review is retired (plan 104 step 1), so it carries no nudge to check.
_PHASE_COMMANDS = ("plan", "design", "spec", "work", "bugfix")


class TestCommandRoutingNudgeMatchesTable(unittest.TestCase):
    def _nudge_text(self, command: str) -> str:
        # design lives in the design plugin; /spec moved back to
        # development-lifecycle with the developer-workflow/creative-workflow loop (plan 103),
        # and /interview-me is gone (/spec asks its own five questions).
        base = _DESIGN_COMMANDS if command == "design" else _COMMANDS
        return (base / f"{command}.md").read_text(encoding="utf-8")

    def test_every_phase_command_has_a_classifiable_work_type(self):
        for command in _PHASE_COMMANDS:
            result = cwt.classify_work_type(role_name=command)
            self.assertEqual(
                result.tier_source, cwt.TIER_SOURCE_ROLE_MATCH,
                f"{command}: expected a table row, got {result.tier_source}",
            )

    def _families(self, command: str) -> tuple:
        """The families the command's own table row resolves to, as the line spells them."""
        model_id = cwt.classify_work_type(role_name=command).model_id
        return tuple(m.split("-")[1].capitalize() for m in cwt.routing_table.concrete_model_ids(model_id))

    def test_nudge_names_the_resolved_family_and_no_other(self):
        for command in _PHASE_COMMANDS:
            with self.subTest(command=command):
                lines = [ln for ln in self._nudge_text(command).splitlines() if _ROUTING_NUDGE_MARKER in ln]
                self.assertEqual(len(lines), 1, f"{command}.md: expected one recommended-model line")
                named = {f for f in ("Opus", "Sonnet", "Haiku", "Fable") if f in lines[0]}
                self.assertEqual(named, set(self._families(command)))

    def test_work_and_bugfix_resolve_to_opusplan(self):
        for command in ("work", "bugfix"):
            self.assertEqual(cwt.classify_work_type(role_name=command).model_id, "opusplan")
            self.assertIn("`opusplan`", self._nudge_text(command))

    # Contract changed on purpose (audit D6, task 112): the planning phases resolve to Opus.
    def test_planning_commands_resolve_to_opus(self):
        for command in ("plan", "design", "spec"):
            self.assertEqual(self._families(command), ("Opus",))

    def test_review_still_resolves_to_sonnet(self):
        self.assertEqual(self._families("review"), ("Sonnet",))

    def test_no_command_file_names_a_model_version(self):
        # Antigravity ships the commands as skills, so its skills are searched too.
        files = [f for pattern in ("src/*/commands/*.md", "dist/*/plugins/*/commands/*.md",
                                   "dist/*/plugins/*/skills/**/*") for f in _ROOT.glob(pattern) if f.is_file()]
        self.assertGreater(len(files), 20)
        hits = [str(f.relative_to(_ROOT)) for f in files
                if _VERSIONED_MODEL.search(f.read_text(encoding="utf-8", errors="ignore"))]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
