#!/usr/bin/env python3
"""Structural spec for the developer-workflows phase-aware model routing (Part D task 1).

Locks the load-bearing facts:

  * The `worker` role agent def carries the correct `model:` frontmatter field
    (T1 executor; opusplan plan→execute split). Crickets plan 105 retired the
    other two role agents.
  * All seven commands contain a one-line routing nudge
    stating the recommended model (not just any mention of a model name):
    - work, bugfix     → opusplan nudge (named explicitly, not a flat Opus pin)
    - plan, design, spec → Opus nudge, by family name with no version
    - developer-workflow, creative-workflow → Sonnet nudge, the same way

`generate.py check` separately proves `dist/` mirrors the source.

(PLAN-efficiency-automation task 3, 2026-07-04: bumped from claude-sonnet-4-6 /
bare claude-opus-4-8 — the already-fired roster drift the token-audit design's
amendment named. This test previously encoded that stale policy as the
expected contract; the values below now match the fixed roster, not a
weakened assertion.)
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
_AGENTS = _ROOT / "src" / "development-lifecycle" / "agents"
_COMMANDS = _ROOT / "src" / "development-lifecycle" / "commands"
# design.md re-homed to the design plugin (PLAN-wave-a-renames-2 task 4) —
# every other command in _COMMAND_ROUTING still lives under development-lifecycle.
_DESIGN_COMMANDS = _ROOT / "src" / "design" / "commands"

sys.path.insert(0, str(_HERE))
from src_model import read_frontmatter  # noqa: E402

_ROUTING_NUDGE_MARKER = "**Recommended model"

# Plan 105 step 7: agent frontmatter pins the alias, not a dated id.
_AGENT_ROUTING = {
    "worker": "sonnet",
    "evaluator": "sonnet",
}

_COMMAND_ROUTING = {
    "work": "opusplan",
    "bugfix": "opusplan",
    # Planning phases route to Opus (audit D6, task 112; was sonnet).
    "plan": "Opus",
    "design": "Opus",
    "spec": "Opus",
    # The making in both loops is Sonnet's.
    "developer-workflow": "Sonnet",
    "creative-workflow": "Sonnet",
}


class TestAgentModelFrontmatter(unittest.TestCase):
    """Each role agent def declares the correct model: field."""

    def _fm(self, name: str) -> dict:
        return read_frontmatter(_AGENTS / f"{name}.md") or {}

    def test_worker_model_is_sonnet(self):
        fm = self._fm("worker")
        self.assertEqual(
            fm.get("model"), "sonnet",
            "worker.md: expected model: sonnet (T1 executor; opusplan plan→execute split)",
        )

    def test_all_routing_models_match_policy(self):
        for name, expected in _AGENT_ROUTING.items():
            with self.subTest(agent=name):
                fm = self._fm(name)
                self.assertEqual(
                    fm.get("model"), expected,
                    f"{name}.md: expected model: {expected}",
                )


class TestCommandRoutingNudge(unittest.TestCase):
    """Each command prompt contains a routing nudge line naming the correct model."""

    def _text(self, name: str) -> str:
        base = _DESIGN_COMMANDS if name == "design" else _COMMANDS
        return (base / f"{name}.md").read_text(encoding="utf-8")

    def _assert_nudge(self, name: str, expected_model: str) -> None:
        lines = [ln for ln in self._text(name).splitlines() if _ROUTING_NUDGE_MARKER in ln]
        self.assertEqual(len(lines), 1, f"{name}.md: expected one line with '{_ROUTING_NUDGE_MARKER}'")
        self.assertIn(
            expected_model, lines[0],
            f"{name}.md: the recommended-model line does not name {expected_model!r}",
        )
        if expected_model != "opusplan":
            other = {"Opus": "Sonnet", "Sonnet": "Opus"}[expected_model]
            self.assertNotIn(other, lines[0], f"{name}.md: the line names {other} too")

    def test_work_nudge_is_opus(self):
        self._assert_nudge("work", "opusplan")

    def test_bugfix_nudge_is_opus(self):
        self._assert_nudge("bugfix", "opusplan")

    # Contract changed on purpose (audit D6, task 112): planning phases recommend Opus.
    def test_plan_nudge_is_opus(self):
        self._assert_nudge("plan", "Opus")

    def test_design_nudge_is_opus(self):
        self._assert_nudge("design", "Opus")

    def test_spec_nudge_is_opus(self):
        self._assert_nudge("spec", "Opus")

    def test_all_command_nudges_match_policy(self):
        for name, expected in _COMMAND_ROUTING.items():
            with self.subTest(command=name):
                self._assert_nudge(name, expected)


if __name__ == "__main__":
    unittest.main()
