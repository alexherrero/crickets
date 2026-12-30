#!/usr/bin/env python3
"""agentm_home.py — find the agentm tree a crickets plugin should use.

    agentm_home.py root        print the agentm tree
    agentm_home.py find REL    print REL inside that tree, when it is a file
    agentm_home.py version     print its version, or "unknown" for a tree with
                               no VERSION file (a working copy); exit 5 when
                               too old

The rule is agentm's own (`harness/hooks/lib/locate-agentm.sh`, agentm task
209), applied here because a plugin has to find agentm before it can run any
agentm file:

  1. $AGENTM_HOME, when set. A value that is not an agentm tree is an error,
     never a fall-through: a session asked to run a working copy must not
     quietly run the installed one.
  2. ~/.local/share/agentm/current, the installed release.

Nothing else: no clone is ever looked for (agentm task 211). Both rungs count
a tree only when it holds scripts/harness_memory.py, as agentm's locator does.

The oldest agentm crickets runs against is MIN_AGENTM. An installed release
carries its version in VERSION (first line); an older one is refused like a
missing one, with the minimum named on stderr, once per process. A tree with no
VERSION file is a working copy named by AGENTM_HOME, and is not judged.

Exit codes: 0 with the path on stdout; 1, silent, when agentm is not found; 2
with a message on stderr when AGENTM_HOME is set and wrong; 5 with a message on
stderr when the installed agentm is older than MIN_AGENTM.

In-process callers load this file by path from their own directory and call
`dirs(rel)`. Every plugin that looks up agentm ships a byte-identical copy;
scripts/test_agentm_home.py pins the copies and the order. Standard library only.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path


# The first agentm that installs as a package (agentm task 209); crickets
# task 107 finds agentm through that package's layout.
MIN_AGENTM = "10.12.0"
TOO_OLD = 5


class AgentmHomeError(RuntimeError):
    """AGENTM_HOME is set and does not name an agentm tree."""


def _key(version: str) -> "tuple[int, ...] | None":
    """(major, minor, patch) of `X.Y.Z`; a -candidate or +build suffix is
    ignored, so 10.13.0-rc1 counts as 10.13.0."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.+-]*)?", version.strip())
    return tuple(int(x) for x in m.groups()) if m else None


def version(root: Path) -> "str | None":
    """The release version in <root>/VERSION, or None (no file: a working
    copy)."""
    try:
        first = (root / "VERSION").read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError):
        return None
    return first or None


def too_old(root: Path) -> "str | None":
    """A message naming the minimum when <root> is an installed agentm older
    than MIN_AGENTM, else None. An unreadable version is too old: a package
    always writes one."""
    v = version(root)
    if v is None:
        return None
    k = _key(v)
    if k is not None and k >= _key(MIN_AGENTM):
        return None
    return (f"agentm: the agentm at {root} is version {v}; crickets needs agentm "
            f"{MIN_AGENTM} or newer. Update it (agentm-update), or set AGENTM_HOME "
            "to a newer tree.")


def _is_tree(root: Path) -> bool:
    return (root / "scripts" / "harness_memory.py").is_file()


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
    return current if _is_tree(current) else None


_warned = False


def dirs(rel: str) -> "list[Path]":
    """[<agentm tree>/<rel>], or [] when there is no agentm. A wrong
    AGENTM_HOME, or an installed agentm older than MIN_AGENTM, gives [] and
    says so on stderr, once per process."""
    global _warned
    try:
        root = locate()
        problem = too_old(root) if root is not None else None
    except AgentmHomeError as exc:
        root, problem = None, str(exc)
    if problem:
        if not _warned:
            print(problem, file=sys.stderr)
            _warned = True
        return []
    return [] if root is None else [root / rel]


def main(argv: "list[str]") -> int:
    if not argv or argv[0] not in ("root", "find", "version") \
            or len(argv) != (2 if argv[0] == "find" else 1):
        print("usage: agentm_home.py root | find REL | version", file=sys.stderr)
        return 2
    try:
        root = locate()
    except AgentmHomeError as exc:
        print(exc, file=sys.stderr)
        return 2
    if root is None:
        return 1
    problem = too_old(root)
    if problem:
        print(problem, file=sys.stderr)
        return TOO_OLD
    if argv[0] == "version":
        print(version(root) or "unknown")
        return 0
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
