#!/usr/bin/env python3
"""Tests for council_review.py: the cross-model review a loop calls when it runs with --council.

It is cross-review.sh with one thing in front: Gemini is never called for a repository it
may not see. The script runs for real, in a real git repository, with test_council.py's
stand-ins for `gh` and `agy`: no network and no model.

stdlib only.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
import test_council as tc  # noqa: E402

SCRIPTS = tc.COUNCIL.parent
REVIEW = SCRIPTS / "council_review.py"
MATERIAL = ("=== ARTIFACT ===\n" + tc.DIFF + "\n=== CONTRACT ===\nrows are kept\n\n=== RULES ===\n"
            "- A lock is held, with `quotes`, $HOME and a \\backslash, to the last line.\n")


class Loop(tc.Repository):
    def setUp(self):
        super().setUp()
        self.git("remote", "add", "origin", "https://github.com/someone/photos")

    def review(self, material: str = MATERIAL, **env: str) -> "subprocess.CompletedProcess[str]":
        (self.top / "world.json").write_text(tc.json.dumps(self.world), encoding="utf-8")
        return subprocess.run([sys.executable, str(REVIEW), "--tier", "high", "--pass", "direction"], input=material,
                              cwd=str(self.cwd), env={**self.env, **env}, capture_output=True, text=True,
                              encoding="utf-8", timeout=60)

    def not_called(self, why: str) -> None:
        done = self.review()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertRegex(done.stdout, r"^CROSS-REVIEW-DEGRADED: .+, using same-model reviewer\n$")
        self.assertIn(why, done.stdout)
        self.assertEqual(self.log("agy.log"), "", "Gemini was called")


@tc.posix_only
class PassThroughTests(Loop):
    def test_the_material_reaches_gemini_whole_and_its_answer_comes_back(self):
        done = self.review()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(MATERIAL.strip(), self.log("agy-prompt.txt"))
        self.assertEqual(done.stdout.strip(), tc.OUTSIDE_SAYS.strip())
        self.assertIn("reviewed by Gemini", done.stderr)

    def test_a_failed_review_reads_as_it_does_from_cross_review(self):
        (self.top / "broken").touch()
        done = self.review()
        self.assertEqual(done.returncode, 1)
        self.assertIn("CROSS-REVIEW-DEGRADED: agy returned no output", done.stdout)

    def test_no_material_is_exit_2(self):
        self.assertEqual(self.review("").returncode, 2)

    def test_a_sign_in_stops_and_is_still_exit_3(self):
        (self.top / "signed-out").touch()
        done = self.review()
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        self.assertIn("CROSS-REVIEW-NEEDS-LOGIN:", done.stdout)
        self.assertNotIn("DEGRADED", done.stdout, "nothing takes its place")

    def without_code_review(self, **env: str) -> "subprocess.CompletedProcess[str]":
        """The call the reference page makes with no code-review plugin: no arguments and no input."""
        (self.top / "world.json").write_text(tc.json.dumps(self.world), encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            alone = Path(d) / "development-lifecycle" / "scripts"
            shutil.copytree(SCRIPTS, alone)
            return subprocess.run([sys.executable, str(alone / "council_review.py")], stdin=subprocess.DEVNULL,
                                  cwd=str(self.cwd), env={**self.env, **env}, capture_output=True, text=True,
                                  encoding="utf-8", timeout=60)

    def test_without_code_review_it_says_so(self):
        for env in ({}, {"ANTIGRAVITY_AGENT": "1"}):
            done = self.without_code_review(**env)
            self.assertEqual((done.returncode, done.stdout), (2, ""), env)
            self.assertIn("code-review plugin isn't installed", done.stderr)

    def test_the_antigravity_hold_comes_before_the_missing_plugin(self):
        self.world["repos"] = {"someone/photos": tc.repo(True, "someone")}
        done = self.without_code_review(ANTIGRAVITY_AGENT="1")
        self.assertEqual((done.returncode, done.stdout), (4, ""), done.stderr)
        self.assertEqual(self.log("agy.log"), "")


@tc.posix_only
class OwnershipTests(Loop):
    def test_gemini_never_sees_a_private_repository_that_isnt_the_operators(self):
        self.world["repos"] = {"someone/photos": tc.repo(True, "someone")}
        self.not_called("private and isn't yours")

    def test_it_sees_the_operators_own_private_one(self):
        self.world["repos"] = {"someone/photos": tc.repo(True, "operator")}
        self.assertEqual(self.review().returncode, 0)

    def test_when_github_cant_say_whose_it_is_the_answer_is_no(self):
        self.world["repos"] = {}
        self.not_called("couldn't be checked")

    def test_with_no_remote_it_cant_be_told(self):
        self.git("remote", "remove", "origin")
        self.not_called("can't be told")

    def test_with_someone_elses_commits_it_cant_be_told(self):
        (self.cwd / "theirs.py").write_text("key = 1\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("-c", "user.email=other@example.com", "commit", "-q", "-m", "From somewhere else")
        self.not_called("aren't yours")

    def test_with_no_commits_it_cant_be_told(self):
        shutil.rmtree(self.cwd / ".git")
        self.git("init", "-q")
        self.git("remote", "add", "origin", "https://github.com/someone/photos")
        self.not_called("couldn't be checked")

    def test_outside_a_repository_it_cant_be_told(self):
        shutil.rmtree(self.cwd / ".git")
        self.not_called("couldn't be checked")


@tc.posix_only
class AntigravityTests(Loop):
    def test_the_outside_model_there_is_claude(self):
        done = self.review(ANTIGRAVITY_AGENT="1")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertRegex(self.log("agy.log"), r"^Claude")

    def test_on_someones_private_repository_it_stops_with_4(self):
        self.world["repos"] = {"someone/photos": tc.repo(True, "someone")}
        for world in (self.world["repos"], {}):
            self.world["repos"] = world
            done = self.review(ANTIGRAVITY_AGENT="1")
            self.assertEqual((done.returncode, done.stdout), (4, ""), done.stderr)
            self.assertIn("may not see this change", done.stderr)
        self.assertEqual(self.log("agy.log"), "")

if __name__ == "__main__":
    unittest.main()
