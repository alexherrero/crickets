#!/usr/bin/env python3
"""CRICKETS_HOOKS=off: every crickets hook skips (plan 225, audit U31).

agy has no flag that turns hooks off, so an unattended `agy -p` call (cross-review,
prose-pass, the nightly lesson compile) would run every crickets hook. Each hook's
entry script reads this one variable and exits 0 before it reads its payload.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
# Installers, checkers and git-hook dispatchers are not events agy fires.
NOT_EVENT_ENTRY = {"install-global.sh", "install-global.ps1", "check-global.sh", "check-global.ps1",
                   "git-hook-dispatch.sh"}


def entry_scripts(suffix: str):
    return sorted(p for p in SRC.glob(f"*/hooks/*/*{suffix}") if p.name not in NOT_EVENT_ENTRY)


PAYLOAD = '{"session_id":"s","cwd":"/nonexistent","tool_name":"Bash","tool_input":{"command":"git push --force"}}'


class HooksOff(unittest.TestCase):
    def test_there_are_hooks_to_check(self):
        self.assertGreaterEqual(len(entry_scripts(".sh")), 8)

    def test_every_bash_hook_reads_the_switch(self):
        for p in entry_scripts(".sh"):
            text = p.read_text(encoding="utf-8")
            self.assertRegex(text, r'\[\[ "\$\{CRICKETS_HOOKS:-\}" == off \]\] && exit 0', p.as_posix())

    def test_every_powershell_hook_reads_the_switch(self):
        for p in entry_scripts(".ps1"):
            text = p.read_text(encoding="utf-8")
            self.assertRegex(text, r"\$env:CRICKETS_HOOKS -eq 'off'", p.as_posix())

    def test_every_hook_with_a_bash_twin_has_a_powershell_twin_with_the_switch(self):
        sh = {p.with_suffix("").as_posix() for p in entry_scripts(".sh")}
        ps = {p.with_suffix("").as_posix() for p in entry_scripts(".ps1")}
        self.assertEqual(sh, ps)

    # On Windows runners `bash` is WSL's launcher, not Git Bash, so the bash hooks run
    # on POSIX only; their PowerShell twins run wherever `pwsh` is on PATH.
    @unittest.skipIf(os.name == "nt", "bash hook -- POSIX only")
    def test_a_bash_hook_with_the_switch_on_exits_zero_and_prints_nothing(self):
        payload = PAYLOAD
        env = {**os.environ, "CRICKETS_HOOKS": "off", "HOME": "/nonexistent-home"}
        for p in entry_scripts(".sh"):
            r = subprocess.run(["bash", str(p)], input=payload, capture_output=True, text=True,
                               env=env, timeout=30, cwd="/")
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), p.as_posix())

    @unittest.skipUnless(shutil.which("pwsh"), "pwsh not on PATH")
    def test_a_powershell_hook_with_the_switch_on_exits_zero_and_prints_nothing(self):
        env = {**os.environ, "CRICKETS_HOOKS": "off"}
        with tempfile.TemporaryDirectory() as tmp:
            for p in entry_scripts(".ps1"):
                r = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(p)], input=PAYLOAD,
                                   capture_output=True, text=True, encoding="utf-8", env=env, timeout=60, cwd=tmp)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), p.as_posix())

    def test_the_switch_is_exact(self):
        # Only `off` turns hooks off; any other value leaves them running.
        for p in entry_scripts(".sh"):
            self.assertNotRegex(p.read_text(encoding="utf-8"), re.compile(r"CRICKETS_HOOKS:-\}\" ==? (on|1|true)"))


if __name__ == "__main__":
    unittest.main()
