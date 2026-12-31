#!/usr/bin/env python3
"""Tests for src/development-lifecycle/scripts/review_report.py: per-mode counts over loop records,
legacy records read as per-step, and sub-agent spend attributed by time window. stdlib only."""
from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS = _ROOT / "src" / "development-lifecycle" / "scripts"
_TOKENS = _ROOT / "src" / "tokens" / "scripts"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lr = _load("loop_record", _SCRIPTS / "loop_record.py")
rr = _load("review_report", _SCRIPTS / "review_report.py")


def step_record(window=("2026-12-13T10:00:00Z", "2026-12-13T11:00:00Z"), **kw):
    rec = lr.new_record("build", kw.pop("size", "large"), **kw)
    rec["created"], rec["updated"] = window
    return rec


def reviewed(rec):
    """correctness: round 1 one real + one noise; round 2 clean; self-review fallback."""
    lr.open_round(rec, "direction")
    lr.set_cross_review(rec, "direction", "cross-model")
    lr.open_round(rec, "correctness")
    lr.add_finding(rec, "correctness", "real", "a.py:1", "bug")
    lr.add_finding(rec, "correctness", "noise", "a.py:2", "nit")
    lr.open_round(rec, "correctness")
    lr.set_cross_review(rec, "correctness", "self-review", "agy timed out")
    return rec


class SummaryTests(unittest.TestCase):
    def test_counts_per_mode(self):
        per_step = reviewed(step_record())
        plan_step = lr.new_record("build", "large", review="per-plan")
        plan_level = lr.new_plan_record("build")
        lr.open_round(plan_level, "correctness")
        lr.add_finding(plan_level, "correctness", "real", "b.py:3", "bug")
        lr.set_cross_review(plan_level, "correctness", "cross-model")
        s = rr.summarize([per_step, plan_step, plan_level])
        a, b = s["per-step"], s["per-plan"]
        self.assertEqual((a["records"], a["reviews_run"], a["rounds"]), (1, 2, 3))
        self.assertEqual((a["findings"]["real"], a["findings"]["noise"], a["findings_total"]), (1, 1, 2))
        self.assertAlmostEqual(a["real_share"], 0.5)
        self.assertEqual((a["cross_review"]["cross-model"], a["fallbacks"]), (1, 1))
        self.assertEqual((b["records"], b["plan_level_records"], b["reviews_run"], b["rounds"]), (2, 1, 1, 1))
        self.assertEqual((b["findings"]["real"], b["fallbacks"]), (1, 0))

    def test_a_record_with_no_review_field_counts_as_per_step(self):
        rec = reviewed(step_record())
        for k in ("review", "scope", "created", "updated"):
            del rec[k]
        s = rr.summarize([rec])
        self.assertEqual(s["per-step"]["records"], 1)
        self.assertEqual(s["per-step"]["records_without_window"], 1)

    def test_a_legacy_simplicity_pass_is_counted(self):
        rec = step_record()
        rec["passes"].insert(2, {"name": "simplicity", "kind": "pass", "tier": "default",
                                 "reviewer": "cross-review", "rounds": [{"n": 1, "findings": [
                                     {"class": "tradeoff", "line": "a.py:1", "text": "x"}]}]})
        s = rr.summarize([rec])["per-step"]
        self.assertEqual((s["reviews_run"], s["findings"]["tradeoff"]), (1, 1))

    def test_done_checks_are_counted_apart_and_decided_and_escalated(self):
        rec = step_record()
        for _ in range(3):
            lr.open_round(rec, "correctness")
            lr.add_finding(rec, "correctness", "real", "a.py:1", "still")
        lr.open_round(rec, "done-check")
        s = rr.summarize([rec])["per-step"]
        self.assertEqual((s["reviews_run"], s["done_checks"], s["escalated"]), (1, 1, 1))
        lr.decide(rec, "correctness", "go on", "yes go on")
        s = rr.summarize([rec])["per-step"]
        self.assertEqual((s["decided"], s["escalated"]), (1, 0))

    def test_a_coordinators_acceptance_is_not_counted_as_the_operators(self):
        rec = step_record()
        for _ in range(4):
            lr.open_round(rec, "correctness")
            lr.add_finding(rec, "correctness", "real", "a.py:1", "again", disposition="fixed")
        lr.accept(rec, "correctness", ["abc1234"], "read the fix")
        s = rr.summarize([rec])
        self.assertEqual([s["per-step"][k] for k in ("decided", "accepted", "escalated")], [0, 1, 0])
        self.assertIn("decided by the operator: 0; accepted by the coordinator: 1; escalated: 0",
                      rr.render(s, "not asked for"))

    def test_no_records_for_a_mode_renders_as_none(self):
        text = rr.render(rr.summarize([reviewed(step_record())]), "not asked for")
        self.assertIn("## per-plan\n\nNo records.", text)
        self.assertIn("real: 1 of 2 (50%)", text)
        self.assertIn("sub-agent spend: not asked for", text)


def msg(mid, ts, out=1_000_000, model="claude-sonnet-5"):
    return json.dumps({"type": "assistant", "timestamp": ts, "message": {
        "id": mid, "model": model, "usage": {
            "input_tokens": 0, "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0, "output_tokens": out}}})


class SpendTests(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.root = Path(self._d.name) / "projects"
        sub = self.root / "-p" / "s1" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-r.jsonl").write_text(msg("r1", "2026-12-13T10:30:00Z") + "\n")  # $10 inside
        (sub / "agent-r.meta.json").write_text(json.dumps({"agentType": "code-review:adversarial-reviewer"}))
        (sub / "agent-x.jsonl").write_text(msg("x1", "2026-12-13T10:40:00Z", 500_000) + "\n")  # $5 explorer
        (sub / "agent-x.meta.json").write_text(json.dumps({"agentType": "explorer"}))
        (sub / "agent-o.jsonl").write_text(msg("o1", "2026-12-13T14:00:00Z") + "\n")  # outside the window
        (sub / "agent-o.meta.json").write_text(json.dumps({"agentType": "evaluator"}))
        (self.root / "-p" / "s1.jsonl").write_text(msg("m1", "2026-12-13T10:30:00Z") + "\n")  # main: ignored

    def tearDown(self):
        self._d.cleanup()

    def test_reviewer_spend_inside_the_window_only(self):
        ps = _load("period_spend", _TOKENS / "period_spend.py")
        rr._TOKENS_DIR = _TOKENS
        messages, _ = ps.collect(self.root)
        s = rr.summarize([reviewed(step_record())])
        rr.attribute_spend(s, messages)
        self.assertEqual(s["per-step"]["spend"]["reviewer_subagents_usd"], 10.0)
        self.assertEqual(s["per-step"]["spend"]["other_subagents_usd"], 5.0)

    def _spend_with(self, *lines):
        ps = _load("period_spend", _TOKENS / "period_spend.py")
        rr._TOKENS_DIR = _TOKENS
        (self.root / "-p" / "s1" / "subagents" / "agent-u.jsonl").write_text("\n".join(lines) + "\n")
        messages, _ = ps.collect(self.root)
        s = rr.summarize([reviewed(step_record())])
        rr.attribute_spend(s, messages)
        return s

    def test_the_tech_leads_spend_is_a_reviewers(self):
        meta = self.root / "-p" / "s1" / "subagents" / "agent-u.meta.json"
        meta.write_text(json.dumps({"agentType": "code-review:tech-lead"}))
        s = self._spend_with(msg("u1", "2026-12-13T10:31:00Z"))
        self.assertEqual(s["per-step"]["spend"]["reviewer_subagents_usd"], 20.0)

    def test_the_art_directors_spend_is_a_reviewers(self):
        meta = self.root / "-p" / "s1" / "subagents" / "agent-u.meta.json"
        meta.write_text(json.dumps({"agentType": "development-lifecycle:art-director"}))
        s = self._spend_with(msg("u1", "2026-12-13T10:31:00Z"))
        self.assertEqual(s["per-step"]["spend"]["reviewer_subagents_usd"], 20.0)

    def test_messages_with_no_price_are_counted_by_model_and_printed(self):
        s = self._spend_with(msg("u1", "2026-12-13T10:31:00Z", model="claude-opus-99"),
                             msg("u2", "2026-12-13T10:32:00Z", model="claude-opus-99"),
                             msg("u3", "2026-12-13T14:00:00Z", model="claude-opus-99"))  # outside the window
        self.assertEqual(s["per-step"]["spend"]["unpriced_messages"], {"claude-opus-99": 2})
        self.assertIn("not priced, so missing from that spend: 2 message(s) (claude-opus-99 2)", rr.render(s, ""))

    def test_synthetic_and_empty_messages_are_not_counted_as_unpriced(self):
        s = self._spend_with(msg("u1", "2026-12-13T10:31:00Z", model="<synthetic>"),
                             msg("u2", "2026-12-13T10:32:00Z", out=0, model="claude-opus-99"))
        self.assertEqual(s["per-step"]["spend"]["unpriced_messages"], {})
        self.assertNotIn("not priced", rr.render(s, ""))

    def test_overlapping_windows_are_not_counted_twice(self):
        ps = _load("period_spend", _TOKENS / "period_spend.py")
        rr._TOKENS_DIR = _TOKENS
        messages, _ = ps.collect(self.root)
        a = reviewed(step_record(window=("2026-12-13T10:00:00Z", "2026-12-13T11:00:00Z")))
        b = reviewed(step_record(window=("2026-12-13T10:15:00Z", "2026-12-13T10:45:00Z")))
        s = rr.summarize([a, b])
        rr.attribute_spend(s, messages)
        self.assertEqual(s["per-step"]["spend"]["reviewer_subagents_usd"], 10.0)
        self.assertEqual(s["per-step"]["spend"]["windows"], 1)

    def test_cli_with_transcripts(self):
        rec = reviewed(step_record())
        rp = Path(self._d.name) / "loop-a.json"
        rp.write_text(json.dumps(rec))
        p = subprocess.run([sys.executable, str(_SCRIPTS / "review_report.py"), str(self._d.name),
                            "--transcripts", str(self.root), "--tokens-scripts", str(_TOKENS), "--json"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["per-step"]["spend"]["reviewer_subagents_usd"], 10.0)


class CliTests(unittest.TestCase):
    def test_folder_search_text_output_and_bad_input(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "loop-a.json").write_text(json.dumps(reviewed(step_record())))
            Path(d, "loop-bad.json").write_text("{nope")
            Path(d, "other.json").write_text("{}")
            p = subprocess.run([sys.executable, str(_SCRIPTS / "review_report.py"), d],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("## per-step", p.stdout)
            self.assertIn("records: 1", p.stdout)
            self.assertIn("skipping", p.stderr)
            bad = subprocess.run([sys.executable, str(_SCRIPTS / "review_report.py"), "/no/such/place"],
                                 capture_output=True, text=True)
            self.assertEqual(bad.returncode, 2)

    def test_a_mode_with_no_windows_reports_spend_as_n_a_not_zero(self):
        rec = reviewed(step_record())
        for k in ("created", "updated"):
            del rec[k]
        s = rr.summarize([rec])
        rr._TOKENS_DIR = _TOKENS
        rr.attribute_spend(s, {})
        text = rr.render(s, "")
        self.assertIn("sub-agent spend: n/a (1 record(s) have no created/updated window)", text)
        self.assertNotIn("$0.00", text)

    def test_missing_tokens_plugin_is_said_not_fatal(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "loop-a.json").write_text(json.dumps(reviewed(step_record())))
            p = subprocess.run([sys.executable, str(_SCRIPTS / "review_report.py"), d, "--transcripts", d,
                                "--tokens-scripts", "/no/such"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("tokens plugin is not installed", p.stdout)


if __name__ == "__main__":
    unittest.main()
