#!/usr/bin/env python3
"""Validate and test every plugin that ships code Claude Code runs itself.

A hook folder with a `register.tsx` puts code in its plugin (src/SCHEMA.md,
"Hooks with code"). For each such plugin this builds the Claude plugin with the
real emitter into a scratch folder, runs `claude plugin validate` on it as
built, then adds the hook's own `*.test.ts(x)` files and runs
`claude plugin test`. A sample plugin (scripts/fixtures/plugin-code/) goes
first, so the check never passes on nothing.

Tests run in one fixed time zone and a scratch Claude config folder, so they
read neither this machine's clock setting nor its settings.

Needs the `claude` CLI. Without it the check says so and passes, unless
`--require-cli` is given, as CI does.

Run: `python3 scripts/check-plugin-code.py [--require-cli]`
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
SOURCES = (ROOT / "scripts" / "fixtures" / "plugin-code", ROOT / "src")
# Its clocks change twice a year, so a test can cover both changes.
TIME_ZONE = "America/Los_Angeles"


def run_claude(claude: str, args: list[str], scratch: Path) -> tuple[int, str]:
    env = {**os.environ, "TZ": TIME_ZONE, "CLAUDE_CONFIG_DIR": str(scratch / "config")}
    done = subprocess.run([claude, "plugin", *args], env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300)
    return done.returncode, done.stdout + done.stderr


def check_source(src: Path, run) -> tuple[list[str], list[str]]:
    """Check each plugin under `src` that has a hook with code. `run(args,
    scratch)` runs one `claude plugin` command. Returns (checked, problems)."""
    from emit_claude import ClaudeEmitter
    from src_model import HOOK_CODE, load_groups

    checked: list[str] = []
    problems: list[str] = []
    for group in load_groups(src):
        hook = next((p for p in group.primitives
                     if p.kind == "hook" and (p.root / HOOK_CODE).is_file()), None)
        if hook is None:
            continue
        checked.append(group.slug)
        tests = sorted(p for p in hook.root.rglob("*")
                       if p.name.endswith((".test.ts", ".test.tsx")) and p.is_file()
                       and ".harness" not in p.relative_to(hook.root).parts)
        if not tests:
            problems.append(f"{group.slug}: hook '{hook.name}' has code and no tests")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            ClaudeEmitter().emit_group(group, scratch)
            plugin = scratch / "plugins" / group.slug
            code, out = run(["validate", str(plugin)], scratch)
            if code:
                problems.append(f"{group.slug}: claude plugin validate failed\n{out}")
                continue
            for t in tests:
                shutil.copy2(t, plugin / "hooks" / hook.name / t.relative_to(hook.root))
            code, out = run(["test", str(plugin)], scratch)
            if code:
                problems.append(f"{group.slug}: claude plugin test failed\n{out}")
    return checked, problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--require-cli", action="store_true",
                    help="fail, instead of skipping, when the claude CLI is missing")
    args = ap.parse_args(argv)
    claude = shutil.which("claude")
    if claude is None:
        print("check-plugin-code: no claude CLI on the PATH — "
              + ("needed here" if args.require_cli else "skipped"))
        return 1 if args.require_cli else 0
    checked: list[str] = []
    problems: list[str] = []
    for src in SOURCES:
        c, p = check_source(src, lambda a, scratch: run_claude(claude, a, scratch))
        checked += c
        problems += p
    if not checked:
        problems.append("found no plugin with code, not even the sample")
    for p in problems:
        print(f"check-plugin-code: {p}")
    if problems:
        return 1
    print(f"check-plugin-code: {len(checked)} plugin(s) validated and tested: {', '.join(checked)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
