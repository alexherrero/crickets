#!/usr/bin/env python3
"""mixed_version_test.py (agentm task 210): the mixed-version job passes on an
agentm release older than MIN_AGENTM only because the bridge refuses it, and
fails on a release fixture it cannot really test against.

Run: python3 scripts/test_mixed_version_test.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import mixed_version_test as mvt  # noqa: E402


@unittest.skipIf(os.name == "nt", "the installed layout is a symlink; CI runs this job on Linux")
class MixedVersionJob(unittest.TestCase):
    def run_job(self, version: str) -> subprocess.CompletedProcess:
        """The job against a fixture release: VERSION and a bare harness_memory.py,
        but none of agentm's real scripts."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            agentm = tmp / "agentm"
            (agentm / "scripts").mkdir(parents=True)
            (agentm / "scripts" / "harness_memory.py").write_text("", encoding="utf-8")
            (agentm / "VERSION").write_text(f"{version}\nfixture\n", encoding="utf-8")
            home = tmp / "home"
            home.mkdir()
            env = {k: v for k, v in os.environ.items() if k not in ("AGENTM_HOME", "AGENTM_SCRIPTS_DIR")}
            # The scratch HOME hides any agentm clone the suites would fall back to.
            env.update(HOME=str(home), USERPROFILE=str(home), PYTHONDONTWRITEBYTECODE="1")
            return subprocess.run([sys.executable, str(SCRIPTS / "mixed_version_test.py"), "--agentm", str(agentm)],
                                  capture_output=True, text=True, env=env, timeout=600)

    def test_an_older_release_passes_because_the_bridge_refuses_it(self) -> None:
        major, minor, _ = mvt._agentm_home()._key(mvt._agentm_home().MIN_AGENTM)
        r = self.run_job(f"{major}.{max(minor - 1, 0)}.0" if minor else f"{major - 1}.0.0")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("the bridge refuses it and names the minimum", r.stdout)

    def test_a_release_with_nothing_to_test_against_fails(self) -> None:
        r = self.run_job(mvt._agentm_home().MIN_AGENTM)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL  none of them skipped for want of agentm", r.stdout)

    def test_a_release_with_no_version_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "scripts").mkdir()
            r = subprocess.run([sys.executable, str(SCRIPTS / "mixed_version_test.py"), "--agentm", tmp],
                               capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL  the release has a VERSION file", r.stdout)


if __name__ == "__main__":
    unittest.main()
