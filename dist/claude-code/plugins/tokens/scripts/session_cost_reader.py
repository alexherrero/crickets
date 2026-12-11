#!/usr/bin/env python3
"""Read real `session-cost` telemetry events back from the device-local
event log (PLAN-observability-ledger task 3) -- the read-side counterpart to
session_cost_writer.py's write path.

fanout_cost_gate.estimate_per_agent_cost() accepts an `observed_records`
param shaped `[{"model", "cost_usd", "tokens_by_kind"}, ...]`; before real data
accumulates, every call falls back to `pricing.cost_usd` over
DEFAULT_AGENT_USAGE_PROFILE (a documented placeholder, never a measured
average). `load_observed_records()` closes that gap: it reads every
`events-*.jsonl` file under the telemetry directory and filters to
`event == "session-cost"` lines.

**Retargeted off the vault (PLAN-observability-ledger task 1 already moved
the write side; this task moves the read side to match).** Used to glob
`kind: session-cost` markdown under the vault and regex-parse `model:` /
`cost_usd:` lines back out; now reads the same JSONL event log
`session_cost_writer.py` appends to.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load_sibling(name: str):
    spec = importlib.util.spec_from_file_location(name, _HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, m)
    spec.loader.exec_module(m)
    return m


event_log = _load_sibling("event_log")


def load_observed_records(*, telemetry_root: "str | Path | None" = None) -> list[dict]:
    """Return `[{"model", "cost_usd", "tokens_by_kind"}, ...]`, one record per
    session and model, from the `session-cost` events across all
    `events-*.jsonl` files under the telemetry directory (`telemetry_root`, or
    `event_log.telemetry_dir()` -- itself `$AGENTM_TELEMETRY_DIR`-overridable
    -- when omitted).

    The Stop hook re-emits a session's running total on every turn, so only
    the latest event per (session, model) is an observation; averaging them
    all would weight long sessions by their turn count. Events with no
    session_id can't be matched up and each stand alone. `tokens_by_kind` is
    carried so the gate can tell "used tokens, had no price" from "free".

    Graceful-empty on any absent/unreadable path, malformed line, or missing
    field -- never raises. An empty return means "no observed data yet",
    which callers (fanout_cost_gate.py) already treat as "fall back to the
    pricing-profile estimate".
    """
    root = Path(telemetry_root) if telemetry_root is not None else event_log.telemetry_dir()
    if not root.is_dir():
        return []

    latest: dict = {}
    for path in sorted(root.glob("events-*.jsonl")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for raw in lines:
            raw = raw.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict) or rec.get("event") != "session-cost":
                continue
            if rec.get("parent_id"):
                # A sub-agent's snapshot (parent_id set): not a session
                # observation. Counting these would shrink the gate's
                # per-model average with many small agent runs.
                continue
            model = rec.get("model")
            cost = rec.get("cost_usd")
            if not isinstance(model, str) or not isinstance(cost, (int, float)):
                continue
            tokens = rec.get("tokens_by_kind")
            session_id = rec.get("session_id")
            has_session = isinstance(session_id, str) and session_id
            key = (session_id, model) if has_session else object()
            ts = rec.get("ts")
            ts = ts if isinstance(ts, str) else ""
            if key in latest and ts < latest[key][0]:
                continue
            latest[key] = (ts, {
                "model": model,
                "cost_usd": float(cost),
                "tokens_by_kind": tokens if isinstance(tokens, dict) else {},
            })
    return [record for _, record in latest.values()]
