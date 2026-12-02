#!/usr/bin/env python3
"""`/work` escalation tripwire (PLAN-efficiency-dispatch task 5).

A counter on the existing per-task verification-gate loop: `FIRE_THRESHOLD`
(3) consecutive failures on the SAME gate for the SAME task fires the
tripwire — writes a /handoff escalation entry (tokens'
`handoff_pack.py`, capability-gated) and returns a loud stop signal. The
tripwire NEVER attempts to change the session's own model; it hands off to
a human or a fresh session instead — `FIRE_THRESHOLD` is a prior, not a
measurement (P14 routing-autonomy verdict §5), tuned later from real firing
data via token-audit's routing-conformance report, not mid-plan.

Locates `tokens/scripts` via `opinion_resolve('efficient')['implements']`
(PLAN-wave-d-opinion-wiring task 2) rather than a hardcoded relative path —
`efficient.md`'s `implements: crickets/tokens` frontmatter names the
capability that carries the standard today (agentm-opinion-registry.md's
`implements:` contract), so the discovery step is now a real registry
lookup instead of an ad hoc `_HERE.parent.parent / "tokens" / "scripts"`
guess. The classification data itself is unchanged: `classify_work_type.py`
+ `routing_table.py` still hold the concrete tier/model/effort rows — the
opinion doesn't duplicate them (`composes: []` — `efficient.md` says the
routing lever isn't folded into the opinion's own body yet), it only points
at the capability that owns them.
"""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path

FIRE_THRESHOLD = 3

_HERE = Path(__file__).resolve().parent
_OPINION_SCRIPTS_REL = Path("scripts")


def _agentm_dirs(rel) -> "list[Path]":
    """[<agentm tree>/<rel>] from agentm_home.py beside this file, the one
    agentm locator (task 107); [] when it or agentm is absent."""
    import importlib.util
    import sys
    module = sys.modules.get("crickets_agentm_home")
    if module is None:
        helper = Path(__file__).resolve().parent / "agentm_home.py"
        if not helper.is_file():
            return []
        spec = importlib.util.spec_from_file_location("crickets_agentm_home", helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules["crickets_agentm_home"] = module
    return module.dirs(rel)


def _opinion_candidate_dirs() -> list[Path]:
    import os
    candidates = []
    env_dir = os.environ.get("AGENTM_SCRIPTS_DIR", "").strip()
    if env_dir:
        candidates.append(Path(os.path.expanduser(env_dir)))
    candidates.append(_HERE / _OPINION_SCRIPTS_REL)  # co-located install
    candidates += _agentm_dirs(_OPINION_SCRIPTS_REL)  # agentm, per agentm_home.py
    return candidates


def _find_opinion_resolver() -> "Path | None":
    for candidate in _opinion_candidate_dirs():
        p = candidate / "opinion_resolver.py"
        if p.is_file():
            return p
    return None


def _load_module_from_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


_FALLBACK_TA_SCRIPTS = _HERE.parent.parent / "tokens" / "scripts"


def _resolve_efficient_implements_dir() -> "Path | None":
    """`opinion_resolve('efficient')['implements']` ("crickets/tokens") ->
    this repo's `src/tokens/scripts` dir.

    Falls back to the same-repo conventional path when agentm's opinion
    resolver itself is unresolvable (e.g. CI, which has no sibling agentm
    checkout) -- `tokens/scripts` is a sibling directory in THIS repo, not
    something agentm provides, so its own absence from a machine should
    never regress a lookup that never depended on agentm before this
    migration. The registry lookup is the discovery mechanism whenever it's
    reachable; the same-repo path is the floor it degrades to, not a
    silently-abandoned parallel mechanism -- both resolve to the same
    directory whenever agentm IS present (a parity test enforces this)."""
    resolver_path = _find_opinion_resolver()
    if resolver_path is not None:
        resolver = _load_module_from_path("_escalation_tripwire_opinion_resolver", resolver_path)
        result = resolver.opinion_resolve("efficient")
        implements = result.get("implements")
        if implements and "/" in implements:
            _, capability = implements.split("/", 1)
            candidate = _HERE.parent.parent / capability / "scripts"
            if candidate.is_dir():
                return candidate
    return _FALLBACK_TA_SCRIPTS if _FALLBACK_TA_SCRIPTS.is_dir() else None


_TA_SCRIPTS = _resolve_efficient_implements_dir()

_HAS_HANDOFF_PACK = False
HandoffEntry = None
build_handoff_pack = None
_classify_work_type = None

if _TA_SCRIPTS is not None:
    sys.path.insert(0, str(_TA_SCRIPTS))
    try:
        from handoff_pack import HandoffEntry as _HandoffEntry, build_handoff_pack as _build_handoff_pack  # type: ignore
        from classify_work_type import classify_work_type as _cwt  # type: ignore
        HandoffEntry = _HandoffEntry
        build_handoff_pack = _build_handoff_pack
        _classify_work_type = _cwt
        _HAS_HANDOFF_PACK = True
    except ImportError:
        pass


@dataclass
class FailureCounter:
    """Per-task, per-gate consecutive-failure counter. Resets on success."""
    consecutive_failures: int = 0

    def record_failure(self) -> None:
        self.consecutive_failures += 1

    def record_success(self) -> None:
        self.consecutive_failures = 0

    def should_fire(self) -> bool:
        return self.consecutive_failures >= FIRE_THRESHOLD


@dataclass(frozen=True)
class TripwireResult:
    fired: bool
    announcement: str
    handoff_pack_dir: str | None = None


def fire_tripwire(
    task_id: str,
    task_title: str,
    gate_name: str,
    error_output: str,
    dest_dir: Path,
    *,
    work_type: str = "worker-build",
) -> TripwireResult:
    """Write the escalation handoff pack (capability-gated) + return the loud
    stop announcement. Takes no model-mutating parameter and calls nothing
    that could switch the session's own model — hand-off only, never a
    self-escalation."""
    if not _HAS_HANDOFF_PACK:
        return TripwireResult(
            fired=True,
            announcement=(
                f"ESCALATION: task {task_id!r} failed gate {gate_name!r} "
                f"{FIRE_THRESHOLD} consecutive times — token-audit unavailable, "
                f"no handoff pack written. Stopping; hand off manually. This "
                f"session never changes its own model to try to push through."
            ),
        )

    classification = _classify_work_type(role_name=work_type)
    entry = HandoffEntry(
        title=f"Escalation: task {task_id} failed {gate_name!r} {FIRE_THRESHOLD}x",
        prompt_text=(
            f"A prior session's task {task_id!r} ({task_title!r}) failed its "
            f"{gate_name!r} verification gate {FIRE_THRESHOLD} consecutive "
            f"times. Full error output:\n\n{error_output}\n\nDiagnose the root "
            f"cause and fix it — do not just retry."
        ),
        tier=classification.tier,
        model_id=classification.model_id,
        effort=classification.effort,
    )
    build_handoff_pack([entry], {"error-output.txt": error_output}, dest_dir)

    announcement = (
        f"ESCALATION: task {task_id!r} failed gate {gate_name!r} "
        f"{FIRE_THRESHOLD} consecutive times. Handoff pack written to "
        f"{dest_dir}. Stopping — this session does not retry a 4th time and "
        f"never changes its own model to try to push through."
    )
    return TripwireResult(fired=True, announcement=announcement, handoff_pack_dir=str(dest_dir))


def check_and_maybe_fire(
    counter: FailureCounter,
    task_id: str,
    task_title: str,
    gate_name: str,
    error_output: str,
    dest_dir: Path,
    *,
    work_type: str = "worker-build",
) -> TripwireResult | None:
    """Record a failure against `counter`; fire iff it now meets the threshold."""
    counter.record_failure()
    if not counter.should_fire():
        return None
    return fire_tripwire(task_id, task_title, gate_name, error_output, dest_dir, work_type=work_type)
