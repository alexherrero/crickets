#!/usr/bin/env python3
"""Bootstrap smoke test (R2.1) — proves bootstrap.sh's own install-orchestration
logic actually works end-to-end, into a scratch $HOME, before this task no test
covered it at all.

`bootstrap.sh` is a THIN wrapper over each host's NATIVE `plugin install` — it
never parses manifests or copies primitives itself. So the thing worth proving
end-to-end is bootstrap.sh's OWN logic: `CRICKETS_SOURCE` (a test's stand-in
for the temporary checkout of the ref it installs), `default-set.json` parsing, the
per-plugin install loop for each host (continue-on-WARN), and the graceful
"neither host found" exit path.

Fakes `claude` and `agy` as recording stubs (log argv, always exit 0) rather
than the real CLIs — a smoke test must never perform a real
`claude plugin install --scope user` against the machine it runs on. `PATH` is
built from a stub-only dir + a minimal `/usr/bin:/bin` (never the real
`claude`/`agy` install location), so a test that forgets to write a stub
genuinely exercises the "host not found" path instead of silently reaching a
real host CLI.

POSIX-only (bash script) — matches the existing precedent for hook-execution
smoke tests (test_conflict_merger_hook.py).
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parent
_BOOTSTRAP = _REPO / "bootstrap.sh"
_DEFAULT_SET = _REPO / "dist" / "default-set.json"


def _write_stub(path: Path, log_path: Path) -> None:
    """A fake host CLI: appends its own argv to `log_path`, always exits 0."""
    path.write_text(
        "#!/usr/bin/env bash\n"
        f'echo "$(basename "$0") $*" >> "{log_path}"\n'
        "exit 0\n",
        encoding="utf-8",
    )
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)


@unittest.skipIf(os.name == "nt", "bootstrap.sh — POSIX bash script only")
@unittest.skipUnless(_BOOTSTRAP.is_file(), f"{_BOOTSTRAP} not present")
@unittest.skipUnless(_DEFAULT_SET.is_file(),
                      "dist/default-set.json not present — run `python3 scripts/generate.py build` first")
class TestBootstrapSmoke(unittest.TestCase):

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "calls.log"
        self.plugins = json.loads(_DEFAULT_SET.read_text(encoding="utf-8"))["plugins"]

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _log_lines(self) -> list[str]:
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.is_file() else []

    def _env(self, repo: Path = _REPO) -> dict:
        env = dict(os.environ)
        env["HOME"] = str(self.home)
        env["CRICKETS_SOURCE"] = str(repo)  # skip the network fetch — use this checkout
        env.pop("CLAUDE_CONFIG_DIR", None)
        env.pop("XDG_STATE_HOME", None)
        env.pop("AGENTM_HOME", None)
        # Stub dir first, then a minimal real PATH for python3/git/bash the
        # script itself needs — deliberately NOT the real claude/agy location.
        env["PATH"] = f"{self.bin}:/usr/bin:/bin"
        return env

    def _run(self, repo: Path = _REPO) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["bash", str(_BOOTSTRAP)], env=self._env(repo), cwd=str(self.home),
            capture_output=True, text=True, timeout=60,
        )

    def test_neither_host_present_exits_1_gracefully(self) -> None:
        result = self._run()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("claude or agy: the host the plugins go into", result.stderr)
        self.assertNotIn("is commit", result.stdout)  # said before anything is read
        self.assertEqual(self._log_lines(), [])

    def test_both_hosts_present_installs_every_default_set_plugin(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        _write_stub(self.bin / "agy", self.log)
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("recommended plugins (install order):", result.stdout)
        for p in self.plugins:
            self.assertIn(p, result.stdout)
        self.assertIn("done. Installed crickets plugins for the detected host(s).", result.stdout)

        lines = self._log_lines()
        claude_installs = [ln for ln in lines if ln.startswith("claude plugin install ")]
        agy_installs = [ln for ln in lines if ln.startswith("agy plugin install ")]
        self.assertEqual(len(claude_installs), len(self.plugins), lines)
        self.assertEqual(len(agy_installs), len(self.plugins), lines)
        for p in self.plugins:
            self.assertTrue(any(f"{p}@crickets --scope user" in ln for ln in claude_installs), lines)
            self.assertTrue(any(f"antigravity/plugins/{p}" in ln for ln in agy_installs), lines)
        self.assertTrue(any(ln.startswith("claude plugin marketplace add") for ln in lines), lines)

    def _agentm(self, version: str) -> None:
        root = self.home / ".local/share/agentm/current"
        (root / "scripts").mkdir(parents=True)
        (root / "scripts/harness_memory.py").write_text("", encoding="utf-8")
        (root / "VERSION").write_text(f"{version}\nabc\n", encoding="utf-8")

    def _installs_and_says(self, why: str) -> None:
        """Every plugin installs as before, and the watcher's one line says why it's off."""
        _write_stub(self.bin / "claude", self.log)
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        installs = [ln for ln in self._log_lines() if ln.startswith("claude plugin install ")]
        self.assertEqual(len(installs), len(self.plugins))
        self.assertIn(f"The GitHub watcher is off: {why}", result.stdout)
        self.assertIn("`/developer-workflow --check --council`", result.stdout)

    def test_without_agentm_it_installs_and_says_the_watcher_is_off(self) -> None:
        self._installs_and_says("it is part of AgentM, which isn't installed.")

    def test_with_an_agentm_too_old_it_installs_and_says_the_watcher_is_off(self) -> None:
        self._agentm("10.35.1")
        self._installs_and_says("it came with AgentM 10.36.0, and this machine has 10.35.1.")

    def test_with_only_antigravity_it_says_nothing_of_a_claude_watcher(self) -> None:
        _write_stub(self.bin / "agy", self.log)
        self.assertNotIn("GitHub watcher", self._run().stdout)

    def test_agy_installs_development_lifecycle_before_everything_requiring_it(self) -> None:
        """`agy` resolves no cross-plugin deps, so bootstrap must order the loop.
        Real-catalog check; the adversarial-name case is the next test."""
        _write_stub(self.bin / "agy", self.log)
        self.assertEqual(self._run().returncode, 0)
        installed = [ln.rsplit("/", 1)[-1] for ln in self._log_lines()
                     if ln.startswith("agy plugin install ")]
        market = json.loads(
            (_REPO / "dist" / "claude-code" / ".claude-plugin" / "marketplace.json")
            .read_text(encoding="utf-8"))
        dependents = [e["name"] for e in market["plugins"]
                      if "development-lifecycle" in (e.get("dependencies") or [])]
        self.assertTrue(dependents, "no plugin requires development-lifecycle — fixture is stale")
        base = installed.index("development-lifecycle")
        for name in dependents:
            self.assertGreater(installed.index(name), base,
                               f"{name} requires development-lifecycle but installs first: {installed}")

    def test_agy_order_holds_when_the_dependent_sorts_first_alphabetically(self) -> None:
        """The case today's catalog cannot exercise: `development-lifecycle`
        already sorts ahead of all six dependents, so alphabetical order passes
        the test above by accident. Here the dependent (`aardvark`) sorts FIRST
        and requires a capability whose provider (`zulu`) sorts LAST — and the
        capability name matches neither directory, as a renamed plugin's would.
        """
        repo = self.root / "fixture-repo"
        (repo / "scripts").mkdir(parents=True)
        (repo / "scripts" / "resolve_install_order.py").write_bytes(
            (_REPO / "scripts" / "resolve_install_order.py").read_bytes())
        dist = repo / "dist"
        (dist / "claude-code" / ".claude-plugin").mkdir(parents=True)
        (dist / "default-set.json").write_text(
            json.dumps({"plugins": ["aardvark", "zulu"]}), encoding="utf-8")
        (dist / "claude-code" / ".claude-plugin" / "marketplace.json").write_text(
            json.dumps({"name": "crickets", "plugins": [
                {"name": "aardvark", "dependencies": ["zebra-power"]},
                {"name": "zulu", "capabilities": ["zebra-power"]},
            ]}), encoding="utf-8")

        _write_stub(self.bin / "agy", self.log)
        result = self._run(repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        installed = [ln.rsplit("/", 1)[-1] for ln in self._log_lines()
                     if ln.startswith("agy plugin install ")]
        self.assertEqual(installed, ["zulu", "aardvark"], result.stdout)

    def test_missing_order_script_warns_instead_of_ordering_silently(self) -> None:
        """The fallback is catalog order — but it says so, rather than looking
        like a resolved order."""
        repo = self.root / "no-order-script"
        repo.mkdir(parents=True)
        dist = repo / "dist"
        dist.mkdir()
        (dist / "default-set.json").write_text(
            json.dumps({"plugins": ["aardvark", "zulu"]}), encoding="utf-8")

        _write_stub(self.bin / "agy", self.log)
        result = self._run(repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("installing in catalog order", result.stderr)
        installed = [ln.rsplit("/", 1)[-1] for ln in self._log_lines()
                     if ln.startswith("agy plugin install ")]
        self.assertEqual(installed, ["aardvark", "zulu"])

    def test_claude_only_installs_nothing_via_agy(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = self._log_lines()
        self.assertTrue(any(ln.startswith("claude plugin install ") for ln in lines))
        self.assertFalse(any(ln.startswith("agy ") for ln in lines))

    # ── crickets-update (task 107) ──────────────────────────────────────────

    def _marketplace(self, source: dict, installed=()) -> None:
        plugins = self.home / ".claude" / "plugins"
        plugins.mkdir(parents=True, exist_ok=True)
        (plugins / "known_marketplaces.json").write_text(
            json.dumps({"crickets": {"source": source}}), encoding="utf-8")
        (plugins / "installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {
            f"{p}@crickets": [{"scope": "user", "version": "0.0.1",
                               "installPath": str(plugins / "cache" / "crickets" / p / "0.0.1")}]
            for p in installed}}), encoding="utf-8")

    def _run_args(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run(["bash", str(_BOOTSTRAP), *args], env=self._env(),
                              cwd=str(self.home), capture_output=True, text=True, timeout=60)

    def test_adds_the_github_marketplace_at_stable(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        self.assertEqual(self._run().returncode, 0)
        self.assertIn("claude plugin marketplace add alexherrero/crickets#stable", self._log_lines())

    def test_a_release_tag_is_the_ref(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        self.assertEqual(self._run_args("v8.2.0").returncode, 0)
        self.assertIn("claude plugin marketplace add alexherrero/crickets#v8.2.0", self._log_lines())

    def test_a_bad_ref_is_refused(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        r = self._run_args("stable;rm")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self._log_lines(), [])

    def test_same_source_updates_in_place(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        first = self.plugins[0]
        self._marketplace({"source": "github", "repo": "alexherrero/crickets", "ref": "stable"},
                          installed=[first])
        self.assertEqual(self._run().returncode, 0)
        lines = self._log_lines()
        self.assertIn("claude plugin marketplace update crickets", lines)
        self.assertFalse(any("marketplace remove" in ln for ln in lines), lines)
        self.assertIn(f"claude plugin update {first}@crickets --scope user", lines)
        self.assertTrue(all(f"install {first}@" not in ln for ln in lines), lines)

    def test_another_source_is_removed_then_added(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        self._marketplace({"source": "directory", "path": "/somewhere/crickets-live/dist/claude-code"},
                          installed=self.plugins)
        r = self._run_args("v8.2.0")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = self._log_lines()
        remove = lines.index("claude plugin marketplace remove crickets")
        add = lines.index("claude plugin marketplace add alexherrero/crickets#v8.2.0")
        self.assertLess(remove, add)
        installs = [ln for ln in lines[add:] if ln.startswith("claude plugin install ")]
        self.assertEqual(len(installs), len(self.plugins), lines)
        self.assertIn("options saved for them are reset", r.stdout)

    def test_another_github_ref_is_removed_then_added(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        self._marketplace({"source": "github", "repo": "alexherrero/crickets", "ref": "v8.2.0"},
                          installed=["privacy"])
        self.assertEqual(self._run().returncode, 0)
        lines = self._log_lines()
        self.assertIn("claude plugin marketplace remove crickets", lines)
        self.assertIn("claude plugin marketplace add alexherrero/crickets#stable", lines)

    def test_the_source_is_read_without_the_checker(self) -> None:
        # A ref with no scripts/install_check.py and none kept: the move still
        # sees the marketplace that is there and replaces it.
        _write_stub(self.bin / "claude", self.log)
        old = self.root / "old-release"
        (old / "dist").mkdir(parents=True)
        (old / "dist" / "default-set.json").write_text(json.dumps({"plugins": ["privacy"]}))
        self._marketplace({"source": "github", "repo": "alexherrero/crickets", "ref": "stable"},
                          installed=["privacy"])
        r = subprocess.run(["bash", str(_BOOTSTRAP), "v8.2.0"], env=self._env(old),
                           cwd=str(self.home), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("claude plugin marketplace remove crickets", self._log_lines())

    def _failing_stub(self, name: str, fail_on: str) -> None:
        """A host stub that logs like the others and exits 1 when its argv
        contains `fail_on`."""
        path = self.bin / name
        path.write_text(
            "#!/usr/bin/env bash\n"
            f'echo "$(basename "$0") $*" >> "{self.log}"\n'
            f'case "$*" in *"{fail_on}"*) exit 1 ;; esac\n'
            "exit 0\n", encoding="utf-8")
        path.chmod(0o755)

    def test_a_failed_add_puts_the_old_source_back(self) -> None:
        self._failing_stub("claude", "add alexherrero/crickets#v9.9.9")
        self._marketplace({"source": "github", "repo": "alexherrero/crickets", "ref": "stable"},
                          installed=["privacy", "wiki"])
        r = self._run_args("v9.9.9")
        self.assertEqual(r.returncode, 1)
        lines = self._log_lines()
        i = lines.index("claude plugin marketplace add alexherrero/crickets#v9.9.9")
        self.assertEqual(lines[i + 1], "claude plugin marketplace add alexherrero/crickets#stable")
        self.assertIn("claude plugin install privacy@crickets --scope user", lines[i + 2:])
        self.assertIn("claude plugin install wiki@crickets --scope user", lines[i + 2:])
        self.assertIn("putting alexherrero/crickets#stable back", r.stderr)

    def test_a_folder_source_is_put_back_as_a_folder(self) -> None:
        self._failing_stub("claude", "add alexherrero/crickets#stable")
        self._marketplace({"source": "directory", "path": "/somewhere/crickets-live/dist/claude-code"})
        self.assertEqual(self._run().returncode, 1)
        self.assertIn("claude plugin marketplace add /somewhere/crickets-live/dist/claude-code",
                      self._log_lines())

    def test_odd_registry_json_does_not_stop_the_run(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        plugins = self.home / ".claude" / "plugins"
        plugins.mkdir(parents=True)
        (plugins / "known_marketplaces.json").write_text("[]")
        (plugins / "installed_plugins.json").write_text('{"plugins": {"a@crickets": "x"}}')
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("claude plugin marketplace add alexherrero/crickets#stable", self._log_lines())

    def test_a_failed_agy_install_records_no_commit(self) -> None:
        self._failing_stub("agy", "plugins/privacy")
        r = self._run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("not recording", r.stderr)
        self.assertFalse((self.home / ".local" / "state" / "crickets" / "antigravity.json").exists())

    def test_help_works_through_a_pipe(self) -> None:
        r = subprocess.run(["bash", "-s", "--", "--help"], input=_BOOTSTRAP.read_text(),
                           env=self._env(), cwd=str(self.home), capture_output=True,
                           text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("crickets-update --check", r.stdout)

    def test_a_piped_run_keeps_its_script_from_the_hosts(self) -> None:
        # Under `curl | bash` the script is stdin; a host CLI that reads stdin
        # must not eat the rest of it.
        stub = self.bin / "claude"
        stub.write_text("#!/usr/bin/env bash\n"
                        f'echo "claude $*" >> "{self.log}"\ncat >/dev/null\nexit 0\n')
        stub.chmod(0o755)
        r = subprocess.run(["bash", "-s"], input=_BOOTSTRAP.read_text(), env=self._env(),
                           cwd=str(self.home), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("==> done.", r.stdout)

    def test_crickets_update_replaces_itself_mid_run(self) -> None:
        # The installed updater is longer than the one it installs; bash must
        # not read the rest of the run from the new file.
        _write_stub(self.bin / "claude", self.log)
        tool = self.home / ".local" / "bin" / "crickets-update"
        tool.parent.mkdir(parents=True)
        tool.write_text("#!/usr/bin/env bash\n" + "# padding\n" * 400
                        + _BOOTSTRAP.read_text().split("\n", 1)[1])
        tool.chmod(0o755)
        r = subprocess.run(["bash", str(tool)], env=self._env(), cwd=str(self.home),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("==> done.", r.stdout)
        self.assertEqual(tool.read_bytes(), _BOOTSTRAP.read_bytes())

    def test_installs_crickets_update(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        self.assertEqual(self._run().returncode, 0)
        tool = self.home / ".local" / "bin" / "crickets-update"
        self.assertTrue(tool.is_file())
        self.assertTrue(os.access(tool, os.X_OK))
        self.assertEqual(tool.read_bytes(), _BOOTSTRAP.read_bytes())

    def test_keeps_the_checker_for_an_older_release(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        self.assertEqual(self._run().returncode, 0)
        kept = self.home / ".local" / "share" / "crickets" / "install_check.py"
        self.assertEqual(kept.read_bytes(), (_REPO / "scripts" / "install_check.py").read_bytes())
        # A release that predates the checker: the kept copy answers, and the
        # newer crickets-update stays.
        old = self.root / "old-release"
        (old / "dist").mkdir(parents=True)
        (old / "dist" / "default-set.json").write_text(json.dumps({"plugins": ["privacy"]}))
        (old / "bootstrap.sh").write_text("# an older bootstrap\n")
        self._marketplace({"source": "github", "repo": "alexherrero/crickets", "ref": "stable"},
                          installed=["privacy"])
        r = subprocess.run(
            ["bash", str(_BOOTSTRAP), "v8.2.0"], env=self._env(old), cwd=str(self.home),
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = self._log_lines()
        self.assertIn("claude plugin marketplace remove crickets", lines)
        self.assertIn("claude plugin marketplace add alexherrero/crickets#v8.2.0", lines)
        self.assertEqual((self.home / ".local" / "bin" / "crickets-update").read_bytes(),
                         _BOOTSTRAP.read_bytes())

    def test_records_the_commit_agy_got(self) -> None:
        _write_stub(self.bin / "agy", self.log)
        self.assertEqual(self._run().returncode, 0)
        rec = json.loads((self.home / ".local" / "state" / "crickets" / "antigravity.json")
                         .read_text(encoding="utf-8"))
        self.assertEqual(rec["ref"], "stable")
        self.assertRegex(rec["commit"], r"^([0-9a-f]{40}|unknown)$")

    def test_check_changes_nothing(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        _write_stub(self.bin / "agy", self.log)
        r = self._run_args("--check")
        self.assertIn("claude-code: no crickets plugins", r.stdout)
        self.assertEqual(self._log_lines(), [])
        self.assertFalse((self.home / ".local" / "bin" / "crickets-update").exists())

    def test_the_checkout_is_removed(self) -> None:
        _write_stub(self.bin / "claude", self.log)
        tmpdir = self.root / "tmp"
        tmpdir.mkdir()
        env = self._env()
        env["TMPDIR"] = str(tmpdir)
        subprocess.run(["bash", str(_BOOTSTRAP)], env=env, cwd=str(self.home),
                       capture_output=True, text=True, timeout=60)
        self.assertEqual(list(tmpdir.iterdir()), [])

    # ── prerequisites and --uninstall (task 108 step 4) ─────────────────────

    def _tools_only(self, *names: str) -> Path:
        """A PATH folder holding only the named commands, linked to the real
        ones (python3 is this interpreter)."""
        d = self.root / "tools"
        d.mkdir(exist_ok=True)
        for name in names:
            real = sys.executable if name == "python3" else shutil.which(name)
            if real and not (d / name).exists():
                (d / name).symlink_to(real)
        return d

    def test_missing_prerequisites_are_reported_together_before_any_fetch(self) -> None:
        env = self._env()
        env.pop("CRICKETS_SOURCE")
        env["PATH"] = str(self._tools_only())  # nothing at all
        tmpdir = self.root / "tmp"
        tmpdir.mkdir()
        env["TMPDIR"] = str(tmpdir)
        r = subprocess.run([shutil.which("bash"), str(_BOOTSTRAP)], env=env, cwd=str(self.home),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1, r.stderr)
        for need in ("- python3:", "- git:", "- claude or agy:"):
            self.assertIn(need, r.stderr)
        self.assertEqual(list(tmpdir.iterdir()), [])
        self.assertNotIn("fetching", r.stdout)

    def test_check_needs_no_host(self) -> None:
        r = self._run_args("--check")
        self.assertNotIn("missing what this needs", r.stderr)

    def test_check_and_uninstall_together_are_refused(self) -> None:
        self.assertEqual(self._run_args("--check", "--uninstall").returncode, 2)

    def _mutating_stubs(self, agy_fails: bool = False) -> None:
        """claude and agy stubs that log, then change the scratch HOME as the
        real CLIs do: an uninstall drops the registry entry and marks the
        cache copy orphaned; a marketplace remove drops the marketplace and
        its plugins; `agy plugin uninstall` deletes the folder."""
        py = (
            f"#!{sys.executable}\n"
            "import json, os, shutil, sys\n"
            "from pathlib import Path\n"
            f"open({str(self.log)!r}, 'a').write(os.path.basename(sys.argv[0]) + ' ' + ' '.join(sys.argv[1:]) + '\\n')\n"
            "home = Path(os.environ['HOME'])\n"
            "reg = home / '.claude' / 'plugins'\n"
            "def load(n):\n"
            "    try: return json.loads((reg / n).read_text())\n"
            "    except Exception: return {}\n"
            "def orphan(name):\n"
            "    for v in (reg / 'cache' / 'crickets' / name).glob('*'):\n"
            "        (v / '.orphaned_at').write_text('1')\n"
            "a = sys.argv[1:]\n"
            "if os.path.basename(sys.argv[0]) == 'claude':\n"
            "    ip = load('installed_plugins.json')\n"
            "    if a[:2] == ['plugin', 'uninstall']:\n"
            "        ip.get('plugins', {}).pop(a[2], None); orphan(a[2].split('@')[0])\n"
            "    elif a[:3] == ['plugin', 'marketplace', 'remove']:\n"
            "        km = load('known_marketplaces.json'); km.pop('crickets', None)\n"
            "        (reg / 'known_marketplaces.json').write_text(json.dumps(km))\n"
            "        shutil.rmtree(reg / 'marketplaces' / 'crickets', ignore_errors=True)\n"
            "        for k in [k for k in ip.get('plugins', {}) if k.endswith('@crickets')]:\n"
            "            ip['plugins'].pop(k); orphan(k.split('@')[0])\n"
            "    if ip: (reg / 'installed_plugins.json').write_text(json.dumps(ip))\n"
            "elif a[:2] == ['plugin', 'uninstall']:\n"
            + ("    sys.exit(1)\n" if agy_fails else
               "    shutil.rmtree(home / '.gemini' / 'config' / 'plugins' / a[2])\n")
        )
        for name in ("claude", "agy"):
            (self.bin / name).write_text(py, encoding="utf-8")
            (self.bin / name).chmod(0o755)

    def _installed(self) -> None:
        """A machine crickets was installed on: two Claude plugins with cache
        copies, two crickets agy plugins, the user's own agy plugins (one
        named like a crickets plugin), and crickets-update's own files."""
        self._marketplace({"source": "github", "repo": "alexherrero/crickets", "ref": "stable"},
                          installed=["privacy", "wiki"])
        reg = self.home / ".claude" / "plugins"
        for p in ("privacy", "wiki"):
            (reg / "cache" / "crickets" / p / "0.0.1").mkdir(parents=True)
        (reg / "marketplaces" / "crickets").mkdir(parents=True)
        agy = self.home / ".gemini" / "config" / "plugins"
        for name, url in (("privacy", "https://github.com/alexherrero/crickets"),
                          ("tokens", "https://github.com/alexherrero/crickets"),
                          ("design", "https://example.com/my-own-design"),
                          ("agentm", "https://github.com/alexherrero/agentm")):
            (agy / name).mkdir(parents=True)
            (agy / name / "plugin.json").write_text(json.dumps(
                {"name": name, "version": "1.0.0", "author": {"url": url}}))
        tool = self.home / ".local" / "bin" / "crickets-update"
        tool.parent.mkdir(parents=True)
        tool.write_bytes(_BOOTSTRAP.read_bytes())
        lib = self.home / ".local" / "share" / "crickets"
        lib.mkdir(parents=True)
        (lib / "install_check.py").write_bytes((_REPO / "scripts" / "install_check.py").read_bytes())
        state = self.home / ".local" / "state" / "crickets"
        state.mkdir(parents=True)
        (state / "antigravity.json").write_text(json.dumps(
            {"commit": "x", "ref": "stable", "plugins": {"privacy": "1", "tokens": "1", "design": "1"}}))

    def _leftovers(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(_REPO / "scripts" / "install_check.py"),
                               "leftovers", *args], env=self._env(), capture_output=True, text=True)

    def test_uninstall_removes_both_hosts_then_its_own_files(self) -> None:
        self._mutating_stubs()
        self._installed()
        r = self._run_args("--uninstall")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = self._log_lines()
        self.assertIn("claude plugin uninstall privacy@crickets --scope user", lines)
        self.assertIn("claude plugin uninstall wiki@crickets --scope user", lines)
        self.assertIn("claude plugin marketplace remove crickets", lines)
        self.assertEqual(sorted(ln for ln in lines if ln.startswith("agy ")),
                         ["agy plugin uninstall privacy", "agy plugin uninstall tokens"])
        left = self._leftovers("--own")
        self.assertEqual((left.returncode, left.stdout), (0, ""))
        agy = self.home / ".gemini" / "config" / "plugins"
        self.assertEqual(sorted(p.name for p in agy.iterdir()), ["agentm", "design"])
        for gone in (".local/share/crickets", ".local/state/crickets"):
            self.assertFalse((self.home / gone).exists(), gone)
        self.assertIn("crickets is uninstalled", r.stdout)

    def test_the_installed_crickets_update_uninstalls_itself(self) -> None:
        self._mutating_stubs()
        self._installed()
        tool = self.home / ".local" / "bin" / "crickets-update"
        r = subprocess.run(["bash", str(tool), "--uninstall"], env=self._env(),
                           cwd=str(self.home), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(tool.exists())

    def test_uninstall_with_nothing_installed(self) -> None:
        self._mutating_stubs()
        r = self._run_args("--uninstall")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no crickets plugins installed", r.stdout)
        self.assertEqual(self._log_lines(), [])

    def test_a_failed_agy_uninstall_keeps_crickets_update(self) -> None:
        self._mutating_stubs(agy_fails=True)
        self._installed()
        r = self._run_args("--uninstall")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Antigravity plugin privacy", r.stderr)
        self.assertIn("run agy plugin uninstall privacy", r.stderr)
        self.assertIn("kept crickets-update", r.stderr)
        self.assertTrue((self.home / ".local" / "bin" / "crickets-update").is_file())
        self.assertTrue((self.home / ".local" / "state" / "crickets" / "antigravity.json").is_file())
        self.assertTrue((self.home / ".local" / "share" / "crickets" / "install_check.py").is_file())

    def test_plugins_of_a_host_not_on_path_are_named_and_kept(self) -> None:
        self._mutating_stubs()
        (self.bin / "agy").unlink()
        self._installed()
        r = self._run_args("--uninstall")
        self.assertEqual(r.returncode, 1)
        self.assertIn("put agy on PATH and run crickets-update --uninstall again", r.stderr)
        self.assertTrue((self.home / ".gemini" / "config" / "plugins" / "privacy").is_dir())
        self.assertTrue((self.home / ".local" / "bin" / "crickets-update").is_file())
        # Claude Code's side still went.
        self.assertIn("claude plugin marketplace remove crickets", self._log_lines())

    def test_uninstall_needs_no_git(self) -> None:
        self._mutating_stubs()
        self._installed()
        env = self._env()
        env.pop("CRICKETS_SOURCE")
        env["PATH"] = f"{self.bin}:" + str(self._tools_only("python3", "mktemp", "rm", "rmdir", "cp"))
        r = subprocess.run([shutil.which("bash"), str(_BOOTSTRAP), "--uninstall"], env=env,
                           cwd=str(self.home), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("fetching", r.stdout)

    def test_a_kept_checker_too_old_to_uninstall_fetches_the_ref(self) -> None:
        self._mutating_stubs()
        self._installed()
        (self.home / ".local" / "share" / "crickets" / "install_check.py").write_text(
            "import sys\nsys.exit(2)\n")
        r = self._run_args("--uninstall")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._leftovers("--own").returncode, 0)

    def test_a_folder_holding_other_files_stays_and_is_named(self) -> None:
        self._mutating_stubs()
        self._installed()
        (self.home / ".local" / "share" / "crickets" / "notes.txt").write_text("mine")
        r = self._run_args("--uninstall")
        self.assertEqual(r.returncode, 1)
        self.assertIn(str(self.home / ".local" / "share" / "crickets"), r.stderr)
        self.assertTrue((self.home / ".local" / "share" / "crickets" / "notes.txt").is_file())
        self.assertFalse((self.home / ".local" / "bin" / "crickets-update").exists())


if __name__ == "__main__":
    unittest.main()
