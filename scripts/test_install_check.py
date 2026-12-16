#!/usr/bin/env python3
"""Tests for install_check.py (crickets task 107, step 6): both hosts report
one commit, and each kind of difference is named.

A scratch HOME holds a Claude Code plugin registry and Antigravity's plugin
copies; a scratch dist/ stands for the commit being installed.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("install_check_under_test", HERE / "install_check.py")
ic = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ic)

SHA = "a" * 40
OLD = "b" * 40
PLUGINS = {"privacy": "1.0.2", "wiki": "1.0.2"}


class Hosts(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.home = self.root / "home"
        self.home.mkdir()
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "XDG_STATE_HOME")}
        env["HOME"] = str(self.home)
        for patcher in (mock.patch.dict(os.environ, env, clear=True),
                        mock.patch.object(Path, "home", return_value=self.home)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.dist = self.root / "dist"
        for name, v in PLUGINS.items():
            self.manifest(self.dist / "claude-code" / "plugins" / name / ".claude-plugin", name, v)
            self.manifest(self.dist / "antigravity" / "plugins" / name, name, v)

    @staticmethod
    def manifest(d: Path, name: str, version: str) -> None:
        d.mkdir(parents=True, exist_ok=True)
        (d / "plugin.json").write_text(json.dumps({"name": name, "version": version}), encoding="utf-8")

    def claude(self, plugins=PLUGINS, sha=SHA, path=None):
        reg = self.home / ".claude" / "plugins"
        reg.mkdir(parents=True, exist_ok=True)
        (reg / "installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {
            f"{n}@crickets": [{"version": v, "gitCommitSha": sha,
                               "installPath": str(path or reg / "cache" / "crickets" / n / v)}]
            for n, v in plugins.items()}}), encoding="utf-8")

    def agy(self, plugins=PLUGINS, sha=SHA):
        for n, v in plugins.items():
            self.manifest(self.home / ".gemini" / "config" / "plugins" / n, n, v)
        ic.record_agy(self.dist, sha, "stable")

    def diffs(self):
        return ic.report(self.dist, SHA)[1]


class OneCommit(Hosts):
    def test_both_hosts_on_the_commit(self):
        self.claude()
        self.agy()
        lines, diffs = ic.report(self.dist, SHA)
        self.assertEqual(diffs, [])
        self.assertEqual(lines, [f"claude-code: 2 plugins, commit {SHA[:12]}",
                                 f"antigravity: 2 plugins, commit {SHA[:12]}"])

    def test_the_cli_exits_0_and_says_so(self):
        self.claude()
        self.agy()
        out = io.StringIO()
        with redirect_stdout(out):
            rc = ic.main(["report", "--dist", str(self.dist), "--commit", SHA])
        self.assertEqual(rc, 0)
        self.assertIn("matches", out.getvalue())

    def test_nothing_installed(self):
        self.assertEqual(ic.report(self.dist, SHA),
                         (["claude-code: no crickets plugins", "antigravity: no crickets plugins"], []))


class Differences(Hosts):
    def test_claude_on_another_commit(self):
        self.claude(sha=OLD)
        self.agy()
        self.assertIn(f"claude-code privacy: commit {OLD[:12]}, want {SHA[:12]}", self.diffs())

    def test_agy_on_another_commit(self):
        self.claude()
        self.agy(sha=OLD)
        self.assertIn(f"antigravity: commit {OLD[:12]}, want {SHA[:12]}", self.diffs())

    def test_agy_never_recorded(self):
        for n, v in PLUGINS.items():
            self.manifest(self.home / ".gemini" / "config" / "plugins" / n, n, v)
        self.assertIn(f"antigravity: commit unrecorded, want {SHA[:12]}", self.diffs())

    def test_a_version_that_differs(self):
        self.claude(plugins={"privacy": "1.0.1", "wiki": "1.0.2"})
        self.agy(plugins={"privacy": "1.0.2", "wiki": "0.9.0"})
        d = self.diffs()
        self.assertIn("claude-code privacy: version 1.0.1, want 1.0.2", d)
        self.assertIn("antigravity wiki: version 0.9.0, want 1.0.2", d)

    def test_a_plugin_on_one_host_only(self):
        self.claude()
        self.agy(plugins={"privacy": "1.0.2"})
        self.assertIn("wiki: installed on claude-code only", self.diffs())

    def test_an_install_outside_the_cache(self):
        self.claude(path=self.root / "clone" / "dist" / "claude-code" / "plugins" / "privacy")
        self.assertTrue(any("not under" in d for d in self.diffs()))

    def test_the_cli_exits_1_and_names_them(self):
        self.claude(sha=OLD)
        out = io.StringIO()
        with redirect_stdout(out):
            rc = ic.main(["report", "--dist", str(self.dist), "--commit", SHA])
        self.assertEqual(rc, 1)
        self.assertIn("2 difference(s)", out.getvalue())

    def test_odd_json_shapes_are_read_as_nothing(self):
        reg = self.home / ".claude" / "plugins"
        reg.mkdir(parents=True)
        for body in ("[]", '{"plugins": []}', '{"plugins": {"privacy@crickets": "x"}}',
                     '{"plugins": {"privacy@crickets": [1]}}'):
            with self.subTest(body=body):
                (reg / "installed_plugins.json").write_text(body)
                self.assertEqual(ic.claude_installed(), {})
                self.assertEqual(ic.report(self.dist, SHA)[1], [])

    def test_other_marketplaces_are_ignored(self):
        self.claude()
        reg = self.home / ".claude" / "plugins" / "installed_plugins.json"
        data = json.loads(reg.read_text())
        data["plugins"]["agentm@agentm"] = [{"version": "1", "installPath": "/elsewhere"}]
        reg.write_text(json.dumps(data))
        self.assertEqual(self.diffs(), [])


class CarriedCopies(Hosts):
    """A release that leaves a plugin's version alone leaves Claude Code's copy,
    and its recorded commit, where they were; the files decide."""

    def setUp(self):
        super().setUp()
        for name in PLUGINS:
            skill = self.dist / "claude-code" / "plugins" / name / "skills" / "s" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(f"# {name}\n", encoding="utf-8")
        self.claude(sha=OLD)
        self.agy()
        self.cache = self.home / ".claude" / "plugins" / "cache" / "crickets"
        for name, v in PLUGINS.items():
            shutil.copytree(self.dist / "claude-code" / "plugins" / name, self.cache / name / v)
            # What Claude Code and a run of the plugin add to the copy.
            (self.cache / name / v / ".in_use").mkdir()
            (self.cache / name / v / ".in_use" / "4242").write_text("", encoding="utf-8")
            (self.cache / name / v / "skills" / "__pycache__").mkdir()
            (self.cache / name / v / "skills" / "__pycache__" / "x.pyc").write_bytes(b"\0")

    def test_same_version_older_commit_identical_files_is_current(self):
        lines, diffs = ic.report(self.dist, SHA)
        self.assertEqual(diffs, [])
        self.assertIn(f"2 recorded at an older commit, files match {SHA[:12]}", lines[0])

    def test_a_changed_file_is_still_reported(self):
        (self.cache / "wiki" / "1.0.2" / "skills" / "s" / "SKILL.md").write_text("# old\n", encoding="utf-8")
        self.assertEqual(self.diffs(), [f"claude-code wiki: commit {OLD[:12]}, want {SHA[:12]}"])

    def test_an_extra_or_missing_file_is_still_reported(self):
        (self.cache / "wiki" / "1.0.2" / "skills" / "s" / "gone.md").write_text("x", encoding="utf-8")
        (self.cache / "privacy" / "1.0.2" / "skills" / "s" / "SKILL.md").unlink()
        self.assertEqual(sorted(self.diffs()), [f"claude-code privacy: commit {OLD[:12]}, want {SHA[:12]}",
                                                f"claude-code wiki: commit {OLD[:12]}, want {SHA[:12]}"])

    def test_an_older_version_is_still_reported(self):
        self.claude(plugins={"privacy": "1.0.1", "wiki": "1.0.2"}, sha=OLD)
        shutil.copytree(self.cache / "privacy" / "1.0.2", self.cache / "privacy" / "1.0.1")
        d = self.diffs()
        self.assertIn("claude-code privacy: version 1.0.1, want 1.0.2", d)
        self.assertIn(f"claude-code privacy: commit {OLD[:12]}, want {SHA[:12]}", d)
        self.assertFalse(any(x.startswith("claude-code wiki") for x in d))

    def test_a_plugin_the_release_does_not_hold_is_still_reported(self):
        self.claude(plugins={**PLUGINS, "gone": "1.0.0"}, sha=OLD)
        (self.cache / "gone" / "1.0.0").mkdir(parents=True)
        self.assertIn(f"claude-code gone: commit {OLD[:12]}, want {SHA[:12]}", self.diffs())


if __name__ == "__main__":
    unittest.main()
