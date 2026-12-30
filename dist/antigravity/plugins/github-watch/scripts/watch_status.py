#!/usr/bin/env python3
"""watch_status.py — say whether the GitHub watcher can run on this machine, and why not.

    watch_status.py

This plugin holds only a list: what to look for on GitHub, and the prompts. The program
that reads it, `agentmwatch`, is part of AgentM. crickets installs with or without it,
and its installer prints what this says, so that nobody waits for a watcher that isn't
there. It changes nothing and asks no network.

Exit code: always 0. Standard library only.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

import agentm_home  # noqa: E402

# The first AgentM with the watcher in it.
MIN_WATCHER = "10.36.0"
PAGE = "https://github.com/alexherrero/crickets/wiki/GitHub-Watch"
REST = "The rest of crickets works without it, and so does `/developer-workflow --check --council`."


def switched_on() -> bool:
    """Whether the runner has the watcher's job, switched on."""
    home = os.environ.get("AGENTM_RUNNER_HOME", "").strip()
    runner = Path(os.path.expanduser(home)) if home else Path.home() / ".agentm" / "runner"
    try:
        job = (runner / "jobs" / "agentmwatch.yaml").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return bool(re.search(r"(?m)^enabled:\s*(?:true|yes|on)\s*(?:#.*)?$", job, re.IGNORECASE))


def status() -> str:
    off = "The GitHub watcher is off: "
    try:
        root = agentm_home.locate()
    except agentm_home.AgentmHomeError as exc:
        return f"{off}{str(exc).removeprefix('agentm: ')}. {REST}"
    if root is None:
        return f"{off}it is part of AgentM, which isn't installed. {REST} To add it: {PAGE}"
    version = agentm_home.version(root)  # None for a working copy, which isn't judged
    if version is not None:
        key = agentm_home._key(version)
        if key is None or key < agentm_home._key(MIN_WATCHER):
            return (f"{off}it came with AgentM {MIN_WATCHER}, and this machine has {version}. "
                    f"Run `agentm-update` to get it. {REST}")
    program = Path.home() / ".local" / "bin" / ("agentmwatch.exe" if os.name == "nt" else "agentmwatch")
    if not program.is_file():
        return (f"{off}AgentM is here, and its program `agentmwatch` isn't. "
                f"Run `agentm-update` once more to get it. {REST}")
    if not switched_on():
        return f"The GitHub watcher is installed and switched off. It starts nothing until you switch it on: {PAGE}"
    return "The GitHub watcher is on."


if __name__ == "__main__":
    print(status())
    sys.exit(0)
