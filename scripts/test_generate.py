#!/usr/bin/env python3
"""Tests for scripts/generate.py core (crickets v3.0 #40, part 2)."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent


def _load_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _load(name):
    spec = importlib.util.spec_from_file_location(name, _HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m  # dataclasses resolve field types via sys.modules[__module__]
    spec.loader.exec_module(m)
    return m


try:
    import yaml  # noqa: F401
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False

generate = _load("generate") if HAVE_YAML else None
if HAVE_YAML:
    emit_claude = _load("emit_claude")
    emit_antigravity = _load("emit_antigravity")


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestDumpJson(unittest.TestCase):
    def test_deterministic_sorted(self):
        a = generate.dump_json({"b": 1, "a": 2})
        b = generate.dump_json({"a": 2, "b": 1})
        self.assertEqual(a, b)
        self.assertTrue(a.endswith("\n"))
        self.assertEqual(json.loads(a), {"a": 2, "b": 1})


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestBuildClean(unittest.TestCase):
    def setUp(self):
        self._saved = dict(generate.EMITTERS)
        generate.EMITTERS.clear()

    def tearDown(self):
        generate.EMITTERS.clear()
        generate.EMITTERS.update(self._saved)

    def test_build_no_emitters_is_noop(self):
        with tempfile.TemporaryDirectory() as t:
            dist = Path(t) / "dist"
            rc = generate.build(src=_ROOT / "src", dist=dist)
            self.assertEqual(rc, 0)
            self.assertFalse(dist.exists())  # no emitters → nothing written

    def test_build_runs_emitter_per_supporting_group(self):
        seen = []

        class Fake(generate.HostEmitter):
            host = "claude-code"  # every group supports it

            def emit_group(self, group, dist_root):
                seen.append(group.slug)
                d = dist_root / "plugins" / group.slug
                d.mkdir(parents=True, exist_ok=True)
                (d / "marker").write_text("x", encoding="utf-8")
                return {"name": group.slug, "source": f"./plugins/{group.slug}"}

            def write_marketplace(self, entries, dist_root, renames=None):
                payload = {"plugins": entries}
                if renames:
                    payload["renames"] = renames
                (dist_root / "marketplace.json").write_text(
                    generate.dump_json(payload), encoding="utf-8")

        generate.register(Fake())
        with tempfile.TemporaryDirectory() as t:
            dist = Path(t) / "dist"
            # root= a temp dir: the build writes the wiki's plugin catalog there,
            # never into the real repo.
            rc = generate.build(src=_ROOT / "src", dist=dist, root=Path(t) / "root")
            self.assertEqual(rc, 0)
            # "research" (wave-c-research task 1): its group.yaml + scripts/
            # dir give it a host-agnostic asset payload, so supports() is
            # True for every host even with zero primitives yet.
            self.assertEqual(sorted(seen),
                             ["code-review", "conventions", "design", "developer-safety",
                              "development-lifecycle", "diagnostics", "github-projects", "github-watch",
                              "maintenance", "obsidian-vault", "privacy", "research",
                              "tokens", "wiki"])
            mk = json.loads((dist / "claude-code" / "marketplace.json").read_text())
            self.assertEqual({e["name"] for e in mk["plugins"]},
                             {"code-review", "conventions", "design", "developer-safety",
                              "development-lifecycle", "diagnostics", "github-projects", "github-watch",
                              "maintenance", "obsidian-vault", "privacy", "research",
                              "tokens", "wiki"})

    def test_clean_removes_dist(self):
        with tempfile.TemporaryDirectory() as t:
            dist = Path(t) / "dist"
            (dist / "plugins").mkdir(parents=True)
            (dist / "x").write_text("y", encoding="utf-8")
            rc = generate.clean(dist=dist)
            self.assertEqual(rc, 0)
            self.assertFalse(dist.exists())


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestCheck(unittest.TestCase):
    def setUp(self):
        self._saved = dict(generate.EMITTERS)
        generate.EMITTERS.clear()
        generate.register(emit_claude.ClaudeEmitter())
        generate.register(emit_antigravity.AntigravityEmitter())
        self.tmp = tempfile.TemporaryDirectory()
        self.dist = Path(self.tmp.name) / "dist"
        # temp repo-root so the real repo's root pointers aren't touched by tests
        self.root = Path(self.tmp.name) / "root"
        generate.build(src=_ROOT / "src", dist=self.dist, root=self.root)

    def tearDown(self):
        generate.EMITTERS.clear()
        generate.EMITTERS.update(self._saved)
        self.tmp.cleanup()

    def test_in_sync_passes(self):
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 0)

    def test_default_set_emitted(self):
        ds = json.loads((self.dist / "default-set.json").read_text(encoding="utf-8"))
        # default-set.json lists every discovered src/ group slug unconditionally
        # (generate.py's _emit, unfiltered by supports()) -- "research" (wave-c-
        # research task 1) already exists as a scripts-only dir with no group.yaml
        # yet, so it's discovered here ahead of task 4's group.yaml + primitives.
        self.assertEqual(ds["plugins"],
                         ["code-review", "conventions", "design", "developer-safety",
                          "development-lifecycle", "diagnostics", "github-projects", "github-watch",
                          "maintenance", "obsidian-vault", "privacy", "research",
                          "tokens", "wiki"])

    def test_changed_file_fails(self):
        f = next(self.dist.rglob("plugin.json"))
        f.write_text(f.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_missing_file_fails(self):
        next(self.dist.rglob("plugin.json")).unlink()
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_extra_file_fails(self):
        (self.dist / "claude-code" / "STRAY.txt").write_text("x", encoding="utf-8")
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    # ── repo-root marketplace pointer (one-word GitHub install) ──────────────
    def test_root_pointers_emitted_with_dist_sources(self):
        cl = json.loads((self.root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(cl["name"], "crickets")
        srcs = {p["name"]: p["source"] for p in cl["plugins"]}
        self.assertEqual(srcs["development-lifecycle"], "./dist/claude-code/plugins/development-lifecycle")
        ag = json.loads((self.root / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
        ag_srcs = {p["name"]: p["source"]["path"] for p in ag["plugins"]}
        self.assertEqual(ag_srcs["development-lifecycle"], "./dist/antigravity/plugins/development-lifecycle")

    def test_root_pointer_drift_fails(self):
        rp = self.root / ".claude-plugin" / "marketplace.json"
        rp.write_text(rp.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_root_pointer_missing_fails(self):
        (self.root / ".agents" / "plugins" / "marketplace.json").unlink()
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    # -- plugins that explain themselves: the catalog page and plugin READMEs --
    _ALL = ["code-review", "conventions", "design", "developer-safety",
            "development-lifecycle", "diagnostics", "github-projects", "github-watch",
            "maintenance", "obsidian-vault", "privacy", "research",
            "tokens", "wiki"]

    def _catalog(self):
        return self.root / generate.CATALOG_REL

    def test_every_plugin_has_a_readme_on_both_hosts(self):
        for host in ("claude-code", "antigravity"):
            for slug in self._ALL:
                readme = self.dist / host / "plugins" / slug / "README.md"
                self.assertTrue(readme.is_file(), readme)
                text = readme.read_text(encoding="utf-8")
                for heading in ("## What it adds", "## What it needs", "## Install"):
                    self.assertIn(heading, text, f"{host}/{slug}")
        cc = (self.dist / "claude-code" / "plugins" / "maintenance" / "README.md").read_text(encoding="utf-8")
        # a plugin that requires another installs it first
        self.assertLess(cc.index("claude plugin install development-lifecycle@crickets"),
                        cc.index("claude plugin install maintenance@crickets"))

    def test_catalog_lists_every_plugin_with_works_alone(self):
        text = self._catalog().read_text(encoding="utf-8")
        self.assertIn("| Plugin | What it does | Works alone? |", text)
        rows = [l for l in text.splitlines() if l.startswith("| [")]
        self.assertEqual(len(rows), len(self._ALL))
        names = {g.slug: g.name for g in generate.load_groups(_ROOT / "src")}
        for slug in self._ALL:
            self.assertTrue(any(f"[{names[slug]}](#" in r for r in rows), slug)
            self.assertIn(f"`{slug}`", text)
        # the column says what a plugin needs, from requires and needs
        self.assertTrue(any(r.startswith("| [Privacy]") and r.endswith("| Yes |") for r in rows))
        self.assertTrue(any(r.startswith("| [Maintenance]") and "No: needs Development Lifecycle" in r
                            for r in rows))

    def test_hand_edited_catalog_fails(self):
        cat = self._catalog()
        cat.write_text(cat.read_text(encoding="utf-8") + "A hand-written line.\n", encoding="utf-8")
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_missing_catalog_fails(self):
        self._catalog().unlink()
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_hand_edited_readme_fails(self):
        readme = self.dist / "antigravity" / "plugins" / "privacy" / "README.md"
        readme.write_text(readme.read_text(encoding="utf-8").replace("Catch", "Find"), encoding="utf-8")
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_no_insider_words_in_the_catalog_or_any_readme(self):
        # check-insider-words.py reads wiki pages and the README; the generated
        # plugin READMEs ship in dist/, so run its own matcher over them here.
        ciw = _load_path("check_insider_words", _ROOT / "src" / "wiki" / "scripts" / "check-insider-words.py")
        rules = ciw.load_rules(_ROOT / "wiki")
        pages = [self._catalog()] + sorted(self.dist.glob("*/plugins/*/README.md"))
        self.assertEqual(len(pages), 1 + 2 * len(self._ALL))
        hits = {str(p): ciw.scan_page(p, rules) for p in pages}
        self.assertEqual({k: v for k, v in hits.items() if v}, {})

    def test_the_committed_catalog_is_the_generated_one(self):
        # the real repo's page, not the temp build's: a hand edit there fails here too
        self.assertEqual((_ROOT / generate.CATALOG_REL).read_bytes(), self._catalog().read_bytes())

    # -- the README and wiki Home carry the catalog's table between markers --
    _PAGE = ("# Front door\n\nIntro.\n\n{start}\nhand-written row\n{end}\n\n## Install\n")

    def _front_doors(self):
        """A root holding a README and a Home with markers, built once."""
        page = self._PAGE.format(start=generate.TABLE_START, end=generate.TABLE_END)
        for rel in generate.FRONT_DOORS:
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            # LF on every OS, as .gitattributes checks the real pages out.
            generate.write_utf8(self.root / rel, page)
        generate.build(src=_ROOT / "src", dist=self.dist, root=self.root)

    def test_front_doors_get_the_table_with_their_own_links(self):
        self._front_doors()
        readme = (self.root / "README.md").read_text(encoding="utf-8")
        home = (self.root / "wiki" / "Home.md").read_text(encoding="utf-8")
        for text in (readme, home):
            self.assertNotIn("hand-written row", text)
            self.assertTrue(text.startswith("# Front door\n\nIntro.\n\n"))
            self.assertTrue(text.endswith("\n\n## Install\n"))
            rows = [l for l in text.splitlines() if l.startswith("| [")]
            self.assertEqual(len(rows), len(self._ALL))
        self.assertIn("| [Privacy](https://github.com/alexherrero/crickets/wiki/Plugins#privacy) |", readme)
        self.assertIn("| [Privacy](Plugins#privacy) |", home)
        # same rows as the catalog, links aside
        cat_rows = [l for l in self._catalog().read_text(encoding="utf-8").splitlines() if l.startswith("| [")]
        self.assertEqual([r.replace("](Plugins#", "](#") for r in home.splitlines() if r.startswith("| [")],
                         cat_rows)
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 0)

    def test_hand_edited_front_door_table_fails(self):
        self._front_doors()
        home = self.root / "wiki" / "Home.md"
        generate.write_utf8(home, home.read_text(encoding="utf-8").replace("| Yes |", "| Maybe |", 1))
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_front_door_edit_outside_the_markers_passes(self):
        self._front_doors()
        readme = self.root / "README.md"
        generate.write_utf8(readme, readme.read_text(encoding="utf-8").replace("Intro.", "A new intro."))
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 0)

    def test_front_door_without_markers_fails(self):
        self._front_doors()
        readme = self.root / "README.md"
        generate.write_utf8(readme, readme.read_text(encoding="utf-8").replace(generate.TABLE_END, ""))
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    # The "What AgentM adds" page: the same splice, its own markers.
    def _agentm_page(self):
        emit_docs = sys.modules["emit_docs"]
        page = self._PAGE.format(start=emit_docs.AGENTM_START, end=emit_docs.AGENTM_END)
        path = self.root / emit_docs.AGENTM_PAGE
        path.parent.mkdir(parents=True, exist_ok=True)
        generate.write_utf8(path, page)
        generate.build(src=_ROOT / "src", dist=self.dist, root=self.root)
        return path

    def test_agentm_page_gets_the_table(self):
        text = self._agentm_page().read_text(encoding="utf-8")
        self.assertNotIn("hand-written row", text)
        self.assertIn("| Plugin | Without AgentM | What it uses AgentM for |", text)
        self.assertIn("| [Development Lifecycle](Plugins#development-lifecycle) | "
                      "Works, except `/plan`, `/work`, `/coordinate`, `/setup`, `/release` and `/bugfix` |", text)
        self.assertTrue(text.startswith("# Front door\n\nIntro.\n\n"))
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 0)

    def test_hand_edited_agentm_table_fails(self):
        path = self._agentm_page()
        generate.write_utf8(path, path.read_text(encoding="utf-8").replace("| Needs it |", "| Mostly works |", 1))
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_agentm_page_edit_outside_the_markers_passes(self):
        path = self._agentm_page()
        generate.write_utf8(path, path.read_text(encoding="utf-8").replace("Intro.", "A new intro."))
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 0)

    def test_agentm_page_without_markers_fails(self):
        emit_docs = sys.modules["emit_docs"]
        path = self._agentm_page()
        generate.write_utf8(path, path.read_text(encoding="utf-8").replace(emit_docs.AGENTM_END, ""))
        self.assertEqual(generate.check(src=_ROOT / "src", dist=self.dist, root=self.root), 1)

    def test_the_committed_agentm_page_carries_the_generated_table(self):
        emit_docs = sys.modules["emit_docs"]
        text = (_ROOT / emit_docs.AGENTM_PAGE).read_text(encoding="utf-8")
        self.assertEqual(text.count(emit_docs.AGENTM_START), 1)
        self.assertEqual(text.count(emit_docs.AGENTM_END), 1)
        self.assertIn("| [Research](Plugins#research) | Needs it |", text)

    def test_the_committed_front_doors_carry_the_generated_table(self):
        names = {g.slug: g.name for g in generate.load_groups(_ROOT / "src")}
        for rel, base in generate.FRONT_DOORS.items():
            text = (_ROOT / rel).read_text(encoding="utf-8")
            self.assertEqual(text.count(generate.TABLE_START), 1, rel)
            self.assertEqual(text.count(generate.TABLE_END), 1, rel)
            for slug in self._ALL:
                self.assertIn(f"[{names[slug]}]({base}", text, rel)


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestWorksAlone(unittest.TestCase):
    def _group(self, requires=(), needs=()):
        src_model = sys.modules["src_model"]
        return src_model.Group(slug="g", name="G", description="d", category="Coding",
                               requires=list(requires), standalone=not requires,
                               needs=[src_model.Need(what=w, for_="x", optional=o) for w, o in needs])

    def test_nothing_needed_works_alone(self):
        self.assertTrue(self._group().works_alone())

    def test_an_optional_need_still_works_alone(self):
        self.assertTrue(self._group(needs=[("agentm", True)]).works_alone())

    def test_a_required_plugin_or_need_does_not(self):
        self.assertFalse(self._group(requires=["development-lifecycle"]).works_alone())
        self.assertFalse(self._group(needs=[("vault", False)]).works_alone())


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestReadmeDeprecated(unittest.TestCase):
    def test_only_a_primitive_with_a_reason_is_left_out(self):
        src_model = sys.modules["src_model"]
        prims = [src_model.Primitive(name=name, kind="command", supported_hosts=["claude-code"],
                                     manifest=Path(name), root=Path(name), frontmatter=fm)
                 for name, fm in (("gone", {"deprecated": "renamed to /kept"}), ("kept", {}),
                                  ("empty", {"deprecated": ""}), ("unset", {"deprecated": None}),
                                  ("false", {"deprecated": False}))]
        group = src_model.Group(slug="g", name="G", description="d", category="Coding",
                                requires=[], standalone=True, primitives=prims)
        text = sys.modules["emit_docs"].plugin_readme(group, "claude-code", {"g": "G"})
        self.assertIn("- **Commands:** `/kept`, `/empty`, `/unset`, `/false`\n", text)


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestWorksInPart(unittest.TestCase):
    """A need that names the commands using it (`only`) leaves the rest of the
    plugin working alone, and the table says which commands need what."""

    def _group(self, requires=(), needs=()):
        src_model = sys.modules["src_model"]
        return src_model.Group(slug="g", name="G", description="d", category="Coding",
                               requires=list(requires), standalone=not requires,
                               needs=[src_model.Need(what=w, for_="x", only=tuple(o)) for w, o in needs])

    def _text(self, group):
        return sys.modules["emit_docs"].works_alone_text(group, {"development-lifecycle": "Development Lifecycle"})

    def test_named_commands_make_it_partly(self):
        g = self._group(needs=[("agentm", ["/plan", "/work", "/setup"])])
        self.assertFalse(g.works_alone())
        self.assertTrue(g.works_in_part())
        self.assertEqual(self._text(g), "Partly: `/plan`, `/work` and `/setup` need AgentM")

    def test_one_command_reads_needs(self):
        g = self._group(needs=[("vault", ["/recall"])])
        self.assertEqual(self._text(g), "Partly: `/recall` needs a memory vault")

    def test_a_need_without_commands_is_still_no(self):
        g = self._group(needs=[("agentm", ["/plan"]), ("vault", [])])
        self.assertFalse(g.works_in_part())
        self.assertEqual(self._text(g), "No: needs a memory vault; `/plan` needs AgentM")

    def test_a_required_plugin_is_still_no(self):
        g = self._group(requires=["development-lifecycle"], needs=[("agentm", ["/plan"])])
        self.assertFalse(g.works_in_part())
        self.assertEqual(self._text(g), "No: needs Development Lifecycle; `/plan` needs AgentM")

    def test_parse_need_refuses_a_string_only(self):
        # A bare string would otherwise be split into its characters.
        with self.assertRaises(ValueError):
            sys.modules["src_model"].parse_need({"what": "agentm", "for": "x", "only": "/plan"})
        need = sys.modules["src_model"].parse_need({"what": "agentm", "for": "x", "only": ["/plan"]})
        self.assertEqual(need.only, ("/plan",))

    def test_the_committed_table_says_partly_for_development_lifecycle(self):
        text = (_ROOT / "README.md").read_text(encoding="utf-8")
        row = next(l for l in text.splitlines() if l.startswith("| [Development Lifecycle]"))
        self.assertTrue(row.endswith("| Partly: `/plan`, `/work`, `/coordinate`, `/setup`, `/release` and `/bugfix` need AgentM |"), row)


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestAgentmTable(unittest.TestCase):
    """One row per plugin that names AgentM in needs:, worded from optional
    and only; plugins that don't name it are listed once below."""

    def _group(self, slug, needs=()):
        src_model = sys.modules["src_model"]
        return src_model.Group(slug=slug, name=slug.title(), description="d", category="Coding",
                               requires=[], standalone=True,
                               needs=[src_model.Need(what=w, for_=f, optional=o, only=tuple(on))
                                      for w, f, o, on in needs])

    def _table(self, groups):
        return sys.modules["emit_docs"].agentm_table(groups)

    def test_rows_follow_optional_and_only(self):
        rows = self._table([
            self._group("aa", [("agentm", "Uses plans.", True, [])]),
            self._group("bb", [("agentm", "Keeps plans.", False, ["/plan"])]),
            self._group("cc", [("agentm", "Saves incidents.", False, []),
                               ("vault", "Writes notes.", False, [])]),
        ])
        self.assertIn("| [Aa](Plugins#aa) | Mostly works | Uses plans. |", rows)
        self.assertIn("| [Bb](Plugins#bb) | Works, except `/plan` | Keeps plans. |", rows)
        self.assertIn("| [Cc](Plugins#cc) | Needs it | Saves incidents. Writes notes. |", rows)

    def test_plugins_without_agentm_are_named_once(self):
        rows = self._table([self._group("aa"), self._group("bb"),
                            self._group("cc", [("vault", "Notes.", False, [])]),
                            self._group("dd", [("agentm", "x", True, [])])])
        self.assertEqual(rows[-1], "Aa, Bb and Cc don't use AgentM themselves.")
        self.assertEqual(sum(1 for r in rows if r.startswith("| [")), 1)


if __name__ == "__main__":
    unittest.main()
