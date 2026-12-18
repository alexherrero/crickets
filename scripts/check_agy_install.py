#!/usr/bin/env python3
"""check_agy_install.py — what a real `agy` loaded from crickets' plugins.

    check_agy_install.py --dist DIR            ask agy, then check the copies
    check_agy_install.py --dist DIR --shape-only
                                               only the shape check, for a
                                               machine agy does not install on

Run after `bootstrap.sh` has installed the recommended set into a HOME (the CI
job `antigravity-install`, crickets task 108 step 4). For each plugin in
DIR/default-set.json it checks:

  - `agy plugin list --json` shows it enabled, at the version in DIR, with
    exactly the skills and rules DIR holds and as many agents. A file agy
    skips, or a plugin.json it cannot read, shows up here as a missing skill
    or a missing version;
  - `agy plugin validate <installed folder>` exits 0;
  - the installed plugin.json reads, at the version in DIR, and
    check-agy-plugin-shape.py's rules pass over the installed folder (these
    two are all --shape-only runs).

Exit 0 when every plugin passes, 1 with one `FAIL <plugin>: ...` line per
problem, 2 when agy cannot be asked.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _shape_module():
    spec = importlib.util.spec_from_file_location("agy_plugin_shape", HERE / "check-agy-plugin-shape.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def plugins_dir() -> Path:
    return Path.home() / ".gemini" / "config" / "plugins"


def released(dist: Path, name: str) -> dict:
    """What DIST's copy of `name` holds: version, skills, rules, agents."""
    d = dist / "antigravity" / "plugins" / name
    try:
        version = json.loads((d / "plugin.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        version = None
    return {"version": version,
            "skills": sorted(p.parent.name for p in (d / "skills").glob("*/SKILL.md")),
            "rules": sorted(p.name for p in (d / "rules").glob("*.md")),
            "agents": len(list((d / "agents").glob("*.md")))}


def shape_problems(folder: Path) -> "list[str]":
    shape = _shape_module()
    problems: "list[str]" = []
    if (folder / "commands").exists():
        problems.append(f"{folder.name}/commands: agy loads no commands")
    for check in (shape.check_rules, shape.check_agents, shape.check_skills, shape.check_hooks):
        try:
            check(folder, problems)
        except (OSError, ValueError) as exc:
            problems.append(f"{folder.name}: {check.__name__} could not read it: {exc}")
    return problems


def check(dist: Path, agy: "str | None") -> "list[str]":
    names = json.loads((dist / "default-set.json").read_text(encoding="utf-8"))["plugins"]
    fails: "list[str]" = []
    listed = {}
    if agy:
        r = subprocess.run([agy, "plugin", "list", "--json"], capture_output=True, text=True, timeout=120)
        try:
            entries = json.loads(r.stdout) if r.returncode == 0 else None
        except ValueError:
            entries = None
        if not isinstance(entries, list):
            raise RuntimeError(f"agy plugin list --json failed ({r.returncode}): {(r.stderr or r.stdout)[-500:]}")
        listed = {e.get("name"): e for e in entries if isinstance(e, dict)}
    for name in names:
        want = released(dist, name)
        folder = plugins_dir() / name
        if agy:
            got = listed.get(name)
            if got is None:
                fails.append(f"FAIL {name}: agy does not list it")
                continue
            if got.get("enabled") is not True:
                fails.append(f"FAIL {name}: agy lists it as not enabled")
            if got.get("version") != want["version"]:
                fails.append(f"FAIL {name}: agy loaded version {got.get('version')!r}, "
                             f"want {want['version']!r} (a plugin.json agy cannot read has none)")
            for kind in ("skills", "rules"):
                have = sorted(got.get(kind) or [])
                if have != want[kind]:
                    missing = sorted(set(want[kind]) - set(have))
                    extra = sorted(set(have) - set(want[kind]))
                    fails.append(f"FAIL {name}: agy loaded {kind} {have}; skipped {missing}"
                                 + (f", extra {extra}" if extra else ""))
            if len(got.get("agents") or []) != want["agents"]:
                fails.append(f"FAIL {name}: agy loaded {len(got.get('agents') or [])} agents, want {want['agents']}")
            folder = Path(got.get("path") or folder)
            v = subprocess.run([agy, "plugin", "validate", str(folder)],
                               capture_output=True, text=True, timeout=120)
            if v.returncode != 0:
                detail = " | ".join(ln.strip() for ln in v.stdout.splitlines() if "✗" in ln) \
                    or (v.stdout + v.stderr).strip()[-300:]
                fails.append(f"FAIL {name}: agy plugin validate exited {v.returncode}: {detail}")
        if not folder.is_dir():
            fails.append(f"FAIL {name}: no installed folder at {folder}")
            continue
        try:
            manifest = json.loads((folder / "plugin.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            fails.append(f"FAIL {name}/plugin.json: unreadable ({exc}); agy skips the plugin")
        else:
            if not isinstance(manifest, dict) or manifest.get("version") != want["version"]:
                got_v = manifest.get("version") if isinstance(manifest, dict) else None
                fails.append(f"FAIL {name}/plugin.json: version {got_v!r}, want {want['version']!r}")
        fails += [f"FAIL {p}" for p in shape_problems(folder)]
    return fails


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dist", type=Path, required=True)
    ap.add_argument("--shape-only", action="store_true",
                    help="skip agy list and validate; check only the installed copies' shape")
    args = ap.parse_args(argv)
    agy = None
    if not args.shape_only:
        agy = shutil.which("agy")
        if not agy:
            print("check_agy_install: agy is not on PATH (use --shape-only where it cannot install)",
                  file=sys.stderr)
            return 2
    try:
        fails = check(args.dist, agy)
    except (RuntimeError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(f"check_agy_install: {exc}", file=sys.stderr)
        return 2
    for f in fails:
        print(f)
    how = "shape only" if args.shape_only else "agy list, validate and shape"
    if fails:
        print(f"check_agy_install: {len(fails)} problem(s) ({how})", file=sys.stderr)
        return 1
    print(f"check_agy_install: every recommended plugin loads clean ({how}, {plugins_dir()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
