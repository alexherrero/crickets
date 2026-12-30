#!/usr/bin/env python3
"""Wiring tests for `--clean-writer`: what the commands, the writer agent and the reference
promise about one clean writer doing a task's writing.

Most of it is prose an agent follows, so each test pins the line that makes one promise.
test_loop_record.py proves who-wrote in the record.

stdlib only.
"""
from __future__ import annotations

import importlib.util
import io
import re
import shlex
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
import wiring_checks as wc  # noqa: E402

_ROOT = _HERE.parent
_DL = _ROOT / "src" / "development-lifecycle"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


lr = _load("loop_record", _DL / "scripts" / "loop_record.py")


def _read(relative: str) -> str:
    return (_DL / relative).read_text(encoding="utf-8")


DEVELOPER = _read("commands/developer-workflow.md")
CREATIVE = _read("commands/creative-workflow.md")
PLAN = _read("commands/plan.md")
WORK = _read("commands/work.md")
WORKER = _read("agents/worker.md")
WRITER = _read("agents/writer.md")
REFERENCE = _read("reference/clean-writer.md")


class TheFlagTests(unittest.TestCase):
    def test_both_commands_take_it_and_point_at_the_one_reference(self):
        for text in (DEVELOPER, CREATIVE):
            self.assertIn("--clean-writer", text.split("---", 2)[1])
            self.assertIn("`${CLAUDE_PLUGIN_ROOT}/reference/clean-writer.md`", text)
            self.assertRegex(text, r"loop_record\.py init --record <record>[^`]*\[--clean-writer\]`")

    def test_one_writer_agent_does_medium_and_large_and_a_small_task_never(self):
        for text in (DEVELOPER, CREATIVE):
            self.assertIn("at medium and large, a `writer` sub-agent (model sonnet) does the Make step", text)
            self.assertIn("A small task is written here even with the flag", text)
            self.assertIn("Without the flag, you write", text)
            self.assertEqual(wc.dispatches_without_a_model(text), [])

    def test_check_mode_ignores_it_and_says_so(self):
        self.assertIn("`--check` ignores the flag: say so in one line", DEVELOPER)


class PlanStepTests(unittest.TestCase):
    def test_a_plan_step_can_ask_and_is_never_given_it_unasked(self):
        self.assertIn("- **Flags:** --clean-writer", PLAN)
        self.assertIn("Never add it unasked", PLAN)

    def test_work_passes_it_on_and_the_writer_takes_the_implementers_place(self):
        self.assertIn("**Pass on the step's Flags.**", WORK)
        self.assertIn("never two writing at once", WORK)
        self.assertIn("You never write beside it", WORKER)


class BriefTests(unittest.TestCase):
    def setUp(self):
        self.brief = REFERENCE.split("## The brief", 1)[1].split("\n## ", 1)[0]

    def test_it_holds_the_five_parts(self):
        parts = re.findall(r"^\d\. \*\*(.+?)\*\*", self.brief, re.M)
        self.assertEqual(parts, ["The spec:", "The approach", "The files the writer may change.",
                                 "The repo's rules.", "The checks to run."])

    def test_it_leaves_out_the_conversation_and_the_opinions(self):
        self.assertIn("Leave out the conversation, your opinions, your reasons and your guesses", self.brief)


class WriterAgentTests(unittest.TestCase):
    def test_it_runs_the_checks_before_it_hands_back(self):
        self.assertIn("Before you hand back, run every check in the brief", WRITER)

    def test_it_may_not_commit_push_start_agents_or_mark_done(self):
        for line in ("Don't commit, push", "Don't start other agents", "Don't mark anything done"):
            self.assertIn(line, WRITER)
        tools = re.search(r"^tools: (.+)$", WRITER, re.M).group(1).split(", ")
        self.assertNotIn("Agent", tools)
        self.assertIn("Bash", tools)

    def test_a_block_is_a_question_not_a_guess(self):
        self.assertIn("don't guess", WRITER)
        self.assertIn("first line starts with `QUESTION:`", WRITER)
        self.assertIn("first line starts with `QUESTION:`", REFERENCE)


class LoopTests(unittest.TestCase):
    def test_the_same_writer_is_resumed_with_the_real_findings_only(self):
        self.assertIn("Resume the same writer", REFERENCE)
        self.assertIn("only the findings you sorted `real`", REFERENCE)
        for call in ("`SendMessage`", "`send_message`", "`invoke_subagent`"):
            self.assertIn(call, REFERENCE)

    def test_a_writer_that_cannot_be_resumed_is_replaced_and_the_report_says_so(self):
        part = REFERENCE.split("## When it can't be resumed", 1)[1]
        for needle in ("the saved brief", "the current change", "those findings", "--reason", "The done-report then says so"):
            self.assertIn(needle, part)

    def test_one_writer_at_a_time_and_the_main_session_keeps_its_hands_off(self):
        self.assertIn("**One writer at a time.**", REFERENCE)
        self.assertIn("**Change none of the task's files until the loop ends.**", REFERENCE)
        for text in (DEVELOPER, CREATIVE):
            self.assertIn("you change none of the task's files until the loop ends", text)

    def test_with_no_writer_the_main_session_writes_and_the_report_says_so(self):
        self.assertIn("If the app can't start a writer, you write", REFERENCE)
        self.assertIn("--by main-session --reason", REFERENCE)

    def calls(self, record):
        """The page's `loop_record.py wrote` calls, in order, as argument lists."""
        fill = {"<record>": record, "<model>": "sonnet", "<why>": "why",
                "<why the first couldn't be resumed>": "why"}
        out = []
        for span in re.findall(r"`loop_record\.py (wrote [^`]+)`", REFERENCE):
            args = shlex.split(span)
            out.append([fill.get(a, a) for a in args])
        self.assertGreaterEqual(len(out), 5)
        return out

    def run_on_a_fresh_record(self, *calls):
        with tempfile.TemporaryDirectory() as d:
            record = str(Path(d) / "loop.json")
            lr.save(record, lr.new_record("both", "large", clean_writer=True))
            for call in calls:
                call = [record if a == "r.json" else a for a in call]
                err = io.StringIO()
                with redirect_stderr(err):
                    self.assertEqual(lr.main(call), 0, "%s: %s" % (call, err.getvalue()))

    def test_each_record_call_is_accepted_at_the_point_the_page_gives_it(self):
        first, second_loop, no_start, replaced, taken_over = self.calls("r.json")[:5]
        self.run_on_a_fresh_record(first, second_loop)
        self.run_on_a_fresh_record(no_start)
        self.run_on_a_fresh_record(first, replaced, taken_over)

    def test_a_shared_record_says_how_the_second_loop_records_its_writer(self):
        self.assertIn("the second loop's writer needs a reason", REFERENCE)


class HeadTests(unittest.TestCase):
    def test_head_is_noted_before_every_turn_not_only_the_first(self):
        self.assertIn("Note it again each time before you resume a writer or start a new one", REFERENCE)
        self.assertIn("with what you noted before this turn", REFERENCE)


class HostTests(unittest.TestCase):
    def test_the_reference_reads_on_both_hosts(self):
        self.assertNotIn("CLAUDE_PLUGIN_ROOT", REFERENCE)
        for host in ("claude-code", "antigravity"):
            plugin = _ROOT / "dist" / host / "plugins" / "development-lifecycle"
            self.assertEqual((plugin / "reference" / "clean-writer.md").read_text(encoding="utf-8"), REFERENCE)
            self.assertTrue((plugin / "agents" / "writer.md").is_file(), host)


if __name__ == "__main__":
    unittest.main()
