#!/usr/bin/env python3
"""Tests for check-old-loop-names.py and the two pointer commands: this repo is
clean, an old name planted anywhere but the allowed places fails the gate, and
each pointer sends its arguments on to the new command."""
from __future__ import annotations

import importlib.util
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_old_loop_names", ROOT / "scripts" / "check-old-loop-names.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

# Built from parts, so the gate passes over this file.
BUILD, CREATE = (f"{verb}-it" for verb in ("build", "create"))
NEW = {BUILD: "developer-workflow", CREATE: "creative-workflow"}
_PLUGIN = "plugins/development-lifecycle"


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

    def plant(self, rel: str, text: str) -> "tuple[int, str]":
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        try:
            return _run("--root", str(self.root))
        finally:
            path.unlink()

    def test_it_fails_outside_the_allowed_places(self):
        for rel, line in (("wiki/reference/Page.md", f"run `/{BUILD}`"),
                          ("scripts/tool.py", f"def test_{CREATE.replace('-', '_')}_runs():"),
                          ("wiki/designs/a.md", f"the {BUILD.upper()} loop\n## Amendment log"),
                          ("wiki/reference/Log.md", f"## Amendment log\n{BUILD}"),
                          ("src/p/group.yaml", f"description: use /{CREATE}"),
                          (f"dist/claude-code/{_PLUGIN}/commands/work.md", f"follow /{BUILD}"),
                          (f"dist/antigravity/{_PLUGIN}/skills/work/SKILL.md", f"follow /{BUILD}"),
                          (f"dist/claude-code/plugins/other/commands/{BUILD}.md", f"/{BUILD}")):
            with self.subTest(rel=rel):
                rc, out = self.plant(rel, f"x\n{line}\n")
                self.assertEqual(rc, 1, out)
                self.assertIn(f"{rel}:", out)

    def test_a_file_name_fails(self):
        rel = f"scripts/test_{BUILD.replace('-', '_')}_wiring.py"
        rc, out = self.plant(rel, "x = 1\n")
        self.assertEqual(rc, 1, out)
        self.assertIn(f"{rel}:0", out)

    def test_each_allowed_place_passes(self):
        allowed = [("CHANGELOG.md", f"/{BUILD} is renamed"),
                   ("wiki/designs/a.md", f"body\n## Amendment log\n/{BUILD} was renamed"),
                   ("src/p/group.yaml", f"  # 1.0.0 = /{CREATE} ran"),
                   *((rel, f"/{BUILD}") for rel in sorted(gate.POINTERS))]
        for rel, text in allowed:
            with self.subTest(rel=rel):
                rc, out = self.plant(rel, f"{text}\n")
                self.assertEqual(rc, 0, out)

    def test_the_log_allowance_ends_at_the_next_section(self):
        text = f"body\n## Amendment log\n### An entry\n/{BUILD} was renamed\n## Later\nrun /{BUILD}\n"
        rc, out = self.plant("wiki/designs/a.md", text)
        self.assertEqual(rc, 1, out)
        self.assertIn("wiki/designs/a.md:6:", out)
        self.assertNotIn("wiki/designs/a.md:4:", out)

    def test_words_that_only_look_alike_are_not_hits(self):
        rc, out = self.plant("wiki/page.md", "Build it, then auto-create items; rebuild-it.\n")
        self.assertEqual(rc, 0, out)


class Pointers(unittest.TestCase):
    def test_each_pointer_names_the_new_command_and_passes_the_arguments_on(self):
        for old, new in NEW.items():
            copies = {
                f"src/development-lifecycle/commands/{old}.md": ("$ARGUMENTS", f"]({new}.md)"),
                f"dist/claude-code/{_PLUGIN}/commands/{old}.md": ("$ARGUMENTS", f"]({new}.md)"),
                f"dist/antigravity/{_PLUGIN}/skills/{old}/SKILL.md":
                    (f"<what the user typed after /{old}>", f"](../{new}/SKILL.md)"),
            }
            for rel, (arguments, link) in copies.items():
                with self.subTest(rel=rel):
                    path = ROOT / rel
                    text = path.read_text(encoding="utf-8")
                    self.assertIn(f"`/{old}` is now `/{new}`.", text)
                    self.assertIn(f"Then run `/{new}` with the same arguments, unchanged: {arguments}", text)
                    self.assertIn(link, text)
                    self.assertTrue((path.parent / link[2:-1]).is_file(), link)


if __name__ == "__main__":
    unittest.main()
