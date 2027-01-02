#!/usr/bin/env python3
"""whose_code.py: may the code in this folder's repository go to Google?

    whose_code.py [A..B]        run in the repository's folder

Exit 0, and nothing printed, when it may: every repository it is a copy of, and those a
fork was made from, are public or your own. Exit 1, with the reason, when it may not or
that can't be told. With a range, the commits looked at are the range's own, not the
folder's HEAD, and a range that can't be read is a no. cross-review.sh runs it before Gemini sees anything, and council.py
holds a change to the same rule.

A server of your own, such as one at home, is named in your global Git configuration:

    git config --global --add crickets.ownServer homeserver

A repository's own configuration can't name one.

This file is shipped by code-review and by development-lifecycle; the two copies are
identical. Needs git, and gh for a repository on GitHub. Standard library only.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Set, Tuple

if os.name == "nt":  # or Windows looks for git, or any program, in the repository first
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

# An address with any other character can't be told: git reads some, such as `[host]` and `%`
# escapes, in ways that change which host it connects to.
_PLAIN = re.compile(r"[A-Za-z0-9._~@:/+-]+")
_REPO = r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+"
_REMOTE = re.compile(rf"^(?:(?:https?|git|ssh)://(?:[^@/]+@)?github\.com/|(?:[^@/:]+@)?github\.com:)({_REPO}?)(?:\.git)?/?$")
# The host in a remote's address: a URL, or scp's `name:path`. A single letter before a
# colon is a Windows drive, and `name::address` runs a helper of git's.
_SERVER_URL = re.compile(r"^(?:https?|git|ssh)://(?:[^@/]*@)?([^@/:]+)(?::\d*)?(?:/|$)")
_SERVER_SCP = re.compile(r"^(?:[^@/:]+@)?([^@/:]{2,}):(?!:|//)")


def _quotable(reason: str) -> str:
    """A reason without what a shell would act on between double quotes, where a session
    puts it: it can hold git's or gh's own words."""
    return reason.translate(str.maketrans('`$"\\', "' '/"))


class CouncilError(Exception):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


def run(argv: Sequence[str], cwd: Optional[Path] = None, stdin: Optional[str] = None,
        timeout: Optional[int] = 180, extra: Optional[Dict[str, str]] = None) -> "subprocess.CompletedProcess[str]":
    env = {**os.environ, "GH_PROMPT_DISABLED": "1", "PYTHONDONTWRITEBYTECODE": "1", **(extra or {})}
    try:
        feed: Dict[str, Any] = {"stdin": subprocess.DEVNULL} if stdin is None else {"input": stdin.encode("utf-8")}
        done = subprocess.run(list(argv), cwd=str(cwd) if cwd else None, env=env, capture_output=True,
                              timeout=timeout, **feed)
        # Read as bytes: Python's text mode would make a lone carriage return a new line.
        # Windows can put a second one before a line's end, so all of those go.
        return subprocess.CompletedProcess(done.args, done.returncode, *(
            re.sub(r"\r+\n", "\n", raw.decode("utf-8", "replace")) for raw in (done.stdout, done.stderr)))
    except FileNotFoundError:
        raise CouncilError(f"{argv[0]} isn't installed")
    except subprocess.TimeoutExpired:
        raise CouncilError(f"{argv[0]} didn't answer in {timeout} seconds")


def ask(argv: Sequence[str], cwd: Optional[Path] = None) -> str:
    done = run(argv, cwd)
    if done.returncode:
        raise CouncilError(f"`{' '.join(argv[:4])} …` failed: {done.stderr.strip()[:300]}")
    return done.stdout


def gh_json(*args: str) -> Any:
    out = ask(["gh", *args])
    try:
        return json.loads(out)
    except ValueError:
        raise CouncilError(f"`gh {' '.join(args[:2])}` gave no JSON")


def _own_servers(root: Path) -> Set[str]:
    """The servers you named as your own, from your global configuration alone. GitHub
    is never one: whose a repository there is, GitHub says."""
    done = run(["git", "config", "--global", "--includes", "--get-all", "crickets.ownServer"], root)
    return {name.strip() for name in done.stdout.split("\n")
            if name.strip() and name.strip().lower() not in ("github.com", "ssh.github.com")}


def _server(url: str) -> str:
    found = (_SERVER_URL if "://" in url else _SERVER_SCP).match(url)
    return found[1] if found else ""


def range_ends(root: Path, said: str) -> Tuple[str, str]:
    """The two commits of `A..B` or `A...B`. An end that starts with `-` is no range, so
    that none can reach git as an option."""
    ends = re.fullmatch(r"(?!-)(.+?)(\.\.\.?)(?!-)(.+)", said)
    if not ends:
        raise CouncilError("not a range A..B")
    base, head = (ask(["git", "rev-parse", "--verify", "--end-of-options", f"{end}^{{commit}}"], root)
                  .strip().splitlines()[-1] for end in (ends[1], ends[3]))
    if len(ends[2]) == 3:
        base = ask(["git", "merge-base", base, head], root).strip()
    return base, head


def _remotes(root: Path) -> Tuple[Set[str], Set[str]]:
    """Every remote's addresses, and the names of the remotes that can be fetched from,
    whose commits are therefore known to be there. An address is left out when it is only
    a word, such as `DISABLED`, and names nothing git would fetch from: `<word>`,
    `<word>.git` or `<word>.bundle`."""
    urls: Set[str] = set()
    fetched: Set[str] = set()
    for line in ask(["git", "remote", "-v"], root).splitlines():
        name, _, rest = line.partition("\t")
        url = re.sub(r" \((?:fetch|push)\)(?: \[[^\]]*\])?$", "", rest)
        only_a_word = (re.fullmatch(r"[\w-]+", url)
                       and not any((root / (url + end)).exists() for end in ("", ".git", ".bundle")))
        if url and not only_a_word:
            urls.add(url)
            if re.search(r" \(fetch\)(?: \[[^\]]*\])?$", rest):
                fetched.add(name)
    return urls, fetched


def not_for_gemini(change: Dict[str, Any]) -> str:
    """Why Gemini may not see this change, or nothing when it may: every repository it
    is in, and those a fork was made from, are public or the operator's own. What
    can't be told is a no."""
    if change["kind"] == "file":
        return "a diff file doesn't say whose code it is"
    me = ""
    try:
        if change["kind"] == "pr":
            repos = [change["repo"]]
        else:
            root = Path(change["root"])
            urls, fetched = _remotes(root)
            mine_too = _own_servers(root)
            found = {url: _REMOTE.match(url) for url in urls if _PLAIN.fullmatch(url)}
            if not urls or len(found) < len(urls) or any(not m and _server(url) not in mine_too for url, m in found.items()):
                return ("this folder isn't a copy of a GitHub repository or one on your own server alone, "
                        "so whose code it is can't be told")
            repos = sorted({m[1] for m in found.values() if m})
            mine = run(["git", "config", "user.email"], root).stdout.strip()
            theirs = ask(["git", "log", "--format=%ce", change["base"], change["head"], "--not",
                          *(f"--remotes={name}" for name in sorted(fetched))], root).split("\n")
            if any(email != mine for email in theirs[:-1]):
                return "some of its commits aren't yours or on this folder's remotes, so whose they are can't be told"
        for repo in repos:
            about = gh_json("api", f"repos/{repo}")
            for one in (about, about.get("parent"), about.get("source")):
                if one is None or one.get("private") is False:
                    continue
                me = me or ask(["gh", "api", "user", "--jq", ".login"]).strip().lower()
                if not me or one["owner"]["login"].lower() != me:
                    return "the repository is private and isn't yours, so its code isn't sent to Google"
    except (CouncilError, OSError, KeyError, TypeError, AttributeError) as exc:
        return _quotable(f"whose code this is couldn't be checked ({' '.join(str(exc).split())[:160]})")
    return ""


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # a Windows console may not be
    except (AttributeError, ValueError, OSError):
        pass
    try:
        root = ask(["git", "rev-parse", "--show-toplevel"]).strip()
    except CouncilError:
        root = "."  # not a copy of a repository, and the rule says no to that
    base = head = "HEAD"
    if len(sys.argv) > 1:
        said = " ".join(sys.argv[1:])
        try:
            base, head = range_ends(Path(root), said)
        except (CouncilError, OSError, IndexError):
            named = " ".join(said.split())[:80]
            print(_quotable(f"the range '{named}' can't be read, so whose commits it holds can't be told"))
            return 1
    why = not_for_gemini({"kind": "range", "root": root, "base": base, "head": head})
    if why:
        print(why)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
