#!/usr/bin/env python3
"""loop_record.py — the developer-workflow / creative-workflow loop's bookkeeping: which passes to run,
what each round found, and when a pass stops.

    loop_record.py passes --profile build|create|both --size small|medium|large
                          [--security] [--prose] [--no-voice]
    loop_record.py init       --record FILE  (same flags as `passes`, plus [--review per-step|per-plan]
                          [--clean-writer] [--council] [--sound] [--pictures])
    loop_record.py wrote      --record FILE --by writer|main-session [--model M] [--reason TEXT]
    loop_record.py open-round --record FILE --pass NAME
    loop_record.py add        --record FILE --pass NAME --class CLASS --line PATH:LINE --text TEXT
                          [--wrong-direction] [--security-finding] [--seat SEAT ...] [--shows KIND]
    loop_record.py seat       --record FILE --pass NAME --seat SEAT --ran yes|stand-in|no [--by WHO] [--reason WHY]
    loop_record.py references --record FILE --reference PATH [PATH ...] --line PATH:LINE   (council)
    loop_record.py look       --record FILE --pass likeness --answer yes|no [--line PICTURE:LINE] [--text WHY]
    loop_record.py stop       --record FILE --pass NAME
    loop_record.py status     --record FILE
    loop_record.py dispose    --record FILE --pass NAME --round N --finding I --disposition TEXT [--operator-quote TEXT]
    loop_record.py accept     --record FILE --pass NAME --commits SHA [SHA ...] --read TEXT   (the coordinator's)
    loop_record.py requirement --record FILE --text TEXT --status met|not-met --evidence TEXT
    loop_record.py not-checked --record FILE --text TEXT
    loop_record.py pair       --record FILE --reference PATH --made PATH [--side-by-side FILE]   (create / both)
    loop_record.py playtest   --record FILE --text TEXT                       (create / both)
    loop_record.py report     --record FILE
    loop_record.py add-security --record FILE      (the finished diff turned out to need it)
    loop_record.py cross-review --record FILE --pass NAME --ran cross-model|self-review|none [--reason TEXT] [--reviewed-by MODEL]
    loop_record.py path       (--slug SLUG | --plan-review) (--plan PLAN.md | --project-root REPO) [--must-exist]
    loop_record.py ready      --slug SLUG (--plan PLAN.md | --project-root REPO)   (may the step be marked done?)
    loop_record.py init --scope plan --record FILE --from-dir FOLDER   (plan-level record, per-plan mode)

The loop is: anchor, size, direction, make, free checks, focused passes, done-report.
This script holds what a script can settle; the command holds the judgment (what a
finding means, which class it gets, what to fix).

Passes by size (`passes` prints them as JSON, in the order to run):
    small    none. Free checks only (tests, linters, asset checks); no reviewer is called.
    medium   direction, ONE pass (the profile's first), done-check.
    large    direction, every pass for the profile, done-check.
    A build task has one pass, correctness, which also covers simplicity (code the spec does not
    need that a smaller change would replace is a `real` finding there). Records written before
    that change carry a `simplicity` pass of their own; they read and report as they always did.
    The security-auditor pass is added after correctness, at medium and large, only when
    `--security` says the task touches auth, secrets, shell execution or network input.
    Passes never run in parallel: the list is an order.

Passes by profile:
    build    correctness
    create   likeness, craft, voice. Voice only for prose (`--prose`), on unless `--no-voice`.
    both     build's, then create's; medium takes the first pass of each.

Review mode (`--review`, default `per-step`): `per-plan` makes a step's record carry no review
passes at all (no direction check, no done-check): the step still writes its record, and the plan is
reviewed once, over its whole diff, in a plan-level record (`init --scope plan --from-dir FOLDER`,
kept at `path --plan-review`): correctness at tier `high` (likeness for create work), plus
security when any step's record asked for it. Same rounds, same stop rule, same `decide`.

Tiers (cross-review.sh's): direction is `high`; correctness is `default` at medium and
`high` at large; every other review pass is `default`; voice is `wording`. The
security-auditor and the done-check are Claude agents (`tier` is null).

A finding has a class and a cited line. The class is one of:
    real       a defect or gap to fix
    tradeoff   a real cost the design accepts on purpose
    misread    the reviewer misunderstood the code or the rule
    noise      true but not worth acting on
A finding with no `path:line` is refused: a finding that cites nothing cannot be checked.

Stop rule, per pass (`stop`): after a round, the pass is
    done        the latest round has no `real` finding (including an empty round)
    carry-on    round 3 found something `real`, all of it is fixed, and a later review reads the
                fix: correctness or likeness after the direction check, security after
                correctness, craft after likeness. The done-check grades a list and the voice
                pass rewrites, so neither counts
    escalate    the operator decides, because one of these holds: a `real` finding is still open
                at round 3; round 4 still found one; or a wrong direction has no answer yet, in
                any round
    decided     the operator settled the pass (`decide`): go ahead past a direction finding,
                or accept a fix that no further round reviewed. The decision is kept and shown
    accepted    the coordinator of a /coordinate run accepted the last round's fixes (`accept`).
                It never reads as the operator's decision
    continue    otherwise (also before any round is opened). After round 3 that means everything
                is fixed and no later review reads it, so one more round opens
A fifth round is refused, and so is a round of a pass whose fixes a later review has already read.
`stop` exits 3 for escalate, 0 for the rest.
A finding counts as fixed when it has a disposition. One that was not fixed is left without, reads
OPEN, and stops the loop. A fix is the agent's own word; the next review is what checks it.
A direction finding recorded with `--wrong-direction` says the approach would not meet the anchor.
Only the operator settles it: `dispose` needs their words for it (`--operator-quote`), as `decide` does.
`decide` is refused when the latest round has no `real` finding: there is nothing to settle.
`decide` is also refused without the operator's own message, quoted (`--operator-quote`): the agent
may not close its own round. Without a decision, an escalated pass stays escalated. The
quote is kept and shown in the report; the script cannot prove the operator wrote it, only that the
agent had to put one on the record.

`accept` is for the coordinator of a plan, never for the session that made the fix; the script cannot
tell them apart, so the commands say it. It settles one case: a review pass at `escalate` with every
`real` finding fixed. It names the commits and what the coordinator read, and the report says the
operator has not read them. It is refused for the direction check, the security pass and the
done-check, while a `real` finding is open, and when any `real` finding of the pass is marked
`--security-finding`. Those are the operator's, through `decide`, which still works after an
acceptance: the operator's word wins.

Doubt theater (`status`): two or more rounds that came back with findings while the whole
record holds no `real` one. Reviews ran and none of it mattered.

Who wrote the change (`wrote`, a list in the record, in order): `writer` is the clean writer
sub-agent, `main-session` the session running the loop. `init` records `main-session` at once, and
for `--clean-writer` on a small task it adds why. `init --clean-writer` at medium or large leaves
the list empty, in either review mode: `wrote` fills it, and `ready` refuses the step until it is
filled. The first `writer` entry needs no reason. A later entry, and any `main-session` entry
`wrote` adds, needs one. A plan-level record wrote no change itself: its list holds only who made
the fixes in that review. A record written before this field has none, and reads as "not
recorded".

The council (`init --council`): three reviewers with different jobs take round 1 of a pass in
SEATS, at medium and large in per-step review: `correctness` for code, `likeness` for visual work.
Profile `both` gets both, in one record. A seated pass carries `seats`, and `seat` says of
each one that it ran, that a stand-in ran, or that it didn't, with who and why; a later call for a
seat replaces the earlier one. In round 1 every finding names who reported it (`add --seat`, once
for each; `main-session` for what no reviewer named). A `real` finding from the tech lead alone
says what it shows (`--shows`, one of SHOWS). A `real` finding from the art director alone cites a
picture file (a picture has no lines, so its `:1` is only for the form). `ready` refuses a record
whose council ran and has a seat unaccounted for. Where a council has no round, the record says why
in `no_council`; writing (`--prose`) and sound (`--sound`) have no visual council, unless the work
has pictures too (`--pictures`). Passes, rounds and the stop rule are the same with it and without.

The art director (`look`) answers "would you ship this?", once a round. A `no` adds a `real` finding
by itself. An answer is owed once the council round is open, while the pass has none and the seat
isn't recorded as not run, and again when the last answer was `no` and the latest round has none. While one is owed, and the operator hasn't decided
the pass, `stop` never reads `done` or `carry-on`, no round opens for this pass or a later one, and
`ready` says no. While the last answer is `no` and the operator hasn't decided the pass, no later
pass opens and `ready` says no, fixed or not. A `no` in round 3 that is fixed reads `continue`, because no later pass sees a
picture. `accept` refuses a pass whose last answer is `no`: only the operator settles it.

Side by side (`pair --side-by-side`, a picture file that serves one reference only and is neither
that reference nor the made file; recording a
reference and made file again replaces the entry). `references` stores the references the spec
names: a folder means every picture in it, hidden files left out. It adds a `real` finding to the
round for each one that no pair shows side by side, and exits 1 when there is one. Once the
likeness council has had a round, and unless the operator decided the pass, `ready` needs that call
and a side-by-side for each reference.

Done-report (`report` prints it as markdown; it only reads the record):
    Requirements   each Done-when line, met or not met, with the evidence for it
    Reviews        each pass: tier, rounds, verdict, and every finding with its class,
                   cited line and disposition. A finding with no disposition reads as
                   its class's default (tradeoff: accepted; misread, noise: dismissed);
                   a `real` one with none reads OPEN
    Not checked    what the run did not look at: the caller's list, plus every review
                   the size called for that never ran. The section is always there; with
                   nothing to list it says so, it is never left out. The done-check
                   is not listed: it grades this report, so it has not run yet
    Pairs, Playtest   creative-workflow only: reference beside what was made, and a checklist
The council's seats and each art director answer show under their pass; a yes never replaces the
operator's own look.
A requirement needs evidence either way; a met one with none is refused. Recording a
Done-when line again replaces its earlier entry, so the report lists each line once.

Where the record goes: beside the spec, `loop-<slug>.json` in the task folder (or
`<repo>/.harness/` with no plan). `path` prints it, the same folder `spec_doc.py place` gives the
spec; the scratch folder under `$TMPDIR` is for review material only, and a record kept there is
lost when the folder is cleared. `path --must-exist` exits 1 when the record is not there, which
is how `/work` holds a plan's one review. A small task has a record too: `init` runs before the
small stop.

`ready` is how `/work` refuses to mark a step done: it exits 1 when the step's record is missing, or
when the record has a done-check that never ran or did not pass. A done-check that passed is an empty
round.

Cross-review outcome: a review pass is meant to be cross-model, and `cross-review.sh` says when
it was not (`CROSS-REVIEW-DEGRADED`). `cross-review` records, per pass, `ran` = `cross-model`
(a second model reviewed it), `self-review` (the script fell back to a same-model reviewer) or
`none` (no review ran), a `reason`, and the `model` that gave the review when the caller names it
(cross-review.sh prints it on stderr: "reviewed by <model> in <n>s"). The record's own `cross_review` is the weakest of its
passes' (none, then self-review, then cross-model), with the reasons of the passes that set it.
A record with no review pass (small) reads `none`, "no review at this size". A record written
before this field existed has none, and reads as "not recorded".

Exit codes: 0 fine; 1 `ready` or `path --must-exist` says no, or `references` found one missing; 2 usage error, unreadable or invalid
record, refused input; 3 escalate.
No agentm, no vault, no network. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import json
import os
import re
import sys
import tempfile
from typing import Any, Dict, List, Optional

PROFILES = ("build", "create", "both")
SIZES = ("small", "medium", "large")
CLASSES = ("real", "tradeoff", "misread", "noise")
ROUND_CAP = 3
# Whose fixes a later pass reads. The done-check and the voice pass look for no defects.
# `simplicity` is only in records written before correctness took it over.
READS_FIXES_OF = {
    "direction": ("correctness", "likeness"),
    "correctness": ("security", "simplicity"),
    "security": ("simplicity",),
    "likeness": ("craft",),
}
RECORD_VERSION = 1
REQ_STATUSES = ("met", "not-met")
WRITERS = ("writer", "main-session")
# The council's seats, by the pass it takes round 1 of. council.py uses the same.
SEATS = {"correctness": ("bugs", "tech-lead", "security"),
         "likeness": ("art-director", "reference-checker", "craft")}
SEAT_RAN = ("yes", "stand-in", "no")
# What a finding from the tech lead has to show before it counts as real.
SHOWS = ("simpler", "hard-to-change", "spare-test", "weak-test", "not-as-asked")
PICTURE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".svg")
ANSWERS = ("yes", "no")
NO_SIDE_BY_SIDE = "no side-by-side picture for "
OWED = "the art director owes an answer on the likeness pass: run `look`, or `seat` when it didn't run"
STANDING_NO = ("the art director's last answer on the likeness pass is no: open another round and run `look`, "
               "or at the round limit the operator settles it with `decide`")
SMALL_TASK_REASON = "a small task is always written in the main session"
# What a finding reads as in the report until someone records what was done with it.
DEFAULT_DISPOSITION = {
    "real": "OPEN",
    "tradeoff": "accepted tradeoff",
    "misread": "dismissed: misread",
    "noise": "dismissed: noise",
}

_LINE_RE = re.compile(r"^\S.*:\d+(?:-\d+)?$")
_COMMIT_RE = re.compile(r"[0-9a-f]{7,40}")

BUILD_PASSES = ("correctness",)  # simplicity is folded into it; old records may still carry one
CREATE_PASSES = ("likeness", "craft", "voice")
REVIEW_MODES = ("per-step", "per-plan")
PLAN_REVIEW_SLUG = "plan-review"


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class RecordError(ValueError):
    """Bad input to the record: refused, never half-applied."""


def passes_for(profile: str, size: str, security: bool = False, prose: bool = False,
               voice: bool = True, review: str = "per-step") -> List[Dict[str, Any]]:
    """The ordered list of reviews to run. `[]` for small, and for `per-plan` review."""
    if review not in REVIEW_MODES:
        raise RecordError("review must be one of %s, not %r" % (", ".join(REVIEW_MODES), review))
    if profile not in PROFILES:
        raise RecordError("profile must be one of %s, not %r" % (", ".join(PROFILES), profile))
    if size not in SIZES:
        raise RecordError("size must be one of %s, not %r" % (", ".join(SIZES), size))
    if size == "small" or review == "per-plan":
        return []

    build = list(BUILD_PASSES)
    create = [p for p in CREATE_PASSES if p != "voice" or (prose and voice)]
    if size == "medium":
        build, create = build[:1], create[:1]
    chosen = []  # type: List[str]
    if profile in ("build", "both"):
        chosen += build
    if profile in ("create", "both"):
        chosen += create

    out = [_entry("direction", "direction", "high", "cross-review")]
    for name in chosen:
        out.append(_pass_entry(name, size))
        if name == "correctness" and security:
            out.append(_entry("security", "pass", None, "agent:security-auditor"))
    out.append(_entry("done-check", "done-check", None, "agent:evaluator"))
    return out


def _pass_entry(name: str, size: str) -> Dict[str, Any]:
    if name == "voice":
        tier = "wording"
    elif name == "correctness" and size == "large":
        tier = "high"
    else:
        tier = "default"
    return _entry(name, "pass", tier, "cross-review")


def _entry(name: str, kind: str, tier: Optional[str], reviewer: str) -> Dict[str, Any]:
    return {"name": name, "kind": kind, "tier": tier, "reviewer": reviewer}


def new_record(profile: str, size: str, security: bool = False, prose: bool = False,
               voice: bool = True, review: str = "per-step",
               clean_writer: bool = False, council: bool = False, sound: bool = False,
               pictures: bool = False) -> Dict[str, Any]:
    entries = passes_for(profile, size, security, prose, voice, review)
    for e in entries:
        e["rounds"] = []
    now = _now()
    rec = {"version": RECORD_VERSION, "profile": profile, "size": size,
           "security": bool(security), "prose": bool(prose), "voice": bool(voice),
           "review": review, "scope": "step", "created": now, "updated": now,
           "passes": entries, "requirements": [], "not_checked": [], "pairs": [], "playtest": [],
           "cross_review": _rolled_up_cross_review(entries), "wrote": []}
    if not clean_writer:
        rec["wrote"].append({"by": "main-session"})
    elif size == "small":
        rec["wrote"].append({"by": "main-session", "reason": SMALL_TASK_REASON})
    if review == "per-plan":
        rec["cross_review"] = {"ran": "none", "reason": PER_PLAN_REASON}
    if council:
        # The likeness council is for visual work.
        kind = "" if pictures else " and ".join(k for k, on in (("writing", prose), ("sound", sound)) if on)
        seated = [e for e in entries if e["name"] in SEATS and not (kind and e["name"] == "likeness")]
        for e in seated:
            e["seats"] = {}
        if not seated and size == "small":
            rec["no_council"] = "a small task runs no reviews"
        elif not seated and review == "per-plan":
            rec["no_council"] = "the plan is reviewed once, over its whole diff, without a council"
        elif kind and any(e["name"] == "likeness" for e in entries):
            rec["no_council"] = "the council is for visual work, and this is %s" % kind
    return rec


def plan_passes_for(profile: str, security: bool = False) -> List[Dict[str, Any]]:
    """The one review a `per-plan` plan gets, over its whole diff: no direction check, no done-check.
    Correctness at the high tier (it also covers simplicity), likeness for create work, and the
    security pass after correctness when any step asked for it."""
    if profile not in PROFILES:
        raise RecordError("profile must be one of %s, not %r" % (", ".join(PROFILES), profile))
    out = []  # type: List[Dict[str, Any]]
    if profile in ("build", "both"):
        out.append(_entry("correctness", "pass", "high", "cross-review"))
        if security:
            out.append(_entry("security", "pass", None, "agent:security-auditor"))
    if profile in ("create", "both"):
        out.append(_entry("likeness", "pass", "default", "cross-review"))
    return out


def new_plan_record(profile: str, security: bool = False) -> Dict[str, Any]:
    entries = plan_passes_for(profile, security)
    for e in entries:
        e["rounds"] = []
    now = _now()
    return {"version": RECORD_VERSION, "profile": profile, "size": "large",
            "security": bool(security), "prose": False, "voice": False,
            "review": "per-plan", "scope": "plan", "created": now, "updated": now,
            "passes": entries, "requirements": [], "not_checked": [], "pairs": [], "playtest": [],
            "cross_review": _rolled_up_cross_review(entries), "wrote": []}


def plan_shape_from_dir(folder: str) -> "tuple[str, bool]":
    """The plan-level record's profile and security flag, from the step records beside the plan."""
    profiles, security = set(), False
    for path in sorted(glob.glob(os.path.join(folder, "loop-*.json"))):
        if os.path.basename(path) == "loop-%s.json" % PLAN_REVIEW_SLUG:
            continue
        rec = load(path)
        profiles.add(rec["profile"])
        security = security or bool(rec.get("security"))
    if not profiles:
        raise RecordError("no step records (loop-*.json) in %s: nothing to review" % folder)
    if len(profiles) == 1:
        return profiles.pop(), security
    return "both", security


# strongest to weakest
RAN_VALUES = ("cross-model", "self-review", "none")
NO_REVIEW_REASON = "no review at this size"
PER_PLAN_REASON = "per-plan review: reviewed once, over the whole plan"


def _rolled_up_cross_review(entries: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The record's own cross-review outcome: the weakest of the passes that recorded one.
    With no review pass at all it reads `none` (no review at this size); with review passes
    but no outcome recorded yet it reads `none` too, saying so: a review that has not been
    written down is not a cross-model one."""
    if not any(p.get("reviewer") == "cross-review" for p in entries):
        return {"ran": "none", "reason": NO_REVIEW_REASON}
    recorded = [p for p in entries if p.get("cross_review")]
    if not recorded:
        return {"ran": "none", "reason": "no cross-review outcome recorded yet"}
    # RAN_VALUES runs strongest to weakest: the weakest outcome has the highest index.
    ran = RAN_VALUES[max(RAN_VALUES.index(p["cross_review"]["ran"]) for p in recorded)]
    reasons = ["%s: %s" % (p["name"], p["cross_review"]["reason"]) for p in recorded
               if p["cross_review"]["ran"] == ran and p["cross_review"].get("reason")]
    out = {"ran": ran, "reason": "; ".join(reasons)}
    models = list(dict.fromkeys(p["cross_review"]["model"] for p in recorded if p["cross_review"].get("model")))
    if models:
        out["model"] = ", ".join(models)
    return out


def set_cross_review(record: Dict[str, Any], name: str, ran: str, reason: str = "", model: str = "") -> None:
    if ran not in RAN_VALUES:
        raise RecordError("--ran must be one of %s, not '%s'" % (", ".join(RAN_VALUES), ran))
    if ran != "cross-model" and not reason.strip():
        raise RecordError("a review that was not cross-model needs a reason (the CROSS-REVIEW-DEGRADED line)")
    entry = _find(record, name)
    if entry.get("reviewer") != "cross-review":
        raise RecordError("the %s pass is not a cross-review pass" % name)
    if ran == "none" and model.strip():
        raise RecordError("--reviewed-by names the model that gave the review; with --ran none there is none")
    entry["cross_review"] = {"ran": ran, "reason": reason.strip()}
    if model.strip():
        entry["cross_review"]["model"] = model.strip()
    record["cross_review"] = _rolled_up_cross_review(record["passes"])


def record_path(slug: str, plan: Optional[str] = None, project_root: Optional[str] = None) -> str:
    """Where the record goes: beside the spec (spec_doc.py place's folder), `loop-<slug>.json`."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", slug):
        raise RecordError("slug '%s' must be lowercase letters, digits, dots, dashes or underscores" % slug)
    if plan:
        return os.path.join(os.path.dirname(os.path.abspath(plan)), "loop-%s.json" % slug)
    if project_root:
        return os.path.join(os.path.abspath(project_root), ".harness", "loop-%s.json" % slug)
    raise RecordError("pass --plan (the task's plan.md) or --project-root (no plan)")


def _find(record: Dict[str, Any], name: str) -> Dict[str, Any]:
    for p in record["passes"]:
        if p["name"] == name:
            return p
    names = ", ".join(p["name"] for p in record["passes"]) or "(none: this size runs no reviews)"
    raise RecordError("no pass named %r in this record; it has: %s" % (name, names))


def open_round(record: Dict[str, Any], name: str) -> int:
    """Open the next round of a pass and return its number."""
    p = _find(record, name)
    at = record["passes"].index(p)
    if any(look_owed(e) for e in record["passes"][:at + 1]):
        raise RecordError(OWED)
    if any(standing_no(e) for e in record["passes"][:at]):
        raise RecordError(STANDING_NO)
    if p["rounds"] and stop_verdict(record, name) != "continue":
        raise RecordError("pass %r has stopped (%s); nothing to open" % (name, stop_verdict(record, name)))
    reader = next((r for r in _readers(record, name) if r["rounds"]), None)
    if reader:
        raise RecordError("pass %r comes before %r, which has already run; the passes run in order"
                          % (name, reader["name"]))
    p["rounds"].append({"n": len(p["rounds"]) + 1, "findings": []})
    return p["rounds"][-1]["n"]


def add_finding(record: Dict[str, Any], name: str, cls: str, line: str, text: str,
                disposition: Optional[str] = None, wrong_direction: bool = False,
                security_finding: bool = False, seats: Optional[List[str]] = None,
                shows: Optional[str] = None) -> None:
    """Record a finding in the pass's latest round."""
    if wrong_direction and (name != "direction" or cls != "real"):
        raise RecordError("--wrong-direction marks a real finding of the direction pass")
    if wrong_direction and (disposition or "").strip():
        raise RecordError("a wrong direction is the operator's to settle: record it without a disposition")
    if cls not in CLASSES:
        raise RecordError("class must be one of %s, not %r" % (", ".join(CLASSES), cls))
    if security_finding and cls != "real":
        raise RecordError("--security-finding marks a real finding")
    if not _LINE_RE.match((line or "").strip()):
        raise RecordError("a finding must cite a line as path:LINE (or path:LINE-LINE), got %r" % line)
    if not (text or "").strip():
        raise RecordError("a finding needs text")
    p = _find(record, name)
    if not p["rounds"]:
        raise RecordError("pass %r has no open round; run open-round first" % name)
    if p.get("decision"):
        raise RecordError("pass %r was decided by the operator; a new finding needs a new decision, "
                          "not a quiet add" % name)
    if p.get("acceptance"):
        raise RecordError("pass %r was accepted by the coordinator; a new finding is the operator's to decide" % name)
    seats = list(dict.fromkeys(seats or []))
    council_round = "seats" in p and len(p["rounds"]) == 1
    if council_round and not seats:
        raise RecordError("round 1 of a council pass needs --seat: who reported it (main-session for "
                          "what no reviewer named)")
    if seats and not council_round:
        raise RecordError("--seat belongs to round 1 of a council pass")
    for seat in seats:
        if seat not in SEATS[name] + ("main-session",):
            raise RecordError("--seat must be one of %s, not %r" % (", ".join(SEATS[name] + ("main-session",)), seat))
        if p["seats"].get(seat, {}).get("ran") == "no":
            raise RecordError("the %s seat is recorded as not run, so it reported nothing" % seat)
    if shows and "tech-lead" not in seats:
        raise RecordError("--shows is for a finding the tech lead reported")
    if shows and shows not in SHOWS:
        raise RecordError("--shows must be one of %s, not %r" % (", ".join(SHOWS), shows))
    if cls == "real" and [s for s in seats if s != "main-session"] == ["tech-lead"] and not shows:
        raise RecordError("a real finding from the tech lead alone needs --shows (%s); without that proof "
                          "it is noise" % ", ".join(SHOWS))
    if cls == "real" and [s for s in seats if s != "main-session"] == ["art-director"] and not _cites_picture(line):
        raise RecordError("a real finding from the art director alone must cite a picture file, as "
                          "made/hero.png:1")
    finding = {"class": cls, "line": line.strip(), "text": text.strip()}
    if seats:
        finding["seats"] = seats
    if shows:
        finding["shows"] = shows
    if disposition and disposition.strip():
        finding["disposition"] = disposition.strip()
    if wrong_direction:
        finding["wrong_direction"] = True
    if security_finding:
        finding["security_finding"] = True
    p["rounds"][-1]["findings"].append(finding)


def set_seat(record: Dict[str, Any], name: str, seat: str, ran: str, by: str = "", reason: str = "") -> None:
    """Record how one of the council's seats ran. A later call for the seat replaces the earlier one."""
    entry = _find(record, name)
    if "seats" not in entry:
        raise RecordError("the %s pass has no council" % name)
    if seat not in SEATS[name]:
        raise RecordError("--seat must be one of %s, not %r" % (", ".join(SEATS[name]), seat))
    if ran not in SEAT_RAN:
        raise RecordError("--ran must be one of %s, not %r" % (", ".join(SEAT_RAN), ran))
    by, reason = (by or "").strip(), (reason or "").strip()
    if ran != "no" and not by:
        raise RecordError("say who ran with --by")
    if ran != "yes" and not reason:
        raise RecordError("say why with --reason")
    if ran == "no" and any(seat in f.get("seats", []) for r in entry["rounds"] for f in r["findings"]):
        raise RecordError("the %s seat has findings recorded, so it did run" % seat)
    if ran == "no" and seat == "art-director" and any("look" in r for r in entry["rounds"][:1]):
        raise RecordError("the art-director seat has answered, so it did run")
    said = {"ran": ran, "by": by, "reason": reason}
    entry["seats"][seat] = {k: v for k, v in said.items() if v}


def add_security(record: Dict[str, Any]) -> bool:
    """Add the security pass after correctness. False when the record already has it.

    `init` takes `--security` from what the plan says; the diff can say more once it
    exists. Refused where no security pass can run: a small task runs no reviews, and
    create-only work has no correctness pass for it to follow.
    """
    if record["size"] == "small":
        raise RecordError("a small task runs no reviews; there is nothing to add a security pass to")
    if record.get("review") == "per-plan" and record.get("scope", "step") == "step":
        # No pass to add: the plan-level record picks the flag up (`init --scope plan --from-dir`).
        already = bool(record.get("security"))
        record["security"] = True
        return not already
    names = [p["name"] for p in record["passes"]]
    if "security" in names:
        return False
    if "correctness" not in names:
        raise RecordError("this record has no correctness pass (profile %s); security follows correctness"
                          % record["profile"])
    entry = _entry("security", "pass", None, "agent:security-auditor")
    entry["rounds"] = []
    record["passes"].insert(names.index("correctness") + 1, entry)
    record["security"] = True
    return True


def dispose(record: Dict[str, Any], name: str, round_n: int, index: int, disposition: str,
            operator_quote: Optional[str] = None) -> None:
    """Record what was done with a finding. `index` counts from 1 within the round.
    A wrong direction needs the operator's own message, as `decide` does."""
    if not (disposition or "").strip():
        raise RecordError("a disposition needs text")
    p = _find(record, name)
    rounds = [r for r in p["rounds"] if r["n"] == round_n]
    if not rounds:
        raise RecordError("pass %r has no round %d" % (name, round_n))
    findings = rounds[0]["findings"]
    if not 1 <= index <= len(findings):
        raise RecordError("round %d of %r has %d finding(s); %d is out of range"
                          % (round_n, name, len(findings), index))
    finding = findings[index - 1]
    if finding.get("wrong_direction"):
        finding["operator_quote"] = _operator_quote(operator_quote, "a wrong direction in pass %r" % name)
    finding["disposition"] = disposition.strip()


def add_requirement(record: Dict[str, Any], text: str, status: str, evidence: str) -> None:
    if status not in REQ_STATUSES:
        raise RecordError("status must be one of %s, not %r" % (", ".join(REQ_STATUSES), status))
    if not (text or "").strip():
        raise RecordError("a requirement needs text")
    if not (evidence or "").strip():
        raise RecordError("a requirement needs evidence, met or not: what was looked at, and what it showed")
    entry = {"text": text.strip(), "status": status, "evidence": evidence.strip()}
    reqs = record["requirements"]
    for i, r in enumerate(reqs):
        if r["text"] == entry["text"]:
            reqs[i] = entry  # newer evidence for the same line replaces the old
            return
    reqs.append(entry)


def add_not_checked(record: Dict[str, Any], text: str) -> None:
    if not (text or "").strip():
        raise RecordError("a not-checked item needs text")
    record["not_checked"].append(text.strip())


def add_wrote(record: Dict[str, Any], by: str, model: str = "", reason: str = "") -> None:
    """Append who wrote the change. Every fallback and every change of writer says why."""
    if by not in WRITERS:
        raise RecordError("--by must be one of %s, not %r" % (", ".join(WRITERS), by))
    reason = (reason or "").strip()
    if not reason and (by == "main-session" or record.get("wrote")):
        raise RecordError("say why with --reason: only the first writer entry needs none")
    entry = {"by": by}
    if (model or "").strip():
        entry["model"] = model.strip()
    if reason:
        entry["reason"] = reason
    record.setdefault("wrote", []).append(entry)


def _written_by(record: Dict[str, Any]) -> str:
    """The report's line on who wrote the change."""
    if "wrote" not in record:
        return "not recorded (this record predates the field)"
    said = "; then ".join(
        "%s%s%s" % (e["by"].replace("-", " "), (" (%s)" % e["model"]) if e.get("model") else "",
                    (": %s" % e["reason"]) if e.get("reason") else "")
        for e in record["wrote"])
    if record.get("scope") == "plan":
        return "each step's own record names its writer" + ((". Fixes in this review: %s" % said) if said else "")
    return said or "nobody recorded yet"


def _create_only(record: Dict[str, Any], what: str) -> None:
    if record["profile"] == "build":
        raise RecordError("%s belong to creative-workflow work; this record's profile is build" % what)


def _same(path: str) -> str:
    """A path as compared: `a/./b.png` and `a/b.png` are one file."""
    return os.path.normcase(os.path.realpath(path.strip()))


def _is_picture(path: str) -> bool:
    return path.strip().lower().endswith(PICTURE_SUFFIXES)


def _cites_picture(line: str) -> bool:
    return _is_picture(line.strip().rsplit(":", 1)[0])


def add_pair(record: Dict[str, Any], reference: str, made: str, side_by_side: Optional[str] = None) -> None:
    _create_only(record, "paired images")
    if not (reference or "").strip() or not (made or "").strip():
        raise RecordError("a pair needs both a reference path and a made path")
    entry = {"reference": reference.strip(), "made": made.strip()}
    if side_by_side is not None:
        picture = side_by_side.strip()
        if not (_is_picture(picture) and os.path.isfile(picture) and os.path.getsize(picture)):
            raise RecordError("--side-by-side must be a picture file that exists and isn't empty, not %r"
                              % side_by_side)
        if _same(picture) in (_same(reference), _same(made)):
            raise RecordError("--side-by-side shows the reference beside what was made; %s is one of the two"
                              % picture)
        for x in record["pairs"]:
            if x.get("side_by_side") and _same(x["side_by_side"]) == _same(picture) \
                    and _same(x["reference"]) != _same(reference):
                raise RecordError("%s is already the side-by-side for %s; give this reference a picture of "
                                  "its own" % (picture, x["reference"]))
        entry["side_by_side"] = picture
    same = (_same(reference), _same(made))
    record["pairs"] = [x for x in record["pairs"] if (_same(x["reference"]), _same(x["made"])) != same] + [entry]


def expand_references(given: List[str]) -> "tuple[List[str], List[str]]":
    """The references, and the files a folder held that aren't pictures. A folder means the pictures
    in it at any depth; anything else is one reference as given, a live page included."""
    references, left_out = [], []  # type: List[str], List[str]
    for item in (g.strip() for g in given):
        if not item:
            raise RecordError("a reference needs a path or a name")
        if not os.path.isdir(item):
            references.append(item)
            continue
        pictures = []  # type: List[str]
        for root, folders, files in os.walk(item):
            folders[:] = sorted(f for f in folders if not f.startswith("."))
            for name in sorted(files):
                if not name.startswith("."):
                    (pictures if _is_picture(name) else left_out).append(os.path.join(root, name))
        if not pictures:
            raise RecordError("the reference folder %s holds no picture" % item)
        references += pictures
    unique = {}  # type: Dict[str, str]
    for r in references:
        unique.setdefault(_same(r), r)  # one file, however it is spelled
    return list(unique.values()), left_out


def _without_side_by_side(record: Dict[str, Any]) -> List[str]:
    covered = {_same(x["reference"]) for x in record["pairs"] if x.get("side_by_side")}
    return [r for r in record.get("references", []) if _same(r) not in covered]


def set_references(record: Dict[str, Any], references: List[str], line: str) -> List[str]:
    """Store the references the spec names, add a finding for each one no pair shows side by side,
    and return those."""
    p = _find(record, "likeness")
    if "seats" not in p:
        raise RecordError("the likeness pass has no council")
    if not p["rounds"]:
        raise RecordError("pass 'likeness' has no open round; run open-round first")
    if not _LINE_RE.match((line or "").strip()):
        raise RecordError("--line must be the spec's Reference line, as path:LINE, not %r" % line)
    record["references"] = list(references)
    missing = _without_side_by_side(record)
    there = {_same(f["text"][len(NO_SIDE_BY_SIDE):]) for f in p["rounds"][-1]["findings"]
             if f["text"].startswith(NO_SIDE_BY_SIDE)}
    for reference in missing:
        if _same(reference) not in there:
            add_finding(record, "likeness", "real", line, NO_SIDE_BY_SIDE + reference,
                        seats=["main-session"] if len(p["rounds"]) == 1 else None)
    return missing


def _answers(p: Dict[str, Any]) -> List[str]:
    """The art director's answers on a pass, in round order."""
    return [r["look"]["answer"] for r in p["rounds"] if "look" in r]


def look_owed(p: Dict[str, Any]) -> bool:
    """Whether the art director still has to answer on this pass. The operator's decision ends it."""
    if "seats" not in p or "art-director" not in SEATS[p["name"]] or not p["rounds"] or p.get("decision"):
        return False
    answers = _answers(p)
    if not answers:  # a seat not recorded yet counts as one that ran
        return p["seats"].get("art-director", {}).get("ran") != "no"
    return answers[-1] == "no" and "look" not in p["rounds"][-1]


def standing_no(p: Dict[str, Any]) -> bool:
    """Whether the art director's last answer on this pass is no, with no decision from the operator."""
    return "seats" in p and _answers(p)[-1:] == ["no"] and not p.get("decision")


def add_look(record: Dict[str, Any], name: str, answer: str, line: str = "", text: str = "") -> None:
    """The art director's answer in the pass's latest round. A `no` is a real finding by itself."""
    p = _find(record, name)
    if "seats" not in p or "art-director" not in SEATS[name]:
        raise RecordError("the %s pass has no art director" % name)
    if answer not in ANSWERS:
        raise RecordError("--answer must be one of %s, not %r" % (", ".join(ANSWERS), answer))
    if not p["rounds"]:
        raise RecordError("pass %r has no open round; run open-round first" % name)
    current, first = p["rounds"][-1], len(p["rounds"]) == 1
    if "look" in current:
        raise RecordError("the art director has already answered in round %d" % current["n"])
    if first and p["seats"].get("art-director", {}).get("ran") == "no":
        raise RecordError("the art-director seat is recorded as not run, so it gave no answer")
    line, text = (line or "").strip(), (text or "").strip()
    if answer == "no":
        if not text or not _cites_picture(line):
            raise RecordError("a no needs --text, and --line on a picture file, as made/hero.png:1")
        add_finding(record, name, "real", line, "the art director would not ship this: %s" % text,
                    seats=["art-director"] if first else None)
    current["look"] = {"answer": answer}
    if text:
        current["look"]["text"] = text


def add_playtest(record: Dict[str, Any], text: str) -> None:
    _create_only(record, "playtest items")
    if not (text or "").strip():
        raise RecordError("a playtest item needs text")
    record["playtest"].append(text.strip())


MIN_QUOTE_CHARS = 4
ACCEPTED_BY = "accepted by the coordinator, not read by the operator"


def _operator_quote(text: Optional[str], what: str) -> str:
    """The operator's message without its quote marks. Refused when there is none."""
    quote = (text or "").strip().strip("\"'`\u201c\u201d").strip()
    if len(quote) < MIN_QUOTE_CHARS or len(re.findall(r"\w", quote)) < 2:
        raise RecordError("%s needs the operator's own message, quoted (--operator-quote); it is not the "
                          "agent's to settle. Without one, the pass escalates to the operator" % what)
    return quote


def decide(record: Dict[str, Any], name: str, decision: str, operator_quote: Optional[str] = None) -> None:
    """Record the operator's call on a pass whose latest round still has a `real` finding.

    The call must carry the operator's own message, quoted: `decide` is reserved for the
    operator, and an agent that closes its own review rounds leaves nothing to escalate.
    """
    p = _find(record, name)
    if not (decision or "").strip():
        raise RecordError("a decision needs text: what the operator decided")
    quote = _operator_quote(operator_quote, "a decision on pass %r" % name)
    if p.get("decision"):
        raise RecordError("pass %r was already decided (%s); a decision is recorded once" % (name, p["decision"]))
    if not p["rounds"] or not any(f["class"] == "real" for f in p["rounds"][-1]["findings"]):
        raise RecordError("pass %r has no real finding in its latest round; there is nothing to decide" % name)
    p["decision"] = decision.strip()
    p["decision_quote"] = quote
    # The real findings left standing are what the operator settled: they read as decided, not OPEN.
    # One left open in an earlier round stops the pass too, so the decision settles it as well.
    for f in (f for r in p["rounds"] for f in r["findings"]):
        if f["class"] == "real" and not f.get("disposition"):
            f["disposition"] = "decided by the operator: %s" % p["decision"]


def accept(record: Dict[str, Any], name: str, commits: List[str], read: str) -> None:
    """Record that the plan's coordinator accepted the last round's fixes, which no review has read.

    Kept apart from `decision`, so it can never read as the operator's. Everything it refuses
    stays at `escalate`, for the operator.
    """
    p = _find(record, name)
    if p["kind"] != "pass" or name == "security":
        raise RecordError("the %s pass is not the coordinator's to accept; the operator decides it" % name)
    verdict = stop_verdict(record, name)
    if verdict != "escalate":
        raise RecordError("pass %r reads %s, not escalate; there is nothing to accept" % (name, verdict))
    real = [f for r in p["rounds"] for f in r["findings"] if f["class"] == "real"]
    if any(not f.get("disposition") for f in real):
        raise RecordError("pass %r has a real finding that is not fixed; the operator decides it" % name)
    if any(f.get("security_finding") for f in real):
        raise RecordError("pass %r has a security finding; the operator decides it" % name)
    if _answers(p)[-1:] == ["no"]:
        raise RecordError("the art director's last answer on pass %r is no; the operator decides it" % name)
    if not commits or not all(_COMMIT_RE.fullmatch(c) for c in commits):
        raise RecordError("--commits needs the commits that hold the fixes, 7 to 40 hex digits each")
    if not (read or "").strip():
        raise RecordError("an acceptance needs text: what the coordinator read and ran")
    p["acceptance"] = {"by": "coordinator", "commits": list(commits), "read": read.strip()}


def _readers(record: Dict[str, Any], name: str) -> List[Dict[str, Any]]:
    """The later passes that read what this one had fixed, in order."""
    names = [p["name"] for p in record["passes"]]
    return [p for p in record["passes"][names.index(name) + 1:] if p["name"] in READS_FIXES_OF.get(name, ())]


def stop_verdict(record: Dict[str, Any], name: str) -> str:
    p = _find(record, name)
    verdict = _rounds_verdict(record, p)
    return "continue" if verdict in ("done", "carry-on") and look_owed(p) else verdict


def _rounds_verdict(record: Dict[str, Any], p: Dict[str, Any]) -> str:
    if p.get("decision"):
        return "decided"
    if p.get("acceptance"):
        return "accepted"
    if not p["rounds"]:
        return "continue"
    real = [f for r in p["rounds"] for f in r["findings"] if f["class"] == "real"]
    if any(f.get("wrong_direction") and not f.get("operator_quote") for f in real):
        return "escalate"
    last = p["rounds"][-1]
    if not any(f["class"] == "real" for f in last["findings"]):
        return "done"
    if last["n"] < ROUND_CAP:
        return "continue"
    if last["n"] > ROUND_CAP or any(not f.get("disposition") for f in real):
        return "escalate"
    # The pass that reads the other fixes sees no picture, so it can't read the fix of a no.
    seen = _readers(record, p["name"]) and last.get("look", {}).get("answer") != "no"
    return "carry-on" if seen else "continue"


def not_ready(record: Dict[str, Any]) -> str:
    """Why the step may not be marked done, or "" when it may. A step record that asked for the
    clean writer must say who wrote. Past that, a record with no done-check (a small step, or
    per-plan review) has nothing to hold it."""
    if record.get("scope", "step") == "step" and record.get("wrote") == []:
        return "the clean writer was asked for and the record does not say who wrote: run `wrote`"
    for p in record["passes"]:
        if "seats" in p and p["rounds"]:
            left = [s for s in SEATS[p["name"]] if s not in p["seats"]]
            if left:
                return "not every seat of the council is accounted for (%s): run `seat`" % ", ".join(left)
    for p in record["passes"]:
        if look_owed(p):
            return OWED
        if standing_no(p):
            return STANDING_NO
        if p["name"] == "likeness" and "seats" in p and p["rounds"] and not p.get("decision"):
            if "references" not in record:
                return "the references are not listed: run `references`"
            missing = _without_side_by_side(record)
            if missing:
                return "%s%s: record it with `pair --side-by-side`" % (NO_SIDE_BY_SIDE, ", ".join(missing))
    for p in record["passes"]:
        if p["kind"] == "done-check":
            if not p["rounds"]:
                return "the done-check has no verdict: run it and record a round, empty when it passed"
            verdict = stop_verdict(record, p["name"])
            if verdict not in ("done", "decided"):
                return "the done-check has not passed (%s)" % verdict
    return ""


def doubt_theater(record: Dict[str, Any]) -> bool:
    rounds_with_findings = 0
    for p in record["passes"]:
        for r in p["rounds"]:
            if any(f["class"] == "real" for f in r["findings"]):
                return False
            if r["findings"]:
                rounds_with_findings += 1
    return rounds_with_findings >= 2


def status(record: Dict[str, Any]) -> Dict[str, Any]:
    counts = {c: 0 for c in CLASSES}
    per_pass = []
    for p in record["passes"]:
        for r in p["rounds"]:
            for f in r["findings"]:
                counts[f["class"]] += 1
        per_pass.append({"name": p["name"], "kind": p["kind"], "tier": p["tier"],
                         "rounds": len(p["rounds"]), "verdict": stop_verdict(record, p["name"])})
    return {"profile": record["profile"], "size": record["size"], "findings": counts,
            "doubt_theater": doubt_theater(record), "passes": per_pass}


def _open_real(record: Dict[str, Any]) -> int:
    n = 0
    for p in record["passes"]:
        for r in p["rounds"]:
            for f in r["findings"]:
                if f["class"] == "real" and not f.get("disposition"):
                    n += 1
    return n


def _seat_lines(p: Dict[str, Any]) -> List[str]:
    """The report's line for each of the council's seats."""
    out = []  # type: List[str]
    for seat in SEATS[p["name"]]:
        found = sum(1 for r in p["rounds"] for f in r["findings"] if seat in f.get("seats", []))
        how = p["seats"].get(seat)
        if not how:
            said = "not recorded"
        elif how["ran"] == "no":
            said = "did not run: %s" % how.get("reason", "")
        elif how["ran"] == "stand-in":
            said = "a stand-in ran (%s): %s" % (how.get("by", ""), how.get("reason", ""))
        else:
            said = "ran (%s)" % how.get("by", "")
        out.append("- seat %s · %s · %d finding(s)" % (seat, said, found))
    return out


def render_report(record: Dict[str, Any]) -> str:
    """The done-report as markdown. Reads the record; changes nothing."""
    lines = []  # type: List[str]
    reqs = record["requirements"]
    met = sum(1 for r in reqs if r["status"] == "met")
    escalated = [p["name"] for p in record["passes"] if stop_verdict(record, p["name"]) == "escalate"]
    decided = [p["name"] for p in record["passes"] if stop_verdict(record, p["name"]) == "decided"]
    accepted = [p["name"] for p in record["passes"] if stop_verdict(record, p["name"]) == "accepted"]
    scope = " · Scope: plan" if record.get("scope") == "plan" else ""
    lines += ["# Done-report", "",
              "Profile: %s · Size: %s%s" % (record["profile"], record["size"], scope),
              "Result: %d of %d requirements met · %d real finding(s) open · escalated: %s · %s%s"
              "doubt theater: %s"
              % (met, len(reqs), _open_real(record), ", ".join(escalated) or "none",
                 ("decided by the operator: %s · " % ", ".join(decided)) if decided else "",
                 ("%s: %s · " % (ACCEPTED_BY, ", ".join(accepted))) if accepted else "",
                 "yes" if doubt_theater(record) else "no"),
              "Written by: %s" % _written_by(record)]
    if record.get("no_council"):
        # With profile both, the code half may have had its council all the same.
        half = " for the likeness pass" if any("seats" in p for p in record["passes"]) else ""
        lines.append("Council: no round%s, because %s" % (half, record["no_council"]))
    lines += ["", "## Requirements", ""]
    if not reqs:
        lines.append("No requirements were recorded.")
    for r in reqs:
        lines.append("- [%s] %s — evidence: %s" % ("met" if r["status"] == "met" else "NOT MET",
                                                   r["text"], r["evidence"]))

    lines += ["", "## Reviews", ""]
    if not record["passes"] and record.get("review") == "per-plan":
        lines.append("No per-step review: this plan reviews once, over the whole plan (review: per-plan).")
    elif not record["passes"]:
        lines.append("No review ran: free checks only (size: %s)." % record["size"])
    for p in record["passes"]:
        if not p["rounds"]:
            if p["kind"] != "done-check":  # it grades this report, so it cannot have run yet
                lines += ["### %s — never ran" % p["name"], ""]
            continue
        tier = p["tier"] or p["reviewer"]
        verdict = stop_verdict(record, p["name"])
        if verdict == "decided":
            verdict = "decided by the operator: %s" % p["decision"]
            if p.get("decision_quote"):
                verdict += ' (operator said: "%s")' % p["decision_quote"]
        elif verdict == "accepted":
            verdict = "%s: %s (commits: %s)" % (ACCEPTED_BY, p["acceptance"]["read"],
                                               ", ".join(p["acceptance"]["commits"]))
        elif verdict == "carry-on":
            verdict = "carry-on: fixed in round %d, read next by %s" % (len(p["rounds"]),
                                                                       _readers(record, p["name"])[0]["name"])
        lines.append("### %s (%s) — %d round(s), %s" % (p["name"], tier, len(p["rounds"]), verdict))
        if "seats" in p:
            lines += _seat_lines(p)
        for r in p["rounds"]:
            look = r.get("look")
            if look:
                said = "yes, would ship it. A yes doesn't replace your own look" if look["answer"] == "yes" \
                    else "no, would not ship it"
                lines.append("- round %d · art director: %s%s"
                             % (r["n"], said, " (%s)" % look["text"] if look.get("text") else ""))
            if not r["findings"]:
                lines.append("- round %d · no findings" % r["n"])
            for f in r["findings"]:
                said = ' (operator said: "%s")' % f["operator_quote"] if f.get("operator_quote") else ""
                who = ", ".join(f.get("seats", []))
                if f.get("shows"):
                    who += "; shows %s" % f["shows"]
                lines.append("- round %d · %s · `%s`%s — %s → %s%s"
                             % (r["n"], f["class"], f["line"], " (%s)" % who if who else "", f["text"],
                                f.get("disposition") or DEFAULT_DISPOSITION[f["class"]], said))
        lines.append("")

    cr = record.get("cross_review")
    lines += ["## Cross-review", ""]
    if not cr:
        lines.append("Not recorded (this record predates the field).")
    else:
        lines.append("- %s%s%s" % (cr["ran"], (" (%s)" % cr["model"]) if cr.get("model") else "",
                                   (" — %s" % cr["reason"]) if cr.get("reason") else ""))
    lines += ["", "## Not checked", ""]
    unchecked = list(record["not_checked"])
    if not record["passes"] and record.get("review") == "per-plan":
        unchecked.append("Every per-step review: the plan is reviewed once, in loop-%s.json." % PLAN_REVIEW_SLUG)
    elif not record["passes"]:
        unchecked.append("Every review: this size runs free checks only.")
    unchecked += ["%s: the review never ran" % p["name"] for p in record["passes"]
                  if not p["rounds"] and p["kind"] != "done-check"]
    if unchecked:
        lines += ["- %s" % u for u in unchecked]
    else:
        lines.append("Nothing recorded as unchecked.")

    if record["profile"] in ("create", "both"):
        lines += ["", "## Paired images", ""]
        lines += ["- reference `%s` · made `%s`%s" % (x["reference"], x["made"], " · side by side `%s`"
                  % x["side_by_side"] if x.get("side_by_side") else "") for x in record["pairs"]] \
            or ["No pairs were recorded."]
        lines += ["", "## Playtest checklist", ""]
        lines += ["- [ ] %s" % t for t in record["playtest"]] or ["No playtest items were recorded."]
    return "\n".join(lines).rstrip("\n") + "\n"


def load(path: str) -> Dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as fh:
            rec = json.load(fh)
    except OSError as exc:
        raise RecordError("cannot read the record %s: %s" % (path, exc))
    except ValueError as exc:
        raise RecordError("the record %s is not valid JSON: %s" % (path, exc))
    if not isinstance(rec, dict) or rec.get("version") != RECORD_VERSION or not isinstance(rec.get("passes"), list):
        raise RecordError("the record %s is not a version-%d loop record" % (path, RECORD_VERSION))
    # Records written before the done-report existed lack these; they read as empty.
    for key in ("requirements", "not_checked", "pairs", "playtest"):
        rec.setdefault(key, [])
    # Records written before the review switch were reviewed per step.
    if rec.get("review", "per-step") not in REVIEW_MODES:
        raise RecordError("the record %s has a review that is not one of %s" % (path, ", ".join(REVIEW_MODES)))
    # Records written before the cross-review field read as not recorded, never as an error.
    cr = rec.get("cross_review")
    if cr is not None and not (isinstance(cr, dict) and cr.get("ran") in RAN_VALUES):
        raise RecordError("the record %s has a cross_review that is not {ran, reason}" % path)
    # Older records have no `wrote`; one that is there must be a list the report can read.
    wrote = rec.get("wrote", [])
    if not (isinstance(wrote, list) and all(isinstance(e, dict) and e.get("by") in WRITERS for e in wrote)):
        raise RecordError("the record %s has a wrote that is not a list of {by, ...}" % path)
    pairs = rec["pairs"]
    if not (isinstance(pairs, list) and all(
            isinstance(x, dict) and isinstance(x.get("reference"), str) and isinstance(x.get("made"), str)
            and isinstance(x.get("side_by_side", ""), str) for x in pairs)):
        raise RecordError("the record %s has pairs that are not {reference, made, side_by_side}" % path)
    references = rec.get("references", [])
    if not (isinstance(references, list) and all(isinstance(r, str) and r for r in references)):
        raise RecordError("the record %s has references that are not a list of paths" % path)
    for p in rec["passes"]:
        rounds = p.get("rounds") if isinstance(p, dict) else None
        if not (isinstance(rounds, list) and isinstance(p.get("name"), str)
                and all(isinstance(r, dict) and isinstance(r.get("findings"), list)
                        and all(isinstance(f, dict) for f in r["findings"]) for r in rounds)):
            raise RecordError("the record %s has a pass that is not {name, rounds: [{findings: [...]}]}" % path)
        known = SEATS.get(p.get("name"), ())
        seats = p.get("seats", {})
        if "seats" in p and not (known and isinstance(seats, dict) and all(
                k in known and isinstance(s, dict) and s.get("ran") in SEAT_RAN for k, s in seats.items())):
            raise RecordError("the record %s has seats that are not {seat: {ran, ...}} on a council pass" % path)
        for look in (r["look"] for r in rounds if "look" in r):
            if not ("seats" in p and "art-director" in known and isinstance(look, dict)
                    and look.get("answer") in ANSWERS and isinstance(look.get("text", ""), str)):
                raise RecordError("the record %s has a look that is not {answer: yes|no} on the art "
                                  "director's pass" % path)
        named = known + ("main-session",) if known else ()
        for f in (f for r in rounds for f in r["findings"]):
            if "seats" in f and not (isinstance(f["seats"], list) and all(s in named for s in f["seats"])):
                raise RecordError("the record %s has a finding whose seats are not a list of known seats" % path)
    return rec


def save(path: str, record: Dict[str, Any]) -> None:
    """Write beside the target and rename over it, so a crash never leaves half a record."""
    record["updated"] = _now()
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".loop-record-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(record, fh, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _shape_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--profile", choices=PROFILES)
    p.add_argument("--size", choices=SIZES)
    p.add_argument("--review", default="per-step", choices=REVIEW_MODES,
                   help="per-step (default): reviews per step; per-plan: one review over the whole plan")
    p.add_argument("--security", action="store_true",
                   help="the task touches auth, secrets, shell execution or network input")
    p.add_argument("--prose", action="store_true", help="the work is prose (turns the voice pass on)")
    p.add_argument("--no-voice", action="store_true", help="leave the voice pass out of prose work")


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="loop_record.py", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    pa = sub.add_parser("passes", help="print the passes to run, as JSON")
    _shape_flags(pa)
    ini = sub.add_parser("init", help="create a record for the task")
    _shape_flags(ini)
    ini.add_argument("--record", required=True)
    ini.add_argument("--scope", default="step", choices=("step", "plan"),
                     help="plan: the plan-level record of a per-plan review (needs --from-dir)")
    ini.add_argument("--from-dir", help="the task folder holding the step records (--scope plan)")
    ini.add_argument("--clean-writer", action="store_true",
                     help="a clean writer was asked for; at medium or large, say who wrote with `wrote`")
    ini.add_argument("--council", action="store_true",
                     help="a council was asked for; at medium or large, say how each seat ran with `seat`")
    ini.add_argument("--sound", action="store_true", help="the work is sound, so no visual council reviews it")
    ini.add_argument("--pictures", action="store_true",
                     help="writing or sound that has pictures too: the visual council reviews them")
    for name, helptext in (("open-round", "open the pass's next round"),
                           ("add", "record a finding in the pass's latest round"),
                           ("stop", "should this pass stop?")):
        sp = sub.add_parser(name, help=helptext)
        sp.add_argument("--record", required=True)
        sp.add_argument("--pass", dest="pass_name", required=True)
        if name == "add":
            sp.add_argument("--class", dest="cls", required=True, choices=CLASSES)
            sp.add_argument("--line", required=True, help="path:LINE the finding cites")
            sp.add_argument("--text", required=True)
            sp.add_argument("--disposition", help="what was done with it, when already known")
            sp.add_argument("--wrong-direction", action="store_true",
                            help="direction pass only: the approach would not meet the anchor; the operator settles it")
            sp.add_argument("--security-finding", action="store_true",
                            help="a real finding about security: a coordinator may not accept its fix")
            sp.add_argument("--seat", action="append", help="who reported it, in round 1 of a council pass")
            sp.add_argument("--shows", choices=SHOWS, help="what the tech lead's finding shows")
    dc = sub.add_parser("decide", help="record the operator's call on a pass with a real finding standing")
    dc.add_argument("--record", required=True)
    dc.add_argument("--pass", dest="pass_name", required=True)
    dc.add_argument("--decision", required=True, help="what the operator decided, in their words")
    dc.add_argument("--operator-quote", required=True,
                    help="the operator's own message, quoted; decide is refused without one")
    ac = sub.add_parser("accept", help="record that a plan's coordinator accepted an escalated pass's last fixes")
    ac.add_argument("--record", required=True)
    ac.add_argument("--pass", dest="pass_name", required=True)
    ac.add_argument("--commits", required=True, nargs="+", metavar="SHA", help="the commits that hold the fixes")
    ac.add_argument("--read", required=True, help="what the coordinator read and ran before accepting")
    st = sub.add_parser("status", help="every pass's verdict, finding counts, doubt theater")
    st.add_argument("--record", required=True)
    ds = sub.add_parser("dispose", help="record what was done with a finding")
    ds.add_argument("--record", required=True)
    ds.add_argument("--pass", dest="pass_name", required=True)
    ds.add_argument("--round", dest="round_n", required=True, type=int)
    ds.add_argument("--finding", dest="index", required=True, type=int, help="1-based, within the round")
    ds.add_argument("--disposition", required=True)
    ds.add_argument("--operator-quote", help="the operator's own message, quoted; needed for a wrong direction")
    se = sub.add_parser("seat", help="record how one of the council's seats ran")
    se.add_argument("--record", required=True)
    se.add_argument("--pass", dest="pass_name", required=True)
    se.add_argument("--seat", required=True)
    se.add_argument("--ran", required=True, choices=SEAT_RAN)
    se.add_argument("--by", default="", help="the model that ran; needed unless it didn't run")
    se.add_argument("--reason", default="", help="why; needed for a stand-in or a seat that didn't run")
    wr = sub.add_parser("wrote", help="record who wrote the change: the clean writer or the main session")
    wr.add_argument("--record", required=True)
    wr.add_argument("--by", required=True, choices=WRITERS)
    wr.add_argument("--model", default="", help="the model that wrote")
    wr.add_argument("--reason", default="", help="why; needed for every entry but the first writer's")
    rq = sub.add_parser("requirement", help="record a Done-when line, met or not, with its evidence")
    rq.add_argument("--record", required=True)
    rq.add_argument("--text", required=True)
    rq.add_argument("--status", required=True, choices=REQ_STATUSES)
    rq.add_argument("--evidence", required=True)
    nc = sub.add_parser("not-checked", help="record something the run did not look at")
    nc.add_argument("--record", required=True)
    nc.add_argument("--text", required=True)
    pr = sub.add_parser("pair", help="record a reference beside what was made (creative-workflow)")
    pr.add_argument("--record", required=True)
    pr.add_argument("--reference", required=True)
    pr.add_argument("--made", required=True)
    pr.add_argument("--side-by-side", help="the picture that shows the reference beside what was made")
    rf = sub.add_parser("references", help="list the spec's references; each needs a side-by-side picture")
    rf.add_argument("--record", required=True)
    rf.add_argument("--reference", required=True, nargs="+", action="extend", metavar="PATH",
                    help="a picture, a folder or a name; repeat the flag or give several")
    rf.add_argument("--line", required=True, help="the spec's Reference line, as path:LINE")
    lk = sub.add_parser("look", help="the art director's answer to: would you ship this?")
    lk.add_argument("--record", required=True)
    lk.add_argument("--pass", dest="pass_name", required=True)
    lk.add_argument("--answer", required=True, choices=ANSWERS)
    lk.add_argument("--line", default="", help="PICTURE:LINE; needed for a no")
    lk.add_argument("--text", default="", help="why; needed for a no")
    pt = sub.add_parser("playtest", help="record a playtest checklist item (creative-workflow)")
    pt.add_argument("--record", required=True)
    pt.add_argument("--text", required=True)
    rp = sub.add_parser("report", help="print the done-report as markdown")
    rp.add_argument("--record", required=True)
    sc = sub.add_parser("add-security", help="add the security pass after correctness")
    sc.add_argument("--record", required=True)
    cx = sub.add_parser("cross-review", help="record whether a pass's review ran cross-model")
    cx.add_argument("--record", required=True)
    cx.add_argument("--pass", dest="pass_name", required=True)
    cx.add_argument("--ran", required=True, choices=RAN_VALUES)
    cx.add_argument("--reason", default="", help="the CROSS-REVIEW-DEGRADED reason; needed unless cross-model")
    cx.add_argument("--reviewed-by", default="", help="the model that gave the review, as cross-review.sh names it on stderr")
    pa2 = sub.add_parser("path", help="print where the record goes, beside the spec")
    pa2.add_argument("--slug")
    pa2.add_argument("--plan-review", action="store_true",
                     help="the plan-level record (slug %s)" % PLAN_REVIEW_SLUG)
    pa2.add_argument("--plan", help="the task's plan.md")
    pa2.add_argument("--project-root", help="the repo root, when there is no plan")
    pa2.add_argument("--must-exist", action="store_true", help="exit 1 when no record is there")
    rd = sub.add_parser("ready", help="may the step be marked done? exit 1 with no record, or no passed done-check")
    rd.add_argument("--slug", required=True)
    rd.add_argument("--plan", help="the task's plan.md")
    rd.add_argument("--project-root", help="the repo root, when there is no plan")
    return p


def _utf8_stdio() -> None:
    """Write UTF-8 whatever the console's code page is: a Windows console's cp1252 cannot encode
    the arrows and dots this prints. A stream that cannot be reconfigured is left alone."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv: Optional[List[str]] = None) -> int:
    _utf8_stdio()
    try:
        args = _build_parser().parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        if args.cmd in ("passes", "init") and getattr(args, "scope", "step") == "step" \
                and not (args.profile and args.size):
            raise RecordError("--profile and --size are required")
        if args.cmd == "passes":
            print(json.dumps(passes_for(args.profile, args.size, args.security, args.prose,
                                        not args.no_voice, args.review), indent=2))
            return 0
        if args.cmd == "init":
            if os.path.exists(args.record):
                raise RecordError("%s already exists; a record is never overwritten" % args.record)
            if args.scope == "plan":
                if args.council:
                    raise RecordError("a plan-level review has no council")
                if not args.from_dir:
                    raise RecordError("--scope plan needs --from-dir, the folder holding the step records")
                profile, security = plan_shape_from_dir(args.from_dir)
                save(args.record, new_plan_record(profile, security or args.security))
                return 0
            save(args.record, new_record(args.profile, args.size, args.security, args.prose,
                                         not args.no_voice, args.review, args.clean_writer, args.council,
                                         args.sound, args.pictures))
            return 0
        if args.cmd == "path":
            if bool(args.slug) == bool(args.plan_review):
                raise RecordError("pass --slug, or --plan-review for the plan-level record, not both")
            target = record_path(PLAN_REVIEW_SLUG if args.plan_review else args.slug,
                                 args.plan, args.project_root)
            print(target)
            if args.must_exist and not os.path.isfile(target):
                print("loop_record: no record at %s" % target, file=sys.stderr)
                return 1
            return 0
        if args.cmd == "ready":
            target = record_path(args.slug, args.plan, args.project_root)
            why = not_ready(load(target)) if os.path.isfile(target) else "no record at %s" % target
            print("not ready: %s" % why if why else "ready")
            return 1 if why else 0
        rec = load(args.record)
        if args.cmd == "cross-review":
            set_cross_review(rec, args.pass_name, args.ran, args.reason, args.reviewed_by)
            save(args.record, rec)
        elif args.cmd == "open-round":
            print(open_round(rec, args.pass_name))
            save(args.record, rec)
        elif args.cmd == "add":
            add_finding(rec, args.pass_name, args.cls, args.line, args.text, args.disposition,
                        args.wrong_direction, args.security_finding, args.seat, args.shows)
            save(args.record, rec)
        elif args.cmd == "stop":
            verdict = stop_verdict(rec, args.pass_name)
            print(verdict)
            if look_owed(_find(rec, args.pass_name)):
                print("loop_record: %s" % OWED, file=sys.stderr)
            return 3 if verdict == "escalate" else 0
        elif args.cmd == "references":
            references, left_out = expand_references(args.reference)
            missing = set_references(rec, references, args.line)
            save(args.record, rec)
            for f in left_out:
                print("left out, not a picture: %s" % f)
            for r in missing:
                print(NO_SIDE_BY_SIDE + r)
            if missing:
                return 1
            print("every reference has a side-by-side picture")
        elif args.cmd == "status":
            print(json.dumps(status(rec), indent=2))
        elif args.cmd == "report":
            sys.stdout.write(render_report(rec))
        elif args.cmd == "add-security":
            print("added" if add_security(rec) else "already there")
            save(args.record, rec)
        else:
            if args.cmd == "dispose":
                dispose(rec, args.pass_name, args.round_n, args.index, args.disposition, args.operator_quote)
            elif args.cmd == "decide":
                decide(rec, args.pass_name, args.decision, args.operator_quote)
            elif args.cmd == "accept":
                accept(rec, args.pass_name, args.commits, args.read)
            elif args.cmd == "seat":
                set_seat(rec, args.pass_name, args.seat, args.ran, args.by, args.reason)
            elif args.cmd == "look":
                add_look(rec, args.pass_name, args.answer, args.line, args.text)
            elif args.cmd == "wrote":
                add_wrote(rec, args.by, args.model, args.reason)
            elif args.cmd == "requirement":
                add_requirement(rec, args.text, args.status, args.evidence)
            elif args.cmd == "not-checked":
                add_not_checked(rec, args.text)
            elif args.cmd == "pair":
                add_pair(rec, args.reference, args.made, args.side_by_side)
            else:
                add_playtest(rec, args.text)
            save(args.record, rec)
        return 0
    except RecordError as exc:
        print("loop_record: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
