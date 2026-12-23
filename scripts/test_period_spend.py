#!/usr/bin/env python3
"""Tests for src/tokens/scripts/period_spend.py -- spend by period from
transcripts: one message once, booked to the day of its own timestamp, main
sessions apart from sub-agents. stdlib only."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "src" / "tokens" / "scripts"
_spec = importlib.util.spec_from_file_location("period_spend_under_test", _SRC / "period_spend.py")
ps = importlib.util.module_from_spec(_spec)
sys.modules["period_spend_under_test"] = ps
_spec.loader.exec_module(ps)

MODEL = "claude-sonnet-5"  # $2 in / $10 out per MTok


def line(mid: str, ts: str, *, out: int = 1_000_000, model: str = MODEL) -> str:
    message = {"model": model, "usage": {
        "input_tokens": 0, "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0, "output_tokens": out}}
    if mid:
        message["id"] = mid
    return json.dumps({"type": "assistant", "timestamp": ts, "message": message})


class PeriodSpendTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "-proj").mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel: str, *lines: str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return p

    def run_period(self, start="2026-11-01", end="2026-12-11", **kw):
        messages, stats = ps.collect(self.root, **kw)
        return ps.summarize(messages, start, end), stats

    def test_a_streamed_message_is_counted_once_at_its_final_usage(self):
        self.write("-proj/s1.jsonl",
                   line("m1", "2026-12-01T10:00:00Z", out=100_000),
                   line("m1", "2026-12-01T10:00:01Z", out=1_000_000))
        s, _ = self.run_period()
        self.assertAlmostEqual(s["main"], 10.0)

    def test_the_same_message_in_a_forked_file_is_counted_once(self):
        self.write("-proj/s1.jsonl", line("m1", "2026-12-01T10:00:00Z"))
        self.write("-proj/s2.jsonl", line("m1", "2026-12-01T10:00:00Z"), line("m2", "2026-12-02T10:00:00Z"))
        s, stats = self.run_period()
        self.assertAlmostEqual(s["main"], 20.0)
        self.assertEqual(stats["cross_file_duplicates"], 1)

    def test_the_copy_with_the_most_tokens_wins_across_files(self):
        self.write("-proj/s1.jsonl", line("m1", "2026-12-01T10:00:00Z", out=500_000))
        self.write("-proj/s2.jsonl", line("m1", "2026-12-01T10:00:00Z", out=1_000_000))
        s, _ = self.run_period()
        self.assertAlmostEqual(s["main"], 10.0)

    def test_a_line_with_no_id_is_counted_each_time(self):
        self.write("-proj/s1.jsonl", line("", "2026-12-01T10:00:00Z"), line("", "2026-12-01T10:01:00Z"))
        s, _ = self.run_period()
        self.assertAlmostEqual(s["main"], 20.0)

    def test_spend_is_booked_to_the_message_own_day_not_the_sessions_last(self):
        self.write("-proj/s1.jsonl",
                   line("m1", "2026-10-31T23:00:00Z"),
                   line("m2", "2026-11-01T00:00:00Z"),
                   line("m3", "2026-12-12T00:00:00Z"))
        s, _ = self.run_period()
        self.assertAlmostEqual(s["main"], 10.0)
        self.assertEqual(list(s["by_day"]), ["2026-11-01"])

    def test_the_day_boundary_follows_the_offset(self):
        self.write("-proj/s1.jsonl", line("m1", "2026-11-01T03:00:00Z"))
        s, _ = self.run_period(tz=ps.timezone(ps.timedelta(hours=-8)))
        self.assertEqual(s["main"], 0.0)  # 2026-10-31 19:00 local

    def test_subagent_files_are_split_from_main_by_path(self):
        self.write("-proj/s1.jsonl", line("m1", "2026-12-01T10:00:00Z"))
        self.write("-proj/s1/subagents/agent-a.jsonl", line("a1", "2026-12-01T10:00:00Z", out=500_000))
        self.write("-proj/s1/subagents/workflows/wf_x/agent-b.jsonl", line("b1", "2026-12-01T10:00:00Z", out=500_000))
        s, _ = self.run_period()
        self.assertAlmostEqual(s["main"], 10.0)
        self.assertAlmostEqual(s["subagent"], 10.0)
        self.assertAlmostEqual(s["subagent_share"], 0.5)

    def test_a_message_carries_its_timestamp_and_a_subagent_its_type(self):
        self.write("-proj/s1.jsonl", line("m1", "2026-12-01T10:00:00Z"))
        a = self.write("-proj/s1/subagents/agent-a.jsonl", line("a1", "2026-12-01T10:05:00Z"))
        (a.parent / "agent-a.meta.json").write_text(json.dumps({"agentType": "security-auditor"}))
        messages, _ = ps.collect(self.root)
        self.assertEqual((messages["m1"]["ts"], messages["m1"]["agent"]), ("2026-12-01T10:00:00Z", ""))
        self.assertEqual((messages["a1"]["ts"], messages["a1"]["agent"]), ("2026-12-01T10:05:00Z", "security-auditor"))

    def test_classify_gives_the_parent_session(self):
        p = self.root / "-proj" / "s1" / "subagents" / "workflows" / "wf_x" / "agent-b.jsonl"
        self.assertEqual(ps.classify_transcript(p, self.root), ("subagent", "s1"))
        self.assertEqual(ps.classify_transcript(self.root / "-proj" / "s1.jsonl", self.root), ("main", "s1"))

    def test_an_unpriced_model_is_listed_not_hidden(self):
        self.write("-proj/s1.jsonl", line("m1", "2026-12-01T10:00:00Z", model="claude-unknown-9"))
        s, _ = self.run_period()
        self.assertEqual(s["total"], 0.0)
        self.assertEqual(s["unpriced"], {"claude-unknown-9": 1_000_000})

    def test_unpriced_tokens_outside_the_period_are_not_listed(self):
        self.write("-proj/s1.jsonl", line("m1", "2026-01-01T10:00:00Z", model="claude-unknown-9"))
        s, _ = self.run_period()
        self.assertEqual(s["unpriced"], {})

    def test_hour_long_cache_writes_are_priced_from_the_transcript(self):
        rec = json.loads(line("m1", "2026-12-01T10:00:00Z", out=0))
        rec["message"]["usage"].update({"cache_creation_input_tokens": 1_000_000,
                                        "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000}})
        self.write("-p/s1.jsonl", json.dumps(rec))
        self.assertAlmostEqual(self.run_period()[0]["total"], 4.00, places=6)

    def test_malformed_lines_and_non_assistant_lines_are_skipped(self):
        self.write("-proj/s1.jsonl", "not json", json.dumps({"type": "user"}), line("m1", "2026-12-01T10:00:00Z"))
        s, _ = self.run_period()
        self.assertAlmostEqual(s["main"], 10.0)

    def test_it_writes_nothing_under_the_root(self):
        self.write("-proj/s1.jsonl", line("m1", "2026-12-01T10:00:00Z"))
        before = sorted(p.name for p in self.root.rglob("*"))
        self.run_period()
        self.assertEqual(before, sorted(p.name for p in self.root.rglob("*")))


if __name__ == "__main__":
    unittest.main()
