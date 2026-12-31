#!/usr/bin/env python3
"""Tests for src/development-lifecycle/scripts/loop_record.py.

The loop's bookkeeping must be exact where a script can settle it: which reviews a
task of a given size and profile runs, in what order and on which tier; what a
round's findings are; when a pass stops; and when a run of reviews was theater.
A wrong pass list silently skips a review or runs one that should not run, and a
wrong stop rule either loops forever or stops with a real defect still open.

stdlib only.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
_SCRIPT = _ROOT / "src" / "development-lifecycle" / "scripts" / "loop_record.py"


def _load():
    spec = importlib.util.spec_from_file_location("loop_record", _SCRIPT)
    m = importlib.util.module_from_spec(spec)
    sys.modules["loop_record"] = m
    spec.loader.exec_module(m)
    return m


lr = _load()


def names(entries):
    return [e["name"] for e in entries]


def by_name(entries):
    return {e["name"]: e for e in entries}


def legacy_large_record():
    """A large build record as written before simplicity was folded into correctness: it
    carries a `simplicity` pass of its own, after correctness. Old records must stay readable."""
    rec = lr.new_record("build", "large")
    entry = {"name": "simplicity", "kind": "pass", "tier": "default", "reviewer": "cross-review",
             "rounds": []}
    i = [p["name"] for p in rec["passes"]].index("correctness")
    rec["passes"].insert(i + 1, entry)
    return rec


class PassListTests(unittest.TestCase):
    """Every size x profile."""

    def test_small_runs_no_reviews_for_any_profile(self):
        for profile in lr.PROFILES:
            self.assertEqual(lr.passes_for(profile, "small", security=True, prose=True), [])

    def test_medium_build_is_direction_one_pass_done_check(self):
        out = lr.passes_for("build", "medium")
        self.assertEqual(names(out), ["direction", "correctness", "done-check"])

    def test_large_build_is_direction_correctness_done_check(self):
        # Contract changed on purpose (unhobbling D1): simplicity is folded into correctness.
        out = lr.passes_for("build", "large")
        self.assertEqual(names(out), ["direction", "correctness", "done-check"])

    def test_no_build_size_runs_a_simplicity_pass(self):
        for profile in ("build", "both"):
            for size in lr.SIZES:
                self.assertNotIn("simplicity", names(lr.passes_for(profile, size, security=True)))

    def test_medium_create_takes_only_the_first_pass(self):
        out = lr.passes_for("create", "medium", prose=True)
        self.assertEqual(names(out), ["direction", "likeness", "done-check"])

    def test_large_create_non_prose_has_no_voice_pass(self):
        out = lr.passes_for("create", "large")
        self.assertEqual(names(out), ["direction", "likeness", "craft", "done-check"])

    def test_large_create_prose_has_voice_last_before_the_done_check(self):
        out = lr.passes_for("create", "large", prose=True)
        self.assertEqual(names(out), ["direction", "likeness", "craft", "voice", "done-check"])

    def test_prose_voice_can_be_turned_off(self):
        out = lr.passes_for("create", "large", prose=True, voice=False)
        self.assertNotIn("voice", names(out))

    def test_both_profile_runs_build_then_create(self):
        out = lr.passes_for("both", "large", prose=True)
        self.assertEqual(names(out), ["direction", "correctness", "likeness",
                                      "craft", "voice", "done-check"])

    def test_both_profile_at_medium_takes_the_first_pass_of_each(self):
        out = lr.passes_for("both", "medium")
        self.assertEqual(names(out), ["direction", "correctness", "likeness", "done-check"])

    def test_every_list_is_one_sequence_of_distinct_names(self):
        # Passes run one after another, never in parallel: a duplicate would be a second
        # run of the same reviewer, and the list is the order.
        for profile in lr.PROFILES:
            for size in lr.SIZES:
                out = names(lr.passes_for(profile, size, security=True, prose=True))
                self.assertEqual(len(out), len(set(out)), (profile, size, out))

    def test_unknown_profile_or_size_is_refused(self):
        with self.assertRaises(lr.RecordError):
            lr.passes_for("nope", "large")
        with self.assertRaises(lr.RecordError):
            lr.passes_for("build", "huge")


class SecurityPassTests(unittest.TestCase):
    def test_security_pass_follows_correctness_only_when_asked(self):
        without = names(lr.passes_for("build", "large"))
        with_sec = names(lr.passes_for("build", "large", security=True))
        self.assertNotIn("security", without)
        self.assertEqual(with_sec, ["direction", "correctness", "security", "done-check"])

    def test_security_runs_at_medium_too(self):
        out = names(lr.passes_for("build", "medium", security=True))
        self.assertEqual(out, ["direction", "correctness", "security", "done-check"])

    def test_security_is_never_added_at_small(self):
        self.assertEqual(lr.passes_for("build", "small", security=True), [])

    def test_security_is_a_claude_agent_with_no_tier(self):
        e = by_name(lr.passes_for("build", "large", security=True))["security"]
        self.assertEqual(e["reviewer"], "agent:security-auditor")
        self.assertIsNone(e["tier"])

    def test_security_does_not_attach_to_create_only_work(self):
        # Its trigger sits inside the build correctness pass; creative-workflow has none.
        self.assertNotIn("security", names(lr.passes_for("create", "large", security=True)))


class TierTests(unittest.TestCase):
    def test_direction_runs_on_the_high_tier(self):
        for size in ("medium", "large"):
            self.assertEqual(by_name(lr.passes_for("build", size))["direction"]["tier"], "high")

    def test_correctness_is_default_at_medium_and_high_at_large(self):
        self.assertEqual(by_name(lr.passes_for("build", "medium"))["correctness"]["tier"], "default")
        self.assertEqual(by_name(lr.passes_for("build", "large"))["correctness"]["tier"], "high")

    def test_other_review_passes_are_default_and_voice_is_wording(self):
        e = by_name(lr.passes_for("both", "large", prose=True))
        for n in ("likeness", "craft"):
            self.assertEqual(e[n]["tier"], "default", n)
        self.assertEqual(e["voice"]["tier"], "wording")

    def test_done_check_is_an_evaluator_with_no_tier(self):
        e = by_name(lr.passes_for("build", "medium"))["done-check"]
        self.assertEqual((e["reviewer"], e["tier"]), ("agent:evaluator", None))

    def test_every_tier_is_one_cross_review_knows(self):
        known = {"default", "high", "wording", None}
        text = (_ROOT / "src" / "code-review" / "scripts" / "cross-review.sh").read_text(encoding="utf-8")
        for t in known - {None}:
            self.assertIn("    %s)" % t, text, "cross-review.sh has no %r tier" % t)
        for profile in lr.PROFILES:
            for size in lr.SIZES:
                for e in lr.passes_for(profile, size, security=True, prose=True):
                    self.assertIn(e["tier"], known, e)


class FindingTests(unittest.TestCase):
    def setUp(self):
        self.rec = lr.new_record("build", "large")

    def test_a_finding_lands_in_the_latest_round(self):
        lr.open_round(self.rec, "correctness")
        lr.add_finding(self.rec, "correctness", "real", "src/a.py:12", "off by one")
        lr.open_round(self.rec, "correctness")
        lr.add_finding(self.rec, "correctness", "noise", "src/a.py:30-31", "naming")
        rounds = _pass(self.rec, "correctness")["rounds"]
        self.assertEqual([len(r["findings"]) for r in rounds], [1, 1])
        self.assertEqual(rounds[1]["findings"][0]["class"], "noise")

    def test_a_finding_with_no_cited_line_is_refused(self):
        lr.open_round(self.rec, "correctness")
        for bad in ("", "src/a.py", "a.py:", ":12", "a.py:x", "12"):
            with self.assertRaises(lr.RecordError, msg=bad):
                lr.add_finding(self.rec, "correctness", "real", bad, "x")

    def test_an_unknown_class_is_refused(self):
        lr.open_round(self.rec, "correctness")
        with self.assertRaises(lr.RecordError):
            lr.add_finding(self.rec, "correctness", "bug", "a.py:1", "x")

    def test_a_finding_without_text_is_refused(self):
        lr.open_round(self.rec, "correctness")
        with self.assertRaises(lr.RecordError):
            lr.add_finding(self.rec, "correctness", "real", "a.py:1", "  ")

    def test_adding_before_a_round_is_open_is_refused(self):
        with self.assertRaises(lr.RecordError):
            lr.add_finding(self.rec, "correctness", "real", "a.py:1", "x")

    def test_an_unknown_pass_is_refused_and_names_the_real_ones(self):
        with self.assertRaises(lr.RecordError) as ctx:
            lr.open_round(self.rec, "security")
        self.assertIn("correctness", str(ctx.exception))

    def test_a_refused_finding_leaves_the_record_unchanged(self):
        lr.open_round(self.rec, "correctness")
        before = json.dumps(self.rec, sort_keys=True)
        with self.assertRaises(lr.RecordError):
            lr.add_finding(self.rec, "correctness", "real", "nolineatall", "x")
        self.assertEqual(json.dumps(self.rec, sort_keys=True), before)


def _pass(rec, name):
    return next(p for p in rec["passes"] if p["name"] == name)


class StopRuleTests(unittest.TestCase):
    def setUp(self):
        self.rec = legacy_large_record()

    def _round(self, *classes, name="correctness"):
        lr.open_round(self.rec, name)
        for i, c in enumerate(classes):
            lr.add_finding(self.rec, name, c, "f.py:%d" % (i + 1), "finding %d" % i)

    def test_a_pass_with_no_round_yet_continues(self):
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "continue")

    def test_an_empty_round_is_done(self):
        self._round()
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "done")

    def test_a_round_with_a_real_finding_continues(self):
        self._round("real", "noise")
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "continue")

    def test_a_round_with_no_real_finding_is_done_whatever_else_it_holds(self):
        self._round("tradeoff", "misread", "noise")
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "done")

    def test_the_second_round_clean_ends_the_pass(self):
        self._round("real")
        self._round("noise")
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "done")

    def test_round_three_with_a_real_finding_escalates(self):
        self._round("real")
        self._round("real")
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "continue")
        self._round("real")
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "escalate")

    def test_round_three_clean_is_done_not_escalated(self):
        self._round("real")
        self._round("real")
        self._round("tradeoff")
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "done")

    def test_a_fourth_round_is_refused(self):
        self._round("real")
        self._round("real")
        self._round("real")
        with self.assertRaises(lr.RecordError):
            lr.open_round(self.rec, "correctness")

    def test_a_stopped_pass_refuses_another_round(self):
        self._round("noise")
        with self.assertRaises(lr.RecordError):
            lr.open_round(self.rec, "correctness")

    def test_passes_are_judged_independently(self):
        self._round("real")
        self._round(name="simplicity")
        self.assertEqual(lr.stop_verdict(self.rec, "correctness"), "continue")
        self.assertEqual(lr.stop_verdict(self.rec, "simplicity"), "done")


class AfterRoundThreeTests(unittest.TestCase):
    """Round 3 used to stop for the operator whenever it found something real, fixed or not:
    29 of 98 passes stopped and 27 were waved through (agentm task 237, D-O1)."""

    def _rounds(self, rec, name, count, fixed=True):
        for _ in range(count):
            lr.open_round(rec, name)
            lr.add_finding(rec, name, "real", "f.py:1", "bug", disposition="fixed" if fixed else None)

    def test_all_fixed_and_a_later_review_reads_it_carries_on(self):
        cases = (("build", {"security": True}, "correctness", "security"),
                 ("build", {}, "direction", "correctness"),
                 ("create", {}, "direction", "likeness"),
                 ("create", {}, "likeness", "craft"))
        for profile, flags, name, reader in cases:
            with self.subTest(profile=profile, name=name):
                rec = lr.new_record(profile, "large", **flags)
                self._rounds(rec, name, 3)
                self.assertEqual(lr.stop_verdict(rec, name), "carry-on")
                self.assertIn("3 round(s), carry-on: fixed in round 3, read next by %s" % reader,
                              lr.render_report(rec))
                self.assertIn("escalated: none", lr.render_report(rec))
                with self.assertRaises(lr.RecordError):
                    lr.open_round(rec, name)

    def test_the_verdict_holds_after_the_later_review_ran(self):
        rec = lr.new_record("build", "large", security=True)
        self._rounds(rec, "correctness", 3)
        lr.open_round(rec, "security")
        self.assertEqual(lr.stop_verdict(rec, "correctness"), "carry-on")

    def test_no_later_review_gets_one_more_round(self):
        # The done-check grades a list and the voice pass rewrites: neither reads a fix for defects.
        for profile, flags, name in (("build", {}, "correctness"), ("build", {"security": True}, "security"),
                                     ("create", {"prose": True}, "craft"), ("both", {}, "correctness"),
                                     ("build", {}, "done-check")):
            with self.subTest(profile=profile, name=name):
                rec = lr.new_record(profile, "large", **flags)
                self._rounds(rec, name, 3)
                self.assertEqual(lr.stop_verdict(rec, name), "continue")
                self.assertEqual(lr.open_round(rec, name), 4)
                self.assertEqual(lr.stop_verdict(rec, name), "done")

    def test_the_extra_round_stops_when_it_finds_something_real_even_if_fixed(self):
        rec = lr.new_record("build", "large")
        self._rounds(rec, "correctness", 4)
        self.assertEqual(lr.stop_verdict(rec, "correctness"), "escalate")
        with self.assertRaises(lr.RecordError):  # no fifth round
            lr.open_round(rec, "correctness")

    def test_a_finding_left_open_stops_with_or_without_a_later_review(self):
        for security in (True, False):
            with self.subTest(security=security):
                rec = lr.new_record("build", "large", security=security)
                self._rounds(rec, "correctness", 1, fixed=False)
                self._rounds(rec, "correctness", 2)
                self.assertEqual(lr.stop_verdict(rec, "correctness"), "escalate")
                lr.dispose(rec, "correctness", 1, 1, "fixed too")
                self.assertEqual(lr.stop_verdict(rec, "correctness"), "carry-on" if security else "continue")

    def test_a_decision_settles_a_finding_left_open_in_an_earlier_round(self):
        rec = lr.new_record("build", "large", security=True)
        self._rounds(rec, "correctness", 1, fixed=False)
        self._rounds(rec, "correctness", 2)
        lr.decide(rec, "correctness", "go on without it", OPERATOR)
        self.assertEqual(lr.stop_verdict(rec, "correctness"), "decided")
        self.assertNotIn("→ OPEN", lr.render_report(rec))

    def test_a_pass_with_two_readers_does_not_reopen_after_either(self):
        for reader in ("correctness", "likeness"):
            with self.subTest(reader=reader):
                rec = lr.new_record("both", "large")
                self._rounds(rec, "direction", 1)
                lr.open_round(rec, reader)
                with self.assertRaises(lr.RecordError):
                    lr.open_round(rec, "direction")

    def test_an_earlier_pass_does_not_reopen_once_its_reader_ran(self):
        rec = lr.new_record("build", "large", security=True)
        self._rounds(rec, "correctness", 1)
        lr.open_round(rec, "security")
        with self.assertRaises(lr.RecordError) as cm:
            lr.open_round(rec, "correctness")
        self.assertIn("already run", str(cm.exception))


class WrongDirectionTests(unittest.TestCase):
    def setUp(self):
        self.rec = lr.new_record("build", "medium")
        lr.open_round(self.rec, "direction")

    def _wrong(self):
        lr.add_finding(self.rec, "direction", "real", "approach.md:1", "cannot reach line 2", wrong_direction=True)

    def test_it_stops_in_any_round_until_the_operator_answers(self):
        self._wrong()
        self.assertEqual(lr.stop_verdict(self.rec, "direction"), "escalate")
        with self.assertRaises(lr.RecordError):
            lr.open_round(self.rec, "direction")
        for quote in (None, "", "ok"):
            with self.assertRaises(lr.RecordError):
                lr.dispose(self.rec, "direction", 1, 1, "approach rewritten", quote)
        self.assertEqual(lr.stop_verdict(self.rec, "direction"), "escalate")
        lr.dispose(self.rec, "direction", 1, 1, "approach rewritten", "use the second way")
        self.assertIn('approach rewritten (operator said: "use the second way")', lr.render_report(self.rec))
        self.assertEqual(lr.stop_verdict(self.rec, "direction"), "continue")
        self.assertEqual(lr.open_round(self.rec, "direction"), 2)

    def test_the_operator_can_decide_to_go_ahead_anyway(self):
        self._wrong()
        lr.decide(self.rec, "direction", "go ahead anyway", OPERATOR)
        self.assertEqual(lr.stop_verdict(self.rec, "direction"), "decided")

    def test_the_mark_is_for_a_real_direction_finding_with_no_disposition(self):
        lr.open_round(self.rec, "correctness")
        for name, cls, disposition in (("correctness", "real", None), ("direction", "noise", None),
                                       ("direction", "real", "fixed")):
            with self.assertRaises(lr.RecordError):
                lr.add_finding(self.rec, name, cls, "a.md:1", "x", disposition, wrong_direction=True)


class DoubtTheaterTests(unittest.TestCase):
    def setUp(self):
        self.rec = legacy_large_record()

    def _round(self, name, *classes):
        lr.open_round(self.rec, name)
        for i, c in enumerate(classes):
            lr.add_finding(self.rec, name, c, "f.py:%d" % (i + 1), "finding")

    def test_two_rounds_of_findings_and_no_real_one_is_theater(self):
        self._round("correctness", "noise")
        self._round("simplicity", "misread", "tradeoff")
        self.assertTrue(lr.doubt_theater(self.rec))

    def test_one_round_of_findings_is_not_theater(self):
        self._round("correctness", "noise")
        self.assertFalse(lr.doubt_theater(self.rec))

    def test_empty_rounds_are_not_theater(self):
        self._round("correctness")
        self._round("simplicity")
        self.assertFalse(lr.doubt_theater(self.rec))

    def test_a_real_finding_anywhere_clears_it(self):
        self._round("correctness", "real")
        self._round("correctness", "noise")
        self._round("simplicity", "noise")
        self.assertFalse(lr.doubt_theater(self.rec))

    def test_two_noise_rounds_in_one_pass_count(self):
        # A hand-edited or imported record can hold them; the flag reads the rounds as
        # written, not how they were reached.
        finding = {"class": "noise", "line": "f.py:1", "text": "x"}
        _pass(self.rec, "correctness")["rounds"] = [{"n": 1, "findings": [finding]},
                                                    {"n": 2, "findings": [dict(finding)]}]
        self.assertTrue(lr.doubt_theater(self.rec))


class RecordFileTests(unittest.TestCase):
    def test_round_trip_through_json(self):
        rec = lr.new_record("create", "large", prose=True)
        lr.open_round(rec, "voice")
        lr.add_finding(rec, "voice", "real", "docs/a.md:3", "stiff")
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "nested" / "loop.json")
            lr.save(path, rec)
            self.assertEqual(lr.load(path), rec)
            self.assertEqual([p.name for p in Path(d, "nested").iterdir()], ["loop.json"])

    def test_a_record_that_is_not_ours_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            for body in ("not json", "[]", '{"version": 9, "passes": []}', '{"version": 1}'):
                p.write_text(body, encoding="utf-8")
                with self.assertRaises(lr.RecordError, msg=body):
                    lr.load(str(p))
            with self.assertRaises(lr.RecordError):
                lr.load(str(Path(d) / "missing.json"))

    def test_status_counts_classes_and_names_each_verdict(self):
        rec = lr.new_record("build", "large")
        lr.open_round(rec, "correctness")
        lr.add_finding(rec, "correctness", "real", "a.py:1", "x")
        lr.add_finding(rec, "correctness", "noise", "a.py:2", "y")
        s = lr.status(rec)
        self.assertEqual(s["findings"], {"real": 1, "tradeoff": 0, "misread": 0, "noise": 1})
        self.assertEqual({p["name"]: p["verdict"] for p in s["passes"]}["correctness"], "continue")
        self.assertFalse(s["doubt_theater"])


class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = lr.main(list(argv))
        return rc, out.getvalue(), err.getvalue()

    def test_passes_prints_json(self):
        rc, out, _ = self.run_cli("passes", "--profile", "build", "--size", "medium")
        self.assertEqual(rc, 0)
        self.assertEqual(names(json.loads(out)), ["direction", "correctness", "done-check"])

    def test_a_full_loop_through_the_cli(self):
        with tempfile.TemporaryDirectory() as d:
            rec = str(Path(d) / "loop.json")
            self.assertEqual(self.run_cli("init", "--record", rec, "--profile", "build", "--size", "large")[0], 0)
            rc, out, _ = self.run_cli("open-round", "--record", rec, "--pass", "correctness")
            self.assertEqual((rc, out.strip()), (0, "1"))
            rc, _, _ = self.run_cli("add", "--record", rec, "--pass", "correctness", "--class", "real",
                                    "--line", "src/a.py:9", "--text", "null deref")
            self.assertEqual(rc, 0)
            self.assertEqual(self.run_cli("stop", "--record", rec, "--pass", "correctness")[1].strip(), "continue")
            for _ in range(2):
                self.run_cli("open-round", "--record", rec, "--pass", "correctness")
                self.run_cli("add", "--record", rec, "--pass", "correctness", "--class", "real",
                             "--line", "src/a.py:9", "--text", "still there")
            rc, out, _ = self.run_cli("stop", "--record", rec, "--pass", "correctness")
            self.assertEqual((rc, out.strip()), (3, "escalate"))
            rc, out, _ = self.run_cli("status", "--record", rec)
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["findings"]["real"], 3)

    def test_init_never_overwrites_a_record(self):
        with tempfile.TemporaryDirectory() as d:
            rec = str(Path(d) / "loop.json")
            self.assertEqual(self.run_cli("init", "--record", rec, "--profile", "build", "--size", "small")[0], 0)
            rc, _, err = self.run_cli("init", "--record", rec, "--profile", "build", "--size", "large")
            self.assertEqual(rc, 2)
            self.assertIn("already exists", err)

    def test_bad_input_exits_2_with_a_message(self):
        with tempfile.TemporaryDirectory() as d:
            rec = str(Path(d) / "loop.json")
            self.run_cli("init", "--record", rec, "--profile", "build", "--size", "large")
            rc, _, err = self.run_cli("add", "--record", rec, "--pass", "correctness", "--class", "real",
                                      "--line", "no-line", "--text", "x")
            self.assertEqual(rc, 2)
            self.assertIn("path:LINE", err)
            self.assertEqual(self.run_cli("passes", "--profile", "nope", "--size", "large")[0], 2)

    def test_the_report_is_written_as_utf8_even_on_a_cp1252_console(self):
        # The report prints an arrow. A Windows console's code page cannot encode it, so
        # the script must not trust the console: it reconfigures its own stdout.
        rec = build_record()
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")
            lr.save(path, rec)
            env = dict(os.environ, PYTHONIOENCODING="cp1252")
            env.pop("PYTHONUTF8", None)
            p = subprocess.run([sys.executable, str(_SCRIPT), "report", "--record", path],
                               capture_output=True, env=env)
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        self.assertIn("\u2192".encode("utf-8"), p.stdout)

    def test_runs_as_a_script(self):
        p = subprocess.run([sys.executable, str(_SCRIPT), "passes", "--profile", "create", "--size", "large",
                            "--prose"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("voice", names(json.loads(p.stdout)))


_GOLDEN = _HERE / "fixtures" / "loop_record"


def build_record():
    """A large developer-workflow run: two rounds of correctness, one of simplicity, a tradeoff kept."""
    rec = legacy_large_record()
    lr.add_requirement(rec, "`parse()` returns an empty list for empty input", "met",
                       "tests/test_parser.py::test_empty_input passes (gate output on disk)")
    lr.add_requirement(rec, "the CLI exits 2 on a missing file", "not-met",
                       "src/cli.py:41 raises FileNotFoundError, which exits 1")
    lr.open_round(rec, "direction")
    lr.open_round(rec, "correctness")
    lr.add_finding(rec, "correctness", "real", "src/parser.py:88", "an empty line ends the loop early")
    lr.add_finding(rec, "correctness", "noise", "src/parser.py:12", "import order")
    lr.dispose(rec, "correctness", 1, 1, "fixed in the next commit")
    lr.open_round(rec, "correctness")
    lr.add_finding(rec, "correctness", "tradeoff", "src/parser.py:60-64", "reads the whole file into memory")
    lr.open_round(rec, "simplicity")
    lr.add_finding(rec, "simplicity", "real", "src/parser.py:101", "dead branch left behind")
    lr.add_not_checked(rec, "behaviour on Windows line endings")
    return rec


def create_record():
    """A creative-workflow run on prose: likeness and voice ran, craft never did."""
    rec = lr.new_record("create", "large", prose=True)
    lr.add_requirement(rec, "the sprite sheet has 8 walk frames", "met",
                       "assets/walk.png is 8 frames wide at 32 px (asset check output)")
    lr.open_round(rec, "likeness")
    lr.add_finding(rec, "likeness", "misread", "assets/walk.png:1", "says the palette has 12 colours; it has 9")
    lr.open_round(rec, "voice")
    lr.add_pair(rec, "reference/walk-ref.png", "assets/walk.png")
    lr.add_playtest(rec, "the walk loops without a visible hitch at 12 fps")
    lr.add_playtest(rec, "the sprite reads clearly on the dark background")
    return rec


def empty_record():
    """A medium run whose one pass came back clean. Still says what it did not check."""
    rec = lr.new_record("build", "medium")
    lr.add_requirement(rec, "`greet()` returns the name it was given", "met", "tests/test_greet.py passes")
    lr.open_round(rec, "direction")
    lr.open_round(rec, "correctness")
    lr.add_not_checked(rec, "behaviour with a non-ASCII name")
    return rec


class ReportTests(unittest.TestCase):
    def assertGolden(self, name, text):
        golden = (_GOLDEN / name).read_text(encoding="utf-8")
        self.assertEqual(text, golden, "report drifted from fixtures/loop_record/%s" % name)

    def test_build_report_matches_the_golden_file(self):
        self.assertGolden("build.report.md", lr.render_report(build_record()))

    def test_create_report_matches_the_golden_file(self):
        self.assertGolden("create.report.md", lr.render_report(create_record()))

    def test_a_clean_run_still_lists_what_was_not_checked(self):
        text = lr.render_report(empty_record())
        self.assertGolden("empty.report.md", text)
        self.assertIn("## Not checked", text)
        self.assertIn("- behaviour with a non-ASCII name", text)
        self.assertIn("round 1 · no findings", text)

    def test_not_checked_is_never_left_out(self):
        rec = lr.new_record("build", "medium")
        for name in ("direction", "correctness", "done-check"):
            lr.open_round(rec, name)
        text = lr.render_report(rec)
        self.assertIn("## Not checked", text)
        self.assertIn("Nothing recorded as unchecked.", text)

    def test_a_small_run_says_no_review_ran(self):
        text = lr.render_report(lr.new_record("build", "small"))
        self.assertIn("No review ran: free checks only (size: small).", text)
        self.assertIn("Every review: this size runs free checks only.", text)

    def test_a_pass_that_never_ran_is_named_in_both_places(self):
        text = lr.render_report(create_record())
        self.assertIn("### craft — never ran", text)
        self.assertIn("- craft: the review never ran", text)

    def test_the_done_check_is_not_listed_as_never_run(self):
        # It grades this report, so at report time it cannot have run.
        for rec in (build_record(), create_record(), empty_record()):
            self.assertNotIn("done-check", lr.render_report(rec))

    def test_an_undisposed_real_finding_reads_open_and_is_counted(self):
        text = lr.render_report(build_record())
        self.assertIn("`src/parser.py:101` — dead branch left behind → OPEN", text)
        self.assertIn("1 real finding(s) open", text)

    def test_a_disposition_replaces_the_default(self):
        text = lr.render_report(build_record())
        self.assertIn("an empty line ends the loop early → fixed in the next commit", text)

    def test_default_dispositions_by_class(self):
        text = lr.render_report(build_record())
        self.assertIn("import order → dismissed: noise", text)
        self.assertIn("reads the whole file into memory → accepted tradeoff", text)

    def test_a_build_report_has_no_create_sections(self):
        text = lr.render_report(build_record())
        self.assertNotIn("Paired images", text)
        self.assertNotIn("Playtest", text)

    def test_the_report_reads_without_changing_the_record(self):
        rec = build_record()
        before = json.dumps(rec, sort_keys=True)
        lr.render_report(rec)
        self.assertEqual(json.dumps(rec, sort_keys=True), before)

    def test_escalated_passes_and_theater_show_in_the_result_line(self):
        rec = lr.new_record("build", "large")
        for _ in range(3):
            lr.open_round(rec, "correctness")
            lr.add_finding(rec, "correctness", "real", "a.py:1", "still broken")
        self.assertIn("escalated: correctness", lr.render_report(rec))
        rec = legacy_large_record()
        lr.open_round(rec, "correctness")
        lr.add_finding(rec, "correctness", "noise", "a.py:1", "x")
        lr.open_round(rec, "simplicity")
        lr.add_finding(rec, "simplicity", "noise", "a.py:2", "y")
        self.assertIn("doubt theater: yes", lr.render_report(rec))


OPERATOR = "yes, go ahead"  # the operator's own words, quoted


class DecideTests(unittest.TestCase):
    """The operator's call on a pass with a real finding standing: go ahead past a
    direction finding, or accept a round-3 fix no further round reviewed."""

    def test_an_escalated_pass_the_operator_accepts_reads_decided(self):
        rec = lr.new_record("build", "large")
        for _ in range(3):
            lr.open_round(rec, "correctness")
            lr.add_finding(rec, "correctness", "real", "a.py:1", "still broken")
        self.assertEqual(lr.stop_verdict(rec, "correctness"), "escalate")
        lr.decide(rec, "correctness", "accept the round-3 fix without a fourth round", OPERATOR)
        self.assertEqual(lr.stop_verdict(rec, "correctness"), "decided")
        text = lr.render_report(rec)
        self.assertIn("escalated: none", text)
        self.assertIn("decided by the operator: correctness", text)
        self.assertIn("3 round(s), decided by the operator: accept the round-3 fix without a fourth round", text)

    def test_a_direction_go_ahead_stops_the_pass_and_no_round_opens_after_it(self):
        rec = lr.new_record("build", "medium")
        lr.open_round(rec, "direction")
        lr.add_finding(rec, "direction", "real", "approach.md:1", "a/ stripped from rename lines")
        lr.decide(rec, "direction", "go ahead with the fix, no recheck", OPERATOR)
        self.assertEqual(lr.stop_verdict(rec, "direction"), "decided")
        with self.assertRaises(lr.RecordError):
            lr.open_round(rec, "direction")
        # nothing slips into a decided pass unseen
        with self.assertRaises(lr.RecordError):
            lr.add_finding(rec, "direction", "real", "approach.md:2", "added after decide")
        # and a second decision cannot rewrite the first
        with self.assertRaises(lr.RecordError):
            lr.decide(rec, "direction", "something else", OPERATOR)
        self.assertEqual(_pass(rec, "direction")["decision"], "go ahead with the fix, no recheck")

    def test_the_standing_finding_reads_decided_not_open(self):
        rec = lr.new_record("build", "medium")
        lr.open_round(rec, "direction")
        lr.add_finding(rec, "direction", "real", "a.md:1", "wrong")
        lr.add_finding(rec, "direction", "real", "a.md:2", "fixed already", disposition="fixed in the approach")
        lr.decide(rec, "direction", "go ahead", OPERATOR)
        self.assertEqual(lr._open_real(rec), 0)
        text = lr.render_report(rec)
        self.assertIn("0 real finding(s) open", text)
        self.assertIn("wrong → decided by the operator: go ahead", text)
        self.assertIn("fixed already → fixed in the approach", text)
        self.assertNotIn("OPEN", text)

    def test_there_is_nothing_to_decide_without_a_real_finding(self):
        rec = lr.new_record("build", "medium")
        with self.assertRaises(lr.RecordError):
            lr.decide(rec, "direction", "go ahead", OPERATOR)
        lr.open_round(rec, "direction")
        lr.add_finding(rec, "direction", "noise", "approach.md:1", "wording")
        with self.assertRaises(lr.RecordError):
            lr.decide(rec, "direction", "go ahead", OPERATOR)
        lr.open_round(rec, "correctness")
        lr.add_finding(rec, "correctness", "real", "a.py:1", "x")
        with self.assertRaises(lr.RecordError):
            lr.decide(rec, "correctness", "  ")

    def test_an_agent_cannot_close_its_own_round_without_the_operators_words(self):
        # U7: 23 of 26 `decide` passes were the agent's own closures. Without a quoted
        # operator message `decide` is refused, so round 3 escalates as designed.
        rec = lr.new_record("build", "large")
        for _ in range(3):
            lr.open_round(rec, "correctness")
            lr.add_finding(rec, "correctness", "real", "a.py:1", "still broken")
        for quote in (None, "", "   ", '""', "ok", "....", "????", "-...-"):
            with self.subTest(quote=quote):
                with self.assertRaises(lr.RecordError) as cm:
                    lr.decide(rec, "correctness", "accept the fix", quote)
                self.assertIn("operator's own message", str(cm.exception))
        self.assertEqual(lr.stop_verdict(rec, "correctness"), "escalate")
        self.assertNotIn("decision", _pass(rec, "correctness"))
        lr.decide(rec, "correctness", "accept the fix", '"Yes, accept the fix."')
        self.assertEqual(_pass(rec, "correctness")["decision_quote"], "Yes, accept the fix.")
        self.assertIn('(operator said: "Yes, accept the fix.")', lr.render_report(rec))

    def test_the_cli_refuses_decide_without_an_operator_quote(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")
            run = lambda *a: lr.main(list(a))
            with redirect_stdout(io.StringIO()):
                run("init", "--record", path, "--profile", "build", "--size", "large")
                for _ in range(3):
                    run("open-round", "--record", path, "--pass", "correctness")
                    run("add", "--record", path, "--pass", "correctness", "--class", "real",
                        "--line", "a.py:1", "--text", "x")
            with redirect_stderr(io.StringIO()):
                try:
                    code = run("decide", "--record", path, "--pass", "correctness", "--decision", "accept the fix")
                except SystemExit as exc:  # argparse's own refusal of the missing flag
                    code = exc.code
            self.assertEqual(code, 2)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run("stop", "--record", path, "--pass", "correctness"), 3)

    def test_decide_through_the_cli_makes_stop_exit_0(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")
            run = lambda *a: lr.main(list(a))
            with redirect_stdout(io.StringIO()):
                run("init", "--record", path, "--profile", "build", "--size", "large")
                for _ in range(3):
                    run("open-round", "--record", path, "--pass", "correctness")
                    run("add", "--record", path, "--pass", "correctness", "--class", "real",
                        "--line", "a.py:1", "--text", "x")
                self.assertEqual(run("stop", "--record", path, "--pass", "correctness"), 3)
                self.assertEqual(run("decide", "--record", path, "--pass", "correctness",
                                     "--decision", "accept the fix",
                                     "--operator-quote", "yes, accept the fix"), 0)
                out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(run("stop", "--record", path, "--pass", "correctness"), 0)
            self.assertEqual(out.getvalue().strip(), "decided")


class AcceptTests(unittest.TestCase):
    """A coordinator's acceptance of an escalated pass's last fixes: never the operator's (task 121)."""

    READ = "read both commits; test_parser passes"

    def _escalated(self, name="correctness", fixed=True, **mark):
        """Four rounds, each with a real finding: the extra round found one too."""
        rec = lr.new_record("create" if name == "likeness" else "build", "medium")
        for n in range(1, 5):
            lr.open_round(rec, name)
            lr.add_finding(rec, name, "real", "a.py:%d" % n, "bug %d" % n,
                           disposition="fixed" if fixed or n < 4 else None, **(mark if n == 4 else {}))
        self.assertEqual(lr.stop_verdict(rec, name), "escalate")
        return rec

    def _refused(self, rec, name, needle):
        before = json.dumps(rec)
        with self.assertRaises(lr.RecordError) as cm:
            lr.accept(rec, name, ["abc1234"], self.READ)
        self.assertIn(needle, str(cm.exception))
        self.assertEqual(json.dumps(rec), before)

    def test_it_is_recorded_as_the_coordinators_and_never_as_the_operators(self):
        for name in ("correctness", "likeness"):
            with self.subTest(name=name):
                rec = self._escalated(name)
                lr.accept(rec, name, ["abc1234", "def5678"], self.READ)
                self.assertEqual(lr.stop_verdict(rec, name), "accepted")
                self.assertEqual(_pass(rec, name)["acceptance"],
                                 {"by": "coordinator", "commits": ["abc1234", "def5678"], "read": self.READ})
                self.assertNotIn("decision", _pass(rec, name))
                text = lr.render_report(rec)
                self.assertIn("accepted by the coordinator, not read by the operator: %s ·" % name, text)
                self.assertIn("4 round(s), accepted by the coordinator, not read by the operator: %s "
                              "(commits: abc1234, def5678)" % self.READ, text)
                self.assertIn("escalated: none", text)
                self.assertNotIn("decided by the operator", text)
                self.assertNotIn("operator said", text)

    def test_a_finding_that_is_not_fixed_is_refused(self):
        self._refused(self._escalated(fixed=False), "correctness", "not fixed")

    def test_a_finding_left_open_in_an_earlier_round_is_refused(self):
        rec = self._escalated()
        del _pass(rec, "correctness")["rounds"][0]["findings"][0]["disposition"]
        self._refused(rec, "correctness", "not fixed")

    def test_a_wrong_direction_is_refused_answered_or_not(self):
        rec = lr.new_record("build", "medium")
        lr.open_round(rec, "direction")
        lr.add_finding(rec, "direction", "real", "approach.md:1", "wrong file", wrong_direction=True)
        self._refused(rec, "direction", "the operator decides it")
        lr.dispose(rec, "direction", 1, 1, "revised", OPERATOR)
        self._refused(rec, "direction", "the operator decides it")

    def test_a_security_finding_is_refused_in_any_pass_and_any_round(self):
        self._refused(self._escalated(security_finding=True), "correctness", "security finding")
        rec = self._escalated()
        _pass(rec, "correctness")["rounds"][0]["findings"][0]["security_finding"] = True
        self._refused(rec, "correctness", "security finding")
        rec = lr.new_record("build", "medium", security=True)
        for n in range(4):
            lr.open_round(rec, "security")
            lr.add_finding(rec, "security", "real", "a.py:1", "injection", disposition="fixed")
        self.assertEqual(lr.stop_verdict(rec, "security"), "escalate")
        self._refused(rec, "security", "the operator decides it")

    def test_the_done_check_is_refused(self):
        self._refused(self._escalated("done-check"), "done-check", "the operator decides it")

    def test_a_pass_that_did_not_escalate_has_nothing_to_accept(self):
        rec = lr.new_record("build", "medium")
        self._refused(rec, "correctness", "nothing to accept")
        for n in range(3):
            lr.open_round(rec, "correctness")
            lr.add_finding(rec, "correctness", "real", "a.py:1", "bug", disposition="fixed")
        self._refused(rec, "correctness", "reads continue")  # the extra round is still owed
        lr.open_round(rec, "correctness")
        self._refused(rec, "correctness", "reads done")
        rec = self._escalated()
        lr.decide(rec, "correctness", "accept it", OPERATOR)
        self._refused(rec, "correctness", "reads decided")

    def test_it_needs_the_commits_and_what_was_read(self):
        for commits, read in (([], self.READ), (["HEAD"], self.READ), (["abc1234", "x"], self.READ),
                              (["abc1234\n"], self.READ),
                              (["abc1234"], " ")):
            with self.subTest(commits=commits, read=read):
                rec = self._escalated()
                with self.assertRaises(lr.RecordError):
                    lr.accept(rec, "correctness", commits, read)
                self.assertEqual(lr.stop_verdict(rec, "correctness"), "escalate")

    def test_an_accepted_pass_is_closed_but_the_operator_can_still_decide(self):
        rec = self._escalated()
        lr.accept(rec, "correctness", ["abc1234"], self.READ)
        with self.assertRaisesRegex(lr.RecordError, "has stopped \\(accepted\\)"):
            lr.open_round(rec, "correctness")
        with self.assertRaisesRegex(lr.RecordError, "was accepted by the coordinator"):
            lr.add_finding(rec, "correctness", "real", "a.py:9", "slipped in")
        self._refused(rec, "correctness", "reads accepted")
        lr.decide(rec, "correctness", "keep it", OPERATOR)
        self.assertEqual(lr.stop_verdict(rec, "correctness"), "decided")
        self.assertNotIn("accepted by the coordinator", lr.render_report(rec))

    def test_the_security_mark_is_for_a_real_finding(self):
        rec = lr.new_record("build", "medium")
        lr.open_round(rec, "correctness")
        with self.assertRaises(lr.RecordError):
            lr.add_finding(rec, "correctness", "noise", "a.py:1", "x", security_finding=True)

    def test_through_the_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")

            def run(*args):
                out = io.StringIO()
                with redirect_stdout(out), redirect_stderr(out):
                    code = lr.main([args[0], "--record", path] + list(args[1:]))
                return code, out.getvalue().strip()

            def escalate(*mark):
                if os.path.exists(path):
                    os.unlink(path)
                run("init", "--profile", "build", "--size", "medium")
                for _ in range(4):
                    run("open-round", "--pass", "correctness")
                    self.assertEqual(run("add", "--pass", "correctness", "--class", "real", "--line", "a.py:1",
                                         "--text", "x", "--disposition", "fixed", *mark)[0], 0)
                self.assertEqual(run("stop", "--pass", "correctness"), (3, "escalate"))

            accept = ("accept", "--pass", "correctness", "--commits", "abc1234", "def5678", "--read", self.READ)
            escalate("--security-finding")
            self.assertEqual(run(*accept)[0], 2)
            self.assertEqual(run("stop", "--pass", "correctness"), (3, "escalate"))
            escalate()
            self.assertEqual(run(*accept)[0], 0)
            self.assertEqual(run("stop", "--pass", "correctness"), (0, "accepted"))
            self.assertIn('"verdict": "accepted"', run("status")[1])


class WroteTests(unittest.TestCase):
    """Each record says who wrote the change."""

    def test_without_the_flag_init_records_the_main_session_at_once(self):
        for size in lr.SIZES:
            rec = lr.new_record("build", size)
            self.assertEqual(rec["wrote"], [{"by": "main-session"}])

    def test_a_small_task_that_asked_is_recorded_as_the_main_sessions_with_why(self):
        rec = lr.new_record("build", "small", clean_writer=True)
        self.assertEqual(rec["wrote"], [{"by": "main-session", "reason": lr.SMALL_TASK_REASON}])
        self.assertEqual(lr.not_ready(rec), "")
        self.assertIn("Written by: main session: a small task is always written in the main session",
                      lr.render_report(rec))

    def test_a_record_that_asked_is_not_ready_until_it_says_who_wrote(self):
        for review in lr.REVIEW_MODES:
            for size in ("medium", "large"):
                rec = lr.new_record("build", size, review=review, clean_writer=True)
                for entry in rec["passes"]:
                    if entry["kind"] == "done-check":
                        lr.open_round(rec, entry["name"])
                self.assertIn("who wrote", lr.not_ready(rec), (size, review))
                self.assertIn("Written by: nobody recorded yet", lr.render_report(rec))
                lr.add_wrote(rec, "writer", "sonnet")
                self.assertEqual(lr.not_ready(rec), "", (size, review))
                self.assertIn("Written by: writer (sonnet)", lr.render_report(rec))

    def test_every_later_entry_and_every_fallback_needs_a_reason(self):
        rec = lr.new_record("build", "large", clean_writer=True)
        with self.assertRaises(lr.RecordError):
            lr.add_wrote(rec, "main-session")
        lr.add_wrote(rec, "writer")
        for by in lr.WRITERS:
            with self.assertRaises(lr.RecordError):
                lr.add_wrote(rec, by, "sonnet", "  ")
        lr.add_wrote(rec, "writer", "sonnet", "the first could not be resumed")
        lr.add_wrote(rec, "main-session", reason="no writer could start")
        self.assertIn("Written by: writer; then writer (sonnet): the first could not be resumed; "
                      "then main session: no writer could start", lr.render_report(rec))
        with self.assertRaises(lr.RecordError):
            lr.add_wrote(rec, "worker", reason="x")

    def test_an_older_record_loads_passes_ready_and_reports_not_recorded(self):
        rec = lr.new_record("build", "medium")
        del rec["wrote"]
        lr.open_round(rec, "done-check")
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")
            lr.save(path, rec)
            old = lr.load(path)
        self.assertNotIn("wrote", old)
        self.assertEqual(lr.not_ready(old), "")
        self.assertIn("Written by: not recorded (this record predates the field)", lr.render_report(old))

    def test_a_malformed_wrote_is_refused_with_a_message(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")
            for bad in (None, "writer", {"by": "writer"}, ["writer"], [{}], [{"by": "worker"}]):
                rec = lr.new_record("build", "medium")
                rec["wrote"] = bad
                lr.save(path, rec)
                err = io.StringIO()
                with redirect_stdout(io.StringIO()), redirect_stderr(err):
                    self.assertEqual(lr.main(["report", "--record", path]), 2, repr(bad))
                self.assertIn("has a wrote that is not", err.getvalue())

    def test_a_plan_record_points_at_the_step_records_and_lists_who_fixed(self):
        rec = lr.new_plan_record("build")
        self.assertEqual(lr.not_ready(rec), "")
        self.assertIn("Written by: each step's own record names its writer\n", lr.render_report(rec))
        lr.add_wrote(rec, "writer", "sonnet")
        self.assertIn("Written by: each step's own record names its writer. Fixes in this review: writer (sonnet)",
                      lr.render_report(rec))

    def test_the_cli_takes_the_flag_and_the_verb(self):
        def run(*argv):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                return lr.main(list(argv)), out.getvalue(), err.getvalue()

        with tempfile.TemporaryDirectory() as d:
            rec = str(Path(d) / "loop-t.json")
            self.assertEqual(run("init", "--record", rec, "--profile", "build", "--size", "medium",
                                 "--review", "per-plan", "--clean-writer")[0], 0)
            ready = ("ready", "--slug", "t", "--plan", str(Path(d) / "plan.md"))
            self.assertEqual(run(*ready)[0], 1)
            rc, _, err = run("wrote", "--record", rec, "--by", "main-session")
            self.assertEqual(rc, 2)
            self.assertIn("--reason", err)
            self.assertEqual(run("wrote", "--record", rec, "--by", "writer", "--model", "sonnet")[0], 0)
            self.assertEqual(run(*ready)[0], 0)
            self.assertIn("Written by: writer (sonnet)", run("report", "--record", rec)[1])


class RequirementReplaceTests(unittest.TestCase):
    def test_recording_a_line_again_replaces_its_entry(self):
        rec = lr.new_record("build", "medium")
        lr.add_requirement(rec, "tests pass", "met", "40 passed")
        lr.add_requirement(rec, "check-all is green", "met", "24 of 25")
        lr.add_requirement(rec, " tests pass ", "met", "42 passed after round 3")
        self.assertEqual([(r["text"], r["evidence"]) for r in rec["requirements"]],
                         [("tests pass", "42 passed after round 3"), ("check-all is green", "24 of 25")])
        self.assertIn("2 of 2 requirements met", lr.render_report(rec))


class AddSecurityTests(unittest.TestCase):
    def test_it_goes_after_correctness_and_before_the_done_check(self):
        rec = lr.new_record("build", "large")
        self.assertTrue(lr.add_security(rec))
        self.assertEqual(names(rec["passes"]), ["direction", "correctness", "security", "done-check"])
        self.assertTrue(rec["security"])

    def test_the_result_is_what_init_with_security_would_have_made(self):
        for size in ("medium", "large"):
            late = lr.new_record("build", size)
            lr.add_security(late)
            self.assertEqual(late["passes"], lr.new_record("build", size, security=True)["passes"])

    def test_adding_it_twice_changes_nothing(self):
        rec = lr.new_record("build", "medium", security=True)
        before = json.dumps(rec, sort_keys=True)
        self.assertFalse(lr.add_security(rec))
        self.assertEqual(json.dumps(rec, sort_keys=True), before)

    def test_it_keeps_the_rounds_already_recorded(self):
        rec = lr.new_record("build", "large")
        lr.open_round(rec, "correctness")
        lr.add_finding(rec, "correctness", "real", "a.py:1", "x")
        lr.add_security(rec)
        self.assertEqual(len(_pass(rec, "correctness")["rounds"][0]["findings"]), 1)

    def test_small_and_create_only_records_refuse_it(self):
        for rec in (lr.new_record("build", "small"), lr.new_record("create", "large")):
            with self.assertRaises(lr.RecordError):
                lr.add_security(rec)

    def test_the_cli_says_added_then_already_there(self):
        with tempfile.TemporaryDirectory() as d:
            rec = str(Path(d) / "loop.json")
            run = CliTests.run_cli
            run(None, "init", "--record", rec, "--profile", "build", "--size", "large")
            self.assertEqual(run(None, "add-security", "--record", rec)[1].strip(), "added")
            self.assertEqual(run(None, "add-security", "--record", rec)[1].strip(), "already there")


class ReportInputTests(unittest.TestCase):
    def setUp(self):
        self.build = lr.new_record("build", "large")
        self.create = lr.new_record("create", "large")

    def test_a_requirement_needs_evidence_met_or_not(self):
        for status in ("met", "not-met"):
            with self.assertRaises(lr.RecordError, msg=status):
                lr.add_requirement(self.build, "it works", status, "  ")

    def test_an_unknown_requirement_status_is_refused(self):
        with self.assertRaises(lr.RecordError):
            lr.add_requirement(self.build, "it works", "partly", "saw it")

    def test_pairs_and_playtest_belong_to_creative_workflow(self):
        with self.assertRaises(lr.RecordError):
            lr.add_pair(self.build, "ref.png", "made.png")
        with self.assertRaises(lr.RecordError):
            lr.add_playtest(self.build, "feels right")
        lr.add_pair(self.create, "ref.png", "made.png")
        lr.add_playtest(self.create, "feels right")
        self.assertEqual(len(self.create["pairs"]), 1)

    def test_a_pair_needs_both_paths(self):
        with self.assertRaises(lr.RecordError):
            lr.add_pair(self.create, "ref.png", " ")

    def test_dispose_refuses_a_missing_round_or_finding(self):
        lr.open_round(self.build, "correctness")
        lr.add_finding(self.build, "correctness", "real", "a.py:1", "x")
        with self.assertRaises(lr.RecordError):
            lr.dispose(self.build, "correctness", 2, 1, "fixed")
        with self.assertRaises(lr.RecordError):
            lr.dispose(self.build, "correctness", 1, 2, "fixed")
        with self.assertRaises(lr.RecordError):
            lr.dispose(self.build, "correctness", 1, 1, " ")

    def test_an_older_record_without_the_new_keys_still_loads_and_reports(self):
        rec = lr.new_record("build", "small")
        for key in ("requirements", "not_checked", "pairs", "playtest"):
            del rec[key]
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "old.json")
            Path(path).write_text(json.dumps(rec), encoding="utf-8")
            text = lr.render_report(lr.load(path))
        self.assertIn("No requirements were recorded.", text)

    def test_the_cli_builds_and_prints_a_report(self):
        with tempfile.TemporaryDirectory() as d:
            rec = str(Path(d) / "loop.json")
            run = CliTests.run_cli
            self.assertEqual(run(None, "init", "--record", rec, "--profile", "create", "--size", "medium")[0], 0)
            self.assertEqual(run(None, "requirement", "--record", rec, "--text", "it matches",
                                 "--status", "met", "--evidence", "side by side")[0], 0)
            self.assertEqual(run(None, "pair", "--record", rec, "--reference", "r.png", "--made", "m.png")[0], 0)
            self.assertEqual(run(None, "playtest", "--record", rec, "--text", "plays")[0], 0)
            self.assertEqual(run(None, "not-checked", "--record", rec, "--text", "sound")[0], 0)
            self.assertEqual(run(None, "open-round", "--record", rec, "--pass", "likeness")[0], 0)
            self.assertEqual(run(None, "add", "--record", rec, "--pass", "likeness", "--class", "real",
                                 "--line", "m.png:1", "--text", "wrong hue", "--disposition", "fixed")[0], 0)
            self.assertEqual(run(None, "dispose", "--record", rec, "--pass", "likeness", "--round", "1",
                                 "--finding", "1", "--disposition", "fixed in the repaint")[0], 0)
            rc, out, _ = run(None, "report", "--record", rec)
        self.assertEqual(rc, 0)
        for want in ("1 of 1 requirements met", "→ fixed in the repaint", "- sound",
                     "reference `r.png` · made `m.png`", "- [ ] plays"):
            self.assertIn(want, out)


class RecordPlacementTests(unittest.TestCase):
    """The record lands beside the spec, so a task's loop history is not lost with /tmp."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.task = Path(self._td.name) / "projects" / "demo" / "tasks" / "001-do-it"
        self.task.mkdir(parents=True)
        self.plan = self.task / "plan.md"
        self.plan.write_text("# plan\n", encoding="utf-8")

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = lr.main(list(argv))
        return code, out.getvalue().strip(), err.getvalue()

    def test_path_is_beside_the_plan_and_the_spec(self):
        code, out, _ = self.run_cli("path", "--slug", "step-1", "--plan", str(self.plan))
        self.assertEqual((code, out), (0, str(self.task / "loop-step-1.json")))

    def test_path_with_no_plan_is_the_repos_harness_folder(self):
        code, out, _ = self.run_cli("path", "--slug", "step-1", "--project-root", self._td.name)
        self.assertEqual((code, out), (0, str(Path(self._td.name) / ".harness" / "loop-step-1.json")))

    def test_path_needs_a_plan_or_a_root_and_a_clean_slug(self):
        self.assertEqual(self.run_cli("path", "--slug", "step-1")[0], 2)
        self.assertEqual(self.run_cli("path", "--slug", "Bad Slug", "--plan", str(self.plan))[0], 2)

    def test_must_exist_exits_1_until_the_record_is_there(self):
        args = ("path", "--slug", "s", "--plan", str(self.plan), "--must-exist")
        code, _out, err = self.run_cli(*args)
        self.assertEqual(code, 1)
        self.assertIn("no record at", err)
        _, target, _ = self.run_cli("path", "--slug", "s", "--plan", str(self.plan))
        self.assertEqual(self.run_cli("init", "--record", target, "--profile", "build", "--size", "small")[0], 0)
        self.assertEqual(self.run_cli(*args)[0], 0)

    def test_ready_needs_the_record_and_a_done_check_that_passed(self):
        ready = ("ready", "--slug", "s", "--plan", str(self.plan))
        _, rec, _ = self.run_cli("path", "--slug", "s", "--plan", str(self.plan))
        code, out, _ = self.run_cli(*ready)
        self.assertEqual(code, 1)
        self.assertIn("no record at", out)
        self.run_cli("init", "--record", rec, "--profile", "build", "--size", "medium")
        self.run_cli("open-round", "--record", rec, "--pass", "correctness")  # every review ran, the check did not
        code, out, _ = self.run_cli(*ready)
        self.assertEqual(code, 1)
        self.assertIn("no verdict", out)
        self.run_cli("open-round", "--record", rec, "--pass", "done-check")
        self.run_cli("add", "--record", rec, "--pass", "done-check", "--class", "real", "--line", "spec.md:3",
                     "--text", "line 3 not recorded", "--disposition", "recorded")
        code, out, _ = self.run_cli(*ready)
        self.assertEqual(code, 1)  # NEEDS_WORK, fixed but not graded again
        self.assertIn("has not passed", out)
        self.run_cli("open-round", "--record", rec, "--pass", "done-check")
        self.assertEqual(self.run_cli(*ready), (0, "ready", ""))

    def test_a_record_with_no_done_check_is_ready(self):
        for extra in (("--size", "small"), ("--size", "large", "--review", "per-plan")):
            slug = "s%d" % len(extra)
            _, rec, _ = self.run_cli("path", "--slug", slug, "--plan", str(self.plan))
            self.assertEqual(self.run_cli("init", "--record", rec, "--profile", "build", *extra)[0], 0)
            self.assertEqual(self.run_cli("ready", "--slug", slug, "--plan", str(self.plan))[0], 0, extra)

    def test_the_cli_marks_and_settles_a_wrong_direction(self):
        _, rec, _ = self.run_cli("path", "--slug", "s", "--plan", str(self.plan))
        self.run_cli("init", "--record", rec, "--profile", "build", "--size", "medium")
        self.run_cli("open-round", "--record", rec, "--pass", "direction")
        self.assertEqual(self.run_cli("add", "--record", rec, "--pass", "direction", "--class", "real", "--line",
                                      "a.md:1", "--text", "wrong files", "--wrong-direction")[0], 0)
        self.assertEqual(self.run_cli("stop", "--record", rec, "--pass", "direction")[:2], (3, "escalate"))
        fix = ("dispose", "--record", rec, "--pass", "direction", "--round", "1", "--finding", "1",
               "--disposition", "rewritten")
        self.assertEqual(self.run_cli(*fix)[0], 2)
        self.assertEqual(self.run_cli(*fix, "--operator-quote", "yes, the other files")[0], 0)
        self.assertEqual(self.run_cli("stop", "--record", rec, "--pass", "direction")[:2], (0, "continue"))

    def test_a_work_style_run_leaves_a_record_with_the_cross_review_field(self):
        """What /work's step does: place, init, review a pass, say how it ran, check the record is there."""
        _, rec, _ = self.run_cli("path", "--slug", "s", "--plan", str(self.plan))
        self.assertEqual(self.run_cli("init", "--record", rec, "--profile", "build", "--size", "medium")[0], 0)
        self.assertEqual(self.run_cli("open-round", "--record", rec, "--pass", "direction")[0], 0)
        self.assertEqual(self.run_cli("cross-review", "--record", rec, "--pass", "direction", "--ran",
                                      "self-review", "--reason", "agy timed out after 180s")[0], 0)
        self.assertEqual(self.run_cli("path", "--slug", "s", "--plan", str(self.plan), "--must-exist")[0], 0)
        saved = json.loads(Path(rec).read_text(encoding="utf-8"))
        self.assertEqual(Path(rec).parent, self.task)
        self.assertEqual(saved["cross_review"], {"ran": "self-review",
                                                 "reason": "direction: agy timed out after 180s"})
        self.assertIn("- self-review", self.run_cli("report", "--record", rec)[1])


class CrossReviewFieldTests(unittest.TestCase):
    def test_a_new_medium_record_has_not_recorded_one_yet(self):
        rec = lr.new_record("build", "medium")
        self.assertEqual(rec["cross_review"]["ran"], "none")
        self.assertIn("recorded yet", rec["cross_review"]["reason"])

    def test_a_small_record_says_no_review_ran_at_this_size(self):
        self.assertEqual(lr.new_record("build", "small")["cross_review"],
                         {"ran": "none", "reason": lr.NO_REVIEW_REASON})

    def test_the_weakest_pass_sets_the_record(self):
        rec = legacy_large_record()
        lr.set_cross_review(rec, "direction", "cross-model")
        self.assertEqual(rec["cross_review"]["ran"], "cross-model")
        lr.set_cross_review(rec, "correctness", "self-review", "agy missing")
        self.assertEqual(rec["cross_review"], {"ran": "self-review", "reason": "correctness: agy missing"})
        lr.set_cross_review(rec, "simplicity", "none", "material over the ceiling")
        self.assertEqual(rec["cross_review"]["ran"], "none")

    def test_all_cross_model_reads_cross_model_with_no_reason(self):
        rec = lr.new_record("build", "medium")
        lr.set_cross_review(rec, "direction", "cross-model")
        self.assertEqual(rec["cross_review"], {"ran": "cross-model", "reason": ""})

    def test_a_fallback_needs_its_reason_and_a_known_value(self):
        rec = lr.new_record("build", "medium")
        with self.assertRaises(lr.RecordError):
            lr.set_cross_review(rec, "direction", "self-review")
        with self.assertRaises(lr.RecordError):
            lr.set_cross_review(rec, "direction", "gemini", "x")

    def test_the_reviewing_model_is_kept_per_pass_rolled_up_and_reported(self):
        with tempfile.TemporaryDirectory() as t:
            rec = os.path.join(t, "loop-x.json")
            lr.main(["init", "--record", rec, "--profile", "build", "--size", "large"])
            for name, model in (("direction", "Gemini Neon (High)"), ("correctness", "Gemini Helium (High)")):
                code = lr.main(["cross-review", "--record", rec, "--pass", name, "--ran", "cross-model",
                                "--reviewed-by", model])
                self.assertEqual(code, 0)
            saved = lr.load(rec)
            self.assertEqual({p["name"]: p["cross_review"]["model"] for p in saved["passes"] if p.get("cross_review")},
                             {"direction": "Gemini Neon (High)", "correctness": "Gemini Helium (High)"})
            self.assertEqual(saved["cross_review"]["model"], "Gemini Neon (High), Gemini Helium (High)")
            self.assertIn("- cross-model (Gemini Neon (High), Gemini Helium (High))", lr.render_report(saved))

    def test_a_review_that_never_ran_has_no_model(self):
        rec = lr.new_record("build", "medium")
        with self.assertRaises(lr.RecordError):
            lr.set_cross_review(rec, "direction", "none", "no reviewer", "Gemini Neon (High)")

    def test_only_a_cross_review_pass_takes_one(self):
        rec = lr.new_record("build", "medium")
        with self.assertRaises(lr.RecordError):
            lr.set_cross_review(rec, "done-check", "cross-model")
        with self.assertRaises(lr.RecordError):
            lr.set_cross_review(rec, "nope", "cross-model")

    def test_an_old_record_without_the_field_still_loads_and_reports(self):
        rec = lr.new_record("build", "medium")
        del rec["cross_review"]
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "old.json")
            Path(path).write_text(json.dumps(rec), encoding="utf-8")
            loaded = lr.load(path)
        self.assertNotIn("cross_review", loaded)
        self.assertIn("Not recorded", lr.render_report(loaded))

    def test_a_malformed_field_is_refused(self):
        rec = lr.new_record("build", "medium")
        rec["cross_review"] = {"ran": "maybe"}
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "bad.json")
            Path(path).write_text(json.dumps(rec), encoding="utf-8")
            with self.assertRaises(lr.RecordError):
                lr.load(path)


class CommandWiringTests(unittest.TestCase):
    """The commands tell the loop to place the record beside the spec and fill the cross-review field."""

    def text(self, name):
        return (_ROOT / "src" / "development-lifecycle" / "commands" / name).read_text(encoding="utf-8")

    def test_build_and_creative_workflow_place_the_record_with_path_and_never_in_scratch(self):
        for name in ("developer-workflow.md", "creative-workflow.md"):
            t = self.text(name)
            self.assertIn("loop_record.py path --slug", t, name)
            self.assertIn("Never keep the record in the scratch folder", t, name)
            self.assertIn("loop_record.py cross-review --record <record>", t, name)

    def test_developer_workflow_records_the_degraded_reason_for_the_direction_check_too(self):
        t = self.text("developer-workflow.md")
        self.assertIn("--pass direction --ran cross-model", t)
        self.assertIn("--ran self-review --reason", t)

    def test_work_will_not_mark_a_loop_step_done_without_the_record(self):
        t = self.text("work.md")
        self.assertIn("loop_record.py\" ready --slug <slug> --plan <plan>", t)
        self.assertIn("do not mark the step done until it exits 0", t)
        self.assertIn("small` included", t)


class ReviewModeTests(unittest.TestCase):
    """The per-plan switch: a step still writes its record, with no review passes."""

    def test_per_step_is_the_default(self):
        self.assertEqual(lr.new_record("build", "large")["review"], "per-step")

    def test_per_plan_gives_a_step_no_passes_at_any_size(self):
        for profile in lr.PROFILES:
            for size in lr.SIZES:
                self.assertEqual(lr.passes_for(profile, size, security=True, prose=True, review="per-plan"), [])

    def test_an_unknown_review_mode_is_refused(self):
        with self.assertRaises(lr.RecordError):
            lr.passes_for("build", "large", review="sometimes")

    def test_a_per_plan_step_record_says_why_it_has_no_review(self):
        rec = lr.new_record("build", "large", review="per-plan")
        self.assertEqual(rec["cross_review"], {"ran": "none", "reason": lr.PER_PLAN_REASON})
        text = lr.render_report(rec)
        self.assertIn("No per-step review", text)
        self.assertNotIn("free checks only", text)
        self.assertIn("loop-plan-review.json", text)

    def test_security_on_a_per_plan_step_is_remembered_not_added_as_a_pass(self):
        rec = lr.new_record("build", "large", review="per-plan")
        self.assertTrue(lr.add_security(rec))
        self.assertTrue(rec["security"])
        self.assertEqual(rec["passes"], [])
        self.assertFalse(lr.add_security(rec))

    def test_a_small_per_plan_step_still_refuses_security(self):
        with self.assertRaises(lr.RecordError):
            lr.add_security(lr.new_record("build", "small", review="per-plan"))

    def test_a_record_with_no_review_field_reads_as_per_step(self):
        rec = lr.new_record("build", "medium")
        for key in ("review", "scope", "created", "updated"):
            del rec[key]
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "old.json")
            Path(path).write_text(json.dumps(rec), encoding="utf-8")
            loaded = lr.load(path)
        self.assertEqual(loaded.get("review", "per-step"), "per-step")
        self.assertIn("### correctness — never ran", lr.render_report(loaded))

    def test_a_record_with_a_bad_review_value_is_refused(self):
        rec = lr.new_record("build", "medium")
        rec["review"] = "whenever"
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bad.json")
            Path(path).write_text(json.dumps(rec), encoding="utf-8")
            with self.assertRaises(lr.RecordError):
                lr.load(path)

    def test_save_stamps_updated_and_keeps_created(self):
        rec = lr.new_record("build", "medium")
        rec["updated"] = "2000-01-01T00:00:00Z"
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "r.json")
            lr.save(path, rec)
            back = lr.load(path)
        self.assertEqual(back["created"], rec["created"])
        self.assertNotEqual(back["updated"], "2000-01-01T00:00:00Z")


class PlanRecordTests(unittest.TestCase):
    def test_a_build_plan_gets_correctness_on_the_high_tier_and_nothing_else(self):
        rec = lr.new_plan_record("build")
        self.assertEqual(names(rec["passes"]), ["correctness"])
        self.assertEqual(rec["passes"][0]["tier"], "high")
        self.assertEqual((rec["scope"], rec["review"]), ("plan", "per-plan"))

    def test_security_follows_correctness(self):
        self.assertEqual(names(lr.new_plan_record("build", security=True)["passes"]), ["correctness", "security"])

    def test_create_and_both_plans(self):
        self.assertEqual(names(lr.new_plan_record("create")["passes"]), ["likeness"])
        self.assertEqual(names(lr.new_plan_record("both")["passes"]), ["correctness", "likeness"])

    def test_it_runs_the_same_rounds_and_stop_rule(self):
        rec = lr.new_plan_record("build")
        lr.open_round(rec, "correctness")
        lr.add_finding(rec, "correctness", "real", "a.py:1", "broken")
        self.assertEqual(lr.stop_verdict(rec, "correctness"), "continue")
        self.assertIn("Scope: plan", lr.render_report(rec))

    def test_the_shape_comes_from_the_step_records_beside_the_plan(self):
        with tempfile.TemporaryDirectory() as d:
            lr.save(os.path.join(d, "loop-a.json"), lr.new_record("build", "medium", review="per-plan"))
            self.assertEqual(lr.plan_shape_from_dir(d), ("build", False))
            sec = lr.new_record("build", "large", security=True, review="per-plan")
            lr.save(os.path.join(d, "loop-b.json"), sec)
            self.assertEqual(lr.plan_shape_from_dir(d), ("build", True))
            lr.save(os.path.join(d, "loop-c.json"), lr.new_record("create", "medium", review="per-plan"))
            self.assertEqual(lr.plan_shape_from_dir(d), ("both", True))

    def test_the_plan_record_itself_is_not_a_step(self):
        with tempfile.TemporaryDirectory() as d:
            lr.save(os.path.join(d, "loop-a.json"), lr.new_record("build", "medium", review="per-plan"))
            lr.save(os.path.join(d, "loop-plan-review.json"), lr.new_plan_record("create"))
            self.assertEqual(lr.plan_shape_from_dir(d), ("build", False))

    def test_no_step_records_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(lr.RecordError):
                lr.plan_shape_from_dir(d)


class ReviewModeCliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(_SCRIPT), *args], capture_output=True, text=True)

    def test_init_review_per_plan_then_plan_scope_and_path(self):
        with tempfile.TemporaryDirectory() as d:
            plan = os.path.join(d, "plan.md")
            Path(plan).write_text("x", encoding="utf-8")
            step = os.path.join(d, "loop-s1.json")
            p = self.run_cli("init", "--record", step, "--profile", "build", "--size", "medium",
                             "--review", "per-plan")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(json.loads(Path(step).read_text())["passes"], [])
            where = self.run_cli("path", "--plan-review", "--plan", plan)
            self.assertEqual(where.stdout.strip(), os.path.join(d, "loop-plan-review.json"))
            self.assertEqual(self.run_cli("path", "--plan-review", "--plan", plan, "--must-exist").returncode, 1)
            p = self.run_cli("init", "--scope", "plan", "--record", where.stdout.strip(), "--from-dir", d)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(self.run_cli("path", "--plan-review", "--plan", plan, "--must-exist").returncode, 0)
            st = self.run_cli("stop", "--record", where.stdout.strip(), "--pass", "correctness")
            self.assertEqual((st.returncode, st.stdout.strip()), (0, "continue"))

    def test_plan_scope_needs_from_dir_and_step_scope_needs_profile_and_size(self):
        with tempfile.TemporaryDirectory() as d:
            rec = os.path.join(d, "r.json")
            self.assertEqual(self.run_cli("init", "--scope", "plan", "--record", rec).returncode, 2)
            self.assertEqual(self.run_cli("init", "--record", rec, "--profile", "build").returncode, 2)

    def test_passes_with_review_per_plan_prints_nothing_to_run(self):
        p = self.run_cli("passes", "--profile", "build", "--size", "large", "--review", "per-plan")
        self.assertEqual(json.loads(p.stdout), [])

    def test_path_needs_a_slug_or_plan_review_and_not_both(self):
        self.assertEqual(self.run_cli("path", "--project-root", ".").returncode, 2)
        self.assertEqual(self.run_cli("path", "--project-root", ".", "--slug", "x", "--plan-review").returncode, 2)


class SourceTests(unittest.TestCase):
    def test_stdlib_only_and_no_agentm(self):
        text = _SCRIPT.read_text(encoding="utf-8")
        for bad in ("agentm", "harness_memory", "process_seam", "vault"):
            self.assertNotIn(bad, text.lower().replace("no agentm, no vault", ""), bad)


def seated(rec, seats=None):
    """Every seat of the council recorded as run."""
    for seat in seats or lr.SEATS["correctness"]:
        lr.set_seat(rec, "correctness", seat, "yes", "a-model")
    return rec


class CouncilTests(unittest.TestCase):
    """`init --council`: who was asked to review round one, and who reported what."""

    def council(self, size="large", profile="build", **kw):
        rec = lr.new_record(profile, size, council=True, **kw)
        if rec["passes"]:
            lr.open_round(rec, "direction")
            lr.open_round(rec, "correctness")
        return rec

    def add(self, rec, cls="real", seats=("bugs",), shows=None, name="correctness"):
        lr.add_finding(rec, name, cls, "a.py:1", "a fault", seats=list(seats), shows=shows)

    def refused(self, call, words):
        with self.assertRaises(lr.RecordError) as caught:
            call()
        self.assertIn(words, str(caught.exception))

    def test_the_passes_and_the_round_limit_are_the_same_with_and_without(self):
        for profile in lr.PROFILES:
            for size in lr.SIZES:
                for review in lr.REVIEW_MODES:
                    with_it = lr.new_record(profile, size, True, review=review, council=True)
                    without = lr.new_record(profile, size, True, review=review)
                    self.assertEqual([{k: v for k, v in e.items() if k != "seats"} for e in with_it["passes"]], without["passes"])
        for rec in (self.council(), lr.new_record("build", "large")):
            if not rec["passes"][1]["rounds"]:
                lr.open_round(rec, "direction")
                lr.open_round(rec, "correctness")
            seen = []
            while True:
                first = "seats" in rec["passes"][1] and len(rec["passes"][1]["rounds"]) == 1
                self.add(rec, seats=("bugs",) if first else ())
                seen.append(lr.stop_verdict(rec, "correctness"))
                if seen[-1] != "continue":
                    break
                lr.open_round(rec, "correctness")
            self.assertEqual(seen, ["continue", "continue", "escalate"])

    def test_medium_and_large_seat_the_correctness_and_likeness_passes_only(self):
        for profile, seated_passes in (("build", ["correctness"]), ("create", ["likeness"]),
                                       ("both", ["correctness", "likeness"])):
            for size in ("medium", "large"):
                rec = lr.new_record(profile, size, True, council=True)
                self.assertEqual([e["name"] for e in rec["passes"] if "seats" in e], seated_passes)

    def test_where_the_council_has_no_round_the_record_and_report_say_why(self):
        for rec, why in ((lr.new_record("build", "small", council=True), "a small task runs no reviews"),
                         (lr.new_record("build", "large", review="per-plan", council=True), "reviewed once"),
                         (lr.new_record("create", "large", prose=True, council=True),
                          "the council is for visual work, and this is writing"),
                         (lr.new_record("create", "large", council=True, sound=True),
                          "the council is for visual work, and this is sound")):
            self.assertIn(why, rec["no_council"])
            self.assertIn("Council: no round, because ", lr.render_report(rec))
            self.assertEqual([e for e in rec["passes"] if "seats" in e], [])

    def test_a_seat_says_how_it_ran_and_why(self):
        rec = self.council()
        for ran, by, reason, words in (("yes", "", "", "--by"), ("stand-in", "x", "", "--reason"),
                                       ("stand-in", "", "y", "--by"), ("no", "", "", "--reason"), ("maybe", "x", "y", "--ran")):
            self.refused(lambda: lr.set_seat(rec, "correctness", "bugs", ran, by, reason), words)
        self.refused(lambda: lr.set_seat(rec, "correctness", "art", "yes", "x"), "--seat must be one of")
        self.refused(lambda: lr.set_seat(rec, "direction", "bugs", "yes", "x"), "has no council")
        self.refused(lambda: lr.set_seat(lr.new_record("build", "large"), "correctness", "bugs", "yes", "x"), "has no council")

    def test_a_later_call_for_a_seat_replaces_the_earlier_one(self):
        rec = self.council()
        lr.set_seat(rec, "correctness", "bugs", "no", reason="signed out")
        lr.set_seat(rec, "correctness", "bugs", "yes", "gemini")
        self.assertEqual(rec["passes"][1]["seats"], {"bugs": {"ran": "yes", "by": "gemini"}})

    def test_round_one_findings_name_their_seats_and_no_other_round_does(self):
        rec = self.council()
        self.refused(lambda: self.add(rec, seats=()), "needs --seat")
        self.refused(lambda: self.add(rec, seats=("art",)), "--seat must be one of")
        self.refused(lambda: self.add(rec, "noise", seats=("bugs",), name="direction"), "round 1 of a council pass")
        self.add(rec, seats=("bugs", "security", "bugs"))
        self.add(rec, seats=("main-session",))
        self.assertEqual([f["seats"] for f in rec["passes"][1]["rounds"][0]["findings"]], [["bugs", "security"], ["main-session"]])
        lr.open_round(rec, "correctness")
        self.refused(lambda: self.add(rec), "round 1 of a council pass")
        self.add(rec, seats=())

    def test_a_seat_that_didnt_run_reported_nothing(self):
        rec = self.council()
        lr.set_seat(rec, "correctness", "security", "no", reason="it failed twice")
        self.refused(lambda: self.add(rec, seats=("security",)), "reported nothing")
        self.add(rec, seats=("bugs",))  # a seat not recorded yet may be recorded after
        self.refused(lambda: lr.set_seat(rec, "correctness", "bugs", "no", reason="x"), "so it did run")

    def test_a_real_finding_from_the_tech_lead_alone_shows_something(self):
        rec = self.council()
        self.refused(lambda: self.add(rec, seats=("tech-lead",)), "needs --shows")
        self.refused(lambda: self.add(rec, seats=("bugs",), shows="simpler"), "--shows is for")
        self.refused(lambda: self.add(rec, seats=("tech-lead",), shows="nicer"), "--shows must be one of")
        self.refused(lambda: self.add(rec, seats=("tech-lead", "main-session")), "needs --shows")
        self.add(rec, "noise", seats=("tech-lead",))
        self.add(rec, seats=("tech-lead", "bugs"))
        self.add(rec, seats=("tech-lead",), shows="weak-test")
        self.assertEqual(rec["passes"][1]["rounds"][0]["findings"][-1]["shows"], "weak-test")

    def test_the_step_isnt_ready_until_every_seat_is_accounted_for(self):
        rec = self.council()
        lr.open_round(rec, "done-check")
        lr.set_seat(rec, "correctness", "bugs", "yes", "gemini")
        self.assertIn("(tech-lead, security)", lr.not_ready(rec))
        seated(rec)
        self.assertEqual(lr.not_ready(rec), "")

    def test_the_report_shows_each_seat_and_each_findings_seats(self):
        rec = self.council()
        lr.set_seat(rec, "correctness", "bugs", "stand-in", "a-model", "Gemini timed out")
        lr.set_seat(rec, "correctness", "tech-lead", "yes", "opus")
        lr.set_seat(rec, "correctness", "security", "no", reason="it failed twice")
        self.add(rec, seats=("bugs", "tech-lead"))
        self.add(rec, seats=("tech-lead",), shows="simpler")
        report = lr.render_report(rec)
        for line in ("- seat bugs · a stand-in ran (a-model): Gemini timed out · 1 finding(s)",
                     "- seat tech-lead · ran (opus) · 2 finding(s)",
                     "- seat security · did not run: it failed twice · 0 finding(s)",
                     "- round 1 · real · `a.py:1` (bugs, tech-lead) — a fault → OPEN",
                     "- round 1 · real · `a.py:1` (tech-lead; shows simpler) — a fault → OPEN"):
            self.assertIn(line, report)

    def test_a_record_from_before_still_loads_is_ready_and_reports(self):
        rec = lr.new_record("build", "large")
        lr.open_round(rec, "direction")
        lr.open_round(rec, "correctness")
        lr.add_finding(rec, "correctness", "noise", "a.py:1", "a nit")
        lr.open_round(rec, "done-check")
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")
            lr.save(path, rec)
            old = lr.load(path)
        self.assertEqual(lr.not_ready(old), "")
        report = lr.render_report(old)
        self.assertNotIn("seat", report)
        self.assertNotIn("Council", report)
        self.assertIn("- round 1 · noise · `a.py:1` — a nit → dismissed: noise", report)

    def test_malformed_seats_are_refused_with_a_message(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")
            for seats, at in (([], 1), ({"bugs": "yes"}, 1), ({"bugs": {"ran": "maybe"}}, 1), ({"bugs": {"ran": "yes"}}, 0)):
                rec = lr.new_record("build", "large", council=True)
                rec["passes"][at]["seats"] = seats
                lr.save(path, rec)
                self.refused(lambda: lr.load(path), "has seats that are not")

    def test_seats_that_dont_belong_are_refused_with_a_message(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")
            for at, seats in ((0, {}), (0, {"bugs": {"ran": "yes"}}), (1, {"art": {"ran": "yes"}})):
                rec = lr.new_record("build", "large", council=True)
                rec["passes"][at]["seats"] = seats
                lr.save(path, rec)
                self.refused(lambda: lr.load(path), "has seats that are not")
            for at, seats in ((1, "bugs"), (1, ["art"]), (1, [1]), (0, ["bugs"])):
                rec = self.council()
                rec["passes"][at]["rounds"][0]["findings"].append(
                    {"class": "noise", "line": "a.py:1", "text": "t", "seats": seats})
                lr.save(path, rec)
                self.refused(lambda: lr.load(path), "finding whose seats")

    def test_a_malformed_pass_is_refused_with_a_message_and_exit_2(self):
        finding = {"class": "noise", "line": "a.py:1", "text": "t", "seats": [["bugs"], {}]}
        for passes in ([1], [{"name": "correctness"}], [{"name": "correctness", "seats": {}}], [{"name": ["x"], "rounds": []}], [{"name": "correctness", "rounds": None}],
                       [{"name": "correctness", "rounds": [1]}], [{"name": "correctness", "rounds": [{"findings": None}]}],
                       [{"name": "correctness", "rounds": [{"findings": [1]}]}],
                       [{"name": "correctness", "rounds": [{"findings": [finding]}]}]):
            with self.subTest(passes=passes), tempfile.TemporaryDirectory() as d:
                path = str(Path(d) / "loop.json")
                Path(path).write_text(json.dumps({"version": lr.RECORD_VERSION, "passes": passes}), encoding="utf-8")
                err = io.StringIO()
                with redirect_stderr(err), redirect_stdout(io.StringIO()):
                    self.assertEqual(lr.main(["status", "--record", path]), 2)
                    os.replace(path, str(Path(d) / "loop-step.json"))
                    self.assertEqual(lr.main(["ready", "--slug", "step", "--plan", str(Path(d) / "plan.md")]), 2)
                self.assertIn("loop_record: the record", err.getvalue())

    def test_from_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "loop.json")

            def run(*args):
                return subprocess.run([sys.executable, str(_SCRIPT), *args, "--record", path], capture_output=True, text=True)

            self.assertEqual(run("init", "--profile", "build", "--size", "medium", "--council").returncode, 0)
            for name in ("direction", "correctness"):
                self.assertEqual(run("open-round", "--pass", name).returncode, 0)
            self.assertEqual(run("seat", "--pass", "correctness", "--seat", "bugs", "--ran", "yes", "--by", "m").returncode, 0)
            finding = ["add", "--pass", "correctness", "--class", "real", "--line", "a.py:1", "--text", "t"]
            self.assertEqual(run(*finding).returncode, 2)
            self.assertEqual(run(*finding, "--seat", "bugs", "--seat", "tech-lead").returncode, 0)
            self.assertEqual(run(*finding, "--seat", "tech-lead", "--shows", "spare-test").returncode, 0)
            refused = subprocess.run([sys.executable, str(_SCRIPT), "init", "--scope", "plan", "--council", "--from-dir", d,
                                      "--record", str(Path(d) / "plan.json")], capture_output=True, text=True)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("a plan-level review has no council", refused.stderr)


class VisualCouncilTests(unittest.TestCase):
    """The likeness council: the art director's answer and a side-by-side for every reference."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)

    def picture(self, name, data=b"x"):
        path = self.d / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return str(path)

    def council(self, size="large", ran="yes", **kw):
        rec = lr.new_record("create", size, council=True, **kw)
        lr.open_round(rec, "direction")
        lr.open_round(rec, "likeness")
        for seat in lr.SEATS["likeness"]:
            if seat == "art-director" and ran == "no":
                lr.set_seat(rec, "likeness", seat, "no", reason="no picture was made")
            elif seat == "art-director" and ran:
                lr.set_seat(rec, "likeness", seat, ran, "m", "" if ran == "yes" else "why")
            elif seat != "art-director":
                lr.set_seat(rec, "likeness", seat, "yes", "m")
        return rec

    def listed(self, rec):
        """One reference, shown side by side."""
        lr.add_pair(rec, "ref.png", "made.png", self.picture("sbs.png"))
        lr.set_references(rec, ["ref.png"], "spec.md:9")
        return rec

    def yes(self, rec):
        lr.add_look(rec, "likeness", "yes")

    def no(self, rec, fixed=True):
        lr.add_look(rec, "likeness", "no", "made/hero.png:1", "the outline is broken")
        if fixed:
            n = len(lr._find(rec, "likeness")["rounds"])
            found = lr._find(rec, "likeness")["rounds"][-1]["findings"]
            lr.dispose(rec, "likeness", n, len(found), "redrawn")

    def verdict(self, rec):
        return lr.stop_verdict(rec, "likeness")

    def done_check(self, rec):
        rec = json.loads(json.dumps(rec))
        entry = lr._find(rec, "done-check")
        entry["rounds"] = [{"n": 1, "findings": []}]
        return lr.not_ready(rec)

    def refused(self, call, words):
        with self.assertRaises(lr.RecordError) as caught:
            call()
        self.assertIn(words, str(caught.exception))

    def test_a_no_is_a_real_finding_by_itself_with_its_seat_in_round_one_only(self):
        rec = self.council()
        self.no(rec)
        rounds = lr._find(rec, "likeness")["rounds"]
        self.assertEqual(rounds[0]["findings"], [{
            "class": "real", "line": "made/hero.png:1", "seats": ["art-director"], "disposition": "redrawn",
            "text": "the art director would not ship this: the outline is broken"}])
        lr.open_round(rec, "likeness")
        self.no(rec)
        self.assertNotIn("seats", rounds[1]["findings"][0])

    def test_a_no_needs_a_picture_and_why_and_a_round_has_one_answer(self):
        rec = self.council()
        for line, text in (("", "why"), ("spec.md:3", "why"), ("made.png:1", "")):
            self.refused(lambda: lr.add_look(rec, "likeness", "no", line, text), "a no needs")
        self.assertEqual(lr._find(rec, "likeness")["rounds"][0], {"n": 1, "findings": []})
        self.refused(lambda: lr.add_look(rec, "likeness", "maybe"), "--answer must be")
        self.refused(lambda: lr.add_look(rec, "direction", "yes"), "has no art director")
        self.yes(rec)
        self.refused(lambda: self.yes(rec), "already answered")
        self.refused(lambda: lr.add_look(lr.new_record("create", "large"), "likeness", "yes"), "no art director")

    def test_a_seat_that_didnt_run_gives_no_answer_and_one_that_answered_ran(self):
        rec = self.council(ran="no")
        self.refused(lambda: self.yes(rec), "not run")
        rec = self.council()
        self.yes(rec)
        self.refused(lambda: lr.set_seat(rec, "likeness", "art-director", "no", reason="x"), "so it did run")

    def test_a_real_finding_from_the_art_director_alone_cites_a_picture(self):
        rec = self.council()
        def add(line, seats, cls="real"):
            lr.add_finding(rec, "likeness", cls, line, "t", seats=list(seats))
        self.refused(lambda: add("spec.md:4", ["art-director"]), "cite a picture")
        self.refused(lambda: add("spec.md:4", ["art-director", "main-session"]), "cite a picture")
        add("made/hero.png:1", ["art-director"])
        add("spec.md:4", ["art-director", "craft"])
        add("spec.md:4", ["art-director"], "noise")

    def test_an_answer_is_owed_in_round_one_when_the_seat_ran(self):
        for ran in ("yes", "stand-in"):
            rec = self.listed(self.council(ran=ran))
            self.assertEqual(self.verdict(rec), "continue")
            self.refused(lambda: lr.open_round(rec, "likeness"), "run `look`")
            self.refused(lambda: lr.open_round(rec, "craft"), "run `look`")
            self.refused(lambda: lr.open_round(rec, "done-check"), "run `look`")
            self.assertIn("run `look`", self.done_check(rec))
            self.yes(rec)
            self.assertEqual(self.verdict(rec), "done")
            self.assertEqual(self.done_check(rec), "")
        self.assertEqual(self.verdict(self.listed(self.council(ran="no"))), "done")

    def test_an_unrecorded_seat_holds_the_round_until_it_answers_or_didnt_run(self):
        rec = self.listed(self.council(ran=""))
        self.assertEqual(self.verdict(rec), "continue")
        for name in ("likeness", "craft"):
            self.refused(lambda: lr.open_round(rec, name), "or `seat` when it didn't run")
        ran = json.loads(json.dumps(rec))
        lr.set_seat(ran, "likeness", "art-director", "yes", "m")
        self.yes(ran)  # round 1 is still the latest, so the answer can be given
        self.assertEqual(self.verdict(ran), "done")
        lr.set_seat(rec, "likeness", "art-director", "no", reason="no picture was made")
        self.assertEqual(self.verdict(rec), "done")
        lr.open_round(rec, "craft")

    def test_an_answer_in_a_later_round_settles_a_seat_recorded_late(self):
        rec = self.listed(self.council(ran="no"))
        lr.add_finding(rec, "likeness", "real", "spec.md:4", "t", "fixed", seats=["craft"])
        lr.open_round(rec, "likeness")
        self.yes(rec)
        lr.set_seat(rec, "likeness", "art-director", "yes", "m")
        self.assertEqual(self.verdict(rec), "done")
        lr.open_round(rec, "craft")

    def test_the_seat_is_about_round_one_so_a_later_answer_doesnt_say_it_ran(self):
        rec = self.council(ran="no")
        lr.add_finding(rec, "likeness", "real", "spec.md:4", "t", "fixed", seats=["craft"])
        lr.open_round(rec, "likeness")
        self.yes(rec)
        lr.set_seat(rec, "likeness", "art-director", "no", reason="no picture was made yet")
        self.assertEqual(lr._find(rec, "likeness")["seats"]["art-director"]["reason"], "no picture was made yet")

    def test_after_a_no_the_art_director_looks_again(self):
        rec = self.listed(self.council())
        self.no(rec)
        self.assertEqual(self.verdict(rec), "continue")
        lr.open_round(rec, "likeness")
        self.assertEqual(self.verdict(rec), "continue", "an empty round 2 is not a second look")
        self.refused(lambda: lr.open_round(rec, "craft"), "run `look`")
        self.assertIn("run `look`", self.done_check(rec))
        self.yes(rec)
        self.assertEqual(self.verdict(rec), "done")

    def held(self, rec):
        for name in ("craft", "done-check"):
            self.refused(lambda: lr.open_round(rec, name), "last answer on the likeness pass is no")
        said = self.done_check(rec)
        self.assertIn("open another round and run `look`", said)
        self.assertIn("`decide`", said)

    def test_a_no_holds_the_later_passes_until_a_later_yes(self):
        rec = self.listed(self.council())
        self.no(rec)
        self.assertEqual(self.verdict(rec), "continue")
        self.held(rec)
        lr.open_round(rec, "likeness")
        self.yes(rec)
        self.assertEqual(self.done_check(rec), "")
        lr.open_round(rec, "craft")

    def test_a_no_left_at_the_limit_holds_them_until_the_operator_decides(self):
        rec = self.three_rounds(self.no)
        lr.open_round(rec, "likeness")
        self.no(rec)
        self.assertEqual(self.verdict(rec), "escalate")
        self.held(rec)
        lr.decide(rec, "likeness", "go on", "go on, it is fine")
        self.assertEqual(self.done_check(rec), "")
        lr.open_round(rec, "craft")

    def test_the_operators_decision_ends_what_is_owed_and_the_side_by_sides(self):
        rec = self.council()
        lr.add_finding(rec, "likeness", "real", "spec.md:4", "t", seats=["craft"])
        lr.decide(rec, "likeness", "ship it", "yes, ship it as it is")
        self.assertEqual(self.verdict(rec), "decided")
        self.assertEqual(self.done_check(rec), "")
        lr.open_round(rec, "craft")

    def three_rounds(self, last):
        rec = self.listed(self.council())
        self.yes(rec)
        lr.add_finding(rec, "likeness", "real", "spec.md:4", "t", "fixed", seats=["craft"])
        lr.open_round(rec, "likeness")
        lr.add_finding(rec, "likeness", "real", "spec.md:4", "t", "fixed")
        lr.open_round(rec, "likeness")
        last(rec)
        return rec

    def test_a_fixed_no_at_round_three_gets_a_fourth_round_and_at_four_escalates(self):
        carried = self.three_rounds(lambda r: lr.add_finding(r, "likeness", "real", "spec.md:4", "t", "fixed"))
        self.assertEqual(self.verdict(carried), "carry-on", "craft reads any other fix")
        rec = self.three_rounds(self.no)
        self.assertEqual(self.verdict(rec), "continue")
        self.assertEqual(lr.open_round(rec, "likeness"), 4)
        self.assertEqual(self.verdict(rec), "continue")
        self.no(rec)
        self.assertEqual(self.verdict(rec), "escalate")
        self.refused(lambda: lr.accept(rec, "likeness", ["abcdef1"], "read them"), "the operator decides it")
        self.refused(lambda: lr.open_round(rec, "likeness"), "nothing to open")
        lr.decide(rec, "likeness", "go on", "go on, it is fine")
        self.assertEqual(self.verdict(rec), "decided")

    def test_an_open_no_at_round_three_escalates(self):
        rec = self.three_rounds(lambda r: self.no(r, fixed=False))
        self.assertEqual(self.verdict(rec), "escalate")

    def test_a_missing_side_by_side_is_a_finding_and_can_be_made_later(self):
        rec = self.council()
        self.yes(rec)
        self.assertIn("run `references`", self.done_check(rec))
        lr.add_pair(rec, "a.png", "made.png")
        self.assertEqual(lr.set_references(rec, ["a.png", "b.png"], "spec.md:9"), ["a.png", "b.png"])
        self.assertEqual(lr.set_references(rec, ["./a.png", "b.png"], "spec.md:9"), ["./a.png", "b.png"])
        found = lr._find(rec, "likeness")["rounds"][0]["findings"]
        self.assertEqual([(f["class"], f["line"], f["text"], f["seats"]) for f in found],
                         [("real", "spec.md:9", "no side-by-side picture for %s.png" % x, ["main-session"])
                          for x in "ab"])
        self.assertEqual(self.verdict(rec), "continue")
        lr.open_round(rec, "likeness")
        self.assertEqual(lr.set_references(rec, ["a.png", "b.png"], "spec.md:9"), ["a.png", "b.png"])
        second = lr._find(rec, "likeness")["rounds"][1]["findings"]
        self.assertEqual(len(second), 2)
        self.assertNotIn("seats", second[0])
        self.assertIn("no side-by-side picture for a.png", self.done_check(rec))
        lr.add_pair(rec, "./a.png", "made.png", self.picture("one.png"))
        lr.add_pair(rec, "b.png", "made.png", self.picture("two.png"))
        self.assertEqual(lr.set_references(rec, ["a.png", "b.png"], "spec.md:9"), [])
        self.assertEqual(self.done_check(rec), "")

    def test_references_needs_a_council_an_open_round_and_a_cited_line(self):
        self.refused(lambda: lr.set_references(lr.new_record("create", "large"), ["a"], "s.md:1"), "no council")
        rec = lr.new_record("create", "large", council=True)
        self.refused(lambda: lr.set_references(rec, ["a"], "s.md:1"), "no open round")
        self.refused(lambda: lr.set_references(self.council(), ["a"], "s.md"), "path:LINE")

    def test_a_folder_means_its_pictures_and_anything_else_is_one_reference(self):
        pictures = [self.picture("ref/a.png"), self.picture("ref/more/b.JPG")]
        notes = self.picture("ref/notes.txt")
        self.picture("ref/.hidden.png")
        self.picture("ref/.cache/c.png")
        found, left_out = lr.expand_references([str(self.d / "ref"), "https://example.com/live"])
        self.assertEqual(found, pictures + ["https://example.com/live"])
        self.assertEqual(left_out, [notes])
        again = os.path.join(str(self.d / "ref"), ".", "a.png")
        self.assertEqual(lr.expand_references([str(self.d / "ref"), again])[0], pictures)
        self.assertEqual(lr.expand_references([again, str(self.d / "ref")])[0], [again, pictures[1]])
        self.picture("empty/notes.txt")
        self.refused(lambda: lr.expand_references([str(self.d / "empty")]), "holds no picture")

    def test_a_side_by_side_is_a_picture_of_its_own(self):
        rec = self.council()
        for bad in (str(self.d / "gone.png"), self.picture("empty.png", b""), self.picture("a.txt")):
            self.refused(lambda: lr.add_pair(rec, "a.png", "made.png", bad), "picture file")
        shared = self.picture("sbs.png")
        lr.add_pair(rec, "a.png", "made.png", shared)
        self.refused(lambda: lr.add_pair(rec, "b.png", "made.png", str(self.d / "." / "sbs.png")),
                     "already the side-by-side for a.png")
        lr.add_pair(rec, "./a.png", "made.png", shared)
        self.assertEqual(rec["pairs"], [{"reference": "./a.png", "made": "made.png", "side_by_side": shared}])
        self.assertIn("· side by side `%s`" % shared, lr.render_report(rec))

    def test_the_reference_or_the_made_file_is_no_side_by_side(self):
        rec = self.council()
        reference, made = self.picture("ref.png"), self.picture("made.png")
        for one in (reference, made, os.path.join(str(self.d), ".", "made.png")):
            self.refused(lambda: lr.add_pair(rec, reference, made, one), "is one of the two")
        self.assertEqual(rec["pairs"], [])

    def test_the_report_shows_each_answer_by_round(self):
        rec = self.council()
        self.no(rec)
        lr.open_round(rec, "likeness")
        self.yes(rec)
        report = lr.render_report(rec)
        self.assertIn("- round 1 · art director: no, would not ship it (the outline is broken)", report)
        self.assertIn("- round 2 · art director: yes, would ship it. A yes doesn't replace your own look", report)
        self.assertIn("- seat art-director · ran (m) · 1 finding(s)", report)

    def test_profile_both_records_all_six_seats(self):
        rec = lr.new_record("both", "large", True, council=True)
        for name in ("correctness", "likeness"):
            lr.open_round(rec, name)
        self.assertIn("(bugs, tech-lead, security)", lr.not_ready(rec))
        for name, seats in lr.SEATS.items():
            for seat in seats:
                lr.set_seat(rec, name, seat, "yes", "m")
        report = lr.render_report(rec)
        self.assertEqual(report.count("\n- seat "), 6)

    def test_writing_on_profile_both_keeps_the_code_council(self):
        rec = lr.new_record("both", "large", prose=True, council=True)
        self.assertEqual([e["name"] for e in rec["passes"] if "seats" in e], ["correctness"])
        self.assertIn("Council: no round for the likeness pass, because the council is for visual work, "
                      "and this is writing", lr.render_report(rec))

    def test_writing_or_sound_with_pictures_keeps_the_visual_council(self):
        rec = lr.new_record("create", "large", prose=True, council=True, pictures=True)
        self.assertEqual([e["name"] for e in rec["passes"] if "seats" in e], ["likeness"])
        self.assertIn("voice", names(rec["passes"]))
        self.assertNotIn("no_council", rec)

    def test_every_reference_is_listed_however_the_flag_is_given(self):
        path = str(self.d / "loop.json")

        def run(*args):
            return subprocess.run([sys.executable, str(_SCRIPT), *args, "--record", path],
                                  capture_output=True, text=True, cwd=str(self.d))

        self.assertEqual(run("init", "--profile", "create", "--size", "medium", "--council").returncode, 0)
        self.assertEqual(run("open-round", "--pass", "likeness").returncode, 0)
        for reference in ("b.png", "d.png"):
            self.picture("sbs-" + reference)
            self.assertEqual(run("pair", "--reference", reference, "--made", "m.png",
                                 "--side-by-side", "sbs-" + reference).returncode, 0)
        for given, listed in ((["--reference", "a.png", "--reference", "b.png"], ["a.png", "b.png"]),
                              (["--reference", "a.png", "b.png"], ["a.png", "b.png"]),
                              (["--reference", "a.png", "b.png", "--reference", "c.png", "./a.png",
                                "--reference", "d.png"], ["a.png", "b.png", "c.png", "d.png"])):
            done = run("references", *given, "--line", "spec.md:9")
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertEqual(lr.load(path)["references"], listed)
        blank = run("references", "--reference", " ", "--reference", "b.png", "--line", "spec.md:9")
        self.assertEqual(blank.returncode, 2, blank.stdout)

    def test_sound_and_pictures_from_the_command_line(self):
        def init(name, *flags):
            path = str(self.d / name)
            done = subprocess.run([sys.executable, str(_SCRIPT), "init", "--record", path, "--profile", "create",
                                   "--size", "large", *flags], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            rec = lr.load(path)
            return rec, [e["name"] for e in rec["passes"] if "seats" in e]

        rec, seats = init("sound.json", "--council", "--sound")
        self.assertEqual(seats, [])
        self.assertIn("this is sound", rec["no_council"])
        for name, flag in (("both.json", "--sound"), ("prose.json", "--prose")):
            rec, seats = init(name, "--council", flag, "--pictures")
            self.assertEqual(seats, ["likeness"])
            self.assertNotIn("no_council", rec)
        rec, seats = init("plain.json", "--pictures")
        self.assertEqual(seats, [])
        self.assertNotIn("no_council", rec)

    def test_sound_without_the_council_changes_nothing(self):
        with_it, without = lr.new_record("create", "large", sound=True), lr.new_record("create", "large")
        for key in ("created", "updated"):
            del with_it[key], without[key]
        self.assertEqual(with_it, without)

    def test_the_old_no_council_text_still_reports(self):
        rec = lr.new_record("create", "large")
        rec["no_council"] = "the council is for code, and this work has no correctness pass"
        self.assertIn("Council: no round, because the council is for code", lr.render_report(rec))

    def test_an_older_record_loads_is_ready_and_reports_as_before(self):
        rec = create_record()
        for name in ("craft", "done-check"):
            lr._find(rec, name)["rounds"] = [{"n": 1, "findings": []}]
        path = str(self.d / "loop.json")
        lr.save(path, rec)
        old = lr.load(path)
        self.assertEqual(lr.not_ready(old), "")
        report = lr.render_report(old)
        self.assertIn("- reference `reference/walk-ref.png` · made `assets/walk.png`\n", report)
        for word in ("side by side", "art director", "Council"):
            self.assertNotIn(word, report)

    def test_malformed_new_fields_are_refused_with_a_message(self):
        path = str(self.d / "loop.json")

        def broken(change, words):
            rec = self.council()
            change(rec)
            lr.save(path, rec)
            self.refused(lambda: lr.load(path), words)

        for bad in ("a.png", [1], [""]):
            broken(lambda r: r.update(references=bad), "has references that are not")
        for bad in ({}, [1], [{"reference": "a"}], [{"reference": "a", "made": "b", "side_by_side": 1}]):
            broken(lambda r: r.update(pairs=bad), "has pairs that are not")
        for at, bad in ((1, "yes"), (1, {"answer": "maybe"}), (1, {"answer": "no", "text": 1}), (0, {"answer": "no"})):
            broken(lambda r: r["passes"][at]["rounds"][0].update(look=bad), "has a look that is not")

    def test_from_the_command_line(self):
        path = str(self.d / "loop.json")
        self.picture("sbs.png")

        def run(*args):
            return subprocess.run([sys.executable, str(_SCRIPT), *args, "--record", path],
                                  capture_output=True, text=True, cwd=str(self.d))

        self.assertEqual(run("init", "--profile", "create", "--size", "medium", "--council").returncode, 0)
        self.assertEqual(run("open-round", "--pass", "likeness").returncode, 0)
        self.assertEqual(run("seat", "--pass", "likeness", "--seat", "art-director", "--ran", "yes",
                             "--by", "m").returncode, 0)
        owed = run("stop", "--pass", "likeness")
        self.assertEqual((owed.returncode, owed.stdout.strip()), (0, "continue"))
        self.assertIn("run `look`", owed.stderr)
        self.assertEqual(run("look", "--pass", "likeness", "--answer", "yes").returncode, 0)
        missing = run("references", "--reference", "ref.png", "--line", "spec.md:3")
        self.assertEqual(missing.returncode, 1, missing.stderr)
        self.assertIn("no side-by-side picture for ref.png", missing.stdout)
        self.assertEqual(run("pair", "--reference", "ref.png", "--made", "m.png",
                             "--side-by-side", "sbs.png").returncode, 0)
        self.assertEqual(run("references", "--reference", "./ref.png", "--line", "spec.md:3").returncode, 0)
        self.assertEqual(run("init", "--profile", "create", "--size", "medium", "--council",
                             "--sound").returncode, 2, "a record is never overwritten")


if __name__ == "__main__":
    unittest.main()
