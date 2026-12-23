#!/usr/bin/env python3
"""Tests for src/tokens/scripts/session_cost_writer.py -- the session-cost
Stop-hook capture half (PLAN-wave-d-tokens-and-privacy task 1, absorbing the
2026-07-05 decision record's PLAN-session-cost-capture scope verbatim).

**Retargeted (PLAN-observability-ledger task 1):** the capture no longer
writes the vault via agentm's `save_entry()` bridge -- it appends telemetry
events to the device-local event log (`event_log.py`). Fully hermetic now:
no agentm sibling checkout dependency survives this module.

Hermetic unit tests cover summarize_by_model() + the graceful no-op paths
(missing/empty transcript, unwritable telemetry dir) + a red-test-first grep
confirming the retired vault-write call site is actually gone.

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


writer = _load("session_cost_writer_under_test", _SRC / "session_cost_writer.py")
analyzer = sys.modules["analyzer"]
event_log = sys.modules["event_log"]


def _fixture_transcript(tmp: Path) -> Path:
    """A minimal 2-message real-shape transcript, one message per model."""
    lines = [
        json.dumps({
            "type": "assistant",
            "timestamp": "2026-07-06T10:00:00Z",
            "message": {
                "model": "claude-sonnet-5",
                "usage": {
                    "input_tokens": 100, "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 0, "output_tokens": 50,
                },
            },
        }),
        json.dumps({
            "type": "assistant",
            "timestamp": "2026-07-06T10:05:00Z",
            "message": {
                "model": "claude-opus-4-8",
                "usage": {
                    "input_tokens": 200, "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 0, "output_tokens": 80,
                },
            },
        }),
    ]
    p = tmp / "session.jsonl"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


class SummarizeByModelTests(unittest.TestCase):
    def test_groups_and_sums_per_model(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            path = _fixture_transcript(Path(tmp.name))
            report = analyzer.analyze_session(path)
            summaries = writer.summarize_by_model(report.messages)
            by_model = {s.model: s for s in summaries}
            self.assertEqual(set(by_model), {"claude-sonnet-5", "claude-opus-4-8"})
            self.assertEqual(by_model["claude-sonnet-5"].tokens_by_kind["input"], 100)
            self.assertEqual(by_model["claude-sonnet-5"].tokens_by_kind["output"], 50)
            self.assertGreater(by_model["claude-sonnet-5"].cost_usd, 0)
            self.assertGreater(by_model["claude-opus-4-8"].cost_usd, 0)
        finally:
            tmp.cleanup()

    def test_empty_messages_yields_no_summaries(self):
        self.assertEqual(writer.summarize_by_model([]), [])


class VaultWriteRetiredTests(unittest.TestCase):
    """Red-test-first: the old vault-write call site must actually be gone,
    not just superseded by a new one sitting alongside it."""

    def test_no_save_entry_call_site_remains(self):
        source = (_SRC / "session_cost_writer.py").read_text(encoding="utf-8")
        self.assertNotIn("save.save_entry(", source)
        self.assertNotIn("load_save_module", source)
        self.assertNotIn("vault_path", source)


class CaptureSessionCostGracefulNoOpTests(unittest.TestCase):
    """The hook must never block session close, even on a bad transcript
    path or an unwritable event log."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_missing_transcript_is_a_clean_noop(self):
        written = writer.capture_session_cost(
            self.tmp / "no-such-transcript.jsonl",
            telemetry_root=self.tmp / "telemetry",
        )
        self.assertEqual(written, [])

    def test_empty_transcript_is_a_clean_noop(self):
        empty = self.tmp / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        written = writer.capture_session_cost(empty, telemetry_root=self.tmp / "telemetry")
        self.assertEqual(written, [])

    def test_unwritable_telemetry_root_is_a_clean_noop(self):
        # A telemetry "root" that is actually a file, not a directory --
        # mkdir(parents=True) on the child path raises NotADirectoryError
        # (an OSError subclass), which append_event() must swallow.
        transcript = _fixture_transcript(self.tmp)
        blocker = self.tmp / "not-a-dir"
        blocker.write_text("x", encoding="utf-8")
        written = writer.capture_session_cost(
            transcript, telemetry_root=blocker / "telemetry",
        )
        self.assertEqual(written, [])

    def test_main_never_raises_and_always_exits_zero(self):
        rc = writer.main(["/no/such/path/session.jsonl", "--session-id", "s1"])
        self.assertEqual(rc, 0)


class CaptureSessionCostRealWriteTests(unittest.TestCase):
    """Proves a real session-cost event lands in the event log with the
    expected shape."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.telemetry_root = self.tmp / "telemetry"

    def tearDown(self):
        self._tmp.cleanup()

    def _written_lines(self) -> list[dict]:
        files = sorted(self.telemetry_root.glob("events-*.jsonl"))
        self.assertEqual(len(files), 1)
        return [json.loads(l) for l in files[0].read_text(encoding="utf-8").splitlines() if l.strip()]

    def test_writes_one_event_per_model(self):
        transcript = _fixture_transcript(self.tmp)
        written = writer.capture_session_cost(
            transcript, session_id="s-fire", telemetry_root=self.telemetry_root, root=self.tmp,
        )
        self.assertEqual(len(written), 2)
        lines = self._written_lines()
        self.assertEqual(len(lines), 2)
        models = {l["model"] for l in lines}
        self.assertEqual(models, {"claude-sonnet-5", "claude-opus-4-8"})

    def test_event_shape_matches_schema(self):
        transcript = _fixture_transcript(self.tmp)
        writer.capture_session_cost(
            transcript, session_id="s-fire", telemetry_root=self.telemetry_root, root=self.tmp,
        )
        record = self._written_lines()[0]
        for key in ("ts", "schema_version", "device", "session_id", "parent_id",
                    "event", "model", "tokens_by_kind", "cost_usd", "tags"):
            self.assertIn(key, record)
        self.assertEqual(record["event"], "session-cost")
        self.assertEqual(record["schema_version"], event_log.SCHEMA_VERSION)
        self.assertEqual(record["session_id"], "s-fire")
        for tk in ("input", "cache_write", "cache_write_1h", "cache_read", "output"):
            self.assertIn(tk, record["tokens_by_kind"])
        for tag in ("plan", "task", "arc", "grade"):
            self.assertIn(tag, record["tags"])


def _assistant_line(model: str, ts: str, *, msg_id: str = "", out: int = 50) -> str:
    message = {
        "model": model,
        "usage": {"input_tokens": 100, "cache_creation_input_tokens": 0,
                  "cache_read_input_tokens": 0, "output_tokens": out},
    }
    if msg_id:
        message["id"] = msg_id
    return json.dumps({"type": "assistant", "timestamp": ts, "message": message})


class HourLongCacheWriteTests(unittest.TestCase):
    """The event keeps the hour-long part of its cache writes, so a reader can
    price them again; `cache_write` still holds the whole total."""

    def test_the_event_carries_the_hour_long_part_inside_the_total(self):
        def write(total, hour):
            return json.dumps({"type": "assistant", "timestamp": "2026-12-22T10:00:00Z", "message": {
                "model": "claude-opus-5-6", "usage": {
                    "input_tokens": 0, "cache_creation_input_tokens": total,
                    "cache_read_input_tokens": 0, "output_tokens": 0,
                    "cache_creation": {"ephemeral_5m_input_tokens": total - hour,
                                       "ephemeral_1h_input_tokens": hour}}}})
        with tempfile.TemporaryDirectory() as d:
            transcript = Path(d) / "s1.jsonl"
            transcript.write_text(write(1_000_000, 1_000_000) + "\n" + write(1_000_000, 0) + "\n", encoding="utf-8")
            telemetry = Path(d) / "telemetry"
            writer.capture_session_cost(transcript, session_id="s1", root=d, telemetry_root=telemetry)
            events = [json.loads(line) for f in telemetry.glob("events-*.jsonl")
                      for line in f.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["tokens_by_kind"]["cache_write"], 2_000_000)
        self.assertEqual(events[0]["tokens_by_kind"]["cache_write_1h"], 1_000_000)
        self.assertAlmostEqual(events[0]["cost_usd"], 13.00, places=6)
        self.assertAlmostEqual(events[0]["by_day"]["2026-12-22"], 13.00, places=6)


class SubagentCaptureTests(unittest.TestCase):
    """The Stop hook reads a session's sub-agent transcripts too: one event
    per agent and model, `parent_id` the session, spend booked by day."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.project = self.tmp / "projects" / "-proj"
        self.project.mkdir(parents=True)
        self.telemetry_root = self.tmp / "telemetry"
        self.transcript = self.project / "sess-1.jsonl"
        self.transcript.write_text(
            _assistant_line("claude-sonnet-5", "2026-12-10T23:59:00Z", msg_id="m1") + "\n"
            + _assistant_line("claude-sonnet-5", "2026-12-11T00:01:00Z", msg_id="m2") + "\n",
            encoding="utf-8")
        agents = self.project / "sess-1" / "subagents"
        agents.mkdir(parents=True)
        self.agent = agents / "agent-aaa.jsonl"
        self.agent.write_text(
            _assistant_line("claude-haiku-5-5", "2026-12-11T01:00:00Z", msg_id="a1") + "\n",
            encoding="utf-8")
        (agents / "agent-aaa.meta.json").write_text(
            json.dumps({"agentType": "web-fetch"}), encoding="utf-8")
        deeper = agents / "workflows" / "wf_1"
        deeper.mkdir(parents=True)
        (deeper / "agent-bbb.jsonl").write_text(
            _assistant_line("claude-haiku-5-5", "2026-12-11T02:00:00Z", msg_id="b1") + "\n",
            encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _capture(self):
        return writer.capture_session_cost(
            self.transcript, session_id="sess-1",
            telemetry_root=self.telemetry_root, root=self.tmp)

    def _lines(self) -> list[dict]:
        files = sorted(self.telemetry_root.glob("events-*.jsonl"))
        return [json.loads(l) for f in files
                for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]

    def test_writes_one_event_per_agent_with_a_real_parent_id(self):
        self._capture()
        subs = [e for e in self._lines() if e["parent_id"]]
        self.assertEqual({e["session_id"] for e in subs}, {"agent-aaa", "agent-bbb"})
        self.assertTrue(all(e["parent_id"] == "sess-1" for e in subs))
        self.assertEqual({e["agent_type"] for e in subs if "agent_type" in e}, {"web-fetch"})
        main = [e for e in self._lines() if not e["parent_id"]]
        self.assertEqual([e["session_id"] for e in main], ["sess-1"])

    def test_every_event_books_cost_to_the_day_of_each_message(self):
        self._capture()
        main = next(e for e in self._lines() if e["session_id"] == "sess-1")
        self.assertEqual(set(main["by_day"]), {"2026-12-10", "2026-12-11"})
        self.assertAlmostEqual(sum(main["by_day"].values()), main["cost_usd"])
        sub = next(e for e in self._lines() if e["session_id"] == "agent-aaa")
        self.assertEqual(set(sub["by_day"]), {"2026-12-11"})

    def test_an_unchanged_agent_is_not_emitted_again(self):
        self._capture()
        first = len([e for e in self._lines() if e["parent_id"]])
        self._capture()
        self.assertEqual(len([e for e in self._lines() if e["parent_id"]]), first)

    def test_a_grown_agent_is_emitted_again(self):
        self._capture()
        with open(self.agent, "a", encoding="utf-8") as fh:
            fh.write(_assistant_line("claude-haiku-5-5", "2026-12-11T03:00:00Z", msg_id="a2") + "\n")
        self._capture()
        again = [e for e in self._lines() if e["session_id"] == "agent-aaa"]
        self.assertEqual(len(again), 2)
        self.assertGreater(again[1]["cost_usd"], again[0]["cost_usd"])

    def test_an_unreadable_agent_never_loses_the_main_event(self):
        (self.project / "sess-1" / "subagents" / "agent-bad.jsonl").write_bytes(b"\xff\xfe\x00 not utf-8\n")
        self._capture()
        self.assertIn("sess-1", {e["session_id"] for e in self._lines()})

    def test_a_session_with_only_subagent_spend_still_records_them(self):
        self.transcript.write_text("", encoding="utf-8")
        self._capture()
        self.assertEqual({e["session_id"] for e in self._lines()}, {"agent-aaa", "agent-bbb"})

    def test_events_without_the_new_fields_keep_the_old_shape(self):
        rec = event_log.build_event("session-cost", session_id="s", model="m")
        for key in ("by_day", "agent_type", "source_bytes"):
            self.assertNotIn(key, rec)


if __name__ == "__main__":
    unittest.main()
