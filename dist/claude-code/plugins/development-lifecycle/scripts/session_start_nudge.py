#!/usr/bin/env python3
"""Session-start advisor line.

Says that a stronger advisor model is available when the project configures
one (`advisorModel`). Advisory only, **never** switches the session's model.
No advisor configured -> "" (silent, not an error string).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load_advisor_rider():
    spec = importlib.util.spec_from_file_location("advisor_rider", _HERE / "advisor_rider.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("advisor_rider", m)
    spec.loader.exec_module(m)
    return m


advisor_rider = _load_advisor_rider()


def session_start_nudge(advisor_model: str | None = None) -> str:
    """Render the session-start line. Never mutates anything — pure text."""
    return advisor_rider.advisor_availability_line(advisor_model) or ""
