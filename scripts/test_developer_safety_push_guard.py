#!/usr/bin/env python3
"""Tests for the push-guard PreToolUse hook (`src/developer-safety/hooks/push-guard/`).

A table of commands against the decision core (`push_guard.decide`), a temp git
repo for the current-branch lookups, and the `.sh` shim run end to end with
sample stdin. The dist copy is run end to end in test_dist_hooks_functional.py.

stdlib only -- no pytest.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
_HOOK_DIR = _REPO / "src" / "developer-safety" / "hooks" / "push-guard"

_spec = importlib.util.spec_from_file_location("push_guard", _HOOK_DIR / "push_guard.py")
pg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pg)


def _git(cwd: str, *args: str) -> None:
    subprocess.run(["git", "-C", cwd, *args], check=True, capture_output=True,
                   text=True, encoding="utf-8")


def _payload(command: str, cwd: str = "", tool: str = "Bash") -> dict:
    p = {"tool_name": tool, "tool_input": {"command": command}}
    if cwd:
        p["cwd"] = cwd
    return p


def _nested(command: str, shells: int) -> str:
    for _ in range(shells):
        command = "bash -c " + shlex.quote(command)
    return command


# Commands that must ask, with a fragment of the reason.
ASK = [
    # deletion
    ("git push origin :feature", "deletes"),
    ("git push origin :refs/heads/feature", "deletes"),
    ("git push --delete origin feature", "deletes"),
    ("git push origin --delete feature", "deletes"),
    ("git push origin -d feature", "deletes"),
    ("git push -df origin feature", "deletes"),
    ("git push --del origin feature", "deletes"),
    ("git push origin main :old", "deletes"),
    # bare force
    ("git push --force", "force"),
    ("git push -f", "force"),
    ("git push origin --force feature", "force"),
    ("git push -fu origin feature", "force"),
    ("git push -uf origin feature", "force"),
    ("git push origin +feature", "force"),
    ("git push origin +HEAD:feature", "force"),
    ("git push --force --force-with-lease origin feature", "force"),
    ("git push --forc origin feature", "force"),
    # lease to a protected target
    ("git push --force-with-lease origin main", "protected"),
    ("git push --force-with-lease=main:abc123 origin main", "protected"),
    ("git push --force-if-includes --force-with-lease origin master", "protected"),
    ("git push --force-with-lease origin HEAD:refs/heads/main", "protected"),
    ("git push --force-with-lease origin stable", "protected"),
    ("git push --force-with-lease origin rc", "protected"),
    ("git push --force-with-lease origin release/1.2", "protected"),
    ("git push --force-with-lease origin release-2", "protected"),
    ("git push --force-with-lease origin refs/tags/v1", "protected"),
    ("git push --force-with-lease origin tag v1", "protected"),
    ("git push --force-with-lease --tags origin", "protected"),
    ("git push --force-with-lease --all origin", "protected"),
    ("git push --force-with-lease origin feature main", "protected"),
    # mirror, prune
    ("git push --mirror origin", "mirror"),
    ("git push --prune origin", "prune"),
    ("git push --mir origin", "mirror"),
    # chains, wrappers, subshells
    ("git status && git push origin :x", "deletes"),
    ("git status || git push -f", "force"),
    ("git status; git push -f", "force"),
    ("echo hi | git push -f", "force"),
    ("git add .\ngit commit -m x\ngit push origin +x", "force"),
    ("git -C /some/repo push -f", "force"),
    ("git -c user.name=x push -f", "force"),
    ("git -c core.sshCommand=ssh -C /r push origin :x", "deletes"),
    ("env X=1 git push -f", "force"),
    ("X=1 Y=2 git push -f", "force"),
    ("env -i X=1 git push origin :x", "deletes"),
    ("/usr/bin/git push -f", "force"),
    ("sudo git push -f", "force"),
    ("command git push -f", "force"),
    ("time git push -f", "force"),
    ("(git push -f)", "force"),
    ("{ git push -f; }", "force"),
    ("if git push -f; then echo ok; fi", "force"),
    ("bash -c 'git push -f'", "force"),
    ("sh -lc \"git push origin :x\"", "deletes"),
    ("eval git push -f", "force"),
    ("echo $(git push -f)", "force"),
    ("echo \"$(git push -f)\"", "force"),
    ("echo `git push -f`", "force"),
    ("git push -f > out.txt 2>&1", "force"),
    ("git push 'origin' ':x'", "deletes"),
    ('git push origin ":x"', "deletes"),
    ("git push \\\n  -f", "force"),
    # found in review
    ("git push --force-with-lease origin HEAD:heads/main", "protected"),
    ("git push --force-with-lease origin 'refs/heads/*:refs/heads/*'", "protected"),
    ("git push --force-with-lease origin 'main*:main*'", "protected"),
    ("bash <<EOF\ngit push origin --delete x\nEOF", "stdin"),
    ("echo 'git push -f' | sh", "stdin"),
    ("((x=1<<2))\ngit push -f", "force"),
    ("cat <<EOF\n$(git push -f)\nEOF", "force"),
    ("git push origin $'--force'", "force"),
    ("git push origin $':x'", "deletes"),
    ("git push origin {:x,y}", "deletes"),
    ("caffeinate -i git push -f", "force"),
    ("watch git push -f", "force"),
    ("fish -c 'git push -f'", "force"),
    ("git --attr-source x push -f", "force"),
    # options between a shell's -c and its script
    ("bash -c -- 'git push --force origin main'", "force"),
    ("bash -co errexit 'git push --force origin main'", "force"),
    ("bash -ceuo pipefail -O extglob -- 'git push origin :x'", "deletes"),
    ("bash -c +e - 'git push -f'", "force"),
    ("bash -coo errexit noglob 'git push -f'", "force"),
    ("zsh -coerrexit 'git push -f'", "force"),
    ("zsh -coerrexit -o pipefail 'git push -f'", "force"),
    ("ksh -co errexit 'git push -f'", "force"),
    # env -S: one string that env splits into words
    ("env -S 'git push --force origin main'", "force"),
    ("env -S'git push --force origin main'", "force"),
    ("env -iS 'X=1 git push -f'", "force"),
    ("env --split-string='git push origin :x'", "deletes"),
    ("env -S 'git push' --force origin main", "force"),
    ("env -S '-u X bash -c \"git push -f\"'", "force"),
    ("env -S 'bash -c \"git\\rx; true\\f\\v\\ngit push -f\"'", "force"),
    ("env -S 'git\\_push\\_--force\\c ignored' origin main", "force"),
    ("env -S 'git push origin \"x'", "could not be parsed"),
    ("env -S 'bash -c \"true\\ngit\\tpush\\t--force origin main\"'", "force"),
    ("env -S " + "-S" * 8 + "'git push -f'", "could not be parsed"),
    # a here-doc with a stray quote or backtick around, or inside, its $(...)
    ("cat <<EOF\nit's $(git push --force origin main) `x\nEOF", "force"),
    ("cat <<EOF\n6\" $(git push --force origin main)\nEOF", "force"),
    ("cat <<EOF\n\\\" $(git push --force origin main)\nEOF", "force"),
    ("cat <<EOF\n$(echo \"it's\"; git push -f)\nEOF", "force"),
    ("cat <<EOF\n`echo \"it's\"; git push -f`\nEOF", "force"),
    ("cat <<EOF\n`git push -f\necho it's`\nEOF", "could not be parsed"),
    # a `)` inside a substitution that does not end it
    ("cat <<EOF\nit's $( (true) && git push -f )\nEOF", "force"),
    ("cat <<EOF\nit's $(f() { :; }; git push -f)\nEOF", "force"),
    ("cat <<EOF\nit's $(case a in b) :;; a) git push -f;; esac)\nEOF", "force"),
    ('echo "$( for f in x; do case $f in x) :;; esac; done; git push -f )"', "force"),
    ('echo "$( if true; then case a in a) :;; esac; fi; git push -f )"', "force"),
    ('echo "$( g() { case $1 in a) :;; esac; }; git push -f )"', "force"),
    ('echo "$( (case a in (a) :;; b) :;; esac); git push -f )"', "force"),
    ('echo "$(echo ${v%%(*})"; git push -f; echo "done :)"', "force"),
    ('echo "$(echo ${v:-(})"; git push -f; echo "done :)"', "force"),
    ("echo ${v:-$(git push -f)}", "force"),
    ("echo ${v:-<(git push -f)}", "force"),
    ("v=${name:- #1}\n(git push -f)", "force"),
    ("(echo ${v%)}; git push -f)", "force"),
    ('echo "$( (echo ${v%)}); git push -f )"', "force"),
    # after a here-string, whose text is one word and not a here-doc
    ("cat <<< \"hi\"\ngit push --force origin main", "force"),
    ("cat <<<'hi'\ngit push --force origin main", "force"),
    ("cat <<<hi\ngit push -f", "force"),
    ("cat <<< \"$x\" | tr a b\ngit push origin :x", "deletes"),
    ("cat 0<<< \"two\nlines\"\ngit push -f", "force"),
    ("while read -r l; do echo $l; done <<< \"$(ls)\"\ngit push -f", "force"),
    ("cat <<< \"$(git push -f)\"", "force"),
    ("git push <<< y --force origin main", "force"),
    ("git push origin main --force<<<hi", "force"),
    ("git push<<<y -f", "force"),
    ("git push <<<\"\" --force origin main", "force"),
    # a shell runs its here-string
    ("bash <<< 'git push --force origin main'", "force"),
    ("bash -s <<<'git push origin :x'", "deletes"),
    ("bash 0<<< 'git push -f'", "force"),
    ("bash -o errexit <<< 'git push -f'", "force"),
    ("bash <<< '-; git push -f'", "force"),
    ("bash <<< 'echo ok' <<< 'git push -f'", "force"),
    ("cat <<< 'git push -f' | sh", "stdin"),
    ("cat <<EOF\nhi\nEOF\ncat <<< hi\ngit push -f", "force"),
    ("cat <<< hi - <<EOF\nhi\nEOF\ngit push -f", "force"),
    ("cat <<< hi - <<EOF\n$(git push -f)\nEOF", "force"),
    # more shells inside one another than it reads
    (_nested("git push --force origin main", 6), "force push"),
    (_nested("git push --force origin main", 7), "too many shells"),
    (_nested("git push --force origin main", 8), "too many shells"),
    ("eval " * 8 + "git push -f", "too many shells"),
    # parse failure
    ('echo "git push', "could not be parsed"),
    ("git push origin 'x", "could not be parsed"),
]

# Commands that must pass with no decision.
PASS = [
    "git push",
    "git push origin main",
    "git push -u origin feature",
    "git push --set-upstream origin feature",
    "git push origin HEAD",
    "git push origin HEAD:feature",
    "git push origin HEAD:main",
    "git push -u origin HEAD:main",
    "git push --tags",
    "git push origin --tags",
    "git push --follow-tags origin main",
    "git push --dry-run origin main",
    "git push --force-with-lease origin feature",
    "git push --force-with-lease=feature:abc origin feature",
    "git push --force-with-lease origin HEAD:feature",
    "git push --force-if-includes --force-with-lease origin my-branch",
    "git push -o ci.skip origin feature",
    "git push --push-option=x origin feature",
    "git push origin feature:refs/heads/feature2",
    "git commit -m $'don\\'t git push'",
    "bash scripts/run.sh && git push origin main",
    "echo $((1<<2)) && git push origin main",
    "cat <<'EOF'\n$(git push -f)\nEOF",
    "git status",
    "git log --grep push",
    "git commit -m 'git push -f is bad'",
    "git remote prune origin",
    "git -C /r log --oneline",
    "git pull --force origin main",
    "git fetch --prune",
    "ls -la",
    'echo "git push origin :x"',
    "echo 'git push -f'",
    'gh pr create --title t --body "run git push origin :x then git push -f"',
    "gh pr merge --auto --squash 12",
    "# git push -f",
    "echo ok # git push -f",
    "cat <<'EOF'\ngit push -f\nEOF",
    "cat <<EOF\ngit push origin :x\nEOF\ngit status",
    'git commit -m "$(cat <<\'EOF\'\nfix: don\'t git push -f\nEOF\n)"',
    "grep -rn 'git push' docs/",
    "xargs echo git push",
    "pushd /tmp && popd",
    "npm run push-docs",
    "git stash push -m x",
    "git subtree push --prefix=a origin b",
    # the forms above, around an ordinary push or text that mentions a forced one
    "bash -c -- 'git push origin feature'",
    "bash -c -- 'git commit -m \"do not git push --force\"'",
    "bash -co errexit 'git push origin feature'",
    "bash -co errexit 'git commit -m \"do not git push --force\"'",
    "env -S 'git push origin feature'",
    "env -S 'git push origin feature # --force'",
    "env -S 'git commit -m \"do not git push --force\"'",
    "env -S \"git commit -m 'don\\'t git push --force'\"",
    "env -S \"X='\\\\\\\\' git push origin feature\"",
    "zsh -cononotify 'echo ok' 'git push --force'",
    "env -u S git push origin feature",
    "env --split-string= 'git push --force origin main'",
    "cat <<EOF\nit's $(git push origin feature) `x\nEOF",
    "git commit -F - <<EOF\nit's a stray ` and git push --force\nEOF",
    "git commit -F - <<EOF\n\\$(git push --force) and \\`git push --force\\`\nEOF",
    "cat <<EOF\n`it's`\nEOF\ngit push origin feature",
    'echo "$(echo case) $(case a in a) echo 1;; esac) $(( (1 + 2) * 3 ))"; git push origin feature',
    'echo "$(echo ${v%%(*})"; git push origin feature',
    "x=$(echo ${v/(/_}); git push origin feature",
    'echo "$(case x in esac)"; git push origin feature',
    "a=(1 2); b=$(cat <(ls)); f() { :; }; git push origin feature",
    "cat <<< \"hi\"\ngit push origin feature",
    "cat <<<'hi'\ngit push origin feature",
    "cat <<< 'git push --force'\ngit push origin feature",
    "bash <<< 'git push origin feature'",
    "bash run.sh <<< 'git push origin feature'",
    "bash <<< \"it's\"\ngit push origin feature",
    "bash -c 'echo ok' <<<'' 'git push -f'",
    "git push origin feature <<< --force",
    "git push origin feature<<<--force",
    "git push origin feature 0<<<--force",
    "cat <<< \"it's\ngit push --force\"\ngit push origin feature",
    "cat <<< hi - <<EOF\ngit push --force\nEOF\ngit push origin feature",
    "cat <<'EOF'\ncat <<< hi\ngit push --force\nEOF\ngit push origin feature",
    _nested("git push origin feature", 6),
    _nested("git status", 8) + " # push",
]


class TestDecisionTable(unittest.TestCase):
    def test_ask_cases(self) -> None:
        for command, fragment in ASK:
            with self.subTest(command=command):
                reason = pg.decide(_payload(command, cwd=tempfile.gettempdir()))
                self.assertTrue(reason, f"expected ask for {command!r}")
                self.assertIn(fragment, reason)
                self.assertNotIn("\n", reason)

    def test_pass_cases(self) -> None:
        for command in PASS:
            with self.subTest(command=command):
                self.assertEqual(pg.decide(_payload(command, cwd=tempfile.gettempdir())), "")

    def test_non_bash_tool_passes(self) -> None:
        for tool in ("Read", "Edit", "Write", "Task"):
            self.assertEqual(pg.decide(_payload("git push -f", tool=tool)), "")

    def test_odd_payloads_pass(self) -> None:
        for p in (None, [], "git push -f", {}, {"tool_name": "Bash"},
                  {"tool_name": "Bash", "tool_input": None},
                  {"tool_name": "Bash", "tool_input": {"command": 5}},
                  {"tool_name": "Bash", "tool_input": {}}):
            self.assertEqual(pg.decide(p), "")

    def test_a_long_chain_of_env_splits_is_quick(self) -> None:
        start = time.monotonic()
        self.assertTrue(pg.decide(_payload("env -S " + "-S" * 20000 + " true; git push -f")))
        self.assertLess(time.monotonic() - start, 5)

    def test_no_push_is_a_fast_pass_even_if_unparseable(self) -> None:
        self.assertEqual(pg.decide(_payload('echo "unterminated')), "")

    def test_one_line_reason_names_every_hazard_once(self) -> None:
        reason = pg.decide(_payload("git push -f; git push -f; git push origin :x"))
        self.assertEqual(reason.count("force push (--force/-f)"), 1)
        self.assertIn("deletes", reason)


class TestLeaseResolvesCurrentBranch(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = self._tmp.name
        _git(self.repo, "init", "-q", "-b", "main")
        _git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.com",
             "commit", "-q", "--allow-empty", "-m", "init")

    def _ask(self, command: str, cwd: str | None = None) -> str:
        return pg.decide(_payload(command, cwd=self.repo if cwd is None else cwd))

    def test_bare_lease_on_main_asks(self) -> None:
        self.assertIn("protected", self._ask("git push --force-with-lease"))
        self.assertIn("protected", self._ask("git push --force-with-lease origin"))
        self.assertIn("protected", self._ask("git push --force-with-lease origin HEAD"))

    def test_bare_lease_on_feature_branch_passes(self) -> None:
        _git(self.repo, "checkout", "-q", "-b", "my-feature")
        self.assertEqual(self._ask("git push --force-with-lease"), "")
        self.assertEqual(self._ask("git push --force-with-lease origin HEAD"), "")

    def test_cd_in_the_command_changes_the_directory(self) -> None:
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        _git(other.name, "init", "-q", "-b", "topic")
        _git(other.name, "-c", "user.name=t", "-c", "user.email=t@example.com",
             "commit", "-q", "--allow-empty", "-m", "init")
        self.assertEqual(self._ask(f"cd '{other.name}' && git push --force-with-lease"), "")
        self.assertIn("protected", self._ask("git push --force-with-lease origin @"))

    def test_release_branch_is_protected(self) -> None:
        _git(self.repo, "checkout", "-q", "-b", "release/1.0")
        self.assertIn("protected", self._ask("git push --force-with-lease"))

    def test_git_dash_c_picks_that_repo(self) -> None:
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        _git(other.name, "init", "-q", "-b", "topic")
        _git(other.name, "-c", "user.name=t", "-c", "user.email=t@example.com",
             "commit", "-q", "--allow-empty", "-m", "init")
        # cwd is the main repo; -C points at the topic repo.
        self.assertEqual(self._ask(f"git -C '{other.name}' push --force-with-lease"), "")
        self.assertIn("protected", self._ask("git -C . push --force-with-lease"))

    def test_unresolvable_branch_asks(self) -> None:
        self.assertIn("could not be resolved",
                      pg.decide(_payload("git push --force-with-lease", cwd="")))
        notrepo = tempfile.TemporaryDirectory()
        self.addCleanup(notrepo.cleanup)
        self.assertIn("could not be resolved", self._ask("git push --force-with-lease", notrepo.name))

    def test_detached_head_asks(self) -> None:
        _git(self.repo, "checkout", "-q", "--detach")
        self.assertIn("could not be resolved", self._ask("git push --force-with-lease"))

    def test_lease_to_an_existing_tag_name_asks(self) -> None:
        _git(self.repo, "tag", "v9")
        self.assertIn("protected", self._ask("git push --force-with-lease origin v9"))
        self.assertEqual(self._ask("git push --force-with-lease origin v10"), "")


class _ShimChecks:
    """The real hook shims, with sample stdin, in a scratch directory.

    Mixed into one class per shim. The `.sh` one is POSIX only, like the
    plugin's other bash-hook tests: on a Windows runner `bash` resolves to
    WSL's launcher, which has no distribution installed. The `.ps1` twin runs
    wherever `pwsh` is on PATH.
    """

    _COMMAND: list = []

    def _run(self, event, raw: str | None = None) -> subprocess.CompletedProcess:
        data = raw if raw is not None else json.dumps(event)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run(self._COMMAND, input=data,
                              capture_output=True, text=True, encoding="utf-8",
                              env=env, timeout=30)

    def test_ask_output_schema(self) -> None:
        r = self._run(_payload("git push origin :x", cwd=tempfile.gettempdir()))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("deletes", out["permissionDecisionReason"])

    def test_pass_prints_nothing(self) -> None:
        for cmd in ("git push -u origin HEAD:main", "ls", "echo 'git push -f'"):
            r = self._run(_payload(cmd, cwd=tempfile.gettempdir()))
            self.assertEqual((r.returncode, r.stdout), (0, ""), cmd)

    def test_malformed_stdin_never_blocks(self) -> None:
        for raw in ("", "not json push", '{"tool_name": "Bash", "tool_input": ', "[1, 2] push", "null push"):
            r = self._run(None, raw=raw)
            self.assertEqual((r.returncode, r.stdout), (0, ""), raw)


@unittest.skipIf(os.name == "nt", "bash hook -- POSIX only")
class TestShimEndToEnd(_ShimChecks, unittest.TestCase):
    _COMMAND = ["bash", str(_HOOK_DIR / "push-guard.sh")]


@unittest.skipUnless(shutil.which("pwsh"), "pwsh not on PATH")
class TestPwshShimEndToEnd(_ShimChecks, unittest.TestCase):
    _COMMAND = ["pwsh", "-NoProfile", "-File", str(_HOOK_DIR / "push-guard.ps1")]


class TestAntigravityAdapter(unittest.TestCase):
    """Antigravity runs the hook through the adapter, which must carry an ask through."""

    def test_adapter_passes_the_ask_through(self) -> None:
        spec = importlib.util.spec_from_file_location(
            "agy_hook_adapter", _REPO / "scripts" / "agy_hook_adapter.py")
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        stdout = json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "ask",
            "permissionDecisionReason": "push-guard: deletes a remote ref (:x)"}})
        self.assertEqual(adapter.translate("PreToolUse", 0, stdout, ""),
                         {"decision": "ask", "reason": "push-guard: deletes a remote ref (:x)"})
        self.assertIsNone(adapter.translate("PreToolUse", 0, "", ""))

    def test_adapter_rebuilds_the_bash_payload(self) -> None:
        spec = importlib.util.spec_from_file_location(
            "agy_hook_adapter2", _REPO / "scripts" / "agy_hook_adapter.py")
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        out = adapter.claude_payload("PreToolUse", {"toolCall": {
            "name": "run_command", "args": {"CommandLine": "git push origin :x"}}}, "/ws")
        self.assertEqual(pg.decide(out), "push-guard: deletes a remote ref (:x)")


if __name__ == "__main__":
    unittest.main()
