#!/usr/bin/env python3
"""agentm_home.py — find the agentm tree a crickets plugin should use.

    agentm_home.py root        print the agentm tree
    agentm_home.py find REL    print REL inside that tree, when it is a file

The rule is agentm's own (`harness/hooks/lib/locate-agentm.sh`, agentm task
209), applied here because a plugin has to find agentm before it can run any
agentm file:

  1. $AGENTM_HOME, when set. A value that is not an agentm tree is an error,
     never a fall-through: a session asked to run a working copy must not
     quietly run the installed one.
  2. ~/.local/share/agentm/current, the installed release.
  3. Until agentm task 211: the clone the installer recorded, as
     `source_clones.agentm` or the directory of `installer_source` in
     `$AGENTM_INSTALL_PREFIX/.agentm-config.json` (default `~/.claude`).
  4. Until agentm task 211: the conventional clone. LEGACY_CLONE below is the
     only place a crickets runtime file names a clone of agentm.

Rungs 1 to 3 count a tree only when it holds scripts/harness_memory.py, as
agentm's locator does. Rung 4 keeps the lookup crickets had before task 107:
the directory, with the caller checking for the file it wants.

Exit codes: 0 with the path on stdout; 1, silent, when agentm is not found; 2
with a message on stderr when AGENTM_HOME is set and wrong.

In-process callers load this file by path from their own directory and call
`dirs(rel)`. Every plugin that looks up agentm ships a byte-identical copy;
scripts/test_agentm_home.py pins the copies and the order. Standard library only.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


class AgentmHomeError(RuntimeError):
    """AGENTM_HOME is set and does not name an agentm tree."""


def _is_tree(root: Path) -> bool:
    return (root / "scripts" / "harness_memory.py").is_file()


def _recorded_clone() -> "Path | None":
    """Until task 211: the clone the installer recorded."""
    prefix = os.environ.get("AGENTM_INSTALL_PREFIX", "").strip()
    cfg = (Path(prefix) if prefix else Path.home() / ".claude") / ".agentm-config.json"
    try:
        d = json.loads(cfg.read_text(encoding="utf-8"))
        roots = [(d.get("source_clones") or {}).get("agentm"),
                 os.path.dirname(d.get("installer_source") or "")]
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    for r in roots:
        root = os.path.expanduser(r.strip()) if isinstance(r, str) else ""
        if root and _is_tree(Path(root)):
            return Path(root)
    return None


def legacy_clone() -> Path:
    """LEGACY_CLONE — until task 211 only; task 211 deletes this function."""
    return Path.home() / "Antigravity" / "agentm"


def locate() -> "Path | None":
    """The agentm tree, or None. Raises AgentmHomeError when AGENTM_HOME is
    set and wrong."""
    override = os.environ.get("AGENTM_HOME", "").strip()
    if override:
        root = Path(os.path.expanduser(override))
        if _is_tree(root):
            return root
        raise AgentmHomeError(
            f"agentm: AGENTM_HOME is set to {override}, which is not an agentm tree; "
            "unset it or point it at one")
    current = Path.home() / ".local" / "share" / "agentm" / "current"
    if _is_tree(current):
        return current
    clone = _recorded_clone()
    if clone is not None:
        return clone
    legacy = legacy_clone()
    return legacy if legacy.is_dir() else None


_warned = False


def dirs(rel: str) -> "list[Path]":
    """[<agentm tree>/<rel>], or [] when there is no agentm. A wrong
    AGENTM_HOME gives [] and says so on stderr, once per process."""
    global _warned
    try:
        root = locate()
    except AgentmHomeError as exc:
        if not _warned:
            print(exc, file=sys.stderr)
            _warned = True
        return []
    return [] if root is None else [root / rel]


def main(argv: "list[str]") -> int:
    if not argv or argv[0] not in ("root", "find") or len(argv) != (1 if argv[0] == "root" else 2):
        print("usage: agentm_home.py root | find REL", file=sys.stderr)
        return 2
    try:
        root = locate()
    except AgentmHomeError as exc:
        print(exc, file=sys.stderr)
        return 2
    if root is None:
        return 1
    if argv[0] == "root":
        print(root)
        return 0
    target = root / argv[1]
    if not target.is_file():
        return 1
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
