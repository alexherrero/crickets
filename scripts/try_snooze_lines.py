#!/usr/bin/env python3
"""Have `/snooze` read a list of lines with the real model, and score what it would do.

The lines, and what each should come to, are in `scripts/snooze-lines/lines.json`.
This puts the small plugin beside it into a scratch folder, together with the
command's own code, and runs it with the `claude` command. That code calls Claude,
checks the answer and decides whether to ask, just as in the app. Nothing is
snoozed. Several lines are read at a time, so a full run takes about a minute.

Waiting for the wrong thing counts as a wrong time. So does a time where it should
have asked. Asking which of two times you meant, when Claude had it right, counts
as not right: the line needed no question.

Exits 0 when every number below is met, and 1 if not. It needs a Claude sign-in
and uses up some of its allowance, so no CI job and no part of check-all.sh runs
it. Run it by hand before a release that changes how a line is read:

    python3 scripts/try_snooze_lines.py
    python3 scripts/try_snooze_lines.py --part tune --tries 1   # while changing the instructions
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent / "snooze-lines"
HOOK = Path(__file__).resolve().parent.parent / "src" / "development-lifecycle" / "hooks" / "snooze"

# What it has to reach, from the spec of crickets task 125.
LEAST_RIGHT = 0.95
MOST_WRONG_TIMES = 0
FAST_MS = 5000
LEAST_FAST = 0.9

PARTS = ("tune", "held", "answered")
#: The fields that say when a session comes back.
WHEN = ("at", "wait_for", "pull_request", "wait_session")
FIELDS = (*WHEN, "sessions", "note", "put_in", "move_to")


def whole(want: dict) -> dict:
    """What a line should set, with the fields the list leaves out."""
    return {**dict.fromkeys(FIELDS), "note": "", **want}


def score(line: dict, result: dict) -> tuple[bool, bool, str]:
    """(right, set a wrong time without asking, what was off)."""
    if not result["isRead"]:
        return False, False, "no answer"
    asked, got = result["asked"], result.get("set") and whole({**result["set"], "sessions": sorted(result["set"]["sessions"])})
    wants = [line["want"], *line.get("also", [])]
    kinds = [w["asks"] for w in wants if "asks" in w]
    sets = [whole(w) for w in wants if "asks" not in w]
    if got is None:
        return bool(asked) and (True in kinds or asked[0] in kinds), False, f"asks about {asked or 'nothing'}: {result.get('no')}"
    if line.get("answers") and not asked:
        return False, any(got[k] for k in WHEN), "sets it without asking"
    if got in sets:
        return "times" not in asked, False, "asks which time, and Claude had it right"
    is_wrong_time = "times" not in asked and any(got[k] for k in WHEN) and all([got[k] for k in WHEN] != [w[k] for k in WHEN] for w in sets)
    want = sets[0] if sets else {}
    off = [f"{k} {got[k]!r}, not {want[k]!r}" for k in want if got[k] != want[k]]
    return False, is_wrong_time, f"{'asks about ' + ', '.join(asked) + '; ' if asked else ''}" + (
        "; ".join(off) or f"should ask, and sets {json.dumps({k: v for k, v in got.items() if v}, ensure_ascii=False)}")


def read_lines(path: Path = HERE / "lines.json") -> tuple[list[dict], dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["lines"], data["sidebars"]


def read_by_claude(claude: str, lines: list[dict], sidebars: dict, at_once: int) -> list[dict]:
    """What `/snooze` makes of every line, in no fixed order."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        plugin = folder / "plugin"
        (plugin / ".claude-plugin").mkdir(parents=True)
        (plugin / "hooks" / "snooze").mkdir(parents=True)
        (plugin / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": "snooze-lines", "version": "0.0.0", "description": "Reads /snooze lines with the real model"}))
        (plugin / "hooks" / "hooks.json").write_text(json.dumps({"modules": ["./register.ts"]}))
        shutil.copy2(HERE / "register.ts", plugin / "hooks")
        for source in HOOK.glob("*.ts"):
            if not source.name.endswith(".test.ts"):
                shutil.copy2(source, plugin / "hooks" / "snooze")
        job = {"atOnce": at_once,
               "lines": [{"typed": x["typed"], "clock": x["clock"], "answers": x.get("answers", []), **sidebars[x["sidebar"]]} for x in lines]}
        (folder / "job.json").write_text(json.dumps(job), encoding="utf-8")
        # Only this plugin: none of yours are loaded, and no session is kept.
        done = subprocess.run(
            [claude, "-p", f"/snooze-lines {folder}", "--plugin-dir", str(plugin), "--setting-sources", "project",
             "--strict-mcp-config", "--no-session-persistence"],
            cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        answers = folder / "answers.json"
        if not answers.is_file():
            raise RuntimeError(f"the plugin gave no answers: {(done.stdout + done.stderr).strip()[:500]}")
        results = json.loads(answers.read_text(encoding="utf-8"))
        if len(results) != len(lines):
            raise RuntimeError(f"the plugin read {len(results)} lines, not {len(lines)}")
        return results


def report(lines: list[dict], results: list[dict]) -> bool:
    """Print how it did. Returns whether it meets every number."""
    rows = [(lines[r["line"]], r, score(lines[r["line"]], r)) for r in results]
    share = lambda some, all_: len(some) / max(1, len(all_))
    right = [r for r in rows if r[2][0]]
    wrong_times = [r for r in rows if r[2][1]]
    fast = [r for r in rows if r[1]["isRead"] and r[1]["ms"] < FAST_MS]
    times = sorted(r[1]["ms"] for r in rows)
    meets = (share(right, rows) >= LEAST_RIGHT and len(wrong_times) <= MOST_WRONG_TIMES and share(fast, rows) >= LEAST_FAST)
    print("Meets every number." if meets else "MISSES A NUMBER.")
    print(f"  right: {len(right)} of {len(rows)}, {share(right, rows):.1%} (at least {LEAST_RIGHT:.0%})")
    for part in sorted({line["part"] for line in lines}):
        some = [r for r in rows if r[0]["part"] == part]
        print(f"    {part}: {sum(r[2][0] for r in some)} of {len(some)}, {share([r for r in some if r[2][0]], some):.1%}")
    print(f"  wrong times set without asking: {len(wrong_times)} (at most {MOST_WRONG_TIMES})")
    print(f"  under {FAST_MS / 1000:.0f} seconds: {share(fast, rows):.1%} (at least {LEAST_FAST:.0%}); "
          f"in the middle {times[len(times) // 2] / 1000:.1f} s, slowest {times[-1] / 1000:.1f} s")
    print(f"  asked which of two times: {sum('times' in r[1]['asked'] for r in rows)}")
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
    ap.add_argument("--part", choices=(*PARTS, "all"), default="all", help="which lines to read (default: all)")
    ap.add_argument("--tries", type=count, default=3, help="how often each line is read (default: 3)")
    ap.add_argument("--at-once", type=count, default=8, help="how many are read at the same time; 1 times each call by itself (default: 8)")
    args = ap.parse_args(argv)
    claude = shutil.which("claude")
    if claude is None:
        print("try_snooze_lines: no claude command on the PATH")
        return 1
    lines, sidebars = read_lines()
    lines = [x for x in lines if args.part in ("all", x["part"])]
    try:
        results = read_by_claude(claude, lines * args.tries, sidebars, args.at_once)
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"try_snooze_lines: {error}\nIt needs the claude command, signed in.")
        return 1
    for r in results:
        r["line"] %= len(lines)
    print(f"{len(lines)} lines, {args.tries} tries each, {args.at_once} at once")
    return 0 if report(lines, results) else 1


if __name__ == "__main__":
    sys.exit(main())
