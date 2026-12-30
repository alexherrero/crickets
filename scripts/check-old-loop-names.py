#!/usr/bin/env python3
"""check-old-loop-names — no file uses the two loop commands' old names.

The code loop is `/developer-workflow` and the art and writing loop is
`/creative-workflow`. For one release their old names still run, through two
short pointer commands. Everything else says the new names, so a caller, page or
script that still says an old one is found here.

What counts as a hit: `build` or `create`, then a hyphen or underscore, then
`it`, in any case, when no letter or digit touches either end. Every tracked
text file is scanned, `dist/` included, and so is every tracked file name.

What is allowed, and nothing else:

  - `CHANGELOG.md`;
  - a design's `## Amendment log` section, up to the next `## ` heading;
  - comment lines in `src/*/group.yaml`, which keep the version notes;
  - the two pointer commands, in `src/` and as each host's `dist/` copy.

  --root DIR    scan DIR instead of this repo (the test plants names there).

Exit: 0 clean · 1 violations · 2 setup error.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

PATTERN = re.compile(r"(?<![A-Za-z0-9])(?:build|create)[-_]it(?![A-Za-z0-9])", re.IGNORECASE)
_OLD = tuple(f"{verb}-it" for verb in ("build", "create"))
_PLUGIN = "plugins/development-lifecycle"
POINTERS = frozenset(
    path for name in _OLD for path in (
        f"src/development-lifecycle/commands/{name}.md",
        f"dist/claude-code/{_PLUGIN}/commands/{name}.md",
        f"dist/antigravity/{_PLUGIN}/skills/{name}/SKILL.md"))
_GROUP_YAML = re.compile(r"src/[^/]+/group\.yaml")


def _tracked(root: Path) -> "list[str] | None":
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "-z"],
                           capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return sorted(p for p in r.stdout.decode("utf-8", "replace").split("\0") if p)


def _walked(root: Path) -> "list[str]":
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*")
                  if p.is_file() and ".git" not in p.relative_to(root).parts)


def scan(root: Path) -> "list[tuple[str, int, str]]":
    """(path, line number, line) for every hit; line 0 is the file's name."""
    files = _tracked(root)
    if files is None:
        files = _walked(root)
    hits = []
    for rel in files:
        if rel == "CHANGELOG.md" or rel in POINTERS:
            continue
        if PATTERN.search(rel):
            hits.append((rel, 0, "the file name"))
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        design = rel.startswith("wiki/designs/")
        group = _GROUP_YAML.fullmatch(rel) is not None
        in_log = False
        for n, line in enumerate(text.splitlines(), 1):
            if design and line.startswith("## "):
                in_log = line.startswith("## Amendment log")
            if in_log:
                continue
            if group and line.lstrip().startswith("#"):
                continue
            if PATTERN.search(line):
                hits.append((rel, n, line.strip()))
    return hits


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = ap.parse_args(argv)
    if not args.root.is_dir():
        print(f"check-old-loop-names: {args.root} is not a directory", file=sys.stderr)
        return 2
    hits = scan(args.root)
    for rel, n, line in hits:
        print(f"{rel}:{n}: {line[:160]}")
    if hits:
        print(f"check-old-loop-names: {len(hits)} place(s) use an old loop command name; "
              "say /developer-workflow or /creative-workflow instead", file=sys.stderr)
        return 1
    print("check-old-loop-names: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
