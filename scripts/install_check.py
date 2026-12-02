#!/usr/bin/env python3
"""install_check.py — what crickets each host has installed, against a commit.

    install_check.py report --dist DIR --commit SHA   one line per host, then
                                                      each difference; exit 1
                                                      when there is one
    install_check.py source                           the crickets marketplace
                                                      source Claude Code has
    install_check.py installed                        the crickets plugins
                                                      Claude Code has, by name
    install_check.py record-agy --dist DIR --commit SHA --ref REF
                                                      note the commit agy's
                                                      copies came from

bootstrap.sh (crickets-update) runs this from the temporary checkout of the
commit it installs (crickets task 107). It reads, and never writes, what each
host keeps:

  Claude Code  ${CLAUDE_CONFIG_DIR:-~/.claude}/plugins/installed_plugins.json
               (each `<plugin>@crickets` entry's version, gitCommitSha and
               installPath) and known_marketplaces.json (the source)
  Antigravity  ~/.gemini/config/plugins/<plugin>/plugin.json (the version),
               and the commit record-agy wrote to
               ${XDG_STATE_HOME:-~/.local/state}/crickets/antigravity.json,
               since agy keeps no note of where a copy came from

A difference is: a host on another commit than SHA, a plugin whose version
differs from the one in DIST, a plugin installed on one host but not the other,
or a Claude Code install path outside its plugin cache. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

MARKETPLACE = "crickets"


def claude_dir() -> Path:
    env = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    return Path(env) if env else Path.home() / ".claude"


def agy_dir() -> Path:
    return Path.home() / ".gemini" / "config" / "plugins"


def agy_record() -> Path:
    base = os.environ.get("XDG_STATE_HOME", "").strip()
    return (Path(base) if base else Path.home() / ".local" / "state") / "crickets" / "antigravity.json"


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def claude_source() -> str:
    """`owner/name#ref`, `url#ref`, `dir:PATH`, or '' when crickets is not added."""
    data = _json(claude_dir() / "plugins" / "known_marketplaces.json") or {}
    src = (data.get(MARKETPLACE) or {}).get("source") or {}
    kind = src.get("source")
    ref = src.get("ref")
    if kind == "github":
        where = src.get("repo", "")
    elif kind in ("git", "url"):
        where = src.get("url", "")
    elif kind == "directory":
        return f"dir:{src.get('path', '')}"
    else:
        return ""
    return f"{where}#{ref}" if ref else where


def claude_installed() -> "dict[str, dict]":
    """{plugin: its installed_plugins.json entry} for each crickets plugin."""
    data = _json(claude_dir() / "plugins" / "installed_plugins.json") or {}
    out = {}
    for key, entries in (data.get("plugins") or {}).items():
        name, _, market = key.partition("@")
        if market == MARKETPLACE and entries:
            out[name] = entries[0]
    return out


def dist_versions(dist: Path, host: str) -> "dict[str, str]":
    manifest = ".claude-plugin/plugin.json" if host == "claude-code" else "plugin.json"
    out = {}
    root = dist / host / "plugins"
    if root.is_dir():
        for d in sorted(root.iterdir()):
            v = (_json(d / manifest) or {}).get("version")
            if v:
                out[d.name] = v
    return out


def agy_installed(names) -> "dict[str, str]":
    """{plugin: version} for each crickets plugin agy holds a copy of."""
    out = {}
    for name in names:
        v = (_json(agy_dir() / name / "plugin.json") or {}).get("version")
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
        lines.append(f"claude-code: {len(claude)} plugins, commit {', '.join(c[:12] for c in commits)}")
        for name, e in sorted(claude.items()):
            if (e.get("gitCommitSha") or "?") != commit:
                diffs.append(f"claude-code {name}: commit {(e.get('gitCommitSha') or '?')[:12]}, want {short}")
            if name in want_claude and e.get("version") != want_claude[name]:
                diffs.append(f"claude-code {name}: version {e.get('version')}, want {want_claude[name]}")
            path = Path(e.get("installPath") or "")
            try:
                inside = path.resolve().is_relative_to(cache)
            except (OSError, ValueError):
                inside = False
            if not inside:
                diffs.append(f"claude-code {name}: installed at {path}, not under {cache}")
    else:
        lines.append("claude-code: no crickets plugins")

    agy = agy_installed(want_agy)
    rec = _json(agy_record()) or {}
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
    sub.add_parser("source")
    sub.add_parser("installed")
    a = sub.add_parser("record-agy")
    a.add_argument("--dist", type=Path, required=True)
    a.add_argument("--commit", required=True)
    a.add_argument("--ref", required=True)
    args = ap.parse_args(argv)
    if args.verb == "source":
        print(claude_source())
        return 0
    if args.verb == "installed":
        print(" ".join(sorted(claude_installed())))
        return 0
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
