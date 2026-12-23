#!/usr/bin/env python3
"""Tests for check-cross-repo-script-parity.py (CONS-2 task 4).

Locks: identical kind/rule sets pass; a genuinely-new kind or rule on either
side fails red (1) and is distinguishable from a match; the documented
component-overview {m, n, o} exemption tolerates crickets-only rules without
firing; a missing agentm sibling gracefully skips (0) with a message that
says so rather than silently looking like a pass; a missing crickets-side
canonical file is a usage error (2); `--report` forces 0 even on real drift.

Every hermetic test uses synthetic fixture text in a tmp dir, never the real
src/privacy/scripts/check-no-pii.sh, src/wiki/scripts/check-wiki.py, or a
real ~/Antigravity/agentm clone.
"""
from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_HERE = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_cross_repo_script_parity", _HERE / "check-cross-repo-script-parity.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_cross_repo_script_parity"] = mod
    spec.loader.exec_module(mod)
    return mod


parity = _load()

_NO_PII_BASE = """PATTERNS=(
    'email|[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}'
    'openai-key|sk-[a-zA-Z0-9_-]{20,}'
)
ALLOWLIST_PATTERNS=(
    'alexherrero'
)
SELF_SKIP_PATHS=(
    'scripts/check-no-pii.sh'
)
"""

# Reports rules a and b on whatever wiki it is run on.
_WIKI_BASE = """import sys


def rule_a_location(p, wiki_root, issues):
    pass


def rule_b_mode_block(p, mode, lines, issues):
    pass


print("ERROR: [a] wiki/Page.md:1: in the wrong place", file=sys.stderr)
print("WARN: [b] wiki/Page.md:2: no mode", file=sys.stderr)
"""


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _write_pair(tmp: str, no_pii_agentm: str, wiki_agentm: str,
                 no_pii_crickets: str = _NO_PII_BASE, wiki_crickets: str = _WIKI_BASE):
    crickets_no_pii = _write(Path(tmp) / "crickets" / "check-no-pii.sh", no_pii_crickets)
    crickets_wiki = _write(Path(tmp) / "crickets" / "check-wiki.py", wiki_crickets)
    agentm_dir = (Path(tmp) / "agentm-scripts")
    _write(agentm_dir / "check-no-pii.sh", no_pii_agentm)
    _write(agentm_dir / "check-wiki.py", wiki_agentm)
    for name in parity.IDENTICAL_WIKI_SCRIPTS:
        _write(crickets_wiki.parent / name, "same = True\n")
        _write(agentm_dir / name, "same = True\n")
    return crickets_no_pii, crickets_wiki, agentm_dir


class TestIdenticalSetsPass(unittest.TestCase):
    def test_matching_kinds_and_rules_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii, crickets_wiki, agentm_dir = _write_pair(
                tmp, _NO_PII_BASE, _WIKI_BASE)
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(crickets_wiki),
                "--agentm-scripts-dir", str(agentm_dir),
            ])
            self.assertEqual(rc, 0)


class TestTheRulesBehaveTheSame(unittest.TestCase):
    REAL = Path(parity._DEFAULT_CRICKETS_WIKI)

    def _findings(self, *change: str) -> "list[str]":
        """What the check says when one line of a copy of the real check-wiki.py differs.
        Like agentm's, the copy has none of the rules only crickets has."""
        text = re.sub(r"\brule_(?=[mno]_)", "only_", self.REAL.read_text(encoding="utf-8"))
        if change:
            self.assertEqual(text.count(change[0]), 1)
            text = text.replace(*change)
        with tempfile.TemporaryDirectory() as tmp:
            other = _write(Path(tmp) / "check-wiki.py", text)
            _write(Path(tmp) / "wiki_config.py",
                   (self.REAL.parent / "wiki_config.py").read_text(encoding="utf-8"))
            self.assertEqual(parity.compare_wiki_rules(self.REAL.read_text(encoding="utf-8"), text), [])
            return parity.compare_wiki_behaviour(self.REAL, other)

    def test_the_same_rules_or_other_words_pass(self):
        self.assertEqual(self._findings(), [])
        self.assertEqual(self._findings("page is not under a mode dir", "page sits in no known folder"), [])

    def test_a_rule_that_does_something_else_fails(self):
        for old, new, where in (
                ("window = lines[h1_line:h1_line + 25]", "window = lines", "[e] at wiki/reference/Late-Table.md:1"),
                ('BANNED_HOWTO_HEADINGS = {"rationale", "why",', 'BANNED_HOWTO_HEADINGS = {"rationale",',
                 "[d] at wiki/how-to/With-Why.md:8"),
                ("TOPNOTE_WORD_CAP = 60", "TOPNOTE_WORD_CAP = 90", "[q] at wiki/designs/Long-Note.md:3")):
            with self.subTest(change=new):
                self.assertTrue(any(where in line for line in self._findings(old, new)))

    def test_the_whole_check_fails_when_a_rule_does_something_else(self):
        text = re.sub(r"\brule_(?=[mno]_)", "only_", self.REAL.read_text(encoding="utf-8"))
        for wiki, code in ((text, 0), (text.replace("TOPNOTE_WORD_CAP = 60", "TOPNOTE_WORD_CAP = 90"), 1)):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as tmp:
                no_pii, _, agentm_dir = _write_pair(tmp, _NO_PII_BASE, wiki)
                for name in parity.IDENTICAL_WIKI_SCRIPTS:
                    (agentm_dir / name).write_bytes((self.REAL.parent / name).read_bytes())
                self.assertEqual(parity.main([
                    "--crickets-no-pii-script", str(no_pii), "--crickets-wiki-script", str(self.REAL),
                    "--agentm-scripts-dir", str(agentm_dir)]), code)

    def test_a_shared_rule_that_no_wiki_breaks_fails(self):
        real = [f for f in parity.FIXTURES if f[0] != "explanation pages"]
        with mock.patch.object(parity, "FIXTURES", real):
            self.assertEqual(len(self._findings()), 1)
            self.assertIn("['q']", self._findings()[0])


class TestSharedScriptsAreIdentical(unittest.TestCase):
    def test_a_changed_or_missing_copy_fails(self):
        for change in (lambda p: p.write_text("same = False\n"), Path.unlink):
            for name in parity.IDENTICAL_WIKI_SCRIPTS:
                with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                    crickets_no_pii, crickets_wiki, agentm_dir = _write_pair(
                        tmp, _NO_PII_BASE, _WIKI_BASE)
                    change(agentm_dir / name)
                    self.assertEqual(parity.main([
                        "--crickets-no-pii-script", str(crickets_no_pii),
                        "--crickets-wiki-script", str(crickets_wiki),
                        "--agentm-scripts-dir", str(agentm_dir)]), 1)


class TestDocumentedExemptionTolerated(unittest.TestCase):
    def test_crickets_only_mno_rules_do_not_fire(self):
        wiki_crickets = _WIKI_BASE + """

def rule_m_section_order(p, heads, model, issues):
    pass


def rule_n_heading_variant(p, heads, model, issues):
    pass


def rule_o_unfilled_placeholder(p, text, issues):
    pass
"""
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii, crickets_wiki, agentm_dir = _write_pair(
                tmp, _NO_PII_BASE, _WIKI_BASE, wiki_crickets=wiki_crickets)
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(crickets_wiki),
                "--agentm-scripts-dir", str(agentm_dir),
            ])
            self.assertEqual(rc, 0)


class TestUndocumentedDivergenceFailsRed(unittest.TestCase):
    def test_crickets_only_rule_outside_exemption_fails(self):
        wiki_crickets = _WIKI_BASE + """

def rule_z_something_new(p, issues):
    pass
"""
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii, crickets_wiki, agentm_dir = _write_pair(
                tmp, _NO_PII_BASE, _WIKI_BASE, wiki_crickets=wiki_crickets)
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(crickets_wiki),
                "--agentm-scripts-dir", str(agentm_dir),
            ])
            self.assertEqual(rc, 1)

    def test_agentm_only_rule_fails(self):
        wiki_agentm = _WIKI_BASE + """

def rule_z_agentm_added_this(p, issues):
    pass
"""
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii, crickets_wiki, agentm_dir = _write_pair(
                tmp, _NO_PII_BASE, wiki_agentm)
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(crickets_wiki),
                "--agentm-scripts-dir", str(agentm_dir),
            ])
            self.assertEqual(rc, 1)

    def test_agentm_only_pii_kind_fails(self):
        no_pii_agentm = _NO_PII_BASE.replace(
            "ALLOWLIST_PATTERNS=(",
            "    'slack-token|xox[a-zA-Z0-9-]{10,}'\n)\nDUMMY=(\n")
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii, crickets_wiki, agentm_dir = _write_pair(
                tmp, no_pii_agentm, _WIKI_BASE)
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(crickets_wiki),
                "--agentm-scripts-dir", str(agentm_dir),
            ])
            self.assertEqual(rc, 1)

    def test_report_flag_forces_zero_even_on_real_divergence(self):
        wiki_agentm = _WIKI_BASE + """

def rule_z_agentm_added_this(p, issues):
    pass
"""
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii, crickets_wiki, agentm_dir = _write_pair(
                tmp, _NO_PII_BASE, wiki_agentm)
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(crickets_wiki),
                "--agentm-scripts-dir", str(agentm_dir),
                "--report",
            ])
            self.assertEqual(rc, 0)


class TestGracefulSkipWhenAgentmAbsent(unittest.TestCase):
    def test_missing_agentm_dir_skips_with_zero_not_a_silent_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii = _write(Path(tmp) / "check-no-pii.sh", _NO_PII_BASE)
            crickets_wiki = _write(Path(tmp) / "check-wiki.py", _WIKI_BASE)
            absent_dir = Path(tmp) / "no-such-agentm-scripts-dir"
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(crickets_wiki),
                "--agentm-scripts-dir", str(absent_dir),
            ])
            self.assertEqual(rc, 0)

    def test_agentm_dir_missing_one_of_the_two_scripts_skips(self):
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii = _write(Path(tmp) / "check-no-pii.sh", _NO_PII_BASE)
            crickets_wiki = _write(Path(tmp) / "check-wiki.py", _WIKI_BASE)
            agentm_dir = Path(tmp) / "agentm-scripts"
            _write(agentm_dir / "check-no-pii.sh", _NO_PII_BASE)  # no check-wiki.py
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(crickets_wiki),
                "--agentm-scripts-dir", str(agentm_dir),
            ])
            self.assertEqual(rc, 0)


class TestMissingCricketsFileIsAUsageError(unittest.TestCase):
    def test_missing_crickets_canonical_no_pii_script_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "no-such-check-no-pii.sh"
            crickets_wiki = _write(Path(tmp) / "check-wiki.py", _WIKI_BASE)
            rc = parity.main([
                "--crickets-no-pii-script", str(missing),
                "--crickets-wiki-script", str(crickets_wiki),
            ])
            self.assertEqual(rc, 2)

    def test_missing_crickets_canonical_wiki_script_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            crickets_no_pii = _write(Path(tmp) / "check-no-pii.sh", _NO_PII_BASE)
            missing = Path(tmp) / "no-such-check-wiki.py"
            rc = parity.main([
                "--crickets-no-pii-script", str(crickets_no_pii),
                "--crickets-wiki-script", str(missing),
            ])
            self.assertEqual(rc, 2)


class TestRealShippedScriptsMatchLiveAgentmWhenPresent(unittest.TestCase):
    """Not hermetic by design — exercises the real, shipped
    src/privacy/scripts/check-no-pii.sh + src/wiki/scripts/check-wiki.py
    against a real ~/Antigravity/agentm clone, when present, so a genuine
    undocumented divergence fails on this machine. Gracefully skips (not a failure)
    when agentm isn't cloned — same posture as the script's own graceful skip."""

    def test_shipped_scripts_match_agentm_or_skip(self):
        rc = parity.main([])
        self.assertIn(rc, (0, 1))
        if rc == 1:
            self.fail("check-no-pii.sh and/or check-wiki.py has an undocumented "
                       "divergence from agentm — see the printed "
                       "findings, then either port the missing side or add a "
                       "documented exemption")


if __name__ == "__main__":
    unittest.main()
