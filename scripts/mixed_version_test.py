#!/usr/bin/env python3
"""mixed_version_test.py — this crickets against agentm's latest release.

    python3 scripts/mixed_version_test.py --agentm DIR

DIR is agentm as its latest release has it, with that release's VERSION file
(CI checks the release tag out and writes it). It is installed the way a
release is, as ~/.local/share/agentm/current in a scratch HOME, and then:

  - when it is older than MIN_AGENTM, `agentm_bridge.py` must refuse it: exit
    5, naming the minimum. That is the right answer to an agentm too old to
    run against, so it passes;
  - otherwise the bridge must accept it, and the suites that run against a
    real agentm (REAL_SUITES) run with it. Each skips where it finds no agentm,
    which here would mean it tested nothing, so such a skip fails. The github-watch
suite also needs agentm's `agentmwatch`: CI builds it and names it in $AGENTMWATCH.

Every run also checks the refusal against a fixture agentm one version below
the minimum, so the job cannot pass on a bridge that has stopped refusing.

One PASS or FAIL line per check; exit 1 if any failed. Stdlib only.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIFECYCLE = ROOT / "src" / "development-lifecycle" / "scripts"
BRIDGE = LIFECYCLE / "agentm_bridge.py"
TOO_OLD = 5

# The suites that drive a real agentm, found through $AGENTM_SCRIPTS_DIR.
REAL_SUITES = (
    "test_agentm_bridge_tracker",
    "test_resolve_plan",
    "test_plan_tracker",
    "test_stage_plan",
    "test_project_homes",
    "test_github_watch",
)


def _agentm_home():
    spec = importlib.util.spec_from_file_location("mixed_agentm_home", LIFECYCLE / "agentm_home.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def installed(agentm: Path, home: Path) -> dict:
    """A scratch HOME whose installed agentm is `agentm`; its environment."""
    current = home / ".local" / "share" / "agentm" / "current"
    current.parent.mkdir(parents=True, exist_ok=True)
    if current.is_symlink() or current.exists():
        current.unlink()
    current.symlink_to(agentm.resolve(), target_is_directory=True)
    env = {k: v for k, v in os.environ.items()
           if k not in ("AGENTM_HOME", "AGENTM_SCRIPTS_DIR", "MEMORY_ROOT", "MEMORY_VAULT_PATH")}
    env.update(HOME=str(home), USERPROFILE=str(home), AGENTM_INSTALL_PREFIX=str(home / ".claude"))
    return env


def bridge(env: dict, project: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(BRIDGE), "plans", "--project-root", str(project)],
                          capture_output=True, text=True, env=env, timeout=120)


class Report:
    def __init__(self) -> None:
        self.failures: list = []

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n      {detail.strip()[-1500:]}"), flush=True)
        if not ok:
            self.failures.append(name)


def check_refusal(report: Report, env: dict, project: Path, version: str, minimum: str, name: str) -> None:
    r = bridge(env, project)
    report.check(name, r.returncode == TOO_OLD and minimum in r.stderr and version in r.stderr,
                 f"exit {r.returncode}\n{r.stdout}\n{r.stderr}")


def run_real_suites(report: Report, agentm: Path) -> None:
    os.environ["AGENTM_SCRIPTS_DIR"] = str(agentm / "scripts")
    sys.path.insert(0, str(ROOT / "scripts"))
    loader = unittest.TestLoader()
    result = unittest.TextTestRunner(verbosity=1).run(
        unittest.TestSuite(loader.loadTestsFromName(n) for n in REAL_SUITES))
    skipped = [f"{t}: {why}" for t, why in result.skipped if "agentm" in why.lower()]
    report.check(f"the real-agentm suites pass against agentm {agentm.name}",
                 result.wasSuccessful() and result.testsRun > 0,
                 f"{len(result.failures)} failed, {len(result.errors)} errors")
    report.check("none of them skipped for want of agentm", not skipped, "\n".join(skipped))


def main(argv: "list | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--agentm", required=True, type=Path, help="agentm at its latest release, with VERSION")
    args = ap.parse_args(argv)
    home_mod = _agentm_home()
    minimum = home_mod.MIN_AGENTM
    report = Report()
    with tempfile.TemporaryDirectory(prefix="crickets-mixed-") as tmp:
        tmp = Path(tmp)
        project = tmp / "project"
        project.mkdir()

        # The refusal, against a fixture one version below the minimum.
        major, minor, patch = home_mod._key(minimum)
        below = f"{major}.{minor - 1}.0" if minor else f"{major - 1}.0.0"
        fixture = tmp / "fixture-agentm"
        (fixture / "scripts").mkdir(parents=True)
        (fixture / "scripts" / "harness_memory.py").write_text("", encoding="utf-8")
        (fixture / "VERSION").write_text(f"{below}\nfixture\n", encoding="utf-8")
        check_refusal(report, installed(fixture, tmp / "home-fixture"), project, below, minimum,
                      f"the bridge refuses an agentm older than {minimum} (fixture {below})")

        # The latest release.
        agentm = args.agentm.resolve()
        version = home_mod.version(agentm)
        if version is None:
            report.check("the release has a VERSION file", False, f"no {agentm / 'VERSION'}")
            return 1
        key = home_mod._key(version)
        env = installed(agentm, tmp / "home")
        if key is None or key < home_mod._key(minimum):
            check_refusal(report, env, project, version, minimum,
                          f"agentm's latest release, {version}, is older than {minimum}: "
                          "the bridge refuses it and names the minimum")
        else:
            r = bridge(env, project)
            report.check(f"the bridge accepts agentm {version}", r.returncode != TOO_OLD,
                         f"exit {r.returncode}\n{r.stderr}")
            run_real_suites(report, agentm)
    print(f"\nmixed versions: {len(report.failures)} failed")
    return 1 if report.failures else 0


if __name__ == "__main__":
    sys.exit(main())
