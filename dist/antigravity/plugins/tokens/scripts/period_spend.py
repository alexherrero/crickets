#!/usr/bin/env python3
"""Period spend from Claude Code transcripts, read-only.

Why this exists: a `session-cost` snapshot is a session's lifetime total, so
summing the latest snapshot per session books all of that session's spend into
the month of its last turn. This module computes spend the other way round:
every assistant message is priced once and booked to the day of its OWN
timestamp.

Rules (each one fixed a real overcount or undercount):
  - A message is one `message.id`. Streaming writes the same id on several
    lines; the last line of a file carries the final usage (analyzer.py's rule).
  - The same id also appears in several FILES when a session is forked or
    resumed (the new file replays the old turns). Across files an id is
    counted once, keeping the copy with the most tokens.
  - A line with no id is counted once, keyed by its file and line number.
  - Main-session transcripts are `<project>/<session>.jsonl`; sub-agent
    transcripts live under `<project>/<session>/subagents/**/agent-*.jsonl`
    (workflow agents one level deeper). The folder name is the parent session.
  - A message's day is its own `timestamp`, in UTC unless `--tz-offset` says
    otherwise.

Read-only: it opens transcripts for reading and prints; it writes nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
from pricing import cost_usd_or_none  # noqa: E402


def classify_transcript(path: Path, root: Path) -> "tuple[str, str]":
    """Return `(kind, parent_session)` for a transcript under `root`.

    kind is `main` or `subagent`; parent_session is the session the spend
    belongs to (the file's own id for a main transcript, the session folder
    for a sub-agent's).
    """
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        parts = path.parts
    if "subagents" in parts:
        i = parts.index("subagents")
        return "subagent", parts[i - 1] if i >= 1 else ""
    return "main", path.stem


def iter_transcripts(root: Path):
    """Every `*.jsonl` under `root`, sorted, skipping unreadable directories."""
    try:
        yield from sorted(root.rglob("*.jsonl"))
    except OSError:
        return


def _parse_ts(ts: str) -> "datetime | None":
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def day_of(ts: str, tz: timezone = timezone.utc) -> str:
    """The calendar day (YYYY-MM-DD) of an ISO timestamp in `tz`, or ''."""
    dt = _parse_ts(ts)
    return dt.astimezone(tz).strftime("%Y-%m-%d") if dt else ""


def read_messages(path: Path):
    """Yield `(msg_id_or_None, line_no, record)` for each assistant line with
    usage, in file order. Malformed lines are skipped."""
    try:
        fh = open(path, encoding="utf-8")
    except OSError:
        return
    with fh:
        for n, raw in enumerate(fh):
            raw = raw.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict) or rec.get("type") != "assistant":
                continue
            msg = rec.get("message")
            if not isinstance(msg, dict) or not msg.get("usage"):
                continue
            mid = msg.get("id")
            yield (mid if isinstance(mid, str) and mid else None), n, rec


def _tokens(usage: dict) -> int:
    return sum(int(usage.get(k, 0) or 0) for k in (
        "input_tokens", "cache_creation_input_tokens",
        "cache_read_input_tokens", "output_tokens"))


def _agent_type(path: Path) -> str:
    """A sub-agent's type from the `.meta.json` beside its transcript, or ''."""
    try:
        data = json.loads((path.parent / (path.stem + ".meta.json")).read_text(encoding="utf-8"))
        value = data.get("agentType") or ""
        return value if isinstance(value, str) else ""
    except (OSError, ValueError, AttributeError):
        return ""


def collect(root: Path, *, tz: timezone = timezone.utc) -> "tuple[dict, dict]":
    """Fold every transcript under `root` into one record per message.

    Returns `(messages, stats)`. `messages` maps a message key to
    `{"kind", "parent", "model", "day", "ts", "agent", "usage"}` (`ts` the message's own
    timestamp, `agent` a sub-agent's type or ''); `stats` counts files,
    lines, ids seen in more than one file, and ids seen as both kinds.
    """
    messages: dict = {}
    stats = {"files": 0, "lines": 0, "cross_file_duplicates": 0, "kind_collisions": 0}
    for path in iter_transcripts(root):
        kind, parent = classify_transcript(path, root)
        agent = _agent_type(path) if kind == "subagent" else ""
        stats["files"] += 1
        # Within a file the last line per id wins (final streamed usage).
        in_file: dict = {}
        for mid, n, rec in read_messages(path):
            stats["lines"] += 1
            key = mid if mid is not None else f"{path}:{n}"
            in_file[key] = rec
        for key, rec in in_file.items():
            msg = rec["message"]
            entry = {
                "kind": kind, "parent": parent,
                "model": msg.get("model") or "unknown",
                "day": day_of(rec.get("timestamp", ""), tz),
                "ts": rec.get("timestamp", "") or "", "agent": agent,
                "usage": msg["usage"],
            }
            prior = messages.get(key)
            if prior is None:
                messages[key] = entry
                continue
            stats["cross_file_duplicates"] += 1
            if prior["kind"] != kind:
                stats["kind_collisions"] += 1
            if _tokens(entry["usage"]) > _tokens(prior["usage"]):
                messages[key] = entry
    return messages, stats


def summarize(messages: dict, start: str, end: str) -> dict:
    """Total spend by kind and model for days in `[start, end]` (inclusive,
    YYYY-MM-DD). Messages with no usable timestamp are counted apart."""
    out = {"main": 0.0, "subagent": 0.0, "by_model": {}, "by_day": {},
           "messages": 0, "undated": 0, "unpriced": {}, "undated_usd": 0.0}
    for e in messages.values():
        cost = cost_usd_or_none(e["usage"], e["model"])
        in_period = bool(e["day"]) and start <= e["day"] <= end
        if cost is None:
            if in_period and e["model"] != "<synthetic>" and _tokens(e["usage"]) > 0:
                out["unpriced"][e["model"]] = out["unpriced"].get(e["model"], 0) + _tokens(e["usage"])
            cost = 0.0
        if not e["day"]:
            out["undated"] += 1
            out["undated_usd"] += cost
            continue
        if not (start <= e["day"] <= end):
            continue
        out["messages"] += 1
        out[e["kind"]] += cost
        out["by_model"][e["model"]] = out["by_model"].get(e["model"], 0.0) + cost
        d = out["by_day"].setdefault(e["day"], {"main": 0.0, "subagent": 0.0})
        d[e["kind"]] += cost
    out["total"] = out["main"] + out["subagent"]
    out["subagent_share"] = (out["subagent"] / out["total"]) if out["total"] else 0.0
    return out


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description="Period spend from transcripts (read-only).")
    ap.add_argument("--root", default=str(Path.home() / ".claude" / "projects"))
    ap.add_argument("--start", required=True, help="first day, YYYY-MM-DD")
    ap.add_argument("--end", required=True, help="last day, YYYY-MM-DD (inclusive)")
    ap.add_argument("--tz-offset-hours", type=float, default=0.0,
                    help="day boundary offset from UTC (default 0: UTC days)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    tz = timezone(timedelta(hours=args.tz_offset_hours))
    messages, stats = collect(Path(args.root), tz=tz)
    s = summarize(messages, args.start, args.end)
    if args.json:
        print(json.dumps({"start": args.start, "end": args.end, **s, "stats": stats}, indent=2, sort_keys=True))
        return 0
    print(f"period {args.start}..{args.end} (day boundary UTC{args.tz_offset_hours:+g})")
    print(f"  total      ${s['total']:,.2f}")
    print(f"  main       ${s['main']:,.2f}")
    print(f"  sub-agents ${s['subagent']:,.2f}  ({s['subagent_share'] * 100:.2f}% of total)")
    print(f"  messages in period: {s['messages']:,}; undated: {s['undated']:,} (${s['undated_usd']:,.2f})")
    print(f"  transcripts: {stats['files']:,}; assistant lines read: {stats['lines']:,}; "
          f"ids seen in more than one file: {stats['cross_file_duplicates']:,}; "
          f"ids seen as both main and sub-agent: {stats['kind_collisions']:,}")
    for model, cost in sorted(s["by_model"].items(), key=lambda kv: -kv[1]):
        print(f"  {model:<28} ${cost:,.2f}")
    if s["unpriced"]:
        print("  unpriced (counted $0): " + ", ".join(f"{m} {t:,} tok" for m, t in sorted(s["unpriced"].items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
