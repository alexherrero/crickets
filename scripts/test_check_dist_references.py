#!/usr/bin/env python3
"""Tests for scripts/check-dist-references.py (R2.1 / cricketsPluginsB#3).

A synthetic fixture dist/ tree proves the classifier: a dangling relative
markdown link is caught, a sibling-plugin ${CLAUDE_PLUGIN_ROOT}/../other
reference resolves cleanly, and a template placeholder (<link>, bare wiki
page slug) is never mistaken for a real path.
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

_SPEC = importlib.util.spec_from_file_location("check_dist_references", _HERE / "check-dist-references.py")
assert _SPEC and _SPEC.loader
cdr = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cdr)  # type: ignore[union-attr]


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TestFindDanglingReferences(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dist = Path(self._tmp.name) / "dist"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_clean_tree_finds_nothing(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "demo" / "skills" / "x" / "SKILL.md",
               "See [the guide](../y.md).\n")
        _write(self.dist / "claude-code" / "plugins" / "demo" / "skills" / "y.md", "# y\n")
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(findings, [])

    def test_dangling_relative_link_is_caught(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "demo" / "agents" / "a.md",
               "Templates in [here](../does-not-exist.md).\n")
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["plugin"], "demo")
        self.assertEqual(findings[0]["target"], "../does-not-exist.md")
        self.assertFalse(findings[0]["grandfathered"])

    def test_link_escaping_the_plugin_tree_is_dangling_even_if_file_exists_elsewhere(self) -> None:
        # A markdown link escaping to a sibling plugin is dangling even when
        # the file exists in this flat tree — Claude Code's versioned plugin
        # cache has no such path. The same holds for ${CLAUDE_PLUGIN_ROOT}/..
        # (see the sibling-plugin test below).
        _write(self.dist / "claude-code" / "plugins" / "demo" / "hooks" / "h.md",
               "See [sibling](../../other/README.md).\n")
        _write(self.dist / "claude-code" / "plugins" / "other" / "README.md", "# other\n")
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["target"], "../../other/README.md")

    def test_plugin_root_var_reaching_a_sibling_plugin_is_dangling(self) -> None:
        # The file exists in this flat tree, but Claude Code installs each
        # plugin at cache/<marketplace>/<plugin>/<version>/, where
        # ${CLAUDE_PLUGIN_ROOT}/../other names nothing. The documenter's prose
        # pass degraded on every dispatch through exactly this path.
        _write(self.dist / "claude-code" / "plugins" / "demo" / "commands" / "c.md",
               "Run `python3 ${CLAUDE_PLUGIN_ROOT}/../other/scripts/tool.py`.\n")
        _write(self.dist / "claude-code" / "plugins" / "other" / "scripts" / "tool.py", "# tool\n")
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["target"], "${CLAUDE_PLUGIN_ROOT}/../other/scripts/tool.py")

    def test_plugin_root_var_reaching_the_sibling_resolver_resolves_cleanly(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "demo" / "commands" / "c.md",
               "Run `python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/sibling_plugin.py\" other scripts/tool.py`.\n")
        _write(self.dist / "claude-code" / "plugins" / "demo" / "scripts" / "sibling_plugin.py", "# resolver\n")
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(findings, [])

    def test_antigravity_fallback_valid_missing_and_wrong_slug(self) -> None:
        _write(self.dist / "antigravity" / "plugins" / "demo" / "scripts" / "ok.py", "# ok\n")
        _write(self.dist / "antigravity" / "plugins" / "other" / "scripts" / "ok.py", "# other\n")
        _write(
            self.dist / "antigravity" / "plugins" / "demo" / "skills" / "good" / "SKILL.md",
            'Run `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/demo}/scripts/ok.py"`.\n',
        )
        self.assertEqual(cdr.find_dangling_references(self.dist), [])

        _write(
            self.dist / "antigravity" / "plugins" / "demo" / "skills" / "bad-rel" / "SKILL.md",
            'Run `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/demo}/scripts/missing.py"`.\n',
        )
        _write(
            self.dist / "antigravity" / "plugins" / "demo" / "skills" / "bad-slug" / "SKILL.md",
            'Run `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/other}/scripts/ok.py"`.\n',
        )
        _write(
            self.dist / "antigravity" / "plugins" / "demo" / "skills" / "bad-fb" / "SKILL.md",
            'Run `python3 "${CLAUDE_PLUGIN_ROOT:-src/demo}/scripts/ok.py"`.\n',
        )
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(len(findings), 3)
        self.assertEqual({f["file"] for f in findings}, {
            "skills/bad-rel/SKILL.md",
            "skills/bad-slug/SKILL.md",
            "skills/bad-fb/SKILL.md",
        })

    def test_quoted_and_nested_brace_plugin_root_references(self) -> None:
        _write(self.dist / "antigravity" / "plugins" / "demo" / "scripts" / "ok.py", "# ok\n")
        _write(
            self.dist / "antigravity" / "plugins" / "demo" / "skills" / "ok-quoted" / "SKILL.md",
            'Run `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/demo}"/scripts/ok.py`.\n',
        )
        self.assertEqual(cdr.find_dangling_references(self.dist), [])

        _write(
            self.dist / "antigravity" / "plugins" / "demo" / "skills" / "bad-quoted-unguarded" / "SKILL.md",
            'Run `python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/missing.py`.\n',
        )
        _write(
            self.dist / "antigravity" / "plugins" / "demo" / "skills" / "bad-quoted-missing" / "SKILL.md",
            'Run `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/demo}"/scripts/missing.py`.\n',
        )
        _write(
            self.dist / "antigravity" / "plugins" / "demo" / "skills" / "bad-nested" / "SKILL.md",
            'Run `python3 "${CLAUDE_PLUGIN_ROOT:-${OTHER}/x}"/scripts/ok.py`.\n',
        )
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual({f["file"] for f in findings}, {
            "skills/bad-quoted-unguarded/SKILL.md",
            "skills/bad-quoted-missing/SKILL.md",
            "skills/bad-nested/SKILL.md",
        })

    def test_plugin_root_var_reaching_outside_the_host_plugins_tree_is_dangling(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "demo" / "commands" / "c.md",
               "Run `python3 ${CLAUDE_PLUGIN_ROOT}/../../not-a-plugin.py`.\n")
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(len(findings), 1)
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/", findings[0]["target"])

    def test_placeholders_are_never_flagged(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "demo" / "templates" / "t.md",
               "See [Overview](Overview) and [x](<link>) and {{commit_url}} "
               "and `${CLAUDE_PLUGIN_ROOT}/…` and a real [broken](../broken.md).\n")
        findings = cdr.find_dangling_references(self.dist)
        # only the one real relative-path reference should surface
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["target"], "../broken.md")

    def test_external_and_anchor_only_links_are_never_flagged(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "demo" / "a.md",
               "[web](https://example.com/x) [mail](mailto:a@example.com) [anchor](#section)\n")
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(findings, [])

    def test_known_violation_is_marked_grandfathered(self) -> None:
        # Mirror a real remaining grandfathered pair exactly (cricketsPluginsB#3's
        # documenter.md -> ../documentation.md pair was fixed + removed 2026-07-05).
        _write(self.dist / "claude-code" / "plugins" / "developer-safety" / "hooks" / "kill-switch" / "hook.md",
               "See [here](../../wiki/how-to/Use-The-Base-Hooks.md).\n")
        findings = cdr.find_dangling_references(self.dist)
        self.assertEqual(len(findings), 1)
        self.assertTrue(findings[0]["grandfathered"])


class TestMainExitCodes(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dist = Path(self._tmp.name) / "dist"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_missing_dist_exits_2(self) -> None:
        self.assertEqual(cdr.main(["--dist-root", str(self.dist)]), 2)

    def test_clean_tree_exits_0(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "demo" / "a.md", "clean\n")
        self.assertEqual(cdr.main(["--dist-root", str(self.dist)]), 0)

    def test_dangling_reference_exits_1_default_mode(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "demo" / "a.md", "[x](../gone.md)\n")
        self.assertEqual(cdr.main(["--dist-root", str(self.dist)]), 1)

    def test_grandfathered_only_exits_0_in_default_mode_but_1_in_strict(self) -> None:
        _write(self.dist / "claude-code" / "plugins" / "developer-safety" / "hooks" / "kill-switch" / "hook.md",
               "[x](../../wiki/how-to/Use-The-Base-Hooks.md)\n")
        self.assertEqual(cdr.main(["--dist-root", str(self.dist)]), 0)
        self.assertEqual(cdr.main(["--dist-root", str(self.dist), "--strict"]), 1)

    def test_real_repo_dist_is_clean_after_grandfathering(self) -> None:
        """The actual gate wired into check-all.sh: run against this repo's
        own dist/ (skips gracefully if not built) and expect a clean pass —
        the real reproduction of the plan's Task 3 Verification bullet."""
        if not cdr.DIST.is_dir():
            self.skipTest("dist/ not built — run scripts/generate.py build first")
        self.assertEqual(cdr.main([]), 0)


if __name__ == "__main__":
    unittest.main()
