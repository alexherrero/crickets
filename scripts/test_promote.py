#!/usr/bin/env python3
"""Tests for promote.py (crickets task 107, step 5): moving `rc` and `stable`.

A fixture holds a bare `origin` and a working clone. main has four commits,
c1 (tagged v1.0.0) through c4, with c3 tagged v1.1.0. A `feature` branch holds
a commit that is not on main. GitHub's checks are a dict the test fills in,
green unless a test says otherwise. Each refusal the script promises has a test,
and so does each move it allows.
"""
from __future__ import annotations

import importlib.util
import io
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("promote_under_test", HERE / "promote.py")
promote = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(promote)

GREEN = [("tests-linux", "completed", "success"), ("syntax", "completed", "skipped")]


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True,
                          text=True).stdout.strip()


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.origin = self.tmp / "origin.git"
        _git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.work = self.tmp / "work"
        _git(self.tmp, "clone", "-q", str(self.origin), str(self.work))
        for k, v in (("user.email", "t@example.com"), ("user.name", "t"),
                     ("commit.gpgsign", "false"), ("tag.gpgsign", "false")):
            _git(self.work, "config", k, v)
        _git(self.work, "checkout", "-q", "-b", "main")
        self.c = {}
        for n in range(1, 5):
            (self.work / "f.txt").write_text(str(n))
            _git(self.work, "add", "f.txt")
            _git(self.work, "commit", "-q", "-m", f"c{n}")
            self.c[n] = _git(self.work, "rev-parse", "HEAD")
        _git(self.work, "tag", "v1.0.0", self.c[1])
        _git(self.work, "tag", "v1.1.0", self.c[3])
        _git(self.work, "checkout", "-q", "-b", "feature", self.c[2])
        (self.work / "g.txt").write_text("side")
        _git(self.work, "add", "g.txt")
        _git(self.work, "commit", "-q", "-m", "side")
        self.side = _git(self.work, "rev-parse", "HEAD")
        _git(self.work, "tag", "v0.9.0", self.side)
        _git(self.work, "checkout", "-q", "main")
        _git(self.work, "push", "-q", "origin", "main", "feature", "--tags")
        self.checks = {}

    def runs(self, sha):
        return self.checks.get(sha, GREEN)

    def plan(self, branch, ref=None, rollback=None):
        return promote.plan_move(self.work, branch, remote="origin", ref=ref,
                                 rollback=rollback, checks=self.runs)

    def move(self, branch, ref=None, rollback=None):
        target, tip, force = self.plan(branch, ref, rollback)
        promote.push(self.work, "origin", branch, target, tip, force)
        return target

    def tip(self, branch):
        return promote.remote_tip(self.work, "origin", branch)

    def refused(self, text, branch, ref=None, rollback=None):
        with self.assertRaises(promote.Refused) as cm:
            self.plan(branch, ref, rollback)
        self.assertIn(text, str(cm.exception))


class Rc(Fixture):
    def test_creates_rc_at_a_commit_on_main(self):
        self.move("rc", "v1.1.0")
        self.assertEqual(self.tip("rc"), self.c[3])

    def test_moves_rc_forward(self):
        self.move("rc", "v1.1.0")
        self.move("rc", self.c[4])
        self.assertEqual(self.tip("rc"), self.c[4])

    def test_refuses_a_commit_not_on_main(self):
        self.refused("not on origin/main", "rc", self.side)

    def test_refuses_to_go_back_without_rollback(self):
        self.move("rc", "v1.1.0")
        self.refused("not a fast-forward", "rc", self.c[2])

    def test_refuses_red_checks(self):
        self.checks[self.c[4]] = [("tests-linux", "completed", "failure")] + GREEN
        self.refused("red checks: tests-linux (failure)", "rc", self.c[4])

    def test_refuses_running_checks(self):
        self.checks[self.c[4]] = [("tests-mac", "in_progress", None)]
        self.refused("still running: tests-mac", "rc", self.c[4])

    def test_refuses_a_commit_with_no_checks(self):
        self.checks[self.c[4]] = []
        self.refused("no checks", "rc", self.c[4])

    def test_refuses_the_same_commit(self):
        self.move("rc", "v1.1.0")
        self.refused("already at", "rc", "v1.1.0")

    def test_refuses_a_ref_that_looks_like_an_option(self):
        self.refused("not a commit name", "rc", "--all")

    def test_a_stale_local_tag_is_replaced_by_the_remote_one(self):
        # Someone moved v1.1.0 on the remote; the local copy points elsewhere.
        _git(self.work, "tag", "-f", "v1.1.0", self.c[2])
        target, _, _ = self.plan("rc", "v1.1.0")
        self.assertEqual(target, self.c[3])

    def test_needs_a_ref(self):
        self.refused("needs the commit", "rc")

    def test_refuses_an_unknown_ref(self):
        self.refused("not a commit", "rc", "no-such-ref")


class Stable(Fixture):
    def test_needs_rc(self):
        self.refused("rc does not exist", "stable")

    def test_creates_stable_at_the_commit_rc_holds(self):
        self.move("rc", "v1.1.0")
        self.move("stable")
        self.assertEqual(self.tip("stable"), self.c[3])

    def test_takes_no_ref(self):
        self.move("rc", "v1.1.0")
        self.refused("give no REF", "stable", self.c[4])

    def test_fast_forwards_to_rc(self):
        self.move("rc", "v1.0.0")
        self.move("stable")
        self.move("rc", self.c[4])
        self.move("stable")
        self.assertEqual(self.tip("stable"), self.c[4])

    def test_refuses_when_rc_is_behind_stable(self):
        self.move("rc", "v1.1.0")
        self.move("stable")
        self.move("rc", rollback="v1.0.0")
        self.refused("not a fast-forward", "stable")

    def test_refuses_red_checks_on_the_rc_commit(self):
        self.move("rc", "v1.1.0")
        self.checks[self.c[3]] = [("tests-windows", "completed", "timed_out")]
        self.refused("red checks", "stable")

    def test_refuses_when_already_there(self):
        self.move("rc", "v1.1.0")
        self.move("stable")
        self.refused("already at", "stable")


class Rollback(Fixture):
    def setUp(self):
        super().setUp()
        self.move("rc", "v1.1.0")
        self.move("stable")

    def test_goes_back_to_an_earlier_release(self):
        self.move("stable", rollback="v1.0.0")
        self.assertEqual(self.tip("stable"), self.c[1])

    def test_rollback_needs_no_green_checks(self):
        # Going back to a release is the way out of a bad one, so checks are not read.
        self.checks[self.c[1]] = [("tests-linux", "completed", "failure")]
        self.move("stable", rollback="v1.0.0")
        self.assertEqual(self.tip("stable"), self.c[1])

    def test_refuses_a_name_that_is_not_a_release_tag(self):
        self.refused("release tag", "stable", rollback="main")
        self.refused("release tag", "stable", rollback="v1.0.0-rc1")

    def test_refuses_a_later_release(self):
        self.move("stable", rollback="v1.0.0")
        self.refused("not an earlier release", "stable", rollback="v1.1.0")

    def test_refuses_a_tag_off_main(self):
        self.refused("not on origin/main", "stable", rollback="v0.9.0")

    def test_refuses_the_current_tip(self):
        self.refused("already at v1.1.0", "stable", rollback="v1.1.0")

    def test_refuses_a_branch_that_does_not_exist(self):
        _git(self.work, "push", "-q", "origin", "--delete", "rc")
        self.refused("does not exist", "rc", rollback="v1.0.0")

    def test_then_forward_again(self):
        self.move("stable", rollback="v1.0.0")
        self.move("rc", self.c[4])
        self.move("stable")
        self.assertEqual(self.tip("stable"), self.c[4])

    def test_the_lease_stops_a_lost_update(self):
        target, tip, force = self.plan("stable", rollback="v1.0.0")
        self.move("rc", self.c[4])
        self.move("stable")  # someone else moved stable meanwhile
        with self.assertRaises(promote.Failed):
            promote.push(self.work, "origin", "stable", target, tip, force)
        self.assertEqual(self.tip("stable"), self.c[4])


class Cli(Fixture):
    def main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(promote, "gh_checks", lambda repo, sha: self.runs(sha)), \
                redirect_stdout(out), redirect_stderr(err):
            rc = promote.main(["--root", str(self.work), "--repo", "o/n", *args])
        return rc, out.getvalue() + err.getvalue()

    def test_dry_run_changes_nothing(self):
        rc, out = self.main("rc", "v1.1.0", "--dry-run")
        self.assertEqual(rc, 0, out)
        self.assertIn("dry run", out)
        self.assertIsNone(self.tip("rc"))

    def test_moves_and_reports(self):
        self.assertEqual(self.main("rc", "v1.1.0")[0], 0)
        rc, out = self.main("stable")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.tip("stable"), self.c[3])

    def test_a_refusal_is_1(self):
        rc, out = self.main("rc", self.side)
        self.assertEqual(rc, 1)
        self.assertIn("refused", out)

    def test_ref_and_rollback_together_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as cm, redirect_stderr(io.StringIO()):
            promote.main(["--root", str(self.work), "rc", "v1.1.0", "--rollback", "v1.0.0"])
        self.assertEqual(cm.exception.code, 2)

    def test_the_repo_comes_from_a_github_remote(self):
        _git(self.work, "remote", "add", "gh", "https://github.com/owner/name.git")
        self.assertEqual(promote._repo_from_remote(self.work, "gh"), "owner/name")
        # An scp-style remote, its user name kept apart so it reads as no address.
        _git(self.work, "remote", "add", "ssh", "git" + "@" + "github.com:owner/name.git")
        self.assertEqual(promote._repo_from_remote(self.work, "ssh"), "owner/name")


class Checks(unittest.TestCase):
    def test_neutral_and_skipped_are_green(self):
        promote.require_green([("a", "completed", "neutral"), ("b", "completed", "skipped"),
                               ("c", "completed", "success")], "0" * 40)

    def test_each_bad_conclusion_is_red(self):
        for c in ("failure", "cancelled", "timed_out", "action_required", "stale", "startup_failure"):
            with self.subTest(conclusion=c), self.assertRaises(promote.Refused):
                promote.require_green([("a", "completed", c)], "0" * 40)


if __name__ == "__main__":
    unittest.main()
