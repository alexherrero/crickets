#!/usr/bin/env python3
"""Tests for check-no-clone-path.py (agentm task 211): this repo is clean, and a
clone path planted in a shipped file fails the gate."""
from __future__ import annotations

import importlib.util
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_no_clone_path", ROOT / "scripts" / "check-no-clone-path.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)


def _run(*argv) -> "tuple[int, str]":
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = gate.main(list(argv))
    return rc, out.getvalue() + err.getvalue()


class ThisRepo(unittest.TestCase):
    def test_this_repo_is_clean(self):
        rc, out = _run()
        self.assertEqual(rc, 0, out)


class Planted(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        (self.root / "src" / "p" / "scripts").mkdir(parents=True)

    def plant(self, rel: str, line: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"x = 1\n{line}\n", encoding="utf-8")

    def test_each_form_fails(self):
        for line in ('root = Path.home() / "Antigravity" / "agentm"',
                     "AGENTM=~/Antigravity/crickets",
                     'os.path.join(home, "Antigravity", "agentm")',
                     "source=$HOME/.local/share/crickets-live/dist",
                     'cfg["source_clones"]["agentm"]',
                     'd.get("installer_source")',
                     "pack=$top/../crickets/src",
                     'candidate = root.parent / "crickets" / "src"'):
            with self.subTest(line=line):
                self.plant("src/p/scripts/x.py", line)
                rc, out = _run("--root", str(self.root))
                self.assertEqual(rc, 1, out)
                self.assertIn("src/p/scripts/x.py:2", out)

    def test_the_installer_is_scanned(self):
        self.plant("bootstrap.sh", "cd ~/Antigravity/crickets")
        self.assertEqual(_run("--root", str(self.root))[0], 1)

    def test_the_files_every_session_loads_are_scanned(self):
        for rel in ("CLAUDE.md", "AGENTS.md"):
            with self.subTest(rel=rel), tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / rel).write_text("@~/Antigravity/agentm/AGENTS.md\n", encoding="utf-8")
                rc, out = _run("--root", tmp)
                self.assertEqual(rc, 1, out)
                self.assertIn(f"{rel}:1", out)

    def test_a_marked_line_is_allowed(self):
        self.plant("src/p/scripts/x.py",
                   'refused = "Antigravity/agentm"  # clone-path-ok: the refusal names it')
        rc, out = _run("--root", str(self.root))
        self.assertEqual(rc, 0, out)
        rc, out = _run("--root", str(self.root), "--inventory")
        self.assertIn("(allowed)", out)

    def test_out_of_scope_files_are_not_scanned(self):
        for rel in ("scripts/dev_tool.py", "wiki/page.md", "CHANGELOG.md", "src/p/group.yaml"):
            with self.subTest(rel=rel):
                self.plant(rel, "~/Antigravity/agentm")
        self.assertEqual(_run("--root", str(self.root))[0], 0)

    def test_an_unrelated_antigravity_path_is_not_a_hit(self):
        self.plant("src/p/scripts/x.py", 'plugins = Path.home() / ".gemini" / "antigravity"')
        self.assertEqual(_run("--root", str(self.root))[0], 0)


if __name__ == "__main__":
    unittest.main()
