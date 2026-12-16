#!/usr/bin/env python3
"""install_check.py — what crickets each host has installed, against a commit.

    install_check.py report --dist DIR --commit SHA   one line per host, then
                                                      each difference; exit 1
                                                      when there is one
    install_check.py record-agy --dist DIR --commit SHA --ref REF
                                                      note the commit agy's
                                                      copies came from

bootstrap.sh (crickets-update) runs this from the temporary checkout of the
commit it installs (crickets task 107). It reads, and never writes, what each
host keeps:

  Claude Code  ${CLAUDE_CONFIG_DIR:-~/.claude}/plugins/installed_plugins.json
               (each `<plugin>@crickets` entry's version, gitCommitSha and
               installPath)
  Antigravity  ~/.gemini/config/plugins/<plugin>/plugin.json (the version),
               and the commit record-agy wrote to
               ${XDG_STATE_HOME:-~/.local/state}/crickets/antigravity.json,
               since agy keeps no note of where a copy came from

A difference is: a host on another commit than SHA, a plugin whose version
differs from the one in DIST, a plugin installed on one host but not the other,
or a Claude Code install path outside its plugin cache. A Claude Code plugin
recorded at an older commit counts as current when its installed files match
DIST: `claude plugin update` keeps the copy it has, and that copy's recorded
commit, whenever a release leaves the plugin's version unchanged, so the
recorded commit alone would report a difference no update can clear. Standard
library only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

MARKETPLACE = "crickets"
# What Claude Code or a run of the plugin adds to an installed copy, which the
# release never holds: the cache's in-use markers (a folder of one file per
# process using the copy), its orphan marker, and Python's bytecode caches.
LOCAL_ONLY = {".in_use", ".orphaned_at", "__pycache__"}


def claude_dir() -> Path:
    env = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    return Path(env) if env else Path.home() / ".claude"


def agy_dir() -> Path:
    return Path.home() / ".gemini" / "config" / "plugins"


def agy_record() -> Path:
    base = os.environ.get("XDG_STATE_HOME", "").strip()
    return (Path(base) if base else Path.home() / ".local" / "state") / "crickets" / "antigravity.json"


def _json(path: Path) -> dict:
    """The JSON object in `path`, or {} when it is missing, unreadable or not
    an object."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def claude_installed() -> "dict[str, dict]":
    """{plugin: its installed_plugins.json entry} for each crickets plugin."""
    plugins = _json(claude_dir() / "plugins" / "installed_plugins.json").get("plugins")
    out = {}
    for key, entries in (plugins if isinstance(plugins, dict) else {}).items():
        name, _, market = str(key).partition("@")
        if market == MARKETPLACE and isinstance(entries, list) and entries \
                and isinstance(entries[0], dict):
            out[name] = entries[0]
    return out


def dist_versions(dist: Path, host: str) -> "dict[str, str]":
    manifest = ".claude-plugin/plugin.json" if host == "claude-code" else "plugin.json"
    out = {}
    root = dist / host / "plugins"
    if root.is_dir():
        for d in sorted(root.iterdir()):
            v = _json(d / manifest).get("version")
            if v:
                out[d.name] = v
    return out


def _tree(root: Path) -> "dict[str, Path] | None":
    """{relative path: file} under `root`, leaving out what only a local copy
    holds, or None when `root` is not a readable directory."""
    if not root.is_dir():
        return None
    out = {}
    try:
        for dirpath, dirnames, filenames in os.walk(root, onerror=_raise):
            dirnames[:] = [d for d in dirnames if d not in LOCAL_ONLY]
            for f in filenames:
                if f in LOCAL_ONLY or f.endswith(".pyc"):
                    continue
                full = Path(dirpath) / f
                out[full.relative_to(root).as_posix()] = full
    except OSError:
        return None
    return out


def _raise(err: OSError) -> None:
    raise err


def same_files(installed: Path, released: Path) -> bool:
    """True when `installed` holds exactly the files under `released`, byte
    for byte, apart from what only a local copy adds."""
    a, b = _tree(installed), _tree(released)
    if a is None or b is None or a.keys() != b.keys():
        return False
    try:
        return all(a[k].read_bytes() == b[k].read_bytes() for k in a)
    except OSError:
        return False


def agy_installed(names) -> "dict[str, str]":
    """{plugin: version} for each crickets plugin agy holds a copy of."""
    out = {}
    for name in names:
        v = _json(agy_dir() / name / "plugin.json").get("version")
        if v:
            out[name] = v
    return out


def report(dist: Path, commit: str) -> "tuple[list[str], list[str]]":
    """(summary lines, differences)."""
    lines, diffs = [], []
    want_claude = dist_versions(dist, "claude-code")
    want_agy = dist_versions(dist, "antigravity")
    short = commit[:12]

    claude = claude_installed()
    cache = (claude_dir() / "plugins" / "cache").resolve()
    if claude:
        commits = sorted({e.get("gitCommitSha") or "?" for e in claude.values()})
        line = f"claude-code: {len(claude)} plugins, commit {', '.join(c[:12] for c in commits)}"
        carried = 0
        for name, e in sorted(claude.items()):
            path = Path(e.get("installPath") or "")
            try:
                inside = path.resolve().is_relative_to(cache)
            except (OSError, ValueError):
                inside = False
            version_ok = name not in want_claude or e.get("version") == want_claude[name]
            if (e.get("gitCommitSha") or "?") != commit:
                # Same version and the same files as the release: Claude Code
                # kept the copy it had, so only its recorded commit is older.
                if inside and version_ok and name in want_claude and same_files(
                        path, dist / "claude-code" / "plugins" / name):
                    carried += 1
                else:
                    diffs.append(f"claude-code {name}: commit {(e.get('gitCommitSha') or '?')[:12]}, want {short}")
            if not version_ok:
                diffs.append(f"claude-code {name}: version {e.get('version')}, want {want_claude[name]}")
            if not inside:
                diffs.append(f"claude-code {name}: installed at {path}, not under {cache}")
        if carried:
            line += f" ({carried} recorded at an older commit, files match {short})"
        lines.append(line)
    else:
        lines.append("claude-code: no crickets plugins")

    agy = agy_installed(want_agy)
    rec = _json(agy_record())
    if agy:
        lines.append(f"antigravity: {len(agy)} plugins, commit {(rec.get('commit') or 'unrecorded')[:12]}")
        if rec.get("commit") != commit:
            diffs.append(f"antigravity: commit {(rec.get('commit') or 'unrecorded')[:12]}, want {short}")
        for name, v in sorted(agy.items()):
            if v != want_agy.get(name):
                diffs.append(f"antigravity {name}: version {v}, want {want_agy.get(name)}")
    else:
        lines.append("antigravity: no crickets plugins")

    if claude and agy:
        for name in sorted(set(claude) ^ set(agy)):
            where = "claude-code" if name in claude else "antigravity"
            diffs.append(f"{name}: installed on {where} only")
    return lines, diffs


def record_agy(dist: Path, commit: str, ref: str) -> Path:
    path = agy_record()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"commit": commit, "ref": ref,
            "plugins": agy_installed(dist_versions(dist, "antigravity"))}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    r = sub.add_parser("report")
    r.add_argument("--dist", type=Path, required=True)
    r.add_argument("--commit", required=True)
    a = sub.add_parser("record-agy")
    a.add_argument("--dist", type=Path, required=True)
    a.add_argument("--commit", required=True)
    a.add_argument("--ref", required=True)
    args = ap.parse_args(argv)
    if args.verb == "record-agy":
        print(record_agy(args.dist, args.commit, args.ref))
        return 0
    lines, diffs = report(args.dist, args.commit)
    for line in lines:
        print(line)
    if diffs:
        print(f"{len(diffs)} difference(s) from {args.commit[:12]}:")
        for d in diffs:
            print(f"  {d}")
        return 1
    print(f"every installed crickets plugin matches {args.commit[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
