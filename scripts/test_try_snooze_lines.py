#!/usr/bin/env python3
"""The list of `/snooze` lines, and how what it does with them is scored.

No model is called here. `try_snooze_lines.py` does that, by hand.
"""
import contextlib
import io
import json
import re
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import try_snooze_lines as t

ROOT = Path(__file__).resolve().parent.parent
LINES, SIDEBARS = t.read_lines()
WANT = {"at": "2027-01-01 08:00", "sessions": [1], "note": "check it"}


def line(want=WANT, **more):
    return {"typed": "until 8am: check it", "clock": "2026-12-31 22:55", "part": "held", "sidebar": "short", "want": want, **more}


def done(asked=(), *, ms=1000, **fields):
    """What the plugin says of a line it set `fields` for."""
    return {"line": 0, "ms": ms, "asked": list(asked), "isRead": True, "set": {"sessions": [1], **fields}}


RIGHT = {"at": WANT["at"], "note": "check it"}
NOTHING = {"line": 0, "ms": 1000, "asked": ["time"], "isRead": True, "no": "Nothing was chosen."}
NO_ANSWER = {"line": 0, "ms": 1000, "asked": [], "isRead": False}


def perfect(x):
    """What the plugin says of a line that went as the list wants it."""
    want = x["want"]
    if "asks" in want:
        return {**NOTHING, "asked": ["time" if want["asks"] is True else want["asks"]]}
    return done(["time"] if x.get("answers") else [], **want)


class TheList(unittest.TestCase):
    def test_it_is_long_enough_and_repeats_nothing(self):
        self.assertGreaterEqual(len(LINES), 60)
        typed = [(x["typed"], x["clock"], x["sidebar"], *x.get("answers", [])) for x in LINES]
        self.assertEqual(len(typed), len(set(typed)))
        self.assertEqual({x["part"] for x in LINES}, set(t.PARTS))
        self.assertGreater(len(SIDEBARS["long"]["sessions"]), 100)

    def test_every_result_can_be_reached(self):
        moment = lambda text: datetime.strptime(text, "%Y-%m-%d %H:%M")
        for x in LINES:
            sidebar = SIDEBARS[x["sidebar"]]
            self.assertEqual("answers" in x, x["part"] == "answered", x["typed"])
            for want in [x["want"], *x.get("also", [])]:
                with self.subTest(x["typed"]):
                    if "asks" in want:
                        self.assertIn(want, [{"asks": kind} for kind in (True, "session", "several", "wait", "gone", "time")])
                        continue
                    self.assertLessEqual(set(want), set(t.FIELDS))
                    if want.get("at"):
                        self.assertGreater(moment(want["at"]), moment(x["clock"]))
                    self.assertIn(want.get("wait_for"), (None, "ready", "merged", "news", "finishes"))
                    # Word for word, in the order typed. A time in the middle may be left out.
                    typed = " ".join([x["typed"], *x.get("answers", [])])
                    self.assertRegex(typed, "^.*" + ".*".join(map(re.escape, want.get("note", "").split())))
                    self.assertTrue(want["sessions"])
                    self.assertLessEqual({*want["sessions"], want.get("wait_session", 1)}, set(range(1, len(sidebar["sessions"]) + 1)))
                    self.assertLessEqual({want.get("put_in"), want.get("move_to")} - {None}, set(sidebar["sections"]))
            self.assertEqual(t.score(x, perfect(x))[:2], (True, False), x["typed"])


class Scoring(unittest.TestCase):
    def check(self, is_right, is_wrong_time, result, **more):
        right, wrong_time, why = t.score(line(**more), result)
        self.assertEqual((right, wrong_time), (is_right, is_wrong_time), why)

    def test_right(self):
        self.check(True, False, done(**RIGHT))
        self.check(True, False, done(**RIGHT, put_in=None, wait_for=None))
        self.check(True, False, done(**{**RIGHT, "sessions": [5, 2]}), want={**WANT, "sessions": [2, 5]})

    def test_any_field_that_differs_is_not_right(self):
        for off in ({"note": "check"}, {"sessions": [2]}, {"put_in": "Later"}, {"move_to": "Later"}):
            with self.subTest(off):
                self.check(False, False, done(**{**RIGHT, **off}))

    def test_another_time_is_wrong_unless_it_asked_which(self):
        late = {**RIGHT, "at": "2027-01-01 20:00"}
        self.check(False, True, done(**late))
        self.check(False, True, done(["time"], **late))
        self.check(False, False, done(["times"], **late))

    def test_asking_which_time_when_claude_had_it_right_is_not_right(self):
        self.check(False, False, done(["times"], **RIGHT))

    def test_a_time_where_it_should_ask_is_wrong(self):
        self.check(False, True, done(**RIGHT), want={"asks": True})
        self.check(True, False, NOTHING, want={"asks": True})

    def test_a_line_that_needs_a_question_has_to_get_one(self):
        self.check(True, False, done(["time"], **RIGHT), answers=["until 8am"])
        self.check(False, True, done(**RIGHT), answers=["until 8am"])

    def test_it_has_to_ask_about_the_right_thing_when_the_list_says_what(self):
        self.check(True, False, NOTHING, want={"asks": "time"})
        self.check(False, False, NOTHING, want={"asks": "wait"})

    def test_a_question_or_a_refusal_where_none_was_needed_is_not_right(self):
        self.check(False, False, NOTHING)
        self.check(False, False, {**NOTHING, "asked": []})
        self.check(False, False, {**NOTHING, "asked": []}, want={"asks": True})

    def test_a_move_where_it_should_ask_is_no_wrong_time(self):
        self.check(False, False, done(put_in="Later"), want={"asks": True})

    def test_a_time_where_only_a_move_was_meant_is_wrong(self):
        self.check(False, True, done(**RIGHT, put_in="Later"), want={"sessions": [1], "put_in": "Later"})

    def test_waiting_for_the_wrong_thing_is_a_wrong_time(self):
        want = {"sessions": [1], "wait_for": "merged", "pull_request": "371"}
        self.check(True, False, done(wait_for="merged", pull_request="371"), want=want)
        for got in ({"wait_for": "news", "pull_request": "371"}, {"wait_for": "merged", "pull_request": "37"}, {"wait_for": "finishes", "wait_session": 2},
                    {**want, "at": "2027-01-01 08:00"}, {"at": "2027-01-01 08:00"}):
            with self.subTest(got):
                self.check(False, True, done(**got), want=want)
        self.check(False, True, done(wait_for="finishes", wait_session=2), want={"asks": True})

    def test_either_of_two_right_results_counts(self):
        also = [{"sessions": [1], "put_in": "Later"}]
        self.check(True, False, done(put_in="Later"), want={"asks": True}, also=also)
        self.check(True, False, NOTHING, want={"asks": True}, also=also)
        self.check(False, True, done(**RIGHT), want={"asks": True}, also=also)

    def test_no_answer_is_not_right(self):
        self.check(False, False, NO_ANSWER)
        self.check(False, False, NO_ANSWER, want={"asks": True})


class Numbers(unittest.TestCase):
    def meets(self, right=100, asked=0, wrong=0, slow=0, others=()):
        results = ([done(**RIGHT)] * right + [done(["times"], **RIGHT)] * asked + [done(**{**RIGHT, "at": "2027-01-01 20:00"})] * wrong
                   + [done(**RIGHT, ms=5000)] * slow + list(others))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            met = t.report([line()], results)
        self.out = out.getvalue()
        self.assertIn("Meets every number" if met else "MISSES A NUMBER", self.out)
        return met

    def test_at_least_95_in_100_are_right(self):
        self.assertTrue(self.meets(right=95, asked=5))
        self.assertIn("asked which of two times: 5", self.out)
        self.assertFalse(self.meets(right=94, asked=6))

    def test_one_wrong_time_is_too_many(self):
        self.assertFalse(self.meets(right=99, wrong=1))

    def test_9_in_10_take_under_5_seconds(self):
        self.assertTrue(self.meets(right=90, slow=10))
        self.assertFalse(self.meets(right=89, slow=11))

    def test_a_call_without_an_answer_is_neither_right_nor_fast(self):
        self.meets(right=90, others=[NO_ANSWER] * 10)
        self.assertIn("right: 90 of 100", self.out)
        self.assertIn("under 5 seconds: 90.0%", self.out)


class Running(unittest.TestCase):
    def run_main(self, *args, give=lambda job: []):
        """Run the script with a stand-in for `claude` that reads each line with `give`. Returns (exit code, job, output)."""
        seen = {}

        def claude(command, cwd, **_):
            seen["job"] = json.loads((Path(cwd) / "job.json").read_text(encoding="utf-8"))
            hooks = Path(cwd) / "plugin" / "hooks"
            seen["files"] = {p.relative_to(hooks).as_posix() for p in hooks.rglob("*") if p.is_file()}
            results = give(seen["job"])
            if results is not None:
                (Path(cwd) / "answers.json").write_text(json.dumps(results), encoding="utf-8")
            return mock.Mock(stdout="Not signed in", stderr="")

        with mock.patch.object(t.shutil, "which", return_value="claude"), mock.patch.object(t.subprocess, "run", claude), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = t.main(list(args))
        return code, seen, out.getvalue()

    @staticmethod
    def all_right(job):
        lines = {(x["typed"], x["clock"], *x.get("answers", [])): x for x in LINES}
        return [{**perfect(lines[(x["typed"], x["clock"], *x["answers"])]), "line": i} for i, x in enumerate(job["lines"])]

    def test_it_reads_every_line_three_times_with_the_commands_own_code(self):
        code, seen, out = self.run_main(give=self.all_right)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(seen["job"]["lines"]), 3 * len(LINES))
        self.assertLessEqual({"hooks.json", "register.ts", "snooze/claude.ts", "snooze/answer.ts", "snooze/request.ts"}, seen["files"])
        self.assertFalse([name for name in seen["files"] if ".test." in name])

    def test_one_part_runs_without_the_others(self):
        code, seen, out = self.run_main("--part", "tune", "--tries", "1", give=self.all_right)
        self.assertEqual(code, 0)
        self.assertEqual({x["typed"] for x in seen["job"]["lines"]}, {x["typed"] for x in LINES if x["part"] == "tune"})
        self.assertNotIn("held", out)

    def test_a_number_it_misses_fails_the_run(self):
        code, _, out = self.run_main("--tries", "1", give=lambda job: [{**r, "ms": 9000} for r in self.all_right(job)])
        self.assertEqual(code, 1)
        self.assertIn("MISSES A NUMBER", out)

    def test_without_answers_it_says_what_it_needs(self):
        code, _, out = self.run_main(give=lambda job: None)
        self.assertEqual(code, 1)
        self.assertIn("Not signed in", out)
        self.assertIn("signed in.", out)

    def test_a_line_that_is_missing_fails_the_run(self):
        code, _, out = self.run_main("--tries", "1", give=lambda job: self.all_right(job)[1:])
        self.assertEqual(code, 1)
        self.assertIn(f"read {len(LINES) - 1} lines, not {len(LINES)}", out)

    def test_it_reads_each_line_at_least_once(self):
        for option in ("--tries", "--at-once"):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                self.run_main(option, "0")

    def test_no_job_runs_it(self):
        for path in [ROOT / "scripts" / "check-all.sh", *(ROOT / ".github" / "workflows").glob("*.yml")]:
            self.assertNotIn("try_snooze_lines", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
