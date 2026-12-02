#!/usr/bin/env python3
"""check-release-version-bump.py — a plugin whose dist/ changed since the last
release must carry a higher version than that release did.

    check-release-version-bump.py [--tag TAG] [--root DIR]

Why a second guard. `check-version-bump.py` compares a branch's `src/` with
`main`. Installs no longer follow `main`: they follow the `stable` branch, which
only ever sits on a release (task 107). A host updates a plugin only when its
version moves, so what matters to an install is whether the files it would get
differ from the last release's while the version does not. That can happen
without any `src/<slug>/` change — a generator change rewrites `dist/` for every
plugin — and `check-version-bump.py` never sees it.

The rule, per host and plugin under `dist/<host>/plugins/<slug>/`:
  - its files differ from the release tag's (the working tree counts, as in
    check-version-bump.py, so a pre-commit run sees uncommitted work), and
  - its manifest version is not a SemVer strictly greater than the tag's
  → an offender, named with its host and both versions.
A plugin absent at the tag (a first release) or absent now (removed) is skipped.

The release tag is the highest `vX.Y.Z` tag merged into HEAD; a candidate tag
(`vX.Y.Z-rcN`) is not a release. With no such tag the guard prints a notice and
exits 0.

Exit codes: 0 clean (or skipped); 1 at least one offender; 2 usage error.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_RELEASE_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
# Where each host's generated plugin keeps its version.
MANIFESTS = {
    "claude-code": ".claude-plugin/plugin.json",
    "antigravity": "plugin.json",
}


def semver_key(version):
    """(major, minor, patch) for `X.Y.Z` (an optional leading v, any -pre/+build
    suffix ignored), else None."""
    if not isinstance(version, str):
        return None
    core = version.strip()
    core = core[1:] if core[:1] == "v" else core
    core = re.split(r"[-+]", core, maxsplit=1)[0]
    parts = core.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


def manifest_version(text):
    """The `version` of a plugin manifest's JSON text, or None."""
    if text is None:
        return None
    try:
        v = json.loads(text).get("version")
    except (ValueError, AttributeError):
        return None
    return v if isinstance(v, str) else None


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def last_release_tag(root: Path) -> "str | None":
    """The highest vX.Y.Z tag merged into HEAD."""
    r = _git(root, "tag", "--merged", "HEAD", "--list", "v*")
    if r.returncode != 0:
        return None
    tags = [t for t in r.stdout.split() if _RELEASE_TAG.match(t)]
    return max(tags, key=lambda t: tuple(int(x) for x in _RELEASE_TAG.match(t).groups()),
               default=None)


def changed_plugins(root: Path, tag: str) -> "set[tuple[str, str]]":
    """(host, slug) pairs whose dist/ files differ between `tag` and the
    working tree, untracked files included."""
    out = _git(root, "diff", "--name-only", tag, "--", "dist").stdout.splitlines()
    out += _git(root, "ls-files", "--others", "--exclude-standard", "--", "dist").stdout.splitlines()
    pairs = set()
    for line in out:
        parts = Path(line.strip()).parts
        if len(parts) >= 4 and parts[0] == "dist" and parts[1] in MANIFESTS and parts[2] == "plugins":
            pairs.add((parts[1], parts[3]))
    return pairs


def _at_tag(root: Path, tag: str, path: str) -> "str | None":
    r = _git(root, "show", f"{tag}:{path}")
    return r.stdout if r.returncode == 0 else None


def _now(root: Path, path: str) -> "str | None":
    p = root / path
    return p.read_text(encoding="utf-8") if p.is_file() else None


def find_unbumped(root: Path, tag: str) -> "list[tuple[str, str, str, str]]":
    """(host, slug, version at tag, version now) for each offender, sorted."""
    offenders = []
    for host, slug in sorted(changed_plugins(root, tag)):
        path = f"dist/{host}/plugins/{slug}/{MANIFESTS[host]}"
        now_text = _now(root, path)
        if now_text is None:
            continue  # removed since the release
        then_text = _at_tag(root, tag, path)
        if then_text is None:
            continue  # new since the release: its first version needs no bump
        then_v, now_v = manifest_version(then_text), manifest_version(now_text)
        then_k, now_k = semver_key(then_v), semver_key(now_v)
        if now_k is None or (then_k is not None and now_k <= then_k):
            offenders.append((host, slug, then_v or "?", now_v or "?"))
    return offenders


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tag", help="the release to compare with (default: the last vX.Y.Z merged into HEAD)")
    ap.add_argument("--root", type=Path, default=ROOT, help="the repository (default: this one)")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    tag = args.tag or last_release_tag(root)
    if not tag:
        print("check-release-version-bump: no vX.Y.Z release tag is merged into HEAD — skipped")
        return 0
    if _git(root, "rev-parse", "--verify", "--quiet", f"{tag}^{{commit}}").returncode != 0:
        print(f"check-release-version-bump: {tag} is not a commit here", file=sys.stderr)
        return 2
    offenders = find_unbumped(root, tag)
    if not offenders:
        print(f"check-release-version-bump: every plugin whose dist/ changed since {tag} has a higher version")
        return 0
    print(f"check-release-version-bump: dist/ changed since {tag} but the version did not go up:",
          file=sys.stderr)
    for host, slug, then_v, now_v in offenders:
        print(f"  {slug} ({host}): {then_v} at {tag}, {now_v} now", file=sys.stderr)
    print("Bump `version:` in src/<plugin>/group.yaml, then run `python3 scripts/generate.py build`.",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
