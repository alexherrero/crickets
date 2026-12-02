#!/usr/bin/env python3
"""promote.py — move the `rc` and `stable` branches that installs follow.

    promote.py rc REF                move rc forward to REF
    promote.py stable                fast-forward stable to the commit rc holds
    promote.py rc --rollback TAG     move rc back to an earlier release tag
    promote.py stable --rollback TAG move stable back to an earlier release tag

    options: --remote NAME (origin) · --repo OWNER/NAME (from the remote URL)
             · --dry-run (print the push, change nothing)

Claude Code installs crickets from the `stable` branch on GitHub, and a
candidate is tried from `rc` first (crickets task 107). Both branches only ever
hold commits that are already on `main`; nothing is committed to them. So a
move is a push of an existing commit to `refs/heads/rc` or `refs/heads/stable`,
and this script refuses any move that breaks the rules:

  rc      REF must be on the remote's main, its checks green, and a
          fast-forward of rc's current tip (or rc does not exist yet).
  stable  the target is the commit rc holds now, so stable only ever reaches a
          commit rc has held; it must be on main, its checks green, and a
          fast-forward of stable's current tip (or stable does not exist yet).
  --rollback TAG
          TAG must be a release tag (vX.Y.Z) on main whose commit is an
          ancestor of the branch's current tip — an earlier release. This is
          the one move that is not a fast-forward; it pushes with a lease on
          the tip it read, so a concurrent move is not lost.

"Checks green" means GitHub reports at least one check run for the commit,
every one has completed, and none ended failure, cancelled, timed out,
action required or stale. A commit with no checks is refused: an unchecked
commit is not known to be green.

Exit codes: 0 moved (or would move, with --dry-run); 1 refused, with the reason
on stderr; 2 usage error or a git/gh failure. Standard library only, plus the
`git` and `gh` commands.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent.parent
BRANCHES = ("rc", "stable")
_RELEASE_TAG = re.compile(r"^v\d+\.\d+\.\d+$")
_BAD = {"failure", "cancelled", "timed_out", "action_required", "stale", "startup_failure"}


class Refused(Exception):
    """A move the rules do not allow."""


class Failed(Exception):
    """git or gh could not answer."""


def _git(root: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise Failed(f"git {' '.join(args)}: {r.stderr.strip() or r.returncode}")
    return r.stdout.strip() if r.returncode == 0 else ""


def remote_tip(root: Path, remote: str, branch: str) -> Optional[str]:
    """The commit `branch` holds on `remote` now, or None when it does not exist."""
    out = _git(root, "ls-remote", "--heads", remote, f"refs/heads/{branch}")
    return out.split()[0] if out else None


def _fetch(root: Path, remote: str) -> None:
    """main, rc, stable and the tags, as the remote holds them now."""
    specs = [f"+refs/heads/{b}:refs/remotes/{remote}/{b}" for b in ("main", *BRANCHES)
             if b == "main" or remote_tip(root, remote, b)]
    # Tags too, forced: a local tag that differs from the remote's is not trusted.
    _git(root, "fetch", "--quiet", remote, *specs, "+refs/tags/*:refs/tags/*")


def _is_ancestor(root: Path, a: str, b: str) -> bool:
    r = subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=root,
                       capture_output=True, text=True)
    if r.returncode not in (0, 1):
        raise Failed(f"git merge-base --is-ancestor {a} {b}: {r.stderr.strip()}")
    return r.returncode == 0


def _commit(root: Path, ref: str) -> str:
    if ref.startswith("-"):
        raise Refused(f"{ref} is not a commit name")
    sha = _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
    if not sha:
        raise Refused(f"{ref} is not a commit here (fetch it first?)")
    return sha


def gh_checks(repo: str, sha: str) -> "list[tuple[str, str, Optional[str]]]":
    """(name, status, conclusion) for each check run GitHub has for `sha`."""
    r = subprocess.run(
        ["gh", "api", "--paginate", f"repos/{repo}/commits/{sha}/check-runs",
         "--jq", ".check_runs[] | [.name, .status, (.conclusion // \"\")] | @json"],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise Failed(f"gh could not read the checks for {sha[:12]}: {r.stderr.strip()}")
    runs = []
    for line in r.stdout.splitlines():
        name, status, conclusion = json.loads(line)
        runs.append((name, status, conclusion or None))
    return runs


def require_green(runs: "list[tuple[str, str, Optional[str]]]", sha: str) -> None:
    if not runs:
        raise Refused(f"{sha[:12]} has no checks on GitHub; an unchecked commit is not green")
    pending = [n for n, status, _ in runs if status != "completed"]
    if pending:
        raise Refused(f"{sha[:12]} has checks still running: {', '.join(sorted(pending))}")
    red = [f"{n} ({c})" for n, _, c in runs if c in _BAD]
    if red:
        raise Refused(f"{sha[:12]} has red checks: {', '.join(sorted(red))}")


def plan_move(root: Path, branch: str, *, remote: str, ref: Optional[str] = None,
              rollback: Optional[str] = None,
              checks: Callable[[str], "list[tuple[str, str, Optional[str]]]"]) -> "tuple[str, Optional[str], bool]":
    """(target sha, current tip, force) for an allowed move; raises Refused."""
    if branch not in BRANCHES:
        raise Refused(f"only {' and '.join(BRANCHES)} are promoted, not {branch}")
    _fetch(root, remote)
    main = f"refs/remotes/{remote}/main"
    tip = remote_tip(root, remote, branch)

    if rollback is not None:
        if not _RELEASE_TAG.match(rollback):
            raise Refused(f"--rollback takes a release tag like v8.2.0, not {rollback}")
        target = _commit(root, f"refs/tags/{rollback}")
        if not _is_ancestor(root, target, main):
            raise Refused(f"{rollback} is not on {remote}/main")
        if tip is None:
            raise Refused(f"{branch} does not exist on {remote}; there is nothing to roll back")
        if target == tip:
            raise Refused(f"{branch} is already at {rollback}")
        if not _is_ancestor(root, target, tip):
            raise Refused(f"{rollback} is not an earlier release than {branch}'s tip {tip[:12]}")
        return target, tip, True

    if branch == "rc":
        if ref is None:
            raise Refused("promote.py rc needs the commit to move rc to")
        target = _commit(root, ref)
    else:
        if ref is not None:
            raise Refused("stable only moves to the commit rc holds; give no REF")
        rc = remote_tip(root, remote, "rc")
        if rc is None:
            raise Refused(f"rc does not exist on {remote}; move rc first")
        target = rc

    if not _is_ancestor(root, target, main):
        raise Refused(f"{target[:12]} is not on {remote}/main")
    if tip is not None:
        if target == tip:
            raise Refused(f"{branch} is already at {target[:12]}")
        if not _is_ancestor(root, tip, target):
            raise Refused(f"{target[:12]} is not a fast-forward of {branch}'s tip {tip[:12]}; "
                          "use --rollback TAG to go back")
    require_green(checks(target), target)
    return target, tip, False


def push(root: Path, remote: str, branch: str, target: str, tip: Optional[str], force: bool) -> None:
    args = ["push", "--quiet", remote, f"{target}:refs/heads/{branch}"]
    if force:
        args.insert(1, f"--force-with-lease=refs/heads/{branch}:{tip}")
    _git(root, *args)


def _repo_from_remote(root: Path, remote: str) -> Optional[str]:
    url = _git(root, "remote", "get-url", remote, check=False)
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url)
    return m.group(1) if m else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("branch", choices=BRANCHES)
    ap.add_argument("ref", nargs="?", help="rc only: the commit, tag or branch to move rc to")
    ap.add_argument("--rollback", metavar="TAG", help="move the branch back to an earlier release tag")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--repo", help="OWNER/NAME on GitHub, for the checks (default: from the remote URL)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.rollback and args.ref:
        ap.error("give REF or --rollback, not both")
    root = args.root.resolve()
    repo = args.repo or _repo_from_remote(root, args.remote)
    if repo is None and not args.rollback:
        print(f"promote: cannot tell the GitHub repo from {args.remote}; pass --repo", file=sys.stderr)
        return 2
    try:
        target, tip, force = plan_move(root, args.branch, remote=args.remote, ref=args.ref,
                                       rollback=args.rollback,
                                       checks=lambda sha: gh_checks(repo, sha))
        what = (f"{args.branch}: {tip[:12] if tip else '(new)'} -> {target[:12]}"
                + (f" (rollback to {args.rollback})" if force else ""))
        if args.dry_run:
            print(f"promote (dry run): {what}")
            return 0
        push(root, args.remote, args.branch, target, tip, force)
        print(f"promote: {what}")
        return 0
    except Refused as exc:
        print(f"promote: refused — {exc}", file=sys.stderr)
        return 1
    except Failed as exc:
        print(f"promote: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
