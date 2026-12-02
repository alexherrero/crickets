#!/usr/bin/env python3
"""Tests for agentm_home.py, the one agentm locator every crickets plugin uses
(task 107).

  - the copies: every plugin that looks up agentm ships the same bytes, and no
    other plugin ships one;
  - the order: AGENTM_HOME, then ~/.local/share/agentm/current, then the
    recorded clone, then the conventional clone, each case on its own;
  - a wrong AGENTM_HOME is an error, never a fall-through;
  - the CLI's exit codes, which the .sh and .ps1 callers read;
  - no runtime file under src/ names a clone of agentm outside the helper.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
CANONICAL = ROOT / "src" / "development-lifecycle" / "scripts" / "agentm_home.py"
COPIES = ("code-review", "conventions", "design", "development-lifecycle", "diagnostics",
          "github-projects", "obsidian-vault", "privacy", "research", "tokens", "wiki")

def _bash_works() -> bool:
    """True when `bash` runs. On a Windows runner `bash` can be System32's WSL
    stub, which prints a no-distribution notice and runs nothing."""
    if shutil.which("bash") is None:
        return False
    try:
        r = subprocess.run(["bash", "-c", "echo ok"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and r.stdout.strip() == "ok"


BASH = _bash_works()


_spec = importlib.util.spec_from_file_location("agentm_home_under_test", CANONICAL)
ah = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ah)


def _tree(root: Path) -> Path:
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "scripts" / "harness_memory.py").write_text("", encoding="utf-8")
    return root


class TheCopies(unittest.TestCase):
    def test_every_copy_is_byte_identical(self):
        want = CANONICAL.read_bytes()
        for plugin in COPIES:
            with self.subTest(plugin=plugin):
                path = ROOT / "src" / plugin / "scripts" / "agentm_home.py"
                self.assertTrue(path.is_file(), f"{plugin} ships no agentm_home.py")
                self.assertEqual(path.read_bytes(), want,
                                 f"{plugin}'s agentm_home.py drifted from development-lifecycle's")

    def test_no_other_plugin_ships_one(self):
        found = sorted(p.parent.parent.name for p in (ROOT / "src").glob("*/scripts/agentm_home.py"))
        self.assertEqual(found, sorted(COPIES))

    def test_every_plugin_that_calls_it_ships_it(self):
        for caller in (ROOT / "src").rglob("*"):
            if not caller.is_file() or caller.name == "agentm_home.py" \
                    or caller.suffix not in (".py", ".sh", ".ps1"):
                continue
            if "agentm_home.py" in caller.read_text(encoding="utf-8", errors="replace"):
                plugin = caller.relative_to(ROOT / "src").parts[0]
                with self.subTest(caller=str(caller.relative_to(ROOT))):
                    self.assertIn(plugin, COPIES)


class _Home(unittest.TestCase):
    """A scratch HOME with nothing in it, and no agentm variables set."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        env = {k: v for k, v in os.environ.items()
               if k not in ("AGENTM_HOME", "AGENTM_INSTALL_PREFIX")}
        env["HOME"] = str(self.home)
        # A child process finds home from USERPROFILE on Windows, not HOME.
        env["USERPROFILE"] = str(self.home)
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        home_patch = mock.patch.object(Path, "home", return_value=self.home)
        home_patch.start()
        self.addCleanup(home_patch.stop)
        # Each test is its own "process" for the say-it-once guard.
        ah._warned = False

    @property
    def current(self) -> Path:
        return self.home / ".local" / "share" / "agentm" / "current"

    def record(self, **cfg) -> None:
        d = self.home / ".claude"
        d.mkdir(exist_ok=True)
        (d / ".agentm-config.json").write_text(json.dumps(cfg), encoding="utf-8")


class TheOrder(_Home):
    def test_nothing_is_none(self):
        self.assertIsNone(ah.locate())
        self.assertEqual(ah.dirs("scripts"), [])

    def test_agentm_home_wins_over_everything(self):
        mine = _tree(self.home / "work" / "agentm")
        _tree(self.current)
        _tree(self.home / "Antigravity" / "agentm")
        os.environ["AGENTM_HOME"] = str(mine)
        self.assertEqual(ah.locate(), mine)
        self.assertEqual(ah.dirs("scripts"), [mine / "scripts"])

    def test_a_wrong_agentm_home_never_falls_through(self):
        _tree(self.current)
        os.environ["AGENTM_HOME"] = str(self.home / "missing")
        with self.assertRaises(ah.AgentmHomeError):
            ah.locate()
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(ah.dirs("scripts"), [])
        self.assertIn("AGENTM_HOME", err.getvalue())

    def test_the_installed_release(self):
        _tree(self.current)
        _tree(self.home / "Antigravity" / "agentm")
        self.assertEqual(ah.locate(), self.current)

    def test_a_current_that_is_not_a_tree_is_skipped(self):
        self.current.mkdir(parents=True)
        legacy = _tree(self.home / "Antigravity" / "agentm")
        self.assertEqual(ah.locate(), legacy)

    def test_the_recorded_clone(self):
        clone = _tree(self.home / "src" / "agentm")
        _tree(self.home / "Antigravity" / "agentm")
        self.record(source_clones={"agentm": str(clone)})
        self.assertEqual(ah.locate(), clone)

    def test_the_recorded_installer_source(self):
        clone = _tree(self.home / "src" / "agentm")
        self.record(installer_source=str(clone / "install.sh"))
        self.assertEqual(ah.locate(), clone)

    def test_the_install_prefix_moves_the_record(self):
        clone = _tree(self.home / "src" / "agentm")
        prefix = self.home / "prefix"
        prefix.mkdir()
        (prefix / ".agentm-config.json").write_text(
            json.dumps({"source_clones": {"agentm": str(clone)}}), encoding="utf-8")
        os.environ["AGENTM_INSTALL_PREFIX"] = str(prefix)
        self.assertEqual(ah.locate(), clone)

    def test_a_broken_record_is_ignored(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / ".agentm-config.json").write_text("{not json", encoding="utf-8")
        self.assertIsNone(ah.locate())

    def test_the_conventional_clone_last(self):
        legacy = self.home / "Antigravity" / "agentm"
        legacy.mkdir(parents=True)
        self.assertEqual(ah.locate(), legacy)
        self.assertEqual(ah.dirs("harness/skills/memory/scripts"),
                         [legacy / "harness/skills/memory/scripts"])


class TheCli(_Home):
    def run_cli(self, *args) -> "tuple[int, str, str]":
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = ah.main(list(args))
        return rc, out.getvalue().strip(), err.getvalue()

    def test_root(self):
        _tree(self.current)
        self.assertEqual(self.run_cli("root"), (0, str(self.current), ""))

    def test_find(self):
        _tree(self.current)
        rc, out, _ = self.run_cli("find", "scripts/harness_memory.py")
        self.assertEqual((rc, out), (0, str(self.current / "scripts" / "harness_memory.py")))
        self.assertEqual(self.run_cli("find", "scripts/nope.py")[0], 1)

    def test_not_found_is_1_and_silent(self):
        self.assertEqual(self.run_cli("root"), (1, "", ""))

    def test_wrong_agentm_home_is_2(self):
        os.environ["AGENTM_HOME"] = str(self.home / "missing")
        rc, out, err = self.run_cli("root")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("not an agentm tree", err)

    def test_usage(self):
        self.assertEqual(self.run_cli()[0], 2)
        self.assertEqual(self.run_cli("find")[0], 2)

    def test_as_a_process(self):
        _tree(self.current)
        r = subprocess.run([sys.executable, str(CANONICAL), "root"],
                           capture_output=True, text=True, env=dict(os.environ))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, str(self.current)))


class TheShellCallers(_Home):
    """The .sh callers reach agentm through the helper, with no clone in HOME."""

    @unittest.skipUnless(BASH, "a working bash is required (not the Windows WSL stub)")
    def test_recent_wiki_changes_finds_the_installed_release(self):
        scripts = _tree(self.current) / "scripts"
        (scripts / "agentm_config.py").write_text(
            "import sys\nprint(sys.argv)\n", encoding="utf-8")
        (scripts / "repo_registry.py").write_text("", encoding="utf-8")
        sh = ROOT / "src" / "wiki" / "scripts" / "recent-wiki-changes.sh"
        probe = ("eval \"$(sed -n '/^_find_agentm_script()/,/^}/p' \"$1\")\"; "
                 "SCRIPT_DIR=\"$(dirname \"$1\")\"; _find_agentm_script repo_registry.py")
        env = {k: v for k, v in os.environ.items() if k != "AGENTM_SCRIPTS_DIR"}
        r = subprocess.run(["bash", "-c", probe, "probe", str(sh)],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.stdout.strip(), str(scripts / "repo_registry.py"), r.stderr)


class ThroughAConsumer(_Home):
    """The `_agentm_dirs` loader every consumer carries."""

    def _bridge(self):
        path = ROOT / "src" / "development-lifecycle" / "scripts" / "agentm_bridge.py"
        spec = importlib.util.spec_from_file_location("bridge_for_agentm_home_test", path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def test_a_wrong_agentm_home_is_said_once_per_process(self):
        sys.modules.pop("crickets_agentm_home", None)
        self.addCleanup(sys.modules.pop, "crickets_agentm_home", None)
        bridge = self._bridge()
        os.environ["AGENTM_HOME"] = str(self.home / "typo")
        err = io.StringIO()
        with redirect_stderr(err):
            for name in ("a.py", "b.py", "c.py"):
                bridge._first_candidate(name)
        self.assertEqual(err.getvalue().count("AGENTM_HOME"), 1, err.getvalue())

    def test_the_installed_release_reaches_the_bridge(self):
        _tree(self.current)
        (self.current / "scripts" / "process_seam.py").write_text("", encoding="utf-8")
        bridge = self._bridge()
        os.environ.pop("AGENTM_SCRIPTS_DIR", None)
        self.assertEqual(bridge.find_seam(),
                         (self.current / "scripts" / "process_seam.py").resolve())

    @unittest.skipUnless(BASH, "a working bash is required (not the Windows WSL stub)")
    def test_a_shell_caller_shows_the_wrong_agentm_home(self):
        sh = ROOT / "src" / "wiki" / "scripts" / "recent-wiki-changes.sh"
        probe = ("eval \"$(sed -n '/^_find_agentm_script()/,/^}/p' \"$1\")\"; "
                 "SCRIPT_DIR=\"$(dirname \"$1\")\"; _find_agentm_script repo_registry.py")
        env = {k: v for k, v in os.environ.items() if k != "AGENTM_SCRIPTS_DIR"}
        env["AGENTM_HOME"] = str(self.home / "typo")
        r = subprocess.run(["bash", "-c", probe, "probe", str(sh)],
                           capture_output=True, text=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "")
        self.assertIn("not an agentm tree", r.stderr)


class TheMinimumVersion(_Home):
    """An installed agentm older than MIN_AGENTM is refused, with the minimum
    named; equal, newer and unversioned (a clone) trees are used; an absent
    agentm stays a quiet skip (crickets task 107, step 7)."""

    def release(self, v: "str | None") -> Path:
        root = _tree(self.current)
        if v is not None:
            (root / "VERSION").write_text(f"{v}\n{'c' * 40}\n", encoding="utf-8")
        (root / "scripts" / "process_seam.py").write_text("", encoding="utf-8")
        return root

    def older(self) -> str:
        major, minor, patch = (int(x) for x in ah.MIN_AGENTM.split("."))
        return f"{major}.{minor - 1}.{patch}" if minor else f"{major - 1}.99.0"

    def newer(self) -> str:
        major, minor, patch = (int(x) for x in ah.MIN_AGENTM.split("."))
        return f"{major}.{minor}.{patch + 1}"

    def bridge_main(self, *argv) -> "tuple[int, str]":
        path = ROOT / "src" / "development-lifecycle" / "scripts" / "agentm_bridge.py"
        os.environ.pop("AGENTM_SCRIPTS_DIR", None)
        r = subprocess.run([sys.executable, str(path), *argv], capture_output=True, text=True,
                           env=dict(os.environ), timeout=60)
        return r.returncode, r.stderr

    def test_older_is_refused_naming_the_minimum(self):
        root = self.release(self.older())
        self.assertIn(f"needs agentm {ah.MIN_AGENTM} or newer", ah.too_old(root))
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(ah.dirs("scripts"), [])
        self.assertIn(ah.MIN_AGENTM, err.getvalue())

    def test_the_bridge_exits_non_zero_naming_the_minimum(self):
        self.release(self.older())
        rc, err = self.bridge_main("capability", "adversarial-review")
        self.assertEqual(rc, 5)
        self.assertIn(f"crickets needs agentm {ah.MIN_AGENTM} or newer", err)

    def test_every_verb_is_refused(self):
        self.release(self.older())
        rc, _ = self.bridge_main("phase-dispatch", "post-work")
        self.assertEqual(rc, 5)

    def test_equal_is_used(self):
        root = self.release(ah.MIN_AGENTM)
        self.assertIsNone(ah.too_old(root))
        self.assertEqual(ah.dirs("scripts"), [root / "scripts"])
        rc, err = self.bridge_main("capability", "adversarial-review")
        self.assertNotEqual(rc, 5, err)

    def test_newer_is_used(self):
        root = self.release(self.newer())
        self.assertIsNone(ah.too_old(root))
        self.assertEqual(ah.dirs("scripts"), [root / "scripts"])
        self.assertEqual(TheCli.run_cli(self, "version"), (0, self.newer(), ""))

    def test_a_tree_without_version_is_a_clone_and_is_used(self):
        root = self.release(None)
        self.assertIsNone(ah.too_old(root))
        self.assertEqual(TheCli.run_cli(self, "version"), (0, "unknown", ""))

    def test_a_candidate_or_build_suffix_counts_as_its_release(self):
        for v in (f"{ah.MIN_AGENTM}-rc1", f"{self.newer()}+build.7"):
            with self.subTest(version=v):
                self.assertIsNone(ah.too_old(self.release(v)))
        self.assertIsNotNone(ah.too_old(self.release(f"{self.older()}-rc9")))

    def test_resolve_project_passes_the_too_old_message_on(self):
        path = ROOT / "src" / "development-lifecycle" / "scripts" / "resolve_project.py"
        spec = importlib.util.spec_from_file_location("resolve_project_version_test", path)
        rp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rp)
        bridge = self.home / "bridge.py"
        bridge.write_text("import sys\nsys.stderr.write('agentm: needs 10.12.0\\n')\nsys.exit(5)\n")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(rp.list_registered_repos(bridge=bridge), [])
        self.assertIn("needs 10.12.0", err.getvalue())

    def test_an_unreadable_version_is_too_old(self):
        root = self.release("not-a-version")
        self.assertIsNotNone(ah.too_old(root))

    def test_absent_agentm_is_still_a_quiet_skip(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(ah.dirs("scripts"), [])
        self.assertEqual(err.getvalue(), "")
        rc, err = self.bridge_main("capability", "adversarial-review")
        self.assertEqual(rc, 1, err)

    def test_the_library_bridges_treat_it_as_absent_and_say_why(self):
        root = self.release(self.older())
        (root / "harness" / "skills" / "memory" / "scripts").mkdir(parents=True)
        (root / "harness" / "skills" / "memory" / "scripts" / "recall.py").write_text("")
        os.environ.pop("AGENTM_SCRIPTS_DIR", None)
        for plugin in ("diagnostics", "research"):
            with self.subTest(plugin=plugin):
                sys.modules.pop("crickets_agentm_home", None)
                self.addCleanup(sys.modules.pop, "crickets_agentm_home", None)
                path = ROOT / "src" / plugin / "scripts" / "agentm_bridge.py"
                spec = importlib.util.spec_from_file_location(f"{plugin}_bridge_version", path)
                bridge = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(bridge)
                err = io.StringIO()
                with redirect_stderr(err):
                    self.assertIsNone(bridge._find_memory_scripts_dir())
                self.assertIn(ah.MIN_AGENTM, err.getvalue())

    def test_the_cli_version_verb_exits_5_when_too_old(self):
        self.release(self.older())
        rc, out, err = TheCli.run_cli(self, "version")
        self.assertEqual((rc, out), (5, ""))
        self.assertIn(ah.MIN_AGENTM, err)

    def test_an_explicit_scripts_dir_is_not_judged(self):
        self.release(self.older())
        path = ROOT / "src" / "development-lifecycle" / "scripts" / "agentm_bridge.py"
        env = dict(os.environ, AGENTM_SCRIPTS_DIR=str(self.home / "nowhere"))
        r = subprocess.run([sys.executable, str(path), "capability", "x"],
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertNotEqual(r.returncode, 5, r.stderr)


class NoClonePathOutsideTheHelper(unittest.TestCase):
    """`git grep` for the conventional clone finds only the helper's marked
    fallback among the files crickets ships."""

    def test_only_the_helper_names_the_clone(self):
        r = subprocess.run(
            ["git", "grep", "-l", "-E",
             r"Antigravity[/\\\"', ]+agentm|\"Antigravity\", *\"agentm\"|\.\./agentm/scripts",
             "--", "src", "bootstrap.sh"],
            cwd=ROOT, capture_output=True, text=True)
        if r.returncode not in (0, 1):
            self.skipTest(f"git grep unavailable: {r.stderr.strip()}")
        hits = [h for h in r.stdout.split() if not h.endswith(".md")
                and not h.endswith("group.yaml")
                and not h.endswith("scripts/agentm_home.py")]
        self.assertEqual(hits, [], "a runtime file names a clone of agentm; use agentm_home.py")


if __name__ == "__main__":
    unittest.main()
