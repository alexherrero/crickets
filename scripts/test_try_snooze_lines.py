#!/usr/bin/env python3
"""The list of `/snooze` lines, and how answers to it are scored.

No model is called here. `try_snooze_lines.py` does that, by hand.
"""
import contextlib
import io
import json
import re
import unittest
from pathlib import Path
from unittest import mock

import try_snooze_lines as t

ROOT = Path(__file__).resolve().parent.parent
LINES, SIDEBARS = t.read_lines()
BLANK = {"sessions": [1], "after_minutes": None, "date": None, "time": None, "wait_for": None, "pull_request": None,
         "wait_session": None, "put_in": None, "move_to": None, "note": "", "question": ""}
SIDEBAR = {"sessions": ["Photo library setup", "NAS"], "sections": ["Now", "Later"]}


def line(typed="until 8am: check it", clock="2026-12-31 22:55", want=None, **more):
    return {"typed": typed, "clock": clock, "part": "held", "want": want or {"at": "2027-01-01 08:00", "sessions": [1], "note": "check it"}, **more}


def answer(**more):
    return {**BLANK, "date": "2027-01-01", "time": "08:00", "note": "check it", **more}


def perfect(want):
    """The answer a model would give to be right."""
    if want.get("asks"):
        return {**BLANK, "question": "Until when?"}
    day, hour = (want.get("at") or " ").split(" ")
    return {**BLANK, **{k: v for k, v in want.items() if k != "at"}, "date": day or None, "time": hour or None}


class TheList(unittest.TestCase):
    def test_it_is_long_enough_and_repeats_nothing(self):
        self.assertGreaterEqual(len(LINES), 60)
        typed = [(x["typed"], x["clock"], x["sidebar"]) for x in LINES]
        self.assertEqual(len(typed), len(set(typed)))
        self.assertEqual({x["part"] for x in LINES}, {"tune", "held"})
        self.assertGreater(len(SIDEBARS["long"]["sessions"]), 100)

    def test_every_answer_can_be_given(self):
        for x in LINES:
            sidebar = SIDEBARS[x["sidebar"]]
            for want in [x["want"], *x.get("also", [])]:
                with self.subTest(x["typed"]):
                    self.assertLessEqual(set(want), set(t.whole({})) | {"sessions", "asks"})
                    if want.get("asks"):
                        self.assertEqual(want, t.ASKS)
                        continue
                    if want.get("at"):
                        self.assertGreater(t.moment(want["at"]), t.moment(x["clock"]))
                    self.assertIn(want.get("wait_for"), (None, *t.WAITS))
                    self.assertIn(want.get("note", ""), x["typed"])
                    self.assertEqual(t.score(x, sidebar, perfect(want)), (True, False, ""))

    def test_the_models_answer_has_the_fields_that_are_scored(self):
        source = (t.HERE / "reader.ts").read_text(encoding="utf-8")
        fields = re.search(r"const FIELDS = \{\n(.*?)\n\}", source, re.S).group(1)
        self.assertEqual(re.findall(r"^  (\w+):", fields, re.M), list(BLANK))
        self.assertEqual(list(t.FIELDS), list(BLANK))


class Scoring(unittest.TestCase):
    def check(self, is_right, is_wrong_time, got, **more):
        right, wrong_time, why = t.score(line(**more), SIDEBAR, got)
        self.assertEqual((right, wrong_time), (is_right, is_wrong_time), why)

    def test_right(self):
        self.check(True, False, answer())
        self.check(True, False, answer(date=None, time=None, after_minutes=545))
        self.check(True, False, answer(after_minutes=545))

    def test_the_note_is_what_was_typed_to_the_letter(self):
        want = {"at": "2027-01-01 08:00", "sessions": [1], "note": "check 'it'."}
        self.check(True, False, answer(note="check 'it'."), typed="until 8am: check 'it'.", want=want)
        self.check(False, False, answer(note="check 'it"), typed="until 8am: check 'it'.", want=want)

    def test_another_time_is_wrong_unless_it_asks(self):
        self.check(False, True, answer(time="20:00"))
        self.check(False, False, answer(time="20:00", question="Morning or evening?"))

    def test_a_time_where_it_should_ask_is_wrong(self):
        self.check(False, True, answer(), want=t.ASKS)
        self.check(True, False, {**BLANK, "question": "Until when?"}, want=t.ASKS)

    def test_a_move_where_it_should_ask_is_no_wrong_time(self):
        self.check(False, False, {**BLANK, "put_in": "Later"}, want=t.ASKS)

    def test_a_wait_without_its_deadline_is_a_wrong_time(self):
        want = {"at": "2027-01-01 08:00", "sessions": [1], "wait_for": "merged", "pull_request": "371", "note": ""}
        got = answer(wait_for="merged", pull_request="PR #371", note="")
        self.check(True, False, got, want=want)
        self.check(False, True, {**got, "date": None, "time": None}, want=want)

    def test_a_wait_where_it_should_ask_is_a_wrong_time(self):
        got = {**BLANK, "wait_for": "finishes", "wait_session": 2}
        self.check(False, True, got, want=t.ASKS)
        self.check(False, True, got, typed="later", want=t.ASKS, also=[{"sessions": [1], "put_in": "Later", "note": ""}])

    def test_waiting_for_the_wrong_thing_is_a_wrong_time(self):
        merged = {"sessions": [1], "wait_for": "merged", "pull_request": "371"}
        finishes = {"sessions": [1], "wait_for": "finishes", "wait_session": 2}
        for want, got in ((merged, {"wait_for": "news", "pull_request": "371"}), (merged, {"wait_for": "merged", "pull_request": "37"}),
                          (finishes, {"wait_for": "finishes", "wait_session": 1})):
            with self.subTest(got):
                self.check(False, True, {**BLANK, **got}, want=want)
        self.check(False, True, answer(wait_for="merged", pull_request="371"))

    def test_a_pull_request_is_its_number_however_it_is_copied(self):
        want = {"sessions": [1], "wait_for": "merged", "pull_request": "88"}
        for copied in ("88", "#88", "PR 88", "pr #88", "pull request 88", "PR88"):
            with self.subTest(copied):
                self.check(True, False, {**BLANK, "wait_for": "merged", "pull_request": copied}, want=want)

    def test_a_wait_uses_only_its_own_field(self):
        merged = {"sessions": [1], "wait_for": "merged", "pull_request": "371"}
        finishes = {"sessions": [1], "wait_for": "finishes", "wait_session": 2}
        for want in (merged, finishes):
            with self.subTest(want):
                self.check(True, False, {**BLANK, "pull_request": "371", "wait_session": 2, **want}, want=want)
        self.check(True, False, answer(pull_request="371", wait_session=2))

    def test_a_time_where_only_a_move_was_meant_is_wrong(self):
        want = {"sessions": [2], "put_in": "Later"}
        self.check(True, False, {**BLANK, "sessions": [2], "put_in": "later"}, typed="nas to later", want=want)
        self.check(False, True, answer(sessions=[2], put_in="Later", note=""), typed="nas to later", want=want)

    def test_another_session_is_not_right(self):
        self.check(False, False, answer(sessions=[2]))

    def test_code_asks_about_what_cannot_be(self):
        for got in (answer(date="2026-12-30"), answer(date="2027-02-30"), answer(time=None), answer(sessions=[3]), answer(sessions=[]),
                    answer(put_in="Garage"), answer(note="look at it"), {**BLANK, "note": "check it"}, {**BLANK, "move_to": "Later"},
                    {**BLANK, "put_in": "Now", "move_to": "Later"}, answer(after_minutes=60), {**BLANK, "after_minutes": 0}, {**BLANK, "after_minutes": 10**12},
                    {**BLANK, "wait_for": "merged"}, {**BLANK, "wait_for": "finishes"}, {**BLANK, "wait_for": "finishes", "wait_session": 3}):
            with self.subTest(got):
                self.check(True, False, got, want=t.ASKS)
                self.check(False, False, got)

    def test_either_of_two_right_answers_counts(self):
        also = [{"sessions": [1], "put_in": "Later", "note": ""}]
        self.check(True, False, {**BLANK, "put_in": "Later"}, typed="later", want=t.ASKS, also=also)
        self.check(True, False, {**BLANK, "question": "Until when?"}, typed="later", want=t.ASKS, also=also)
        self.check(False, True, answer(note=""), typed="later", want=t.ASKS, also=also)

    def test_no_answer_is_not_right(self):
        self.check(False, False, None)
        for text in (None, "", "{", "[]", '"hello"', "{}"):
            self.assertIsNone(t.parsed(text), text)
        for wrong in ({"more": 1}, {"note": None}, {"sessions": None}, {"sessions": [True]}, {"after_minutes": "60"}, {"after_minutes": True},
                      {"wait_for": "other"}, {"wait_session": "2"}, {"pull_request": 371}, {"put_in": 1}):
            self.assertIsNone(t.parsed(json.dumps({**BLANK, **wrong})), wrong)
        self.assertEqual(t.parsed(json.dumps(BLANK)), BLANK)


class Numbers(unittest.TestCase):
    def meets(self, right=100, asked=0, wrong=0, slow=0, others=()):
        say = lambda got, ms=1000: {"line": 0, "ms": ms, "text": json.dumps(got), "answeredBy": "claude-test"}
        answers = ([say(answer())] * right + [say(answer(question="When?"))] * asked + [say(answer(time="20:00"))] * wrong
                   + [say(answer(), 5000)] * slow + list(others))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            met = t.report("sonnet", [line(sidebar="only")], {"only": SIDEBAR}, answers)
        self.out = out.getvalue()
        self.assertIn("meets every number" if met else "MISSES A NUMBER", self.out)
        return met

    def test_at_least_95_in_100_are_right(self):
        self.assertTrue(self.meets(right=95, asked=5))
        self.assertFalse(self.meets(right=94, asked=6))

    def test_one_wrong_time_is_too_many(self):
        self.assertFalse(self.meets(right=99, wrong=1))

    def test_9_in_10_take_under_5_seconds(self):
        self.assertTrue(self.meets(right=90, slow=10))
        self.assertFalse(self.meets(right=89, slow=11))

    def test_a_call_without_an_answer_is_neither_right_nor_fast(self):
        for none in ({"failed": "aborted"}, {"text": "{"}):
            with self.subTest(none):
                self.meets(right=90, others=[{"line": 0, "ms": 1000, **none}] * 10)
                self.assertIn("right: 90 of 100", self.out)
                self.assertIn("under 5 seconds: 90.0%", self.out)


class Running(unittest.TestCase):
    def run_main(self, *args, give=lambda job: []):
        """Run the script with a stand-in for `claude` that answers each line with `give`. Returns (exit code, job, output)."""
        seen = {}

        def claude(command, cwd, **_):
            seen["job"] = json.loads((Path(cwd) / "job.json").read_text(encoding="utf-8"))
            seen["files"] = sorted(p.name for p in (Path(cwd) / "plugin" / "hooks").iterdir())
            answers = give(seen["job"])
            if answers is not None:
                (Path(cwd) / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
            return mock.Mock(stdout="Not signed in", stderr="")

        with mock.patch.object(t.shutil, "which", return_value="claude"), mock.patch.object(t.subprocess, "run", claude), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = t.main(list(args))
        return code, seen, out.getvalue()

    @staticmethod
    def all_right(job):
        wants = {(x["typed"], x["clock"]): x["want"] for x in LINES}
        return [{"model": m, "line": i, "ms": 1000, "text": json.dumps(perfect(wants[x["typed"], x["clock"]]))}
                for m in job["models"] for i, x in enumerate(job["lines"])]

    def test_it_reads_every_line_three_times_with_the_model_in_use(self):
        code, seen, out = self.run_main(give=self.all_right)
        self.assertEqual(code, 0, out)
        self.assertEqual(seen["job"]["models"], [t.MODEL])
        self.assertEqual(len(seen["job"]["lines"]), 3 * len(LINES))
        self.assertEqual(seen["files"], ["hooks.json", "reader.ts", "register.ts"])

    def test_the_tuning_lines_run_without_the_others(self):
        code, seen, out = self.run_main("--part", "tune", "--tries", "1", give=self.all_right)
        self.assertEqual(code, 0)
        self.assertEqual({x["typed"] for x in seen["job"]["lines"]}, {x["typed"] for x in LINES if x["part"] == "tune"})
        self.assertNotIn("held", out)

    def test_one_model_that_misses_a_number_fails_the_run(self):
        code, _, out = self.run_main("--model", "sonnet", "--model", "haiku", "--tries", "1",
                                     give=lambda job: [a if a["model"] == "sonnet" else {**a, "ms": 9000} for a in self.all_right(job)])
        self.assertEqual(code, 1)
        self.assertIn("sonnet (never answered): meets every number", out)
        self.assertIn("haiku (never answered): MISSES A NUMBER", out)

    def test_without_answers_it_says_what_it_needs(self):
        code, _, out = self.run_main(give=lambda job: None)
        self.assertEqual(code, 1)
        self.assertIn("Not signed in", out)
        self.assertIn("signed in.", out)

    def test_an_answer_that_is_missing_fails_the_run(self):
        code, _, out = self.run_main("--tries", "1", give=lambda job: self.all_right(job)[1:])
        self.assertEqual(code, 1)
        self.assertIn(f"gave {len(LINES) - 1} answers, not {len(LINES)}", out)

    def test_it_reads_each_line_at_least_once(self):
        for option in ("--tries", "--at-once"):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                self.run_main(option, "0")

    def test_no_job_runs_it(self):
        for path in [ROOT / "scripts" / "check-all.sh", *(ROOT / ".github" / "workflows").glob("*.yml")]:
            self.assertNotIn("try_snooze_lines", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
