#!/usr/bin/env python3
"""Tests for check-release-version-bump.py (crickets task 107, step 4).

A fixture repo holds three plugins on both hosts, tagged as release v1.0.0.
Then one plugin changes and bumps its version, one changes and does not, and one
is left alone. Only the unbumped plugin is named, once per host.
"""
from __future__ import annotations

import importlib.util
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("crvb", HERE / "check-release-version-bump.py")
crvb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(crvb)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True,
                          text=True).stdout.strip()


class Fixture(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        _git(self.root, "init", "-q", "-b", "main")
        _git(self.root, "config", "user.email", "t@example.com")
        _git(self.root, "config", "user.name", "t")
        _git(self.root, "config", "commit.gpgsign", "false")
        _git(self.root, "config", "tag.gpgsign", "false")
        for slug in ("bumped", "unbumped", "untouched"):
            self.write(slug, "1.0.0", "first")
        self.commit("release")
        _git(self.root, "tag", "v1.0.0")

    def write(self, slug: str, version: str, body: str) -> None:
        for host, manifest in crvb.MANIFESTS.items():
            d = self.root / "dist" / host / "plugins" / slug
            (d / Path(manifest).parent).mkdir(parents=True, exist_ok=True)
            (d / manifest).write_text(json.dumps({"name": slug, "version": version}), encoding="utf-8")
            (d / "skill.md").write_text(body, encoding="utf-8")

    def commit(self, msg: str) -> None:
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", msg)

    def run_main(self, *args) -> "tuple[int, str]":
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = crvb.main(["--root", str(self.root), *args])
        return rc, out.getvalue() + err.getvalue()


class TheRule(Fixture):
    def test_names_only_the_unbumped_plugin_on_each_host(self):
        self.write("bumped", "1.1.0", "second")
        self.write("unbumped", "1.0.0", "second")
        self.commit("work")
        self.assertEqual(crvb.find_unbumped(self.root, "v1.0.0"), [
            ("antigravity", "unbumped", "1.0.0", "1.0.0"),
            ("claude-code", "unbumped", "1.0.0", "1.0.0"),
        ])
        rc, out = self.run_main()
        self.assertEqual(rc, 1)
        self.assertIn("unbumped (claude-code): 1.0.0 at v1.0.0, 1.0.0 now", out)
        self.assertNotIn("bumped (", out.replace("unbumped (", ""))
        self.assertNotIn("untouched", out)

    def test_a_clean_tree_passes(self):
        self.write("bumped", "1.0.1", "second")
        self.commit("work")
        self.assertEqual(self.run_main()[0], 0)

    def test_uncommitted_work_counts(self):
        self.write("unbumped", "1.0.0", "second")
        self.assertEqual(self.run_main()[0], 1)

    def test_an_untracked_file_counts(self):
        (self.root / "dist" / "claude-code" / "plugins" / "unbumped" / "new.md").write_text("x")
        self.assertEqual(crvb.find_unbumped(self.root, "v1.0.0"),
                         [("claude-code", "unbumped", "1.0.0", "1.0.0")])

    def test_a_downgrade_or_garbage_is_an_offender(self):
        self.write("bumped", "0.9.0", "second")
        self.write("unbumped", "banana", "second")
        self.assertEqual(sorted(s for _, s, _, _ in crvb.find_unbumped(self.root, "v1.0.0")),
                         ["bumped", "bumped", "unbumped", "unbumped"])

    def test_a_new_or_removed_plugin_is_skipped(self):
        self.write("brand-new", "0.1.0", "x")
        shutil.rmtree(self.root / "dist" / "claude-code" / "plugins" / "untouched")
        shutil.rmtree(self.root / "dist" / "antigravity" / "plugins" / "untouched")
        self.assertEqual(crvb.find_unbumped(self.root, "v1.0.0"), [])


class TheTag(Fixture):
    def test_the_last_release_ignores_candidates(self):
        self.write("bumped", "1.1.0", "second")
        self.commit("work")
        _git(self.root, "tag", "v1.1.0-rc1")
        _git(self.root, "tag", "v1.0.1")
        self.assertEqual(crvb.last_release_tag(self.root), "v1.0.1")

    def test_versions_sort_as_numbers(self):
        self.write("bumped", "1.1.0", "second")
        self.commit("work")
        _git(self.root, "tag", "v1.10.0")
        _git(self.root, "tag", "v1.9.0")
        self.assertEqual(crvb.last_release_tag(self.root), "v1.10.0")

    def test_a_tag_not_merged_into_head_is_not_the_last_release(self):
        _git(self.root, "checkout", "-q", "-b", "other")
        self.write("bumped", "2.0.0", "other")
        self.commit("elsewhere")
        _git(self.root, "tag", "v2.0.0")
        _git(self.root, "checkout", "-q", "main")
        self.assertEqual(crvb.last_release_tag(self.root), "v1.0.0")

    def test_no_release_tag_skips(self):
        _git(self.root, "tag", "-d", "v1.0.0")
        rc, out = self.run_main()
        self.assertEqual(rc, 0)
        self.assertIn("skipped", out)

    def test_an_explicit_tag(self):
        self.write("unbumped", "1.0.0", "second")
        self.commit("work")
        _git(self.root, "tag", "v1.0.1")
        self.assertEqual(self.run_main()[0], 0)  # nothing changed since v1.0.1
        self.assertEqual(self.run_main("--tag", "v1.0.0")[0], 1)

    def test_an_unknown_tag_is_a_usage_error(self):
        self.assertEqual(self.run_main("--tag", "v9.9.9")[0], 2)


if __name__ == "__main__":
    unittest.main()
