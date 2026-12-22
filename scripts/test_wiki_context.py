#!/usr/bin/env python3
"""Tests for wiki_context.py: wiki-author's context step, with and without agentm.

agentm#814: a missing script must mean "no vault", never "vault found", and the
step must not run whatever scripts/ the current repo happens to hold.
"""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import no_harness_fixture as nhf  # noqa: E402

SCRIPT = ROOT / "src" / "wiki" / "scripts" / "wiki_context.py"
SKILL = ROOT / "src" / "wiki" / "skills" / "wiki-author" / "SKILL.md"
DOCUMENTER = ROOT / "src" / "wiki" / "agents" / "documenter.md"

_REGISTRY = """import json
print(json.dumps({"repos": [
    {"slug": "demo", "root_path": "/r/demo", "wiki_path": "/r/demo/docs"},
    {"slug": "bare", "root_path": "/r/bare"}]}))
"""


class _Case(unittest.TestCase):
    no_home = False

    def setUp(self):
        self.p = nhf.ScratchProject(no_home=self.no_home)
        self.addCleanup(nhf.shutil.rmtree, self.p.root, ignore_errors=True)
        self.home = self.p.root / "home"
        self.home.mkdir()

    def run_verb(self, *args, agentm=True, vault=True, cwd=None):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("AGENTM_", "MEMORY_"))}
        env.update(HOME=str(self.home), USERPROFILE=str(self.home), PYTHONIOENCODING="utf-8")
        if agentm:
            env["AGENTM_SCRIPTS_DIR"] = str(self.p.agentm)
        if vault:
            env["MEMORY_ROOT"] = str(self.p.vault)
        r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                           cwd=cwd or self.p.repo, env=env, timeout=60)
        out = r.stdout.decode("utf-8")
        return r.returncode, [tuple(x.split("\t")) for x in out.splitlines()], r.stderr.decode("utf-8")

    def note(self, *parts):
        path = self.p.vault.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# note\n", encoding="utf-8")
        return path


class WithoutAgentm(_Case):
    def test_context_says_no_vault(self):
        self.note("standards", "voice", "plain.md")  # a vault alone is not agentm
        rc, lines, err = self.run_verb("context", agentm=False)
        self.assertEqual((rc, lines), (1, []))
        self.assertIn("no vault", err)

    def test_repos_says_no_vault(self):
        rc, lines, err = self.run_verb("repos", agentm=False)
        self.assertEqual((rc, lines), (1, []))
        self.assertIn("no vault", err)

    def test_the_current_repos_own_scripts_are_never_run(self):
        scripts = self.p.repo / "scripts"
        scripts.mkdir()
        for name in ("harness_memory.py", "process_seam.py", "repo_registry.py"):
            (scripts / name).write_text("open('RAN', 'w').close()\nprint('/found')\n", encoding="utf-8")
        for verb in ("context", "repos"):
            rc, lines, _ = self.run_verb(verb, agentm=False)
            self.assertEqual((rc, lines), (1, []), verb)
        self.assertFalse((self.p.repo / "RAN").exists())

    def test_agentm_with_no_vault_is_no_vault(self):
        rc, lines, err = self.run_verb("context", vault=False)
        self.assertEqual((rc, lines), (1, []))
        self.assertIn("no vault", err)


class WithAgentm(_Case):
    def test_context_names_voice_and_design_notes(self):
        voice = self.note("standards", "voice", "plain.md")
        own = self.note("projects", "demo", "wiki-style", "ours.md")
        design = self.note("projects", "demo", "designs", "shape.md")
        rc, lines, _ = self.run_verb("context")
        self.assertEqual(rc, 0)
        self.assertEqual([(k, Path(p).resolve()) for k, p in lines],
                         [("voice", voice), ("project-voice", own), ("design", design)])

    def test_repos_lists_each_repo_and_its_wiki(self):
        (self.p.agentm / "repo_registry.py").write_text(_REGISTRY, encoding="utf-8")
        rc, lines, _ = self.run_verb("repos")
        self.assertEqual(rc, 0)
        self.assertEqual(lines, [("demo", "/r/demo", "/r/demo/docs"),
                                 ("bare", "/r/bare", str(Path("/r/bare") / "wiki"))])


class AProjectAgentmDoesNotKnow(_Case):
    no_home = True

    def test_the_voice_lessons_still_come(self):
        voice = self.note("standards", "voice", "plain.md")
        rc, lines, err = self.run_verb("context")
        self.assertEqual(rc, 2)
        self.assertEqual([(k, Path(p).resolve()) for k, p in lines], [("voice", voice)])
        self.assertIn("no project", err)


class TheCallers(unittest.TestCase):
    def test_both_callers_use_it_and_neither_calls_the_dead_verb(self):
        for path in (SKILL, DOCUMENTER):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertIn("scripts/wiki_context.py\" context", text)
                self.assertIn("scripts/wiki_context.py\" repos", text)
                self.assertNotIn("documenter-context", text)


if __name__ == "__main__":
    unittest.main()
