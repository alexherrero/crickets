#!/usr/bin/env python3
"""review_report.py — compare the two review modes over the loop records.

    review_report.py PATH [PATH ...] [--transcripts ROOT] [--json]

Each PATH is a `loop-*.json` record or a folder searched for them (a task folder, `tasks/`, a
repo's `.harness/`). Each record counts under its own mode: `per-step`, or `per-plan` (the step
records of a per-plan plan, which hold no reviews, and the plan-level `loop-plan-review.json`
that holds the one review). A record written before the switch existed counts as `per-step`.

Per mode it prints:
    records          step records and plan-level records
    reviews          review passes that ran (a pass with at least one round), their rounds,
                     and the operator-decided, coordinator-accepted and escalated ones
    findings         by class, how many were `real`, and the share
    cross-review     passes by how the review ran: cross-model, self-review, none. Self-review
                     and none are the fallbacks
    sub-agent spend  see below

Sub-agent spend needs `--transcripts` (Claude Code's `~/.claude/projects`) and the `tokens`
plugin's `period_spend.py`. It sums the cost of reviewer sub-agents (`adversarial-reviewer*`,
`security-auditor`, `tech-lead`, `art-director`, `evaluator`) whose messages fall between a record's
`created` and `updated` stamps. The window is time, not session, so another session running reviewers at the same time
is counted too: it is an upper bound, and it says so. A message whose model has no price adds
nothing to the sum, so those messages are counted and printed by model: a total with some of them
is too low. Records written before the stamps existed
have no window and are listed as not attributable. Read-only; nothing is written.

Exit 0; 2 on a usage error or an unreadable record. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent
REVIEW_AGENTS = ("adversarial-reviewer", "adversarial-reviewer-cross", "security-auditor", "tech-lead", "art-director", "evaluator")
CLASSES = ("real", "tradeoff", "misread", "noise")
MODES = ("per-step", "per-plan")
_TOKEN_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_LR = _load_module("loop_record_for_report", _HERE / "loop_record.py")


def find_records(paths: List[str]) -> List[str]:
    found = []  # type: List[str]
    for p in paths:
        if os.path.isdir(p):
            for dirpath, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
                found += [os.path.join(dirpath, f) for f in files
                          if f.startswith("loop-") and f.endswith(".json")]
        elif os.path.isfile(p):
            found.append(p)
        else:
            raise ValueError("no such file or folder: %s" % p)
    return sorted(set(found))


def _parse(ts: str) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def _merge(windows: List[Tuple[datetime.datetime, datetime.datetime]]):
    out = []  # type: List[List[datetime.datetime]]
    for a, b in sorted(windows):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def summarize(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Per-mode totals. `records` are loaded loop records (with a `_path` added)."""
    out = {}  # type: Dict[str, Any]
    for mode in MODES:
        mine = [r for r in records if r.get("review", "per-step") == mode]
        m = {"records": len(mine),
             "plan_level_records": sum(1 for r in mine if r.get("scope") == "plan"),
             "reviews_run": 0, "rounds": 0, "decided": 0, "accepted": 0, "escalated": 0, "done_checks": 0,
             "findings": {c: 0 for c in CLASSES}, "cross_review": {"cross-model": 0, "self-review": 0, "none": 0,
                                                                  "not recorded": 0},
             "windows": []}  # type: Dict[str, Any]
        for r in mine:
            for p in r.get("passes", []):
                rounds = p.get("rounds", [])
                if not rounds:
                    continue
                if p.get("kind") == "done-check":
                    m["done_checks"] += 1
                    continue
                m["reviews_run"] += 1
                m["rounds"] += len(rounds)
                verdict = _LR.stop_verdict(r, p["name"])
                m["decided"] += verdict == "decided"
                m["accepted"] += verdict == "accepted"
                m["escalated"] += verdict == "escalate"
                for rd in rounds:
                    for f in rd["findings"]:
                        m["findings"][f["class"]] += 1
                if p.get("reviewer") == "cross-review":
                    ran = (p.get("cross_review") or {}).get("ran", "not recorded")
                    m["cross_review"][ran] += 1
            a, b = _parse(r.get("created", "")), _parse(r.get("updated", ""))
            if a and b and b >= a:
                m["windows"].append((a, b))
        total = sum(m["findings"].values())
        m["findings_total"] = total
        m["real_share"] = (m["findings"]["real"] / total) if total else None
        m["fallbacks"] = m["cross_review"]["self-review"] + m["cross_review"]["none"]
        m["records_without_window"] = m["records"] - len(m["windows"])
        out[mode] = m
    return out


def attribute_spend(summary: Dict[str, Any], messages: Dict[str, Any]) -> None:
    """Add `spend` to each mode: reviewer sub-agent cost inside the mode's merged windows."""
    cost_fn = _load_cost()
    for mode, m in summary.items():
        windows = _merge(m["windows"])
        reviewer = other = 0.0
        unpriced = {}  # type: Dict[str, int]
        for e in messages.values():
            if e.get("kind") != "subagent":
                continue
            t = _parse(e.get("ts", ""))
            if t is None or not any(a <= t <= b for a, b in windows):
                continue
            cost = cost_fn(e["usage"], e["model"])
            if cost is None:
                # Claude Code's own notices (`<synthetic>`) and empty messages cost nothing.
                if e["model"] != "<synthetic>" and any(e["usage"].get(k) for k in _TOKEN_KEYS):
                    unpriced[e["model"]] = unpriced.get(e["model"], 0) + 1
                cost = 0.0
            if any(e.get("agent", "").endswith(x) for x in REVIEW_AGENTS):
                reviewer += cost
            else:
                other += cost
        m["spend"] = {"reviewer_subagents_usd": round(reviewer, 2), "other_subagents_usd": round(other, 2),
                      "windows": len(windows), "unpriced_messages": unpriced}


def _load_cost():
    return _load_module("pricing_for_report", _tokens_dir() / "pricing.py").cost_usd_or_none


_TOKENS_DIR = None  # type: Optional[Path]


def _tokens_dir() -> Path:
    if _TOKENS_DIR is None:
        raise RuntimeError("the tokens plugin's scripts folder is not set")
    return _TOKENS_DIR


def find_tokens_scripts(override: Optional[str]) -> Optional[Path]:
    """The tokens plugin's `scripts/` folder: `--tokens-scripts`, else the sibling resolver."""
    if override:
        p = Path(override)
        return p if (p / "period_spend.py").is_file() else None
    try:
        r = subprocess.run([sys.executable, str(_HERE / "sibling_plugin.py"), "tokens", "scripts/period_spend.py"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    return Path(r.stdout.strip()).parent


def render(summary: Dict[str, Any], spend_note: str) -> str:
    lines = ["# Review modes compared", ""]
    for mode in MODES:
        m = summary[mode]
        lines += ["## %s" % mode, ""]
        if not m["records"]:
            lines += ["No records.", ""]
            continue
        f = m["findings"]
        share = "n/a" if m["real_share"] is None else "%d%%" % round(100 * m["real_share"])
        lines += [
            "- records: %d (%d plan-level)" % (m["records"], m["plan_level_records"]),
            "- review passes run: %d in %d round(s); done-checks run: %d; decided by the operator: %d; "
            "accepted by the coordinator: %d; escalated: %d" % (m["reviews_run"], m["rounds"], m["done_checks"], m["decided"],
                                m["accepted"], m["escalated"]),
            "- findings: %d (%s); real: %d of %d (%s)"
            % (m["findings_total"], ", ".join("%s %d" % (c, f[c]) for c in CLASSES), f["real"],
               m["findings_total"], share),
            "- cross-review: %s; fallbacks (self-review or none): %d"
            % (", ".join("%s %d" % (k, v) for k, v in m["cross_review"].items() if v) or "no review passes",
               m["fallbacks"]),
        ]
        if "spend" in m and not m["spend"]["windows"]:
            lines.append("- sub-agent spend: n/a (%d record(s) have no created/updated window)"
                         % m["records_without_window"])
        elif "spend" in m:
            s = m["spend"]
            lines.append("- sub-agent spend in the records' windows (upper bound): reviewers $%.2f, other "
                         "sub-agents $%.2f over %d window(s); %d record(s) have no window"
                         % (s["reviewer_subagents_usd"], s["other_subagents_usd"], s["windows"],
                            m["records_without_window"]))
            if s["unpriced_messages"]:
                lines.append("- not priced, so missing from that spend: %d message(s) (%s)"
                             % (sum(s["unpriced_messages"].values()),
                                ", ".join("%s %d" % kv for kv in sorted(s["unpriced_messages"].items()))))
        else:
            lines.append("- sub-agent spend: %s" % spend_note)
        lines.append("")
    lines.append("Spend is by time window, not session: a reviewer running in another session at the "
                 "same time is counted too.")
    return "\n".join(lines).rstrip("\n") + "\n"


def main(argv: Optional[list] = None) -> int:
    global _TOKENS_DIR
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", help="loop-*.json records, or folders to search")
    ap.add_argument("--transcripts", help="Claude Code transcripts root (~/.claude/projects) for spend")
    ap.add_argument("--tokens-scripts", help="the tokens plugin's scripts folder (default: found by sibling_plugin)")
    ap.add_argument("--json", action="store_true")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        lr = _LR
        records = []
        for path in find_records(args.paths):
            try:
                rec = lr.load(path)
            except lr.RecordError as exc:
                print("review_report: skipping %s: %s" % (path, exc), file=sys.stderr)
                continue
            rec["_path"] = path
            records.append(rec)
    except ValueError as exc:
        print("review_report: %s" % exc, file=sys.stderr)
        return 2
    summary = summarize(records)
    note = "not asked for (pass --transcripts)"
    if args.transcripts:
        tdir = find_tokens_scripts(args.tokens_scripts)
        if tdir is None:
            note = "n/a (the tokens plugin is not installed)"
        else:
            _TOKENS_DIR = tdir
            ps = _load_module("period_spend_for_report", tdir / "period_spend.py")
            messages, _ = ps.collect(Path(args.transcripts))
            attribute_spend(summary, messages)
    for m in summary.values():
        m["windows"] = len(m["windows"])
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        sys.stdout.write(render(summary, note))
    return 0


if __name__ == "__main__":
    sys.exit(main())
