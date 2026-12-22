#!/usr/bin/env python3
"""Tests for the unpublished wiki folders: designs/ and internals/ stay in
the repo, never reach the published wiki, and stay out of the user sidebar.

Two scripts carry the rule, both in the wiki plugin:

  - check-wiki.py accepts an internals/ folder (rule a) and refuses a
    user-facing sidebar that links into an unpublished folder (rule j).
  - wiki_publish_transform.py drops those folders from the publish tree and
    points published links into them at the file's source in the repo.

Both read the list from wiki/wiki.json (wiki_config.py) and take
`--unpublished` as an override. With neither, nothing is unpublished, because
wiki-init scaffolds designs/ as a published section.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
UNPUBLISHED = ("designs", "internals")


def _load(mod_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(mod_name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


cw = _load("check_wiki_unpublished_under_test", "../src/wiki/scripts/check-wiki.py")
wpt = _load("wiki_publish_transform_under_test", "../src/wiki/scripts/wiki_publish_transform.py")


class CheckWikiInternalsArea(unittest.TestCase):
    """The Internals home is a known folder (rule a), and with the opt-in
    list a user-facing sidebar may not link into the unpublished folders
    (rule j). The design and Internals sidebars list their own pages."""

    def _wiki(self, tmp: str, root_sidebar: str) -> Path:
        root = Path(tmp) / "wiki"
        (root / "designs").mkdir(parents=True)
        (root / "internals").mkdir()
        (root / "explanation").mkdir()
        (root / "Home.md").write_text("# Home\n")
        (root / "_Sidebar.md").write_text(root_sidebar)
        (root / "explanation" / "Why.md").write_text("# Why\n\nProse.\n")
        (root / "designs" / "a-design.md").write_text("# A design\n\nProse.\n")
        (root / "designs" / "_Sidebar.md").write_text("[A design](a-design)\n")
        (root / "internals" / "Internals.md").write_text(
            "<!-- mode: index -->\n# Internals\n\n[A design](a-design)\n")
        (root / "internals" / "_Sidebar.md").write_text("[Internals](Internals)\n")
        return root

    def _hard(self, root: Path, unpublished=UNPUBLISHED) -> list:
        return [i for i in cw.collect_issues(root, unpublished) if i.severity == "hard"]

    def test_internals_folder_and_hidden_sidebars_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Home](Home)\n[Why](Why)\n")
            self.assertEqual(self._hard(root), [])

    def test_root_sidebar_linking_a_design_fires_rule_j(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n[A design](a-design)\n")
            hard = self._hard(root)
            self.assertEqual([i.rule for i in hard], ["j"])
            self.assertIn("a-design", hard[0].message)

    def test_section_sidebar_linking_internals_fires_rule_j(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n")
            (root / "explanation" / "_Sidebar.md").write_text("[Internals](Internals)\n")
            self.assertEqual([i.rule for i in self._hard(root)], ["j"])

    def test_without_the_list_a_design_in_the_root_sidebar_is_fine(self):
        # The plugin default: other repos publish designs/ as wiki-init made it.
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n[A design](a-design)\n")
            self.assertEqual(self._hard(root, ()), [])
            self.assertEqual([i for i in cw.collect_issues(root) if i.severity == "hard"], [])

    def test_a_folder_outside_the_list_still_fails_rule_a(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n[Stray](Stray)\n")
            (root / "misc").mkdir()
            (root / "misc" / "Stray.md").write_text("# Stray\n")
            self.assertIn("a", [i.rule for i in self._hard(root)])

    def test_cli_flag_reaches_rule_j(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n[A design](a-design)\n")
            argv = sys.argv
            err = io.StringIO()
            try:
                sys.argv = ["check-wiki.py", "--strict", "--no-readme", "--root", str(root),
                            "--unpublished", "designs,internals"]
                with contextlib.redirect_stderr(err):
                    rc_on = cw.main()
                sys.argv = ["check-wiki.py", "--strict", "--no-readme", "--root", str(root)]
                with contextlib.redirect_stderr(io.StringIO()):
                    rc_off = cw.main()
            finally:
                sys.argv = argv
            self.assertEqual(rc_on, 1)
            self.assertIn("unpublished folder", err.getvalue())
            self.assertEqual(rc_off, 0)


    def _config(self, root: Path, folders: dict) -> None:
        (root / "wiki.json").write_text(json.dumps({"folders": folders}))

    def test_the_config_reaches_rule_j_and_the_flag_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n[A design](a-design)\n")
            self.assertEqual(self._hard(root, None), [])
            self._config(root, {"explanation": "user", "designs": "unpublished",
                                "internals": "unpublished"})
            self.assertEqual([i.rule for i in self._hard(root, None)], ["j"])
            self.assertEqual(self._hard(root, ()), [])

    def test_a_declared_folder_passes_and_its_mode_is_the_page_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n[Setup](Setup)\n")
            (root / "contributing").mkdir()
            (root / "contributing" / "Setup.md").write_text("# Setup\n\nProse.\n")
            rest = {"explanation": "user", "designs": "user", "internals": "unpublished"}
            self.assertEqual([i.rule for i in self._hard(root, None)], ["a"])
            self._config(root, {**rest, "contributing": "contributor"})
            self.assertEqual(self._hard(root, None), [])
            self._config(root, {**rest, "contributing": {"audience": "contributor",
                                                         "mode": "how-to"}})
            self.assertIn("b", [i.rule for i in self._hard(root, None)])

    def test_a_usual_folder_the_config_leaves_out_fails_rule_a(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n")
            self._config(root, {"explanation": "user", "designs": "user"})
            self.assertEqual([i.rule for i in self._hard(root, None)], ["a"])

    def test_an_unusable_config_stops_the_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._wiki(tmp, "[Why](Why)\n")
            self._config(root, {"designs": "secret"})
            r = subprocess.run([sys.executable, cw.__file__, "--root", str(root)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("audience 'secret'", r.stderr)


class PublishTransformUnpublishedFolders(unittest.TestCase):
    """With the list, designs/ and internals/ never reach the published
    wiki, and a published link into them points at the repo source."""

    BLOB = "https://github.com/alexherrero/crickets/blob/main/wiki/"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        files = {
            "Home.md": "# Home\n\nSee [the build design](crickets-build#generator).\n",
            "_Sidebar.md": "[Home](Home)\n",
            "reference/Known-Issues.md": (
                "# Known issues\n\n[review](../designs/crickets-review) and "
                "[CI gates](CI-Gates.md) and [Install](Install)\n\n"
                "![flow](../designs/diagrams/flow.svg)\n\n"
                "```\n[fenced](crickets-review)\n```\n"),
            "reference/Install.md": "# Install\n",
            "designs/crickets-build.md": "---\ntitle: x\n---\n# Build\n",
            "designs/crickets-review.md": "# Review\n",
            "designs/_Sidebar.md": "[Review](crickets-review)\n",
            "designs/diagrams/flow.svg": "<svg/>",
            "internals/Internals.md": "# Internals\n",
            "internals/CI-Gates.md": "# CI gates\n",
        }
        for rel, body in files.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(body, encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, *extra: str):
        with contextlib.redirect_stdout(io.StringIO()):
            rc = wpt.main([str(self.root), "--repo", "alexherrero/crickets", *extra])
        self.assertEqual(rc, 0)

    def _published(self) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix()
                      for p in self.root.rglob("*") if p.is_file())

    def test_no_design_or_internals_page_is_published(self):
        self._run("--unpublished", "designs,internals")
        self.assertFalse((self.root / "designs").exists())
        self.assertFalse((self.root / "internals").exists())
        self.assertEqual(self._published(), ["Home.md", "_Sidebar.md",
                                             "reference/Install.md",
                                             "reference/Known-Issues.md"])

    def test_links_into_unpublished_pages_point_at_the_source(self):
        self._run("--unpublished", "designs,internals")
        home = (self.root / "Home.md").read_text()
        self.assertIn(f"]({self.BLOB}designs/crickets-build.md#generator)", home)
        issues = (self.root / "reference/Known-Issues.md").read_text()
        self.assertIn(f"[review]({self.BLOB}designs/crickets-review.md)", issues)
        self.assertIn(f"[CI gates]({self.BLOB}internals/CI-Gates.md)", issues)
        self.assertIn("![flow](https://raw.githubusercontent.com/alexherrero/crickets/main/"
                      "wiki/designs/diagrams/flow.svg)", issues)
        self.assertIn("[Install](Install)", issues)          # published page: untouched
        self.assertIn("[fenced](crickets-review)", issues)   # fenced: untouched

    def test_running_twice_changes_nothing_more(self):
        self._run("--unpublished", "designs,internals")
        before = {p: p.read_text() for p in self.root.rglob("*.md")}
        self._run("--unpublished", "designs,internals")
        self.assertEqual({p: p.read_text() for p in self.root.rglob("*.md")}, before)

    def test_a_link_to_a_sidebar_is_not_pointed_at_a_hidden_folder(self):
        # Every folder has its own _Sidebar.md; the hidden folders' copies
        # must not capture a published page's link to the published one.
        (self.root / "Home.md").write_text(
            "# Home\n\nEdit [the sidebar](_Sidebar.md) when adding a page.\n")
        (self.root / "internals" / "_Sidebar.md").write_text("[Internals](Internals)\n")
        self._run("--unpublished", "designs,internals")
        self.assertIn("[the sidebar](_Sidebar.md)", (self.root / "Home.md").read_text())

    def _config(self, text: str) -> None:
        (self.root / "wiki.json").write_text(text)

    def test_the_config_gives_the_same_wiki_as_the_flag_and_is_not_published(self):
        self._config(json.dumps({"folders": {
            "reference": "user", "designs": "unpublished", "internals": "unpublished"}}))
        self._run()
        self.assertEqual(self._published(), ["Home.md", "_Sidebar.md",
                                             "reference/Install.md",
                                             "reference/Known-Issues.md"])
        self.assertIn(f"]({self.BLOB}designs/crickets-build.md#generator)",
                      (self.root / "Home.md").read_text())
        before = {p: p.read_text() for p in self.root.rglob("*.md")}
        self._run()
        self.assertEqual({p: p.read_text() for p in self.root.rglob("*.md")}, before)

    def test_the_flag_wins_over_the_config(self):
        self._config('{"folders": {"designs": "unpublished", "internals": "user"}}')
        self._run("--unpublished", "internals")
        self.assertTrue((self.root / "designs").is_dir())
        self.assertFalse((self.root / "internals").exists())

    def test_an_unusable_config_or_folder_name_changes_nothing(self):
        def tree():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        for conf, extra in (("{not json", []), ('{"folders": {"..": "unpublished"}}', []),
                            ('{"folders": {"designs": "hidden"}}', []),
                            ('{"folders": {"designs": "user"}}', ["--unpublished", "../x"])):
            with self.subTest(conf=conf, extra=extra):
                self._config(conf)
                before = tree()
                with contextlib.redirect_stderr(io.StringIO()):
                    rc = wpt.main([str(self.root), "--repo", "a/b", *extra])
                self.assertEqual(rc, 2)
                self.assertEqual(tree(), before)

    def test_without_the_list_everything_is_published(self):
        # The plugin default, for repos whose designs are a published section.
        self._run()
        self.assertIn("designs/crickets-review.md", self._published())
        self.assertIn("internals/CI-Gates.md", self._published())
        home = (self.root / "Home.md").read_text()
        self.assertIn("](crickets-build#generator)", home)


if __name__ == "__main__":
    unittest.main()
