#!/usr/bin/env python3
"""Tests for wiki-restructure.py: what a list of moves changes, what it refuses,
and that nothing is written before the preview's code comes back."""
import contextlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent / "src" / "wiki" / "scripts"
_spec = importlib.util.spec_from_file_location("wiki_restructure", _SCRIPTS / "wiki-restructure.py")
wr = importlib.util.module_from_spec(_spec)
sys.modules["wiki_restructure"] = wr
_spec.loader.exec_module(wr)

REPO = "https://github.com/you/tool"
OTHER = "https://github.com/them/tool"
NOTE = "> [!NOTE]\n> **Goal:** do it. **Prereqs:** none.\n\n"
HOWTO = "# {0}\n\n" + NOTE + "## Steps\n\n1. **Go.** See [Flags](Flags).\n"

PAGES = {
    "README.md": (f"# Tool\n\n[Install]({REPO}/wiki/Install), [migrate]({REPO}/wiki/Migrate#undo), "
                  f"[file](wiki/how-to/Migrate.md), [license](LICENSE).\n"),
    "LICENSE": "text\n",
    "check.sh": "# see wiki/how-to/Migrate.md\n",
    "wiki/Home.md": "# Tool\n\nStart with [Install](Install).\n",
    "wiki/_Sidebar.md": ("**[Home](Home)**\n\n### [How-to](How-To)\n- [Install it](Install)\n- [Migrate it](Migrate)\n"
                         "### [Reference](Reference)\n- [Flags](Flags)\n### [Explanation](Explanation)\n- [Why](Why)\n"),
    "wiki/how-to/_Sidebar.md": ("**[Home](Home)**\n\n### [How-to](How-To)\n- [Install it](Install)\n"
                                "- [Migrate it](Migrate)\n### [Reference](Reference)\n"),
    "wiki/how-to/How-To.md": ("<!-- mode: index -->\n# Guides\n\n## Start\n\n| Page | What it does |\n|---|---|\n"
                              "| [Install](Install) | Put it on. |\n\n## Upgrades\n\n| Page | What it does |\n|---|---|\n"
                              "| [Migrate](Migrate) | Bring an old `a\\|b` along, see [the flags](../reference/Flags.md). |\n\n"
                              "## See also\n\n[Reference](Reference)\n"),
    "wiki/how-to/Install.md": HOWTO.format("Install") + "\n![shot](pic.png)\n",
    "wiki/how-to/Migrate.md": HOWTO.format("Migrate") + "\nAfter [Install](Install.md), ![shot](pic.png).\n",
    "wiki/how-to/pic.png": "png\n",
    "wiki/reference/_Sidebar.md": "### [Reference](Reference)\n- [Flags](Flags)\n",
    "wiki/reference/Reference.md": ("<!-- mode: index -->\n# Reference\n\nLook it up.\n\n- **[Flags](Flags)** — every flag.\n"
                                    "\n## See also\n\n[Guides](How-To)\n"),
    "wiki/reference/Flags.md": ("# Flags\n\n## ⚡ Quick Reference\n\n| Flag | What |\n|---|---|\n| `-a` | [migrates](Migrate) |\n"),
    "wiki/explanation/_Sidebar.md": "### [Explanation](Explanation)\n- [Why](Why)\n",
    "wiki/explanation/Explanation.md": "<!-- mode: index -->\n# Explanation\n\n- [Why](Why): the reason.\n",
    "wiki/explanation/Why.md": (
        "# Why\n\n[a](Migrate#undo) [[b|Migrate]] [[Migrate]] [c](../how-to/Migrate.md) <a href=\"Migrate\">d</a> [e][ref]\n"
        "`[f](Migrate)` `wiki/how-to/Migrate.md`\n\n"
        f"[g]({REPO}/blob/main/wiki/how-to/Migrate.md) [h]({REPO}/blob/v1.0/wiki/how-to/Migrate.md) "
        f"[i]({OTHER}/blob/main/wiki/how-to/Migrate.md) [j](https://them.dev/wiki/how-to/Migrate.md)\n\n"
        "```\n[k](Migrate) wiki/how-to/Migrate.md\n```\n\n[ref]: Migrate\n"),
    "wiki/internals/_Sidebar.md": "**[Home](Home)**\n\n### [Internals](Internals)\n- [Gates](Gates)\n",
    "wiki/internals/Internals.md": ("<!-- mode: index -->\n# Internals\n\nFor maintainers.\n\n- [Gates](Gates.md)\n"),
    "wiki/internals/Gates.md": "# Gates\n\nText, and [Migrate](Migrate).\n",
}
CONFIG = {"folders": {"how-to": "user", "reference": "user", "explanation": "user", "internals": "unpublished"}}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "repo"
        for name, text in PAGES.items():
            self.write(name, text)
        self.config(CONFIG)
        for cmd in (["init", "-q"], ["remote", "add", "origin", "https://github.com/you/tool.git"], ["add", "-A"]):
            subprocess.run(["git", "-C", str(self.root), *cmd], check=True, capture_output=True)
        self.list = self.root.parent / "moves.json"

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def config(self, data):
        self.write("wiki/wiki.json", json.dumps(data))

    def read(self, name):
        return (self.root / name).read_bytes().decode("utf-8")

    def files(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and ".git" not in p.relative_to(self.root).parts}

    def run_it(self, moves, *extra):
        if moves is not None:
            self.list.write_text(moves if isinstance(moves, str) else json.dumps(
                [dict(zip(("from", "to", "group"), m)) for m in moves]), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = wr.main([str(self.list), "--repo-root", str(self.root), *extra])
        return rc, out.getvalue()

    def move(self, *moves):
        """Preview, then apply with the preview's code; returns the preview."""
        rc, preview = self.run_it(moves)
        self.assertEqual(rc, 0, preview)
        rc, out = self.run_it(None, "--apply", preview.split("--apply ")[1].strip())
        self.assertEqual(rc, 0, out)
        return preview


class TestApproval(Base):
    MOVE = ("how-to/Migrate.md", "internals/Migrate.md")

    def test_the_preview_writes_nothing_and_its_code_makes_the_change(self):
        before = self.files()
        rc, preview = self.run_it([self.MOVE])
        self.assertEqual((rc, self.files()), (0, before))
        self.assertIn("rename wiki/how-to/Migrate.md => wiki/internals/Migrate.md", preview)
        self.assertIn("--- a/wiki/_Sidebar.md", preview)
        self.assertEqual(self.run_it(None, "--apply", "0" * 12)[0], 2)
        self.assertEqual(self.files(), before)
        self.assertEqual(self.run_it(None, "--apply", preview.split("--apply ")[1].strip())[0], 0)
        self.assertNotIn("wiki/how-to/Migrate.md", self.files())
        self.assertIn("doesn't exist", self.run_it([self.MOVE])[1])

    def test_a_code_is_refused_once_the_wiki_or_the_list_changes(self):
        for change in (lambda: self.write("wiki/reference/Flags.md", PAGES["wiki/reference/Flags.md"] + "\n[m](Migrate)\n"),
                       lambda: self.run_it([(*self.MOVE, "Old")])):
            code = self.run_it([self.MOVE])[1].split("--apply ")[1].strip()
            change()
            before = self.files()
            rc, out = self.run_it(None, "--apply", code)
            self.assertEqual((rc, self.files()), (2, before), out)

    def test_a_list_that_cannot_be_used_is_refused(self):
        self.write("wiki/how-to/README.md", "x\n")
        for moves, why in (
                ("{", "JSON"), ("[]", "at least one"), ('[{"from": "how-to/Install.md"}]', "needs"),
                ('[{"from": "how-to/Install.md", "to": "how-to/B.md", "why": "x"}]', "needs"),
                ([("how-to/Nope.md", "how-to/B.md")], "doesn't exist"),
                ([("how-to/Install.md", "how-to/Migrate.md")], "already taken"),
                ([("how-to/Install.md", "how-to/B.md"), ("how-to/Migrate.md", "how-to/B.md")], "already taken"),
                ([("how-to/Install.md", "how-to/B.md"), ("how-to/Install.md", "how-to/C.md")], "listed twice"),
                ([("how-to/Install.md", "elsewhere/B.md")], "folders"),
                ([("how-to/Install.md", "../B.md")], "isn't a page"),
                ([("how-to/Install.md", "how-to/../../B.md")], "isn't a page"),
                ([("Home.md", "how-to/B.md")], "isn't a page"),
                ([("how-to/How-To.md", "how-to/B.md")], "front page"),
                ([("how-to/README.md", "how-to/B.md")], "front page"),
                ([("how-to/Install.md", "reference/flags.md")], "same name"),
                ([("how-to/Install.md", "how-to/B.md", "Start")], "take out `group`")):
            with self.subTest(moves=moves):
                before = self.files()
                rc, out = self.run_it(moves)
                self.assertEqual((rc, self.files()), (2, before), out)
                self.assertIn(why, out)

    def test_a_problem_that_only_changes_its_name_does_not_stop_a_move(self):
        for name in ("wiki/_Sidebar.md", "wiki/how-to/_Sidebar.md"):  # in no sidebar, before or after
            self.write(name, PAGES[name].replace("- [Migrate it](Migrate)\n", ""))
        self.move(("how-to/Migrate.md", "how-to/Upgrade.md"))
        self.config({"folders": {**CONFIG["folders"], "architecture": "user"}})
        self.write("docs/a.png", "png\n")
        self.write("wiki/architecture/_Sidebar.md", "### Architecture\n")
        self.write("wiki/explanation/Why.md", "# Why\n\n![d](../../docs/a.png)\n")
        self.move(("explanation/Why.md", "architecture/core/Why.md"))
        self.assertIn("](../../../docs/a.png)", self.read("wiki/architecture/core/Why.md"))

    def test_a_missing_image_is_still_found(self):
        self.write("wiki/how-to/Install.md", PAGES["wiki/how-to/Install.md"].replace("pic.png", "Migrate/../pic.png"))
        root = wr.Wiki(self.root, REPO, wr.read_pages(self.root))
        self.assertEqual(sum(root.dead().values()), 0)
        root.pages["wiki/how-to/Install.md"] += "![x](gone.png)\n"
        self.assertEqual(list(root.dead()), [("wiki/how-to/Install.md", "gone.png")])

    def test_a_change_that_breaks_the_wiki_gets_no_code(self):
        self.write("wiki/_Sidebar.md", PAGES["wiki/_Sidebar.md"] + "\nNew here? Read [this](Migrate).\n")
        rc, out = self.run_it([self.MOVE])
        self.assertEqual(rc, 1, out)
        self.assertIn("unpublished", out)
        self.assertNotIn("--apply", out)

    def test_what_was_already_broken_does_not_stop_a_move(self):
        self.write("wiki/internals/Gates.md", "# Gates\n\n[gone](Nowhere) [lost](../x/Y.md)\n")
        self.move(self.MOVE)


class TestLinks(Base):
    def test_a_rename_reaches_every_kind_of_link(self):
        self.move(("how-to/Migrate.md", "how-to/Upgrade.md"))
        self.assertEqual(self.read("wiki/explanation/Why.md"), (
            "# Why\n\n[a](Upgrade#undo) [[b|Upgrade]] [[Migrate|Upgrade]] [c](../how-to/Upgrade.md) <a href=\"Upgrade\">d</a> [e][ref]\n"
            "`[f](Migrate)` `wiki/how-to/Upgrade.md`\n\n"
            f"[g]({REPO}/blob/main/wiki/how-to/Upgrade.md) [h]({REPO}/blob/v1.0/wiki/how-to/Migrate.md) "
            f"[i]({OTHER}/blob/main/wiki/how-to/Migrate.md) [j](https://them.dev/wiki/how-to/Migrate.md)\n\n"
            "```\n[k](Migrate) wiki/how-to/Upgrade.md\n```\n\n[ref]: Upgrade\n"))
        self.assertEqual(self.read("README.md"),
                         f"# Tool\n\n[Install]({REPO}/wiki/Install), [migrate]({REPO}/wiki/Upgrade#undo), "
                         "[file](wiki/how-to/Upgrade.md), [license](LICENSE).\n")

    def test_the_links_inside_a_moved_page_still_work(self):
        self.move(("how-to/Migrate.md", "internals/Migrate.md"))
        self.assertIn("After [Install](../how-to/Install.md), ![shot](../how-to/pic.png).",
                      self.read("wiki/internals/Migrate.md"))

    def test_a_page_that_leaves_the_published_wiki(self):
        preview = self.move(("how-to/Migrate.md", "internals/Migrate.md"))
        self.assertIn(f"[migrate]({REPO}/blob/HEAD/wiki/internals/Migrate.md#undo)", self.read("README.md"))
        judge = preview.split("Decide whether each link stays:\n")[1].split("\n\n")[0]
        self.assertIn("wiki/reference/Flags.md:7: Migrate", judge)
        self.assertIn("README.md:3:", judge)
        self.assertNotIn("internals/Gates.md", judge)
        self.assertIn("  check.sh: line 1", preview)
        self.assertEqual(self.read("check.sh"), PAGES["check.sh"])

    def test_a_link_that_wraps_and_an_address_by_itself(self):
        self.write("wiki/internals/Gates.md", "# Gates\n\nSee the [migration\nguide](Migrate).\n")
        self.write("README.md", f"# Tool\n\nUpgrading? <{REPO}/wiki/Migrate> or {REPO}/wiki/Migrate#undo.\n"
                   "`not\nthis [one](wiki/x/../how-to/Migrate.md)`\n")
        self.move(("how-to/Migrate.md", "how-to/Upgrade.md"))
        self.assertEqual(self.read("wiki/internals/Gates.md"),
                         "# Gates\n\nSee the [migration\nguide](Upgrade).\n")
        self.assertEqual(self.read("README.md"),
                         f"# Tool\n\nUpgrading? <{REPO}/wiki/Upgrade> or {REPO}/wiki/Upgrade#undo.\n"
                         "`not\nthis [one](wiki/x/../how-to/Migrate.md)`\n")

    def test_names_that_swap_places_are_not_followed_twice(self):
        self.write("wiki/how-to/Migrate.md", "<!-- mode: how-to -->\n" + PAGES["wiki/how-to/Migrate.md"])
        self.move(("how-to/Install.md", "internals/Old.md"), ("how-to/Migrate.md", "reference/Install.md"))
        self.assertIn("[migrates](Install)", self.read("wiki/reference/Flags.md"))
        self.assertIn("After [Install](../internals/Old.md)", self.read("wiki/reference/Install.md"))

    def test_home_is_rebuilt_when_it_comes_from_the_readme(self):
        self.config({**CONFIG, "home_from_readme": REPO})
        self.move(("how-to/Migrate.md", "how-to/Upgrade.md"))
        self.assertIn("[migrate](Upgrade#undo)", self.read("wiki/Home.md"))


class TestLists(Base):
    def test_a_rename_in_place_keeps_its_place(self):
        self.move(("how-to/Install.md", "how-to/Set-Up.md"))
        for name in ("wiki/_Sidebar.md", "wiki/how-to/_Sidebar.md", "wiki/how-to/How-To.md"):
            self.assertEqual(self.read(name), PAGES[name].replace("(Install)", "(Set-Up)"))

    def test_a_page_moving_out_of_sight_is_listed_only_there(self):
        self.move(("how-to/Migrate.md", "internals/Migrate.md"))
        self.assertEqual(self.read("wiki/_Sidebar.md"), PAGES["wiki/_Sidebar.md"].replace("- [Migrate it](Migrate)\n", ""))
        self.assertEqual(self.read("wiki/how-to/_Sidebar.md"),
                         PAGES["wiki/how-to/_Sidebar.md"].replace("- [Migrate it](Migrate)\n", ""))
        self.assertEqual(self.read("wiki/how-to/How-To.md"),  # the emptied heading goes too
                         re.sub(r"## Upgrades\n.*?(?=## See)", "", PAGES["wiki/how-to/How-To.md"], flags=re.DOTALL))
        self.assertEqual(self.read("wiki/internals/_Sidebar.md"),
                         PAGES["wiki/internals/_Sidebar.md"] + "\n#### Guides\n- [Migrate it](Migrate)\n")
        self.assertEqual(self.read("wiki/internals/Internals.md"), PAGES["wiki/internals/Internals.md"] + (
            "\n## Guides\n\n| Page | What it covers |\n|---|---|\n"
            "| [Migrate](Migrate.md) | Bring an old `a\\|b` along, see [the flags](../reference/Flags.md). |\n"))

    def test_pages_in_one_group_share_a_heading(self):
        self.move(("how-to/Migrate.md", "internals/Migrate.md", "Old"), ("explanation/Why.md", "internals/Why.md", "old"))
        self.assertTrue(self.read("wiki/internals/_Sidebar.md").endswith("#### Old\n- [Migrate it](Migrate)\n- [Why](Why)\n"))
        self.assertTrue(self.read("wiki/internals/Internals.md").endswith("| [Why](Why.md) | The reason. |\n"))

    def test_a_page_joins_a_published_section_in_its_style(self):
        self.write("wiki/how-to/Migrate.md", "<!-- mode: how-to -->\n" + PAGES["wiki/how-to/Migrate.md"])
        self.move(("how-to/Migrate.md", "reference/Migrate.md"))
        self.assertIn("- [Flags](Flags)\n- [Migrate it](Migrate)\n### [Explanation]", self.read("wiki/_Sidebar.md"))
        self.assertEqual(self.read("wiki/reference/_Sidebar.md"), PAGES["wiki/reference/_Sidebar.md"] + "- [Migrate it](Migrate)\n")
        self.assertIn("- **[Flags](Flags)** — every flag.\n- **[Migrate](Migrate)** — Bring an old", self.read("wiki/reference/Reference.md"))

    def test_a_see_also_link_is_not_a_place_in_the_list(self):
        also = "\n## See also\n\n- [Migrate](Migrate)\n"
        for name in ("how-to/How-To", "reference/Reference"):
            self.write(f"wiki/{name}.md", PAGES[f"wiki/{name}.md"].partition("\n## See also")[0] + also)
        self.write("wiki/how-to/Migrate.md", "<!-- mode: how-to -->\n" + PAGES["wiki/how-to/Migrate.md"])
        self.move(("how-to/Migrate.md", "reference/Migrate.md"))
        listed, _, rest = self.read("wiki/reference/Reference.md").partition("\n## See also")
        self.assertIn("- **[Migrate](Migrate)** — Bring an old", listed)
        self.assertIn("- [Migrate](Migrate)\n", rest)
        listed, _, rest = self.read("wiki/how-to/How-To.md").partition("\n## See also")
        self.assertNotIn("Migrate", listed)
        self.assertIn("- [Migrate](Migrate)\n", rest)

    HINTED = "<!-- mode: how-to -->\n" + PAGES["wiki/how-to/Migrate.md"]

    def test_the_section_is_found_however_the_sidebar_names_it(self):
        self.write("wiki/how-to/Migrate.md", self.HINTED)
        start = self.files()
        plain = ("### \U0001f527 How-to\n- [Install](Install)\n- [Migrate it](Migrate)\n"
                 "### Reference\n- [Flags](Flags)\n### Explanation\n- [Why](Why)\n")
        scaffolded = ("### Tool Wiki\n\n- [How-to](How-To)\n- [Install](Install)\n- [Migrate it](Migrate)\n"
                      "- [Reference](Reference)\n\n### For contributors\n\n- [Explanation](Explanation)\n- [Why](Why)\n")
        for sidebar, after in ((plain, "- [Flags](Flags)\n"), (scaffolded, "- [Reference](Reference)\n")):
            with self.subTest(sidebar=sidebar[:12]):
                for name, data in start.items():
                    (self.root / name).write_bytes(data)
                (self.root / "wiki/reference/Migrate.md").unlink(missing_ok=True)
                self.write("wiki/_Sidebar.md", sidebar)
                self.move(("how-to/Migrate.md", "reference/Migrate.md"))
                moved = "- [Migrate it](Migrate)\n"
                self.assertEqual(self.read("wiki/_Sidebar.md"), sidebar.replace(moved, "").replace(after, after + moved))

    def test_a_section_emptied_and_refilled_by_one_list_keeps_its_place(self):
        self.write("wiki/_Sidebar.md", "### How-to\n- [Install](Install)\n- [Migrate it](Migrate)\n"
                   "### Reference\n- [Flags](Flags)\n### Explanation\n- [Why](Why)\n")
        self.write("wiki/reference/_Sidebar.md", "### Reference\n- [Flags](Flags)\n")
        self.write("wiki/reference/Reference.md", "<!-- mode: index -->\n# Reference\n\n## Look up\n\n"
                   "| Page | What |\n|---|---|\n| [Flags](Flags) | Every flag. |\n\n## See also\n\n[Guides](How-To)\n")
        self.write("wiki/how-to/Migrate.md", self.HINTED)
        self.move(("reference/Flags.md", "internals/Flags.md"), ("how-to/Migrate.md", "reference/Migrate.md", "Look up"))
        self.assertEqual(self.read("wiki/_Sidebar.md"), "### How-to\n- [Install](Install)\n"
                         "### Reference\n\n#### Look up\n- [Migrate it](Migrate)\n### Explanation\n- [Why](Why)\n")
        self.assertIn("## Look up\n\n| Page | What it covers |\n|---|---|\n| [Migrate](Migrate) | Bring an old",
                      self.read("wiki/reference/Reference.md"))
        self.assertNotIn("\0", "".join(data.decode("utf-8") for data in self.files().values()))

    def test_a_hidden_page_leaves_every_published_front_page(self):
        name = "wiki/explanation/Explanation.md"
        listed = PAGES[name] + "- [Migrate](Migrate): the upgrade.\n"
        self.write(name, listed)
        self.write("wiki/how-to/Migrate.md", self.HINTED)
        self.move(("how-to/Migrate.md", "reference/Migrate.md"))
        self.assertEqual(self.read(name), listed)
        self.move(("reference/Migrate.md", "internals/Migrate.md"))
        self.assertEqual(self.read(name), PAGES[name])

    def test_a_description_moves_with_its_entry(self):
        self.write("wiki/_Sidebar.md", PAGES["wiki/_Sidebar.md"].replace("(Migrate)", "(Migrate) — from v1"))
        self.write("wiki/how-to/How-To.md", PAGES["wiki/how-to/How-To.md"].replace("| [Migrate](Migrate) |", "| [Migrate](Migrate) (old) |"))
        self.write("wiki/how-to/Migrate.md", self.HINTED)
        self.move(("how-to/Migrate.md", "reference/Migrate.md"))
        self.assertIn("- [Migrate it](Migrate) — from v1\n", self.read("wiki/_Sidebar.md"))
        self.assertIn("- **[Migrate](Migrate)** — (old) Bring an old", self.read("wiki/reference/Reference.md"))

    def test_a_page_nobody_listed_gets_its_title(self):
        for name in ("wiki/_Sidebar.md", "wiki/how-to/_Sidebar.md"):
            self.write(name, PAGES[name].replace("- [Migrate it](Migrate)\n", ""))
        self.write("wiki/how-to/How-To.md", "# Guides\n\n[Install](Install)\n")
        self.write("wiki/how-to/Migrate.md", PAGES["wiki/how-to/Migrate.md"].replace("# Migrate", "# Move an old one", 1))
        self.write("wiki/internals/Gates.md", "# Gates\n\nText.\n")
        self.move(("how-to/Migrate.md", "internals/Migrate.md"))
        self.assertIn("- [Move an old one](Migrate)\n", self.read("wiki/internals/_Sidebar.md"))
        self.assertIn("| [Move an old one](Migrate.md) |  |\n", self.read("wiki/internals/Internals.md"))

    def test_a_component_folder_left_with_only_its_sidebar_goes(self):
        self.config({"folders": {**CONFIG["folders"], "architecture": "user"}})
        self.write("wiki/architecture/Architecture.md", "# Architecture\n\n- [Core](Core)\n")
        self.write("wiki/architecture/_Sidebar.md", "### [Architecture](Architecture)\n- [Core](Core)\n")
        self.write("wiki/architecture/core/_Sidebar.md", "### Core\n\n- [Core](Core)\n")
        self.write("wiki/architecture/core/Core.md", "<!-- mode: index -->\n# Core\n")
        self.move(("architecture/core/Core.md", "internals/Core.md"))
        self.assertFalse((self.root / "wiki/architecture/core").exists())
        self.assertEqual(self.read("wiki/architecture/_Sidebar.md"), "### [Architecture](Architecture)\n")

    def test_a_page_keeps_its_mode_among_mixed_pages(self):
        self.move(("how-to/Migrate.md", "internals/Migrate.md"), ("explanation/Why.md", "internals/Why.md"))
        self.assertTrue(self.read("wiki/internals/Migrate.md").startswith("<!-- mode: how-to -->\n# Migrate"))
        self.assertTrue(self.read("wiki/internals/Why.md").startswith("# Why"))  # already the folder's mode

    def test_a_page_of_the_wrong_shape_for_its_new_folder_is_refused(self):
        rc, out = self.run_it([("how-to/Install.md", "reference/Install.md")])
        self.assertEqual(rc, 1, out)
        self.assertIn("reference page should open with", out)


if __name__ == "__main__":
    unittest.main()
