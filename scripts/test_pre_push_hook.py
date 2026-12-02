#!/usr/bin/env python3
"""Tests for the privacy plugin's pre-push hook (src/privacy/templates/hooks/pre-push).

Since crickets task 107 the hook finds check-no-pii.sh in the installed privacy
plugin, never in a clone of crickets, and blocks the push when it finds none:

  - found: Claude Code's recorded install path, then Antigravity's copy;
  - override: $AGENT_TOOLKIT_PATH wins over both;
  - missing: exit 1, and the output names the command that fixes it;
  - a finding from the scanner still blocks, and a clean scan passes.

Every case runs in a scratch HOME and CLAUDE_CONFIG_DIR with a stub scanner,
so no real install or clone is read.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "src" / "privacy" / "templates" / "hooks" / "pre-push"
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


PUSH = "refs/heads/x 1111111111111111111111111111111111111111 refs/heads/x 0000000000000000000000000000000000000000\n"


@unittest.skipUnless(BASH, "a working bash is required (not the Windows WSL stub)")
class PrePush(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = self.tmp / "home"
        self.cfg = self.home / ".claude"
        (self.cfg / "plugins").mkdir(parents=True)
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("AGENT_TOOLKIT_PATH", "CLAUDE_CONFIG_DIR")}
        self.env.update(HOME=str(self.home), CLAUDE_CONFIG_DIR=str(self.cfg))

    def scanner(self, root: Path, exit_code: int = 0, tag: str = "scanner") -> Path:
        path = root / "scripts" / "check-no-pii.sh"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'#!/usr/bin/env bash\necho "{tag} ran $*" >&2\nexit {exit_code}\n',
                        encoding="utf-8")
        return path

    def claude_install(self, exit_code: int = 0) -> Path:
        install = self.cfg / "plugins" / "cache" / "crickets" / "privacy" / "1.0.2"
        self.scanner(install, exit_code, tag="claude")
        (self.cfg / "plugins" / "installed_plugins.json").write_text(json.dumps({
            "version": 2,
            "plugins": {"privacy@crickets": [{"scope": "user", "installPath": str(install),
                                              "version": "1.0.2"}]},
        }), encoding="utf-8")
        return install

    def push(self) -> subprocess.CompletedProcess:
        return subprocess.run(["bash", str(HOOK), "origin", "url"], input=PUSH, env=self.env,
                              capture_output=True, text=True, cwd=self.tmp, timeout=60)

    def test_found_in_the_claude_install(self):
        self.claude_install()
        r = self.push()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("claude ran --all", r.stderr)

    def test_found_in_the_antigravity_copy(self):
        self.scanner(self.home / ".gemini" / "config" / "plugins" / "privacy", tag="agy")
        r = self.push()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("agy ran --all", r.stderr)

    def test_claude_comes_before_antigravity(self):
        self.claude_install()
        self.scanner(self.home / ".gemini" / "config" / "plugins" / "privacy", tag="agy")
        self.assertIn("claude ran", self.push().stderr)

    def test_a_stale_record_is_not_a_scanner(self):
        install = self.claude_install()
        shutil.rmtree(install)
        r = self.push()
        self.assertEqual(r.returncode, 1)
        self.assertIn("BLOCKED", r.stderr)

    def test_override_wins(self):
        self.claude_install()
        self.scanner(self.tmp / "toolkit", tag="override")
        self.env["AGENT_TOOLKIT_PATH"] = str(self.tmp / "toolkit")
        r = self.push()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("override ran", r.stderr)

    def test_an_override_without_a_scanner_falls_to_the_install(self):
        self.claude_install()
        self.env["AGENT_TOOLKIT_PATH"] = str(self.tmp / "empty")
        self.assertIn("claude ran", self.push().stderr)

    def test_missing_blocks_and_names_the_fix(self):
        r = self.push()
        self.assertEqual(r.returncode, 1)
        self.assertIn("BLOCKED", r.stderr)
        self.assertIn("claude plugin install privacy@crickets", r.stderr)

    def test_no_clone_is_looked_up(self):
        # A crickets clone where the old hook looked is not a scanner any more.
        self.scanner(self.home / "Antigravity" / "crickets", tag="clone")
        r = self.push()
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("clone ran", r.stderr)

    def test_a_finding_blocks(self):
        self.claude_install(exit_code=1)
        r = self.push()
        self.assertEqual(r.returncode, 1)
        self.assertIn("PII findings", r.stderr)

    def test_an_existing_branch_scans_the_range(self):
        self.claude_install()
        rng = "refs/heads/x 2222222222222222222222222222222222222222 refs/heads/x 3333333333333333333333333333333333333333\n"
        r = subprocess.run(["bash", str(HOOK), "origin", "url"], input=rng, env=self.env,
                           capture_output=True, text=True, cwd=self.tmp, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--diff 3333333333333333333333333333333333333333..2222222222222222222222222222222222222222", r.stderr)


if __name__ == "__main__":
    unittest.main()
