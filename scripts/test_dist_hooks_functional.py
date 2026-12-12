#!/usr/bin/env python3
"""Functional harness: every emitted plugin's hooks.json command actually runs
from its real dist location (R2.1 / cricketsBuild — dist functional layer).

Before this test, every hook script was unit-tested from `src/` — never
proven to run with `${CLAUDE_PLUGIN_ROOT}` substituted against the real
emitted tree. This test walks every `dist/claude-code/plugins/*/hooks/hooks.json`
entry, substitutes `${CLAUDE_PLUGIN_ROOT}` with that plugin's real dist path
(exactly how Claude Code invokes it — as an env var expanded by a shell, not
a Python format-string), feeds fixture stdin matching the event's shape, and
asserts a sane exit code / stdout shape. Covers, at minimum: the
PreToolUse hooks, the SessionStart "memory recall" hooks (harness-context +
conflict-merger, which inject harness/vault state into session context), and
the `evidence-tracker` hook — plus every other emitted hook, generically.

A negative-path sanity companion proves the positive test isn't vacuous: with
`CLAUDE_PLUGIN_ROOT` unresolved, the substitution breaks and the hook fails.

Requires a freshly built `dist/` (`python3 scripts/generate.py build`) — skips
gracefully (not a failure) if `dist/claude-code/plugins/` doesn't exist yet.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parent
_DIST_PLUGINS = _REPO / "dist" / "claude-code" / "plugins"

# Minimal fixture stdin per Claude Code hook event shape. `cwd` is filled in
# per-test with the isolated fixture directory.
_FIXTURE_STDIN_TEMPLATES: dict[str, dict] = {
    "PreToolUse": {
        "session_id": "fixture", "hook_event_name": "PreToolUse",
        "tool_name": "Read", "tool_input": {"file_path": "README.md"},
    },
    "PostToolUse": {
        "session_id": "fixture", "hook_event_name": "PostToolUse",
        "tool_name": "Read", "tool_input": {"file_path": "README.md"},
    },
    "Stop": {"session_id": "fixture", "hook_event_name": "Stop"},
    "SessionStart": {"session_id": "fixture", "hook_event_name": "SessionStart"},
    "UserPromptSubmit": {"session_id": "fixture", "hook_event_name": "UserPromptSubmit", "prompt": "hello"},
}

_TRACEBACK_MARKER = "Traceback (most recent call last)"


def _find_bash() -> str:
    """Resolve a real (Git) bash — on Windows a bare `bash` PATH lookup can
    resolve to `C:\\Windows\\System32\\bash.exe` (the WSL launcher stub)
    ahead of Git's bash.exe, which fails every command with "Windows
    Subsystem for Linux has no installed distributions" instead of running
    it. GH's windows-latest runners ship Git Bash under Program Files;
    `shell: bash` workflow steps special-case around this, but a raw Python
    subprocess call does not, so resolve it explicitly here.
    """
    if os.name != "nt":
        return "bash"
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    for candidate in (
        Path(program_files) / "Git" / "bin" / "bash.exe",
        Path(program_files) / "Git" / "usr" / "bin" / "bash.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return "bash"  # fall back to PATH lookup (may hit the WSL stub)


_BASH = _find_bash()


def _iter_hook_commands():
    """Yield (plugin_name, event, command, timeout) for every hooks.json entry."""
    if not _DIST_PLUGINS.is_dir():
        return
    for plugin_dir in sorted(_DIST_PLUGINS.iterdir()):
        hooks_json = plugin_dir / "hooks" / "hooks.json"
        if not hooks_json.is_file():
            continue
        data = json.loads(hooks_json.read_text(encoding="utf-8"))
        for event, matcher_blocks in data.get("hooks", {}).items():
            for block in matcher_blocks:
                for h in block.get("hooks", []):
                    yield plugin_dir.name, event, h["command"], h.get("timeout", 10)


def _run_hook(command: str, *, event: str, cwd: Path, plugin_root: str | None) -> subprocess.CompletedProcess:
    """Run one hooks.json `command` string through a real shell (so
    `${CLAUDE_PLUGIN_ROOT}` gets shell-expanded exactly as Claude Code does
    it — never a Python-side string substitution)."""
    env = dict(os.environ)
    if plugin_root is not None:
        env["CLAUDE_PLUGIN_ROOT"] = plugin_root
    else:
        env.pop("CLAUDE_PLUGIN_ROOT", None)
    # Some hooks (harness-context-session-start) import sibling .py modules
    # from ${CLAUDE_PLUGIN_ROOT}/scripts/ — running them from the REAL dist
    # location would otherwise leave __pycache__/*.pyc litter inside the
    # tracked dist/ tree, which generate.py check then flags as unexpected
    # drift. Not reproducible on a macOS interpreter with a redirected
    # sys.pycache_prefix, but real on a stock CPython (e.g. CI's ubuntu-latest)
    # — keep this test's dist/ reads read-only regardless of platform.
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    fixture = dict(_FIXTURE_STDIN_TEMPLATES.get(event, {"session_id": "fixture", "hook_event_name": event}))
    fixture["cwd"] = cwd.as_posix()
    # Invoke through (Git) bash explicitly (never `shell=True`) — hooks.json
    # commands are POSIX shell syntax (`${CLAUDE_PLUGIN_ROOT}/...`) on every
    # host, including Windows (Claude Code ships Git Bash there too).
    # `shell=True` on Windows spawns cmd.exe, which passes
    # `${CLAUDE_PLUGIN_ROOT}` through literally instead of expanding it —
    # every hook "resolved" to a path containing the literal string and
    # failed. `_BASH` (see `_find_bash`) gives POSIX expansion on all three
    # OSes without hitting the WSL bash.exe stub PATH can resolve to first.
    return subprocess.run(
        [_BASH, "-c", command], input=json.dumps(fixture), env=env, cwd=str(cwd),
        capture_output=True, text=True, timeout=30,
    )


@unittest.skipUnless(
    _DIST_PLUGINS.is_dir(),
    "dist/claude-code/plugins/ not present — run `python3 scripts/generate.py build` first",
)
class TestDistHooksFunctional(unittest.TestCase):

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.cwd = Path(self._tmp.name)
        # commit-on-stop snapshots into a side ref (refs/auto-save/<ts>) — an
        # isolated fixture git repo keeps that write off the real crickets repo.
        subprocess.run(["git", "init", "-q"], cwd=self.cwd, check=True)
        subprocess.run(["git", "config", "user.email", "fixture@example.com"], cwd=self.cwd, check=True)
        subprocess.run(["git", "config", "user.name", "fixture"], cwd=self.cwd, check=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_every_emitted_hook_runs_from_its_dist_location(self) -> None:
        commands = list(_iter_hook_commands())
        self.assertTrue(commands, "no hooks.json entries found under dist/claude-code/plugins/")
        for plugin_name, event, command, _timeout in commands:
            # POSIX-style (forward slashes) even on Windows: this value gets
            # substituted into a bash command line (`${CLAUDE_PLUGIN_ROOT}/...`)
            # — Git Bash's MSYS path translation wants a `D:/a/...` drive path,
            # not the native `D:\a\...` backslash form `str()` would give here.
            plugin_root = (_DIST_PLUGINS / plugin_name).as_posix()
            with self.subTest(plugin=plugin_name, event=event, command=command):
                result = _run_hook(command, event=event, cwd=self.cwd, plugin_root=plugin_root)
                self.assertEqual(
                    result.returncode, 0,
                    f"{plugin_name} {event} hook exited {result.returncode} from its real dist "
                    f"location ({plugin_root})\ncommand: {command}\n"
                    f"stdout: {result.stdout!r}\nstderr: {result.stderr!r}",
                )
                self.assertNotIn(_TRACEBACK_MARKER, result.stdout, f"{plugin_name} {event}: traceback on stdout")
                self.assertNotIn(_TRACEBACK_MARKER, result.stderr, f"{plugin_name} {event}: traceback on stderr")

    def test_broken_plugin_root_substitution_fails(self) -> None:
        """Negative-path sanity: an unresolved `${CLAUDE_PLUGIN_ROOT}` must NOT
        silently succeed. Proves the positive test above is exercising the
        real dist path rather than passing vacuously (e.g. because the
        underlying script graceful-skips regardless of its own location)."""
        commands = list(_iter_hook_commands())
        self.assertTrue(commands, "no hooks.json entries found under dist/claude-code/plugins/")
        broken = [
            (plugin_name, event)
            for plugin_name, event, command, _timeout in commands
            if _run_hook(command, event=event, cwd=self.cwd, plugin_root=None).returncode != 0
        ]
        self.assertTrue(
            broken,
            "expected at least one hook to fail when ${CLAUDE_PLUGIN_ROOT} is unresolved — "
            "if none fail, the positive-path test above isn't proving the dist path matters",
        )


@unittest.skipUnless(
    _DIST_PLUGINS.is_dir(),
    "dist/claude-code/plugins/ not present — run `python3 scripts/generate.py build` first",
)
class TestEvidenceTrackerFires(unittest.TestCase):
    """The evidence gate resolves its helper from the hook's own directory, so
    it fires in a project that has no `.claude/hooks/` (it used to look for a
    relative path that no install ever created, and so never ran)."""

    PLAN = (
        "# Plan\n\n### 1. A step\n- **What:** x\n- **Verification:** run tests/test_a.py\n"
        "- **Status:** [ ]\n"
    )

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.project = Path(self._tmp.name)
        (self.project / ".harness").mkdir()
        self.plan = self.project / ".harness" / "PLAN.md"
        self.plan.write_text(self.PLAN, encoding="utf-8")
        entries = [c for c in _iter_hook_commands() if c[0] == "code-review"]
        self.assertEqual(len(entries), 1, entries)
        self.command = entries[0][2]
        self.root = (_DIST_PLUGINS / "code-review").as_posix()

    def _run(self, event: dict) -> subprocess.CompletedProcess:
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=self.root, PYTHONDONTWRITEBYTECODE="1")
        env.pop("ABLATE_EVIDENCE_TRACKER", None)
        return subprocess.run(
            [_BASH, "-c", self.command], input=json.dumps(event), env=env,
            cwd=str(self.project), capture_output=True, text=True, timeout=30,
        )

    def _flip(self) -> dict:
        return {"tool_name": "Edit", "tool_input": {
            "file_path": str(self.plan), "old_string": "- **Status:** [ ]",
            "new_string": "- **Status:** [x]"}}

    def test_a_flip_without_evidence_is_blocked(self) -> None:
        self.assertFalse((self.project / ".claude").exists())
        result = self._run(self._flip())
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("default-FAIL", result.stderr)

    def test_a_flip_after_an_evidence_read_passes(self) -> None:
        evidence = self.project / "tests" / "test_a.py"
        evidence.parent.mkdir()
        evidence.write_text("assert True\n", encoding="utf-8")
        read = {"tool_name": "Read", "tool_input": {"file_path": str(evidence)}}
        self.assertEqual(self._run(read).returncode, 0)
        self.assertEqual(self._run(self._flip()).returncode, 0)


@unittest.skipUnless(
    _DIST_PLUGINS.is_dir(),
    "dist/claude-code/plugins/ not present — run `python3 scripts/generate.py build` first",
)
class TestPushGuardFires(unittest.TestCase):
    """The emitted push-guard hook runs from dist and answers `ask` for a destructive push."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.project = Path(self._tmp.name)
        entries = [c for c in _iter_hook_commands()
                   if c[0] == "developer-safety" and "push-guard" in c[2]]
        self.assertEqual(len(entries), 1, entries)
        self.command = entries[0][2]
        self.root = (_DIST_PLUGINS / "developer-safety").as_posix()

    def _run(self, tool: str, command: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=self.root, PYTHONDONTWRITEBYTECODE="1")
        event = {"hook_event_name": "PreToolUse", "tool_name": tool,
                 "cwd": self.project.as_posix(), "tool_input": {"command": command}}
        return subprocess.run(
            [_BASH, "-c", self.command], input=json.dumps(event), env=env,
            cwd=str(self.project), capture_output=True, text=True, encoding="utf-8", timeout=30,
        )

    def test_a_deletion_asks(self) -> None:
        result = self._run("Bash", "git status && git push origin :old-branch")
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertIn("deletes", out["permissionDecisionReason"])

    def test_a_plain_push_passes_silently(self) -> None:
        for command in ("git push -u origin HEAD:main", "echo 'git push -f'", "ls"):
            result = self._run("Bash", command)
            self.assertEqual((result.returncode, result.stdout), (0, ""), command)

    def test_another_tool_passes_silently(self) -> None:
        result = self._run("Read", "git push -f")
        self.assertEqual((result.returncode, result.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
