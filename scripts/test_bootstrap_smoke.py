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
import stat
import subprocess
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
        self.assertIn("neither 'claude' nor 'agy' found on PATH", result.stderr)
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


if __name__ == "__main__":
    unittest.main()
