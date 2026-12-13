#!/usr/bin/env python3
"""review_mode.py — which review a plan gets: per step, or once over the whole plan.

    review_mode.py read [--plan PLAN.md] [--project-root REPO]

Prints `per-step` or `per-plan`. The first of these that is set wins:
    1. the plan's frontmatter, `review: per-plan` (or `per-step`)
    2. `.harness/project.json`, `{"review": {"mode": "per-plan"}}`
    3. `per-step`, the default

`per-step` is the loop as it always ran: a direction check and a correctness pass for each
medium or large step. `per-plan` leaves each step with its record and its free checks only, and
`/work` runs one correctness review over the plan's whole diff before close-out (see
`loop_record.py`'s review mode). The planning session picks the mode per plan, to compare the two
with `review_report.py`.

A value that is neither falls back to the next source and says so on stderr; this never raises.
Exit 0 always. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Optional

MODES = ("per-step", "per-plan")
DEFAULT = "per-step"
_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)


def _from_plan(plan: Optional[str]) -> Optional[str]:
    if not plan:
        return None
    try:
        text = Path(plan).read_text(encoding="utf-8")
    except OSError:
        return None
    m = _FRONT.match(text)
    if not m:
        return None
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and k.strip() == "review":
            return v.strip().strip("\"'") or None
    return None


def _from_project(root: Optional[str]) -> Optional[str]:
    try:
        data = json.loads((Path(root or ".") / ".harness" / "project.json").read_text(encoding="utf-8"))
        block = data.get("review") if isinstance(data, dict) else None
        mode = block.get("mode") if isinstance(block, dict) else None
        return mode if isinstance(mode, str) else None
    except (OSError, ValueError):
        return None


def read_mode(plan: Optional[str] = None, project_root: Optional[str] = None) -> str:
    for source, value in (("the plan's frontmatter", _from_plan(plan)),
                          ("project.json", _from_project(project_root))):
        if value is None:
            continue
        if value in MODES:
            return value
        print("review_mode: ignoring review %r in %s (want one of %s)" % (value, source, ", ".join(MODES)),
              file=sys.stderr)
    return DEFAULT


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    rd = sub.add_parser("read", help="print per-step or per-plan")
    rd.add_argument("--plan")
    rd.add_argument("--project-root")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    print(read_mode(args.plan, args.project_root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
