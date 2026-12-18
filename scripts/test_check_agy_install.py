#!/usr/bin/env python3
"""Tests for check_agy_install.py (crickets task 108 step 4): a stub `agy`
answers `plugin list --json` and `plugin validate` from files the test writes,
so each kind of problem the real agy reports can be staged. The CI job
`antigravity-install` runs the same script against the real agy.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("check_agy_install_under_test", HERE / "check_agy_install.py")
cai = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cai)

SKILL = "---\nname: {n}\ndescription: does {n}\n---\nbody\n"


@unittest.skipIf(os.name == "nt", "stub agy is a POSIX script")
class CheckAgyInstall(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.home = self.root / "home"
        self.dist = self.root / "dist"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for p in (mock.patch.object(Path, "home", return_value=self.home),
                  mock.patch.dict(os.environ, {"PATH": f"{self.bin}:/usr/bin:/bin"})):
            p.start()
            self.addCleanup(p.stop)
        (self.dist).mkdir()
        (self.dist / "default-set.json").write_text(json.dumps({"plugins": ["alpha", "beta"]}))
        for name, skills in (("alpha", ["one", "two"]), ("beta", [])):
            d = self.dist / "antigravity" / "plugins" / name
            d.mkdir(parents=True)
            (d / "plugin.json").write_text(json.dumps({"name": name, "version": "1.0.0"}))
            for s in skills:
                (d / "skills" / s).mkdir(parents=True)
                (d / "skills" / s / "SKILL.md").write_text(SKILL.format(n=s))
        # "Installed": agy's copies, as `agy plugin install` makes them.
        shutil.copytree(self.dist / "antigravity" / "plugins", self.home / ".gemini" / "config" / "plugins")
        self.listing = [
            {"name": "alpha", "enabled": True, "version": "1.0.0", "skills": ["one", "two"],
             "path": str(self.home / ".gemini/config/plugins/alpha")},
            {"name": "beta", "enabled": True, "version": "1.0.0",
             "path": str(self.home / ".gemini/config/plugins/beta")},
        ]
        self.invalid = set()

    def stub(self):
        (self.root / "list.json").write_text(json.dumps(self.listing))
        fails = " ".join(f"*/{n}) echo '  ✗ {n} is broken'; exit 1 ;;" for n in sorted(self.invalid))
        agy = self.bin / "agy"
        agy.write_text(
            "#!/bin/sh\n"
            f'if [ "$2" = list ]; then cat "{self.root / "list.json"}"; exit 0; fi\n'
            f'if [ "$2" = validate ]; then case "$3" in {fails} *) exit 0 ;; esac; fi\n'
            "exit 3\n")
        agy.chmod(0o755)

    def run_main(self, *extra):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cai.main(["--dist", str(self.dist), *extra])
        return rc, out.getvalue(), err.getvalue()

    def test_a_clean_install_passes(self):
        self.stub()
        rc, out, _ = self.run_main()
        self.assertEqual(rc, 0, out)
        self.assertIn("loads clean", out)

    def test_a_skipped_skill_is_named(self):
        self.listing[0]["skills"] = ["one"]
        self.stub()
        rc, out, _ = self.run_main()
        self.assertEqual(rc, 1)
        self.assertIn("FAIL alpha: agy loaded skills ['one']; skipped ['two']", out)

    def test_an_unreadable_manifest_is_named_twice(self):
        del self.listing[1]["version"]
        self.invalid.add("beta")
        (self.home / ".gemini/config/plugins/beta/plugin.json").write_text("{not json")
        self.stub()
        rc, out, _ = self.run_main()
        self.assertEqual(rc, 1)
        self.assertIn("FAIL beta: agy loaded version None", out)
        self.assertIn("FAIL beta: agy plugin validate exited 1: ✗ beta is broken", out)
        self.assertIn("FAIL beta/plugin.json: unreadable", out)

    def test_a_missing_or_disabled_plugin_is_named(self):
        self.listing[0]["enabled"] = False
        del self.listing[1]
        self.stub()
        _, out, _ = self.run_main()
        self.assertIn("FAIL alpha: agy lists it as not enabled", out)
        self.assertIn("FAIL beta: agy does not list it", out)

    def test_shape_only_needs_no_agy_and_still_fails_a_broken_copy(self):
        skill = self.home / ".gemini/config/plugins/alpha/skills/two/SKILL.md"
        skill.write_text("no frontmatter\n")
        (self.home / ".gemini/config/plugins/beta/plugin.json").write_text("{not json")
        rc, out, _ = self.run_main("--shape-only")
        self.assertEqual(rc, 1)
        self.assertIn("FAIL alpha/skills/two/SKILL.md: no readable frontmatter", out)
        self.assertIn("FAIL beta/plugin.json: unreadable", out)

    def test_no_agy_on_path_is_exit_2(self):
        rc, _, err = self.run_main()
        self.assertEqual(rc, 2)
        self.assertIn("agy is not on PATH", err)


if __name__ == "__main__":
    unittest.main()
