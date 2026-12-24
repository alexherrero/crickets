#!/usr/bin/env python3
"""Tests for scripts/lint_src.py (crickets v3.0 #40, part 1).

Builds temp src/ fixtures and asserts lint_tree() flags each schema violation.
Run: python3 scripts/test_lint_src.py
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("lint_src", _HERE / "lint_src.py")
lint_src = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lint_src)

try:
    import yaml  # noqa: F401
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestLintSrc(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.src = Path(self.tmp.name) / "src"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _group(self, slug, *, name="G", standalone=True, requires=None, body=None):
        d = self.src / slug
        d.mkdir(parents=True, exist_ok=True)
        if body is None:
            body = (f"name: {name}\ndescription: d\n"
                    f"standalone: {str(standalone).lower()}\nrequires: {requires or []}\n"
                    f"capabilities: [cap]\nadds: [a]\n")
        (d / "group.yaml").write_text(body, encoding="utf-8")
        return d

    def _skill(self, group, name, *, hosts="[claude-code]", drop=None):
        d = self.src / group / "skills" / name
        d.mkdir(parents=True, exist_ok=True)
        fields = {"name": name, "description": "d", "kind": "skill", "supported_hosts": hosts}
        for k in (drop or []):
            fields.pop(k, None)
        fm = "\n".join(f"{k}: {v}" for k, v in fields.items())
        (d / "SKILL.md").write_text(f"---\n{fm}\n---\n# {name}\n", encoding="utf-8")
        return d

    def _snippet(self, group, name, *, hosts="[claude-code, antigravity]"):
        d = self.src / group / "snippets"
        d.mkdir(parents=True, exist_ok=True)
        fm = f"name: {name}\ndescription: d\nkind: snippet\nsupported_hosts: {hosts}"
        (d / f"{name}.md").write_text(f"---\n{fm}\n---\n# {name}\n", encoding="utf-8")
        return d

    def _agent(self, group, name, *, description="d", tools=None, body=""):
        d = self.src / group / "agents"
        d.mkdir(parents=True, exist_ok=True)
        fm = (f"name: {name}\ndescription: {description}\nkind: agent\n"
              f"supported_hosts: [claude-code]\n")
        if tools is not None:
            fm += f"tools: {tools}\n"
        (d / f"{name}.md").write_text(f"---\n{fm}---\n# {name}\n{body}\n", encoding="utf-8")
        return d

    def test_valid_tree_passes(self):
        self._group("developer", standalone=True, requires=[])
        self._skill("developer", "foo")
        self.assertEqual(lint_src.lint_tree(self.src), [])

    def test_kind_host_expressibility_fails_when_emitter_drops_the_kind(self):
        # kind=snippet, claude-code — src_model.KIND_HOST_EXPRESSIBLE says
        # emit_claude.py has no instruction-file primitive for `snippet`.
        self._group("developer", standalone=True, requires=[])
        self._snippet("developer", "foo", hosts="[claude-code]")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("drops this kind on the floor" in e for e in errs), errs)

    def test_kind_host_expressibility_passes_for_the_host_that_supports_it(self):
        self._group("developer", standalone=True, requires=[])
        self._snippet("developer", "foo", hosts="[antigravity]")
        self.assertEqual(lint_src.lint_tree(self.src), [])

    def test_missing_standalone_fails(self):
        self._group("developer", body="name: G\ndescription: d\nrequires: []\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("missing required field 'standalone'" in e for e in errs), errs)

    def test_dangling_requires_fails(self):
        self._group("github-ci", standalone=False, requires=["nonexistent"])
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("not an existing group" in e for e in errs), errs)

    def test_invariant_violation_fails(self):
        self._group("developer", standalone=True, requires=[])
        self._group("bad", standalone=True, requires=["developer"])
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("invariant violated" in e for e in errs), errs)

    def test_primitive_missing_kind_fails(self):
        self._group("developer")
        self._skill("developer", "foo", drop=["kind"])
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("missing required field 'kind'" in e for e in errs), errs)

    def test_primitive_missing_supported_hosts_fails(self):
        self._group("developer")
        self._skill("developer", "foo", drop=["supported_hosts"])
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("missing required field 'supported_hosts'" in e for e in errs), errs)

    def test_unknown_host_fails(self):
        self._group("developer")
        self._skill("developer", "foo", hosts="[gemini-cli]")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("unknown host" in e for e in errs), errs)

    def test_name_mismatch_fails(self):
        self._group("developer")
        d = self._skill("developer", "foo")
        (d / "SKILL.md").write_text(
            "---\nname: bar\ndescription: d\nkind: skill\nsupported_hosts: [claude-code]\n---\n",
            encoding="utf-8",
        )
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("is named 'foo'" in e for e in errs), errs)

    # --- agent tool allowlists ---

    def _agent_errs(self, **kw):
        self._group("developer")
        self._agent("developer", "grader", **kw)
        return lint_src.lint_tree(self.src)

    def test_read_only_agent_with_read_tools_passes(self):
        self.assertEqual(self._agent_errs(description="Read-only grader.", tools="Read, Glob, Grep"), [])

    def test_read_only_agent_with_webfetch_passes(self):
        self.assertEqual(
            self._agent_errs(description="Read-only classifier.", tools="Read, Glob, Grep, WebFetch"), [])

    def test_read_only_agent_without_tools_line_fails(self):
        # The shipped evaluator's shape before the fix: the claim lived in prose only.
        errs = self._agent_errs(description="Read-only grader.")
        self.assertTrue(any("read-only but has no 'tools:' line" in e for e in errs), errs)

    def test_read_only_agent_granting_edit_fails(self):
        errs = self._agent_errs(description="Read-only grader.", tools="Read, Grep, Edit")
        self.assertTrue(any("grants Edit" in e for e in errs), errs)

    def test_read_only_agent_granting_write_as_yaml_list_fails(self):
        errs = self._agent_errs(description="Read-only grader.", tools="[Read, Write]")
        self.assertTrue(any("grants Write" in e for e in errs), errs)

    def test_read_only_agent_granting_notebookedit_fails(self):
        errs = self._agent_errs(description="Read-only grader.", tools="Read, NotebookEdit")
        self.assertTrue(any("grants NotebookEdit" in e for e in errs), errs)

    def test_read_only_agent_granting_wildcard_fails(self):
        errs = self._agent_errs(description="Read-only grader.", tools="'*'")
        self.assertTrue(any("grants *" in e for e in errs), errs)

    def test_read_only_claim_in_body_counts(self):
        errs = self._agent_errs(description="A coordinator.", tools="Read, Write",
                                body="## Read-only by contract\nIt mutates nothing.")
        self.assertTrue(any("grants Write" in e for e in errs), errs)

    def test_read_only_self_declaration_in_body_counts(self):
        errs = self._agent_errs(description="Grades things.",
                                body="A **read-only** sub-agent that grades an artifact.")
        self.assertTrue(any("read-only but has no 'tools:' line" in e for e in errs), errs)

    def test_read_only_tool_note_in_a_writer_body_is_not_a_claim(self):
        # documenter's shape: it writes, and calls one of its tools read-only.
        self.assertEqual(self._agent_errs(
            description="Structural maintainer of the wiki.",
            tools="Read, Write, Edit, Glob, Grep, Bash",
            body="**Tools:** Read, Write, Edit, Glob, Grep, Bash (read-only: `git diff`)."), [])

    def test_agent_without_tools_line_fails(self):
        errs = self._agent_errs(description="Structural maintainer of the wiki.")
        self.assertTrue(any("grants it every tool" in e for e in errs), errs)

    def test_agent_declaring_full_tool_access_may_omit_tools(self):
        self.assertEqual(self._agent_errs(description="Active executor role. Full tool access."), [])

    def test_malformed_tools_value_fails(self):
        errs = self._agent_errs(description="A role.", tools="{a: 1}")
        self.assertTrue(any("'tools' must be" in e for e in errs), errs)

    # --- enhances / capabilities (soft composition) ---

    # --- adds / needs / docs: what the catalog and the plugin READMEs come from ---

    _BASE = "name: G\ndescription: d\nstandalone: true\nrequires: []\ncapabilities: [cap]\n"

    def test_missing_adds_fails(self):
        self._group("g", body=self._BASE)
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("missing required field 'adds'" in e for e in errs), errs)

    def test_empty_adds_fails(self):
        self._group("g", body=self._BASE + "adds: []\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("'adds' must be a non-empty list" in e for e in errs), errs)

    def test_valid_needs_and_docs_pass(self):
        self._group("g", body=self._BASE + "adds: [a]\ndocs: Some-Page\nneeds:\n"
                              "  - what: agentm\n    for: plans live there\n    optional: false\n"
                              "  - what: github-project\n    for: the board\n")
        self.assertEqual(lint_src.lint_tree(self.src), [])

    def test_unknown_need_fails(self):
        self._group("g", body=self._BASE + "adds: [a]\nneeds:\n  - what: database\n    for: x\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("'needs' what 'database' is not one of" in e for e in errs), errs)

    def test_a_list_as_need_is_reported_not_a_crash(self):
        # an unhashable `what` used to raise TypeError inside the `in NEED_NAMES` test
        self._group("g", body=self._BASE + "adds: [a]\nneeds:\n  - what: [agentm]\n    for: x\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("'needs' what" in e for e in errs), errs)

    def test_need_without_for_fails(self):
        self._group("g", body=self._BASE + "adds: [a]\nneeds:\n  - what: vault\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("missing 'for'" in e for e in errs), errs)

    def test_need_with_bad_optional_or_extra_key_fails(self):
        self._group("g", body=self._BASE + "adds: [a]\nneeds:\n"
                              "  - what: vault\n    for: x\n    optional: maybe\n    why: y\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("optional must be a bool" in e for e in errs), errs)
        self.assertTrue(any("unknown key(s) ['why']" in e for e in errs), errs)

    def test_need_with_only_commands_passes(self):
        self._group("g", body=self._BASE + "adds: [a]\nneeds:\n"
                              "  - what: agentm\n    for: x\n    only: [/plan, /work]\n")
        self.assertEqual(lint_src.lint_tree(self.src), [])

    def test_need_with_bad_only_fails(self):
        for only in ("/plan", "[]", "[plan]", "null"):
            with self.subTest(only=only):
                self._group("g", body=self._BASE + "adds: [a]\nneeds:\n"
                                      f"  - what: agentm\n    for: x\n    only: {only}\n")
                errs = lint_src.lint_tree(self.src)
                self.assertTrue(any("only must be a non-empty list of /commands" in e for e in errs), errs)

    def test_optional_need_with_only_fails(self):
        self._group("g", body=self._BASE + "adds: [a]\nneeds:\n"
                              "  - what: agentm\n    for: x\n    optional: true\n    only: [/plan]\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("cannot be optional" in e for e in errs), errs)

    def test_empty_docs_fails(self):
        self._group("g", body=self._BASE + "adds: [a]\ndocs: ''\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("'docs' must be a wiki page name" in e for e in errs), errs)

    def test_valid_enhances_passes(self):
        self._group("wf", body="name: WF\ndescription: d\nstandalone: true\n"
                                "requires: []\ncapabilities: [review, work]\nadds: [a]\n")
        self._group("cr", body="name: CR\ndescription: d\nstandalone: true\nrequires: []\n"
                               "capabilities: [cr-cap]\nadds: [a]\n"
                               "enhances:\n  - group: wf\n    capability: review\n    effect: x\n")
        self.assertEqual(lint_src.lint_tree(self.src), [])

    def test_enhances_dangling_target_fails(self):
        self._group("cr", body="name: CR\ndescription: d\nstandalone: true\n"
                               "requires: []\nenhances: [nonexistent]\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("enhances target 'nonexistent' is not an existing group" in e for e in errs), errs)

    def test_enhances_self_fails(self):
        self._group("wf", body="name: WF\ndescription: d\nstandalone: true\n"
                               "requires: []\ncapabilities: [review]\nenhances: [wf]\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("no self-enhance" in e for e in errs), errs)

    def test_enhances_intersects_requires_fails(self):
        self._group("wf", body="name: WF\ndescription: d\nstandalone: true\nrequires: []\n")
        self._group("x", body="name: X\ndescription: d\nstandalone: false\n"
                              "requires: [wf]\nenhances: [wf]\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("hard dependency, not an enhancement" in e for e in errs), errs)

    def test_enhances_undeclared_capability_fails(self):
        self._group("wf", body="name: WF\ndescription: d\nstandalone: true\n"
                               "requires: []\ncapabilities: [review]\n")
        self._group("cr", body="name: CR\ndescription: d\nstandalone: true\nrequires: []\n"
                               "enhances:\n  - group: wf\n    capability: deploy\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("capability 'deploy' is not declared in wf's capabilities" in e for e in errs), errs)

    def test_capabilities_must_be_string_list(self):
        self._group("wf", body="name: WF\ndescription: d\nstandalone: true\n"
                               "requires: []\ncapabilities: [1, 2]\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("'capabilities' must be a list of strings" in e for e in errs), errs)

    def test_missing_capabilities_fails(self):
        # AG Phase-2 hygiene: every plugin must declare what it provides.
        self._group("wf", body="name: WF\ndescription: d\nstandalone: true\nrequires: []\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("missing required field 'capabilities'" in e for e in errs), errs)

    def test_empty_capabilities_fails(self):
        self._group("wf", body="name: WF\ndescription: d\nstandalone: true\n"
                               "requires: []\ncapabilities: []\n")
        errs = lint_src.lint_tree(self.src)
        self.assertTrue(any("'capabilities' must be non-empty" in e for e in errs), errs)


    def _hook(self, group, name, *, hosts="[claude-code]", files=()):
        d = self.src / group / "hooks" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "hook.md").write_text(
            f"---\nname: {name}\ndescription: d\nkind: hook\nsupported_hosts: {hosts}\n---\n# {name}\n",
            encoding="utf-8")
        for f in files:
            (d / f).write_text("export {}\n", encoding="utf-8")

    def test_one_hook_with_code_per_group_passes(self):
        for g in ("a", "b"):
            self._group(g)
            self._hook(g, "panel", files=["register.tsx"])
            self._hook(g, "plain", hosts="[claude-code, antigravity]")
        self.assertEqual(lint_src.lint_tree(self.src), [])

    def test_hook_with_code_is_claude_code_only(self):
        self._group("a")
        self._hook("a", "panel", hosts="[claude-code, antigravity]", files=["register.tsx"])
        errs = lint_src.lint_tree(self.src)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("claude-code as its only host", errs[0])

    def test_two_hooks_with_code_in_one_group_fail(self):
        self._group("a")
        self._hook("a", "one", files=["register.tsx"])
        self._hook("a", "two", files=["register.tsx"])
        errs = lint_src.lint_tree(self.src)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("already has a hook with code ('one')", errs[0])

    def test_hook_code_under_another_name_fails(self):
        for name in ("register.ts", "register.js", "register.jsx", "register.mjs"):
            with self.subTest(name):
                self._group("a")
                self._hook("a", name.replace(".", "-"), files=[name])
                errs = [e for e in lint_src.lint_tree(self.src) if name in e]
                self.assertEqual(len(errs), 1, errs)
                self.assertIn("must be named register.tsx", errs[0])


if __name__ == "__main__":
    unittest.main()
