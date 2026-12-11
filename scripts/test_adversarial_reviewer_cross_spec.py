#!/usr/bin/env python3
"""adversarial-reviewer-cross falls back to a self-review it can actually run.

Its tools are Read, Glob, Grep and Bash: no tool dispatches a sub-agent, so a
fallback that says "dispatch the in-process adversarial-reviewer" could never run
(audit finding U8, plan 223). The fallback is a self-review under the
adversarial-reviewer contract.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_AGENT = _HERE.parent / "src" / "code-review" / "agents" / "adversarial-reviewer-cross.md"
sys.path.insert(0, str(_HERE))
from src_model import read_frontmatter  # noqa: E402


class TestCrossReviewerFallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _AGENT.read_text(encoding="utf-8")
        cls.fm = read_frontmatter(_AGENT) or {}

    def test_the_agent_has_no_tool_to_dispatch_a_sub_agent(self):
        tools = {t.strip() for t in str(self.fm.get("tools", "")).split(",")}
        self.assertFalse(tools & {"Agent", "Task"}, tools)

    def test_the_fallback_is_a_self_review_not_a_dispatch(self):
        self.assertNotIn("dispatch the in-process", self.text)
        self.assertNotIn("Then fall back to the in-process reviewer", self.text)
        self.assertIn("## Self-review fallback", self.text)
        self.assertIn("`adversarial-reviewer` contract", self.text)

    def test_a_sign_in_is_still_never_a_fallback(self):
        self.assertIn("**Do not fall back.**", self.text)


if __name__ == "__main__":
    unittest.main()
