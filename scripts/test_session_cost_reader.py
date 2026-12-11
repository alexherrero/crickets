#!/usr/bin/env python3
"""Tests for src/tokens/scripts/session_cost_reader.py -- the read-side
counterpart to session_cost_writer.py's event-log write path
(PLAN-observability-ledger task 3).

stdlib only -- no pytest.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
_SRC = _ROOT / "src" / "tokens" / "scripts"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


reader = _load("session_cost_reader_under_test", _SRC / "session_cost_reader.py")
event_log = sys.modules["event_log"]
writer = _load("session_cost_writer_for_reader_test", _SRC / "session_cost_writer.py")

gate = _load("fanout_cost_gate_for_reader_test", _SRC / "fanout_cost_gate.py")

class LoadObservedRecordsGracefulEmptyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_missing_telemetry_dir_is_empty(self):
        self.assertEqual(
            reader.load_observed_records(telemetry_root=self.tmp / "no-such-dir"), [],
        )

    def test_empty_telemetry_dir_is_empty(self):
        d = self.tmp / "telemetry"
        d.mkdir()
        self.assertEqual(reader.load_observed_records(telemetry_root=d), [])

    def test_malformed_line_is_skipped_not_raised(self):
        d = self.tmp / "telemetry"
        d.mkdir()
        (d / "events-202607.jsonl").write_text("not json at all\n", encoding="utf-8")
        self.assertEqual(reader.load_observed_records(telemetry_root=d), [])

    def test_non_session_cost_events_are_filtered_out(self):
        d = self.tmp / "telemetry"
        d.mkdir()
        record = event_log.build_event("run-start", model="claude-sonnet-5", cost_usd=1.0)
        event_log.append_event(record, telemetry_root=d)
        self.assertEqual(reader.load_observed_records(telemetry_root=d), [])

    def test_a_subagent_snapshot_is_not_a_session_observation(self):
        d = self.tmp / "telemetry"
        d.mkdir()
        for sid, parent in (("s1", None), ("agent-a", "s1")):
            event_log.append_event(event_log.build_event(
                "session-cost", session_id=sid, parent_id=parent,
                model="claude-sonnet-5", cost_usd=1.0), telemetry_root=d)
        got = reader.load_observed_records(telemetry_root=d)
        self.assertEqual(len(got), 1)

    def test_missing_model_or_cost_field_is_skipped(self):
        d = self.tmp / "telemetry"
        d.mkdir()
        (d / "events-202607.jsonl").write_text(
            json.dumps({"event": "session-cost", "model": None, "cost_usd": 1.0}) + "\n",
            encoding="utf-8",
        )
        self.assertEqual(reader.load_observed_records(telemetry_root=d), [])


class LoadObservedRecordsRealDataTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.telemetry_root = self.tmp / "telemetry"

    def tearDown(self):
        self._tmp.cleanup()

    def test_reads_events_written_by_the_writer(self):
        transcript = self.tmp / "session.jsonl"
        transcript.write_text(
            json.dumps({
                "type": "assistant", "timestamp": "2026-07-06T10:00:00Z",
                "message": {
                    "model": "claude-sonnet-5",
                    "usage": {"input_tokens": 1_000_000, "cache_creation_input_tokens": 0,
                              "cache_read_input_tokens": 0, "output_tokens": 0},
                },
            }) + "\n",
            encoding="utf-8",
        )
        written = writer.capture_session_cost(
            transcript, telemetry_root=self.telemetry_root, root=self.tmp,
        )
        self.assertEqual(len(written), 1)

        records = reader.load_observed_records(telemetry_root=self.telemetry_root)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["model"], "claude-sonnet-5")
        self.assertAlmostEqual(records[0]["cost_usd"], 2.00, places=2)

    def test_multiple_events_across_models_all_read_back(self):
        for model in ("claude-sonnet-5", "claude-opus-4-8", "claude-sonnet-5"):
            record = event_log.build_event("session-cost", model=model, cost_usd=1.5)
            event_log.append_event(record, telemetry_root=self.telemetry_root)
        records = reader.load_observed_records(telemetry_root=self.telemetry_root)
        self.assertEqual(len(records), 3)
        self.assertEqual(sum(1 for r in records if r["model"] == "claude-sonnet-5"), 2)

    def test_malformed_session_ts_and_model_never_raise(self):
        self.telemetry_root.mkdir(parents=True)
        base = {"event": "session-cost", "model": "claude-sonnet-5", "cost_usd": 1.0,
                "session_id": "s1", "ts": "2026-07-06T10:00:00Z"}
        lines = [base, {**base, "ts": 1783335600}, {**base, "session_id": ["s1"]},
                 {**base, "model": ["m"]}]
        (self.telemetry_root / "events-202607.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in lines), encoding="utf-8")
        # s1 once (its dated capture wins), the unmatched session on its own.
        self.assertEqual(len(reader.load_observed_records(telemetry_root=self.telemetry_root)), 2)

    def test_a_sessions_repeated_captures_are_one_observation(self):
        for ts, cost in (("2026-07-06T10:00:00Z", 1.0), ("2026-07-06T11:00:00Z", 4.0)):
            event_log.append_event(
                event_log.build_event("session-cost", session_id="s1", ts=ts,
                                      model="claude-sonnet-5", cost_usd=cost),
                telemetry_root=self.telemetry_root)
        event_log.append_event(
            event_log.build_event("session-cost", session_id="s2", ts="2026-07-06T09:00:00Z",
                                  model="claude-sonnet-5", cost_usd=2.0),
            telemetry_root=self.telemetry_root)
        records = reader.load_observed_records(telemetry_root=self.telemetry_root)
        self.assertEqual(sorted(r["cost_usd"] for r in records), [2.0, 4.0])

    def test_gate_ignores_unpriced_sessions_read_from_the_real_log(self):
        """Reader and gate together: the gate's $0 filter needs the reader's tokens."""
        for sid, cost in (("s1", 0.0), ("s2", 0.0), ("s3", 3.0)):
            event_log.append_event(
                event_log.build_event("session-cost", session_id=sid, model="claude-opus-5-5",
                                      tokens_by_kind={"input": 1000, "output": 50}, cost_usd=cost),
                telemetry_root=self.telemetry_root)
        records = reader.load_observed_records(telemetry_root=self.telemetry_root)
        self.assertAlmostEqual(
            gate.estimate_per_agent_cost("claude-opus-5-5", observed_records=records), 3.0)

    def test_default_telemetry_root_reads_env_override(self, *, monkeypatch=None):
        import os
        from unittest import mock

        with mock.patch.dict(os.environ, {"AGENTM_TELEMETRY_DIR": str(self.telemetry_root)}):
            record = event_log.build_event("session-cost", model="claude-sonnet-5", cost_usd=0.5)
            event_log.append_event(record)  # no telemetry_root -- resolves via env
            records = reader.load_observed_records()  # no telemetry_root -- resolves via env
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["model"], "claude-sonnet-5")


if __name__ == "__main__":
    unittest.main()
