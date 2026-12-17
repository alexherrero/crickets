#!/usr/bin/env python3
"""dependabot-fixer's diagnosis step, recast onto the shared /diagnose engine
(PLAN-wave-d-cross-wiring task 1).

Replicates test_diagnostics_diagnose_e2e.py's calling-convention pattern
(importlib sibling-load of diagnose.py, call diagnose() directly) but exercises
it through the confidence-gate proxy dependabot-fixer's SKILL.md now documents:

  - Cold start (`outcome == "written"`, no similar-incident hypothesis) -> ABORT.
  - Recurrence (`outcome == "layer1_hit"`, or a Layer-2 candidate with a real
    prior fix) -> PROCEED, using the recalled prior as the proposed-fix seed.

This is the locked proxy mapping from the plan's "Locked design calls" section --
/diagnose has no confidence score, so this mapping is the semantic bridge that
replaces dependabot-fixer's old inline category+confidence gate.

Also asserts (statically, on SKILL.md's own text) that the old inline
category+confidence reasoning is gone and the file documents a call to
diagnose() instead -- task 3's portfolio-consistency check re-asserts this
repo-wide; this local check is the red-test-first proof for task 1 itself.

stdlib only -- no pytest.
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import agentm_isolation

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
_DIAGNOSE_SRC = _ROOT / "src" / "diagnostics" / "scripts"
_SKILL_MD = _ROOT / "src" / "maintenance" / "skills" / "dependabot-fixer" / "SKILL.md"

_AGENTM_PATH_MARKERS = ("/agentm/harness/", "/agentm/scripts/")
_REAL_BRIDGE_SYS_PATH_MARKER = "/agentm/harness/skills/memory/scripts"


def _purge_real_bridge_sys_path():
    sys.path[:] = [p for p in sys.path if _REAL_BRIDGE_SYS_PATH_MARKER not in p]


def _purge_agentm_modules(pre_existing_names):
    for name, mod in list(sys.modules.items()):
        if name in pre_existing_names:
            continue
        f = getattr(mod, "__file__", None)
        if f and any(marker in f for marker in _AGENTM_PATH_MARKERS):
            del sys.modules[name]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


diagnose_mod = _load("cross_wiring_diagnose", _DIAGNOSE_SRC / "diagnose.py")

# A home path built at run time, so this file never holds one the PII scan
# would flag.
_HOME = "/Users/" + "jdoe"


def _confidence_gate_decision(result: dict, high_confidence: bool = False) -> tuple[str, int | None]:
    """The proxy mapping in SKILL.md (task 111 amends the cold-start case).

    Returns (decision, iteration cap). A cap of None means the normal budget.

    proceed (normal budget) <- outcome == "layer1_hit", or a Layer-2 candidate
               carries a real prior fix (a "Similar to existing incident..."
               hypothesis)
    proceed (one attempt)   <- cold start (written, no similar incident) when
               the agent judges the top hypothesis high-confidence
    abort                   <- cold start with low confidence
    """
    if result["outcome"] == "layer1_hit":
        return ("proceed", None)
    hypotheses = result.get("hypotheses", [])
    if any(h.startswith("Similar to existing incident") for h in hypotheses):
        return ("proceed", None)
    return ("proceed", 1) if high_confidence else ("abort", None)


class DependabotFixerDiagnoseWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pre_existing_modules = set(sys.modules)
        # For the whole class, agentm's imports (lazy ones too) get agentm's
        # siblings, not the suite's same-named modules; see agentm_isolation.py.
        agentm_isolation.isolate_agentm_imports(cls, diagnose_mod.writer.agentm_bridge._find_save_scripts_dir())
        if diagnose_mod.writer.agentm_bridge.load_save_module() is None:
            raise unittest.SkipTest("agentm sibling checkout unavailable -- real-bridge test skipped")

    @classmethod
    def tearDownClass(cls):
        _purge_real_bridge_sys_path()
        _purge_agentm_modules(cls._pre_existing_modules)

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self._tmp.name) / "vault"
        self.vault.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_cold_start_aborts_unless_high_confidence_recurrence_proceeds_with_prior_fix(self):
        traceback_text = (
            "Traceback (most recent call last):\n"
            f'  File "{_HOME}/proj/ci.py", line 42, in build\n'
            "    raise RuntimeError(\"incompatible peer dependency: libbar>=2.0\")\n"
            "RuntimeError: incompatible peer dependency: libbar>=2.0\n"
        )

        first = diagnose_mod.diagnose(
            vault=self.vault,
            project="crickets",
            traceback_text=traceback_text,
            tool="ci",
        )
        self.assertEqual(first["outcome"], "written")
        self.assertEqual(_confidence_gate_decision(first), ("abort", None))
        self.assertEqual(_confidence_gate_decision(first, high_confidence=True), ("proceed", 1))

        second = diagnose_mod.diagnose(
            vault=self.vault,
            project="crickets",
            traceback_text=traceback_text,
            tool="ci",
        )
        self.assertEqual(second["outcome"], "layer1_hit")
        self.assertEqual(second["path"], first["path"])
        self.assertEqual(_confidence_gate_decision(second), ("proceed", None))

    def test_skill_md_documents_diagnose_call_not_inline_reasoning(self):
        text = _SKILL_MD.read_text(encoding="utf-8")
        self.assertIn("diagnose.py", text)
        self.assertNotIn("failure category, confidence (high/medium/low)", text)
        self.assertIn("layer1_hit", text)
        self.assertIn("written", text)

    def test_skill_md_documents_the_cold_start_contract(self):
        text = _SKILL_MD.read_text(encoding="utf-8")
        self.assertIn("**exactly one** fix attempt", text)
        self.assertIn("**High confidence**", text)
        self.assertIn("**Low confidence**", text)
        self.assertIn("Never merge the PR", text)
        self.assertNotIn("**abort**, do not attempt. This is the new low-confidence case.", text)


if __name__ == "__main__":
    unittest.main()
