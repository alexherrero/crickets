#!/usr/bin/env python3
"""Have the real model read a list of `/snooze` lines, and score its answers.

The lines, and what each should come to, are in `scripts/snooze-lines/lines.json`.
This puts the small plugin beside it into a scratch folder, and runs it with the
`claude` command. The plugin makes the same call `/snooze` makes, several at a
time, so a full run takes about a minute for each model.

An answer is scored by what code would do with it. Code asks when a time has
gone, when a session or section isn't there, when a wait doesn't say for what,
and when the note holds words nobody typed. It takes stray quotation marks off a
value. Waiting for the wrong thing counts as a wrong time too.

Exits 0 when every model that was run meets the numbers below, and 1 if not.
It needs a Claude sign-in and uses up some of its allowance, so no CI job and
no part of check-all.sh runs it. Run it by hand before a release that changes
how a line is read:

    python3 scripts/try_snooze_lines.py                      # the model in use
    python3 scripts/try_snooze_lines.py --model sonnet --model haiku
    python3 scripts/try_snooze_lines.py --part tune --tries 1   # while changing the instructions
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent / "snooze-lines"
MODEL = "sonnet"

# What a model has to reach, from the spec of crickets task 125.
LEAST_RIGHT = 0.95
MOST_WRONG_TIMES = 0
FAST_MS = 5000
LEAST_FAST = 0.9

ASKS = {"asks": True}
#: The fields that say when a session comes back.
WHEN = ("at", "wait_for", "pull_request", "wait_session")
WAITS = ("ready", "merged", "news", "finishes")
#: What each field of an answer holds. All but NEVER_NULL can be null.
FIELDS = {"sessions": list, "after_minutes": int, "date": str, "time": str, "wait_for": str, "pull_request": str, "wait_session": int,
          "put_in": str, "move_to": str, "note": str, "question": str}
NEVER_NULL = ("sessions", "note", "question")
QUOTES = "\"'“”‘’` "


def moment(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M")


def clean(value):
    """A value without the quotation marks a model sometimes puts around it."""
    return value.strip(QUOTES) if isinstance(value, str) else value


def outcome(line: dict, sidebar: dict, answer: dict) -> dict:
    """What code would do with an answer: ask, or the things it would set."""
    typed, now = line["typed"], moment(line["clock"])
    sections = {name.lower(): name for name in sidebar["sections"]}
    sessions = sorted(set(answer["sessions"]))
    note = clean(answer["note"]).rstrip(".")
    named = [clean(answer[field]) or None for field in ("put_in", "move_to")]
    day, hour = clean(answer["date"]), clean(answer["time"])
    length, wait, pull = answer["after_minutes"], answer["wait_for"], clean(answer["pull_request"])
    try:
        times = {now + timedelta(minutes=length)} if length is not None else set()
        times |= {moment(f"{day} {hour}")} if day or hour else set()
    except (OverflowError, ValueError):
        return ASKS
    at = min(times, default=None)
    if (clean(answer["question"])
            or len(times) > 1
            or not sessions or not all(1 <= n <= len(sidebar["sessions"]) for n in sessions)
            or any(name and name.lower() not in sections for name in named)
            or (at and at <= now)
            or note not in typed
            or (wait == "finishes" and not 1 <= (answer["wait_session"] or 0) <= len(sidebar["sessions"]))
            or (wait not in (None, "finishes") and not pull)
            or not (at or wait or (named[0] and not named[1]))):
        return ASKS
    put_in, move_to = (name and sections[name.lower()] for name in named)
    return {
        "at": at and at.strftime("%Y-%m-%d %H:%M"),
        "sessions": sessions,
        "note": note,
        "wait_for": wait,
        "pull_request": re.sub(r"^(?:pr|pull request)?\s*#?(?=\d+$)", "", pull, flags=re.I) if pull and wait else None,
        "wait_session": answer["wait_session"] if wait else None,
        "put_in": put_in,
        "move_to": move_to,
    }


def whole(want: dict) -> dict:
    """An expected answer with the fields it leaves out."""
    if want.get("asks"):
        return ASKS
    blank = dict.fromkeys(("at", "wait_for", "pull_request", "wait_session", "put_in", "move_to"))
    return {**blank, "note": "", **want}


def score(line: dict, sidebar: dict, answer: dict | None) -> tuple[bool, bool, str]:
    """(right, set a wrong time without asking, what was off)."""
    if answer is None:
        return False, False, "no answer"
    got = outcome(line, sidebar, answer)
    wanted = [whole(w) for w in [line["want"], *line.get("also", [])]]
    if got in wanted:
        return True, False, ""
    if got == ASKS:
        return False, False, f"asks: {answer['question'] or 'code would ask, because of ' + json.dumps(answer, ensure_ascii=False)}"
    comes_back = [got[k] for k in WHEN]
    is_wrong_time = any(comes_back) and all(w == ASKS or comes_back != [w[k] for k in WHEN] for w in wanted)
    want = wanted[0]
    off = [f"{k} {v!r}, not {want.get(k)!r}" for k, v in got.items() if want != ASKS and v != want.get(k)]
    return False, is_wrong_time, "; ".join(off) or f"should ask, and sets {json.dumps({k: v for k, v in got.items() if v}, ensure_ascii=False)}"


def read_lines(path: Path = HERE / "lines.json") -> tuple[list[dict], dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["lines"], data["sidebars"]


def ask_models(claude: str, models: list[str], lines: list[dict], sidebars: dict, at_once: int) -> list[dict]:
    """Every model's answer to every line, in no fixed order."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        plugin = folder / "plugin"
        (plugin / ".claude-plugin").mkdir(parents=True)
        (plugin / "hooks").mkdir()
        (plugin / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": "snooze-lines", "version": "0.0.0", "description": "Reads /snooze lines with the real model"}))
        (plugin / "hooks" / "hooks.json").write_text(json.dumps({"modules": ["./register.ts"]}))
        for source in HERE.glob("*.ts"):
            shutil.copy2(source, plugin / "hooks")
        job = {"models": models, "atOnce": at_once,
               "lines": [{"typed": x["typed"], "clock": x["clock"], **sidebars[x["sidebar"]]} for x in lines]}
        (folder / "job.json").write_text(json.dumps(job), encoding="utf-8")
        # Only this plugin: none of yours are loaded, and no session is kept.
        done = subprocess.run(
            [claude, "-p", f"/snooze-lines {folder}", "--plugin-dir", str(plugin), "--setting-sources", "project",
             "--strict-mcp-config", "--no-session-persistence"],
            cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        answers = folder / "answers.json"
        if not answers.is_file():
            raise RuntimeError(f"the plugin gave no answers: {(done.stdout + done.stderr).strip()[:500]}")
        given = json.loads(answers.read_text(encoding="utf-8"))
        if len(given) != len(models) * len(lines):
            raise RuntimeError(f"the plugin gave {len(given)} answers, not {len(models) * len(lines)}")
        return given


def parsed(text: str | None) -> dict | None:
    """The answer, if it has the form that was asked for."""
    try:
        answer = json.loads(text or "")
    except ValueError:
        return None
    has_form = (isinstance(answer, dict) and set(answer) == set(FIELDS)
                and all(type(v) is FIELDS[k] or (v is None and k not in NEVER_NULL) for k, v in answer.items())
                and all(type(n) is int for n in answer["sessions"]) and answer["wait_for"] in (None, *WAITS))
    return answer if has_form else None


def report(model: str, lines: list[dict], sidebars: dict, answers: list[dict]) -> bool:
    """Print how one model did. Returns whether it meets every number."""
    rows = [(lines[a["line"]], a, score(lines[a["line"]], sidebars[lines[a["line"]]["sidebar"]], parsed(a.get("text")))) for a in answers]
    share = lambda some, all_: len(some) / max(1, len(all_))
    right = [r for r in rows if r[2][0]]
    wrong_times = [r for r in rows if r[2][1]]
    fast = [r for r in rows if "text" in r[1] and r[1]["ms"] < FAST_MS]
    times = sorted(r[1]["ms"] for r in rows)
    meets = (share(right, rows) >= LEAST_RIGHT and len(wrong_times) <= MOST_WRONG_TIMES and share(fast, rows) >= LEAST_FAST)
    print(f"\n{model} ({', '.join(sorted({a['answeredBy'] for a in answers if 'answeredBy' in a})) or 'never answered'}): "
          f"{'meets every number' if meets else 'MISSES A NUMBER'}")
    print(f"  right: {len(right)} of {len(rows)}, {share(right, rows):.1%} (at least {LEAST_RIGHT:.0%})")
    for part in sorted({line["part"] for line in lines}):
        some = [r for r in rows if r[0]["part"] == part]
        print(f"    {part}: {sum(r[2][0] for r in some)} of {len(some)}, {share([r for r in some if r[2][0]], some):.1%}")
    print(f"  wrong times set without asking: {len(wrong_times)} (at most {MOST_WRONG_TIMES})")
    print(f"  under {FAST_MS / 1000:.0f} seconds: {share(fast, rows):.1%} (at least {LEAST_FAST:.0%}); "
          f"in the middle {times[len(times) // 2] / 1000:.1f} s, slowest {times[-1] / 1000:.1f} s")
    failed = Counter(a["failed"] for a in answers if "failed" in a)
    if failed:
        print(f"  no answer: {dict(failed)}")
    misses = Counter((line["part"], line["typed"], ("WRONG TIME " if wrong else "") + why) for line, _, (ok, wrong, why) in rows if not ok)
    for (part, typed, why), n in sorted(misses.items()):
        print(f"  - [{part}] {typed!r} x{n}: {why}")
    return meets


def count(text: str) -> int:
    if int(text) < 1:
        raise argparse.ArgumentTypeError("it has to be 1 or more")
    return int(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", action="append", help=f"sonnet, haiku or a full name; more than one is fine (default: {MODEL})")
    ap.add_argument("--part", choices=("tune", "held", "all"), default="all", help="which lines to read (default: all)")
    ap.add_argument("--tries", type=count, default=3, help="how often each line is read (default: 3)")
    ap.add_argument("--at-once", type=count, default=8, help="how many calls run at the same time (default: 8)")
    args = ap.parse_args(argv)
    claude = shutil.which("claude")
    if claude is None:
        print("try_snooze_lines: no claude command on the PATH")
        return 1
    lines, sidebars = read_lines()
    lines = [x for x in lines if args.part in ("all", x["part"])]
    models = args.model or [MODEL]
    try:
        answers = ask_models(claude, models, lines * args.tries, sidebars, args.at_once)
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"try_snooze_lines: {error}\nIt needs the claude command, signed in.")
        return 1
    for a in answers:
        a["line"] %= len(lines)
    print(f"{len(lines)} lines, {args.tries} tries each, {args.at_once} calls at once")
    return 0 if all([report(m, lines, sidebars, [a for a in answers if a["model"] == m]) for m in models]) else 1


if __name__ == "__main__":
    sys.exit(main())
