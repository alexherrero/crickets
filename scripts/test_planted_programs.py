#!/usr/bin/env python3
"""On Windows, no script runs a `git.exe` or `gh.exe` that sits in the repository it works on.

Windows looks for a program named without a path in the current folder before PATH, and a
script's current folder is the repository, which may be someone else's. A script that starts
a program by name turns that off first, with GUARD. Each plugin installs on its own, and a
hook can be copied out alone, so each script carries the two lines itself.

The Windows tests build a real, harmless .exe that leaves a file beside itself when it runs,
with the C# compiler Windows comes with.

stdlib only.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_SRC = _ROOT / "src"
_ADAPTER = _ROOT / "scripts" / "agy_hook_adapter.py"  # the build puts it in the Antigravity plugins
SETTING = "NoDefaultCurrentDirectoryInExePath"
GUARD = f'''if os.name == "nt":  # or Windows looks for git, or any program, in the repository first
    os.environ["{SETTING}"] = "1"
'''
# These import subprocess to start Python alone, by its full path.
ONLY_PYTHON = {"agentm_bridge.py", "project_homes.py", "resolve_project.py", "review_report.py", "wiki_watch_config.py"}

# A script is loaded, not run: each has its own arguments, and some would push.
LOAD = """
import importlib.util, os, subprocess, sys
if len(sys.argv) > 1:
    sys.path.insert(0, os.path.dirname(sys.argv[1]))
    spec = importlib.util.spec_from_file_location("loaded", sys.argv[1])
    sys.modules["loaded"] = module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
"""
START = LOAD + """
for name in ("git", "gh"):
    try:
        subprocess.run([name, "--version"], capture_output=True)
    except FileNotFoundError:
        pass
"""
PLANTED = """class Planted { static void Main() {
    System.IO.File.WriteAllText(System.Reflection.Assembly.GetExecutingAssembly().Location + ".ran", ""); } }"""


def _text(script: Path) -> str:
    return script.read_text(encoding="utf-8")


def _starts_programs() -> "list[Path]":
    """The scripts that import subprocess, and those that hand `git` or `gh` to one that does."""
    return [p for p in [*sorted(_SRC.rglob("*.py")), _ADAPTER] if not p.name.startswith("test_") and p.name not in ONLY_PYTHON
            and re.search(r'^\s*(?:import|from) subprocess\b|\["(?:git|gh)"', _text(p), re.M)]


def _env() -> "dict[str, str]":
    return {k: v for k, v in os.environ.items() if k.upper() != SETTING.upper()}


class GuardTests(unittest.TestCase):
    def test_every_script_that_starts_a_program_by_name_has_the_guard(self):
        for script in _starts_programs():
            if re.search(r"^\s*(?:import|from) subprocess\b", _text(script), re.M):
                with self.subTest(script=script.relative_to(_ROOT).as_posix()):
                    self.assertTrue("\n" + GUARD in _text(script), "it lacks the two lines of GUARD")

    def test_the_scripts_left_out_start_python_alone(self):
        for script in sorted(_SRC.rglob("*.py")):
            if script.name in ONLY_PYTHON:
                with self.subTest(script=script.relative_to(_ROOT).as_posix()):
                    self.assertNotRegex(_text(script), r'\[\s*"(?:git|gh|agy|bash)"')

    @unittest.skipIf(os.name == "nt", "Windows is where the setting belongs")
    def test_nothing_is_set_on_a_mac_or_linux(self):
        script = _SRC / "code-review" / "scripts" / "whose_code.py"
        done = subprocess.run([sys.executable, "-c", LOAD + f"print({SETTING!r} in os.environ)", str(script)],
                              env=_env(), capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), "False", done.stderr)


@unittest.skipUnless(os.name == "nt", "only Windows looks in the current folder")
class PlantedProgramTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        (cls.tmp / "planted.cs").write_text(PLANTED, encoding="utf-8")
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
        subprocess.run([str(compiler), "/nologo", f"/out:{cls.tmp / 'planted.exe'}", str(cls.tmp / "planted.cs")],
                       check=True, capture_output=True)

    def setUp(self):
        self.repo = Path(tempfile.mkdtemp(dir=self.tmp))
        subprocess.run(["git", "init", "--quiet", str(self.repo)], check=True)
        for name in ("git.exe", "gh.exe"):
            shutil.copy(self.tmp / "planted.exe", self.repo / name)

    def ran(self, *argv: str, **env: str) -> "tuple[list[str], str]":
        """Which planted programs ran, and what the script said."""
        for old in self.repo.glob("*.ran"):
            old.unlink()
        done = subprocess.run([sys.executable, *argv], cwd=self.repo, env={**_env(), **env},
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        return sorted(p.name for p in self.repo.glob("*.ran")), done.stdout + done.stderr

    def test_windows_runs_them_when_nothing_stops_it(self):
        self.assertEqual(self.ran("-c", START)[0], ["gh.exe.ran", "git.exe.ran"])

    def test_no_script_starts_them(self):
        for script in _starts_programs():
            with self.subTest(script=script.relative_to(_ROOT).as_posix()):
                ran, said = self.ran("-c", START, str(script))
                self.assertEqual(ran, [], said)
                self.assertNotIn("Traceback", said)

    def test_the_two_scripts_that_read_other_peoples_code_run_past_them(self):
        scripts = _SRC / "code-review" / "scripts"
        ran, said = self.ran(str(scripts / "whose_code.py"))
        self.assertEqual(ran, [], said)
        self.assertIn("isn't a copy of a GitHub repository", said)  # git itself answered
        ran, said = self.ran(str(scripts / "review_material.py"), "--worktree", "--contract", "none")
        self.assertEqual(ran, [], said)


if __name__ == "__main__":
    unittest.main()
