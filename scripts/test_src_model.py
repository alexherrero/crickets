#!/usr/bin/env python3
"""Tests for scripts/src_model.py (crickets v3.0 #40, part 2)."""
from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent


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

src_model = _load("src_model") if HAVE_YAML else None


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestSrcModel(unittest.TestCase):
    def test_real_tree_shape(self):
        groups = src_model.load_groups(_ROOT / "src")
        by = {g.slug: g for g in groups}
        # "research" (wave-c-research task 1): a scripts-only dir with no
        # group.yaml yet -- load_groups discovers it by directory presence
        # alone, ahead of task 4's group.yaml + primitives.
        self.assertEqual(set(by),
                         {"code-review", "conventions", "design", "developer-safety",
                          "development-lifecycle", "diagnostics", "github-projects", "github-watch",
                          "maintenance", "obsidian-vault", "privacy", "research",
                          "tokens", "wiki"})
        # obsidian-vault (V5-2): the re-homed `vault` storage backend lands as a
        # group asset under scripts/ (LC-2 — engine-consumed, not a host primitive).
        # Task 2 additionally re-homed the vault-specific conflict-merger out of the
        # kernel: scripts/vault_conflicts.py (another group asset) + the
        # conflict-merger-session-start hook. Task 6 adds the operator-facing
        # `vault-doctor` skill (the thin packaging surface over the read-only
        # scripts/doctor_vault.py). So two *discovered* primitives now: the
        # claude-only hook (SessionStart has no Antigravity equivalent) + the skill
        # (both hosts). The backend scripts emit on every host, so the group still
        # supports both.
        ov = by["obsidian-vault"]
        self.assertTrue(ov.standalone)
        self.assertEqual(ov.requires, [])
        self.assertEqual(ov.enhances, [])
        self.assertEqual(ov.capabilities, ["storage-backend"])
        self.assertEqual({(p.name, p.kind) for p in ov.primitives},
                         {("conflict-merger-session-start", "hook"),
                          ("vault-doctor", "skill")})
        cm = {p.name: p for p in ov.primitives}["conflict-merger-session-start"]
        # agy 1.4 has SessionStart, so the hook ships there too (obsidian-vault 0.4.0).
        self.assertEqual(cm.supported_hosts, ["claude-code", "antigravity"])
        doctor = {p.name: p for p in ov.primitives}["vault-doctor"]
        self.assertEqual(sorted(doctor.supported_hosts), ["antigravity", "claude-code"])
        self.assertTrue(ov.has_group_assets())
        self.assertTrue(ov.supports("claude-code"))
        self.assertTrue(ov.supports("antigravity"))
        # composition: the developer seed is retired (part 6); maintenance still requires
        # development-lifecycle (AG Wave A rename 2: github-ci -> maintenance,
        # requires: re-pointed developer-workflows -> development-lifecycle at
        # renames-1). wiki flipped to standalone + an enhance during the
        # scaffold (part 1, capability-less); the documenter-wiring part tightened the enhance
        # to target the 'documentation' capability, now declared on development-lifecycle
        # (AG Wave A rename 1: developer-workflows -> development-lifecycle).
        self.assertEqual(by["maintenance"].requires, ["development-lifecycle"])
        wm = by["wiki"]
        self.assertEqual(wm.requires, [])
        self.assertTrue(wm.standalone)
        self.assertEqual([e.group for e in wm.enhances], ["development-lifecycle"])
        self.assertEqual(wm.enhances[0].capability, "documentation")
        # part 2 folded in the bucket-A primitives (copy-not-move from agentm);
        # part 3 task 2 added the read-only style-scope-evaluator agent (DC-4);
        # part 4 task 4 added the wiki-watch skill (cross-host) + the wiki-watch
        # command (claude-only scheduling entry, DC-W4). The provisioning part
        # (wiki-maintenance-provisioning 3/4) added the wiki-init command → 9
        # primitives. Keyed by (name, kind) since wiki-watch is BOTH a skill and a
        # command (same name, distinct kinds + emit subdirs — no collision).
        # Crickets plan 105 step 5 collapsed the group: diataxis-author and the
        # wiki-watch skill folded into wiki-author and the /wiki-watch command,
        # and the two evaluator agents retired → 5 primitives.
        self.assertEqual({(p.name, p.kind) for p in wm.primitives}, {
            ("documenter", "agent"), ("wiki-author", "skill"),
            ("recent-wiki-changes", "command"), ("wiki-watch", "command"),
            ("wiki-init", "command")})
        self.assertEqual(by["privacy"].requires, [])
        self.assertTrue(by["privacy"].standalone)
        self.assertFalse(by["maintenance"].standalone)
        # 0.2.0: pii-scrubber skill + pii-patterns rule. 0.5.0
        # (PLAN-wave-d-tokens-and-privacy task 4) adds the privacy-review
        # skill as a third primitive (the Semgrep pack + scrub_text.py are
        # bundled scripts/, not manifest-carrying primitives). Crickets plan
        # 105 step 4 merged privacy-review into pii-scrubber: two primitives.
        self.assertEqual(len(by["privacy"].primitives), 2)
        # development-lifecycle (AG Wave A rename 1, ex-developer-workflows):
        # standalone base; the six phase capabilities (setup..bugfix) plus
        # 'documentation' — added by wiki-maintenance's documenter-wiring part
        # so that plugin's enhance can target capability: documentation (the
        # deferred half of part-1 DC-1).
        dw = by["development-lifecycle"]
        self.assertTrue(dw.standalone)
        self.assertEqual(dw.requires, [])
        self.assertEqual(dw.capabilities,
                         ["developer-workflows", "development-lifecycle",
                          "setup", "plan", "work", "review", "release", "bugfix", "documentation"])
        dw_cmds = {p.name for p in dw.primitives if p.kind == "command"}
        self.assertLessEqual({"setup", "plan", "work"}, dw_cmds)
        # developer-safety (part 3/6): standalone, enhances development-lifecycle
        # (the first real enhances edge), carries the control hooks.
        ds = by["developer-safety"]
        self.assertTrue(ds.standalone)
        self.assertEqual(ds.requires, [])
        self.assertEqual([e.group for e in ds.enhances], ["development-lifecycle"])
        ds_hooks = {p.name for p in ds.primitives if p.kind == "hook"}
        self.assertLessEqual({"kill-switch", "commit-on-stop"}, ds_hooks)
        # code-review (part 4/6): standalone, capability-targeted enhances edge,
        # carries the adversarial-reviewer agents.
        cr = by["code-review"]
        self.assertTrue(cr.standalone)
        self.assertEqual(cr.requires, [])
        self.assertEqual(len(cr.enhances), 1)
        self.assertEqual((cr.enhances[0].group, cr.enhances[0].capability),
                         ("development-lifecycle", "review"))
        cr_agents = {p.name for p in cr.primitives if p.kind == "agent"}
        self.assertLessEqual({"adversarial-reviewer", "adversarial-reviewer-cross"}, cr_agents)
        # a primitive's shape (commit-on-stop now lives in developer-safety)
        prims = {p.name: p for p in by["developer-safety"].primitives}
        self.assertEqual(prims["commit-on-stop"].kind, "hook")
        self.assertIn("claude-code", prims["commit-on-stop"].supported_hosts)

    def test_supports_host(self):
        by = {g.slug: g for g in src_model.load_groups(_ROOT / "src")}
        self.assertTrue(by["development-lifecycle"].supports("claude-code"))

    def test_deterministic_order(self):
        a = [g.slug for g in src_model.load_groups(_ROOT / "src")]
        b = [g.slug for g in src_model.load_groups(_ROOT / "src")]
        self.assertEqual(a, b)
        self.assertEqual(a, sorted(a))

    def test_missing_src_returns_empty(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(src_model.load_groups(Path(t) / "nope"), [])

    def test_backcompat_no_enhances_capabilities(self):
        # a group that declares neither field → both default to empty lists.
        # (Real src plugins all declare capabilities since AG Phase-2 hygiene, so
        # src_model's backcompat default is exercised with a synthetic fixture; the
        # non-empty requirement is enforced by lint_src, not the model.)
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            (src / "bare").mkdir(parents=True)
            (src / "bare" / "group.yaml").write_text(
                "name: Bare\ndescription: d\nrequires: []\nstandalone: true\n",
                encoding="utf-8")
            by = {g.slug: g for g in src_model.load_groups(src)}
            self.assertEqual(by["bare"].enhances, [])
            self.assertEqual(by["bare"].capabilities, [])

    def test_enhances_and_capabilities_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            (src / "wf").mkdir(parents=True)
            (src / "wf" / "group.yaml").write_text(
                "name: WF\nrequires: []\nstandalone: true\n"
                "capabilities: [review, work]\n", encoding="utf-8")
            # enhancer A — dict form, capability-targeted
            (src / "cr").mkdir(parents=True)
            (src / "cr" / "group.yaml").write_text(
                "name: CR\nrequires: []\nstandalone: true\n"
                "enhances:\n  - group: wf\n    capability: review\n"
                "    effect: dispatches reviewers\n", encoding="utf-8")
            # enhancer B — string shorthand
            (src / "sf").mkdir(parents=True)
            (src / "sf" / "group.yaml").write_text(
                "name: SF\nrequires: []\nstandalone: true\n"
                "enhances: [wf]\n", encoding="utf-8")
            by = {g.slug: g for g in src_model.load_groups(src)}
            # the enhancee's declared capabilities
            self.assertEqual(by["wf"].capabilities, ["review", "work"])
            self.assertEqual(by["wf"].enhances, [])
            # dict-form enhance round-trips group + capability + effect
            self.assertEqual(len(by["cr"].enhances), 1)
            e = by["cr"].enhances[0]
            self.assertEqual((e.group, e.capability, e.effect),
                             ("wf", "review", "dispatches reviewers"))
            # string-shorthand enhance: group only, capability None
            self.assertEqual(len(by["sf"].enhances), 1)
            self.assertEqual(by["sf"].enhances[0].group, "wf")
            self.assertIsNone(by["sf"].enhances[0].capability)
            # standalone + enhances coexist (invariant untouched)
            self.assertTrue(by["cr"].standalone)
            self.assertEqual(by["cr"].requires, [])

    def test_command_discovery(self):
        # `commands/*.md` are discovered as `command` primitives (the surface
        # the developer-workflows phase commands ride on). Root is the .md file
        # itself (like an agent), so the emitter copies the single file.
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            (src / "wf" / "commands").mkdir(parents=True)
            (src / "wf" / "group.yaml").write_text(
                "name: WF\nrequires: []\nstandalone: true\n", encoding="utf-8")
            (src / "wf" / "commands" / "plan.md").write_text(
                "---\nname: plan\nkind: command\n"
                "supported_hosts: [claude-code, antigravity]\ndescription: d\n---\n"
                "# plan\n", encoding="utf-8")
            by = {g.slug: g for g in src_model.load_groups(src)}
            prims = {p.name: p for p in by["wf"].primitives}
            self.assertIn("plan", prims)
            cmd = prims["plan"]
            self.assertEqual(cmd.kind, "command")
            self.assertEqual(cmd.root, src / "wf" / "commands" / "plan.md")
            self.assertEqual(cmd.supported_hosts, ["claude-code", "antigravity"])

    def test_snippet_discovery(self):
        # `snippets/*.md` are discovered as `snippet` primitives (the AGENTS.md /
        # CLAUDE.md-fragment kind). Root is the .md file itself (like an agent),
        # so the emitter copies the single file.
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            (src / "sf" / "snippets").mkdir(parents=True)
            (src / "sf" / "group.yaml").write_text(
                "name: SF\nrequires: []\nstandalone: true\n", encoding="utf-8")
            (src / "sf" / "snippets" / "no-coauthor.md").write_text(
                "---\nname: no-coauthor\nkind: snippet\n"
                "supported_hosts: [claude-code, antigravity]\ndescription: d\n---\n"
                "Do not add a Co-Authored-By trailer.\n", encoding="utf-8")
            by = {g.slug: g for g in src_model.load_groups(src)}
            prims = {p.name: p for p in by["sf"].primitives}
            self.assertIn("no-coauthor", prims)
            sn = prims["no-coauthor"]
            self.assertEqual(sn.kind, "snippet")
            self.assertEqual(sn.root, src / "sf" / "snippets" / "no-coauthor.md")

    def test_real_tree_commands_in_expected_groups(self):
        # command primitives live in development-lifecycle (the phase commands),
        # code-review (the standalone /code-review), wiki
        # (recent-wiki-changes, folded in part 2; + wiki-watch, the part-4
        # claude-only scheduling entry), design (/design — re-homed from development-lifecycle at AG Wave A rename 2
        # task 4), tokens (handoff-pack/token-audit), github-projects
        # (report-board-drift, the board-write-path task 6 scheduling entry —
        # mirrors wiki-watch's pattern), and diagnostics (/diagnose, wave-c-diagnostics).
        # No other group ships commands.
        groups = src_model.load_groups(_ROOT / "src")
        by = {g.slug: g for g in groups}
        cmd_groups = {g.slug for g in groups for p in g.primitives if p.kind == "command"}
        # code-review ships no commands since plan 104 step 6 retired
        # /code-review, /doubt and /simplify (/developer-workflow --check replaces them).
        self.assertEqual(cmd_groups, {"development-lifecycle", "design",
                                      "wiki", "tokens", "github-projects", "diagnostics"})
        dw_cmds = {p.name for p in by["development-lifecycle"].primitives if p.kind == "command"}
        self.assertIn("plan", dw_cmds)
        cr_cmds = {p.name for p in by["code-review"].primitives if p.kind == "command"}
        self.assertEqual(cr_cmds, set())
        wm_cmds = {p.name for p in by["wiki"].primitives if p.kind == "command"}
        self.assertEqual(wm_cmds, {"recent-wiki-changes", "wiki-watch", "wiki-init"})


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestBuildRenamesMap(unittest.TestCase):
    """scripts/src_model.py's `build_renames_map` — the Claude Code marketplace
    `renames` map assembled from every group's `renamed_from:` chain (Loose
    Ends arc, "Release and generator polish" task 2)."""

    def _group(self, slug: str, renamed_from=()) -> "src_model.Group":
        return src_model.Group(
            slug=slug, name=slug, description="d", category="Coding",
            requires=[], standalone=True, renamed_from=list(renamed_from))

    def test_no_renamed_from_contributes_nothing(self):
        groups = [self._group("a"), self._group("b")]
        self.assertEqual(src_model.build_renames_map(groups), {})

    def test_single_hop(self):
        groups = [self._group("wiki", renamed_from=["wiki-maintenance"])]
        self.assertEqual(src_model.build_renames_map(groups),
                         {"wiki-maintenance": "wiki"})

    def test_two_hop_chain_not_collapsed(self):
        # Claude Code's own contract: a name renamed twice gets TWO chained
        # entries, not one entry collapsed straight to the final name — so a
        # user on the middle name (token-audit) still resolves.
        groups = [self._group("tokens", renamed_from=["status-line-meter", "token-audit"])]
        self.assertEqual(src_model.build_renames_map(groups), {
            "status-line-meter": "token-audit",
            "token-audit": "tokens",
        })

    def test_multiple_groups_independent(self):
        groups = [
            self._group("wiki", renamed_from=["wiki-maintenance"]),
            self._group("tokens", renamed_from=["status-line-meter", "token-audit"]),
            self._group("privacy"),  # no renamed_from — contributes nothing
        ]
        self.assertEqual(src_model.build_renames_map(groups), {
            "wiki-maintenance": "wiki",
            "status-line-meter": "token-audit",
            "token-audit": "tokens",
        })

    def test_load_groups_parses_renamed_from(self):
        # end-to-end through the real group.yaml parser, not just the Group
        # dataclass constructed by hand above.
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            (src / "wiki").mkdir(parents=True)
            (src / "wiki" / "group.yaml").write_text(
                "name: Wiki\ndescription: d\nstandalone: true\nrequires: []\n"
                "renamed_from: [wiki-maintenance]\n",
                encoding="utf-8")
            group = src_model.load_groups(src)[0]
            self.assertEqual(group.renamed_from, ["wiki-maintenance"])

    def test_load_groups_defaults_renamed_from_to_empty(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "src"
            (src / "plain").mkdir(parents=True)
            (src / "plain" / "group.yaml").write_text(
                "name: Plain\ndescription: d\nstandalone: true\nrequires: []\n",
                encoding="utf-8")
            group = src_model.load_groups(src)[0]
            self.assertEqual(group.renamed_from, [])


class TestBundleIgnore(unittest.TestCase):
    """R2.1 / cricketsBuild#3: a stray `.harness/` under a group's `scripts/`
    (or `templates/`) asset root must never leak into the emitted dist/."""

    def _fixture_group(self, root: Path) -> "src_model.Group":
        manifest = root / "fixture" / "group.yaml"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text("name: F\ndescription: d\nstandalone: true\n", encoding="utf-8")
        return src_model.Group(
            slug="fixture", name="F", description="d", category="Coding",
            requires=[], standalone=True, manifest=manifest,
        )

    def test_planted_harness_dir_reproduces_the_gap_without_the_fix(self) -> None:
        # Direct reproduction of the pre-fix gap: bundle_ignore()'s patterns
        # alone (not the .harness fix) let a .harness/ dir through.
        old_patterns = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src_scripts = root / "fixture" / "scripts"
            (src_scripts / ".harness").mkdir(parents=True)
            (src_scripts / ".harness" / "PLAN.md").write_text("x", encoding="utf-8")
            (src_scripts / "real.py").write_text("x", encoding="utf-8")
            dest = root / "dist-fixture"
            shutil.copytree(src_scripts, dest, ignore=old_patterns)
            self.assertTrue((dest / ".harness").exists(), "reproduction fixture is wrong — .harness should leak pre-fix")

    def test_planted_harness_dir_excluded_after_the_fix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            group = self._fixture_group(root)
            src_scripts = root / "fixture" / "scripts"
            (src_scripts / ".harness").mkdir(parents=True)
            (src_scripts / ".harness" / "PLAN.md").write_text("x", encoding="utf-8")
            (src_scripts / "real.py").write_text("x", encoding="utf-8")
            plugin_dir = root / "dist" / "fixture"
            src_model.copy_group_scripts(group, plugin_dir)
            self.assertFalse((plugin_dir / "scripts" / ".harness").exists())
            self.assertTrue((plugin_dir / "scripts" / "real.py").exists())

    def test_planted_harness_dir_excluded_from_templates_too(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            group = self._fixture_group(root)
            src_templates = root / "fixture" / "templates"
            (src_templates / ".harness").mkdir(parents=True)
            (src_templates / "real.md").write_text("x", encoding="utf-8")
            plugin_dir = root / "dist" / "fixture"
            src_model.copy_group_templates(group, plugin_dir)
            self.assertFalse((plugin_dir / "templates" / ".harness").exists())
            self.assertTrue((plugin_dir / "templates" / "real.md").exists())

    def test_planted_harness_dir_excluded_from_reference_too(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            group = self._fixture_group(root)
            src_reference = root / "fixture" / "reference"
            (src_reference / ".harness").mkdir(parents=True)
            (src_reference / "real.md").write_text("x", encoding="utf-8")
            plugin_dir = root / "dist" / "fixture"
            src_model.copy_group_reference(group, plugin_dir)
            self.assertFalse((plugin_dir / "reference" / ".harness").exists())
            self.assertTrue((plugin_dir / "reference" / "real.md").exists())

    def test_a_watch_list_goes_to_the_top_of_the_plugin_and_only_when_there_is_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            group = self._fixture_group(root)
            plugin_dir = root / "dist" / "fixture"
            plugin_dir.mkdir(parents=True)
            src_model.copy_group_watch_list(group, plugin_dir)
            self.assertEqual(list(plugin_dir.iterdir()), [])
            (root / "fixture" / "watch.yaml").write_bytes(b"format: 1\n")
            src_model.copy_group_watch_list(group, plugin_dir)
            self.assertEqual((plugin_dir / "watch.yaml").read_bytes(), b"format: 1\n")


class TestReferenceShape(unittest.TestCase):
    """PLAN-wave-c-design-and-conventions task 5: `reference/` is a group-level
    asset dir (like `scripts/`/`templates/`), not a primitive kind -- a
    reference/*.md file carries no name/description/kind/supported_hosts/
    version frontmatter requirement."""

    def test_reference_dir_makes_a_zero_primitive_group_support_every_host(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "fixture" / "group.yaml"
            manifest.parent.mkdir(parents=True, exist_ok=True)
            manifest.write_text("name: F\ndescription: d\nstandalone: true\n", encoding="utf-8")
            (manifest.parent / "reference").mkdir()
            (manifest.parent / "reference" / "fact.md").write_text("# Fact\n", encoding="utf-8")
            group = src_model.Group(
                slug="fixture", name="F", description="d", category="Coding",
                requires=[], standalone=True, enhances=[], capabilities=[],
                manifest=manifest,
            )
            self.assertTrue(group.has_group_assets())
            self.assertTrue(group.supports("claude-code"))
            self.assertTrue(group.supports("antigravity"))

    def test_reference_is_a_known_kind_dir_not_flagged_by_lint(self) -> None:
        self.assertIn("reference", src_model.KNOWN_KIND_DIRS)
        self.assertNotIn("reference", src_model.PRIMITIVE_KINDS)


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestOpinionInterpolation(unittest.TestCase):
    """PLAN-opinion-consumer-grammar task 2: interpolate_opinions() /
    render_primitive_text() -- the generate.py-build-time splice of a
    committed opinion snapshot into a cross-plugin consumer's marker pair."""

    def _snapshot(self, tmp: Path, name: str, body: str) -> Path:
        snap_dir = tmp / "opinion-snapshots"
        snap_dir.mkdir(parents=True, exist_ok=True)
        (snap_dir / f"{name}.md").write_text(
            f"---\nname: {name}\nkind: opinion\n---\n{body}\n", encoding="utf-8")
        return snap_dir

    def test_marker_present_and_snapshot_found_splices_the_body(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            snap_dir = self._snapshot(tmp, "good", "The standard prose.")
            text = "before\n<!-- opinion:good -->\nold stale text\n<!-- /opinion:good -->\nafter\n"
            out = src_model.interpolate_opinions(text, ["good"], snap_dir)
            self.assertIn("The standard prose.", out)
            self.assertNotIn("old stale text", out)
            self.assertIn("before\n<!-- opinion:good -->", out)
            self.assertIn("<!-- /opinion:good -->\nafter", out)

    def test_no_marker_present_leaves_text_untouched(self):
        # the self-provider case: opinions: is declared but there's no marker
        # to splice into -- the caller's own hardwired prose stays as-is.
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            snap_dir = self._snapshot(tmp, "good", "The standard prose.")
            text = "no marker anywhere in this body\n"
            out = src_model.interpolate_opinions(text, ["good"], snap_dir)
            self.assertEqual(out, text)

    def test_marker_present_but_no_snapshot_leaves_text_untouched(self):
        # a cross-plugin opinion not yet baked (no snapshot file shipped yet) --
        # never crash, never blank the marker.
        with tempfile.TemporaryDirectory() as t:
            snap_dir = Path(t) / "opinion-snapshots"
            snap_dir.mkdir()
            text = "<!-- opinion:good -->\noriginal\n<!-- /opinion:good -->\n"
            out = src_model.interpolate_opinions(text, ["good"], snap_dir)
            self.assertEqual(out, text)

    def test_repeated_marker_pair_for_the_same_opinion_splices_every_occurrence(self):
        # Regression: interpolate_opinions() previously used re.sub(count=1),
        # which left a second occurrence of the same opinion's marker holding
        # stale seed prose (found in adversarial review, close-out).
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            snap_dir = self._snapshot(tmp, "good", "THE-STANDARD")
            text = ("A <!-- opinion:good -->STALE-FIRST<!-- /opinion:good --> B "
                    "<!-- opinion:good -->STALE-SECOND<!-- /opinion:good --> C")
            out = src_model.interpolate_opinions(text, ["good"], snap_dir)
            self.assertEqual(out.count("THE-STANDARD"), 2)
            self.assertNotIn("STALE-FIRST", out)
            self.assertNotIn("STALE-SECOND", out)

    def test_multiple_opinions_each_spliced_independently(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            snap_dir = self._snapshot(tmp, "good", "GOOD-BODY")
            (snap_dir / "efficient.md").write_text(
                "---\nname: efficient\nkind: opinion\n---\nEFFICIENT-BODY\n", encoding="utf-8")
            text = ("<!-- opinion:good -->\nx\n<!-- /opinion:good -->\n"
                    "<!-- opinion:efficient -->\ny\n<!-- /opinion:efficient -->\n")
            out = src_model.interpolate_opinions(text, ["good", "efficient"], snap_dir)
            self.assertIn("GOOD-BODY", out)
            self.assertIn("EFFICIENT-BODY", out)

    def test_render_primitive_text_no_opinions_key_returns_source_unchanged(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            f = tmp / "cmd.md"
            f.write_text("---\nname: x\nkind: command\n---\n# X\n", encoding="utf-8")
            prim = src_model.Primitive(
                name="x", kind="command", supported_hosts=["claude-code"],
                manifest=f, root=f, frontmatter={"name": "x", "kind": "command"})
            self.assertEqual(src_model.render_primitive_text(prim), f.read_text(encoding="utf-8"))

    def test_render_primitive_text_with_opinions_key_interpolates(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            snap_dir = self._snapshot(tmp, "good", "THE-STANDARD")
            f = tmp / "cmd.md"
            f.write_text(
                "---\nname: x\nkind: command\nopinions: [good]\n---\n"
                "# X\n<!-- opinion:good -->\nstale\n<!-- /opinion:good -->\n",
                encoding="utf-8")
            prim = src_model.Primitive(
                name="x", kind="command", supported_hosts=["claude-code"],
                manifest=f, root=f, frontmatter={"name": "x", "kind": "command", "opinions": ["good"]})
            out = src_model.render_primitive_text(prim, snap_dir)
            self.assertIn("THE-STANDARD", out)
            self.assertNotIn("stale", out)


if __name__ == "__main__":
    unittest.main()
