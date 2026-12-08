---
title: code-review — design
status: launched
kind: design
scope: feature
area: crickets/code-review
governs: [src/code-review/]
parent: crickets-hld.md
seeded: 2026-06-20
approved: 2026-06-23
---

> [!NOTE]
> **LAUNCHED (lifted 2026-06-24, AG Phase 3; originally approved 2026-06-23) · locked 2026-06-28 (final AG design sweep).** child-design — **the `code-review` capability** (adversarial review — assume the code is broken and prove otherwise). `status: launched` (lifted into tracked `wiki/designs/` 2026-06-24, AG Phase 3). Points *up* at the [crickets HLD](crickets-hld.md).

> [!WARNING]
> **Partly out of date (2026-11-22):** crickets plan 104 retired pieces this page still describes as current; see the amendment log. The later wiki migration reconciles the body.

# code-review

## Objective

`code-review` **assumes the code is broken and makes you prove it isn't** — adversarial review that reports a failing test, a `file:line` defect, or `NO ISSUES FOUND`, and **never fixes**. It is an implementation of the **`good`** opinion applied to code: the standard that a change has to survive a hostile read. This discipline is the contract every reviewer returns against.

## Overview

The primitives, all delivered.

**Commands** *(operator-invoked):*

| Command | What it does |
|---|---|
| `/code-review` | Standalone adversarial review of a diff or PR. |
| `/doubt` | In-flight review of a decision *before* it stands. |
| `/simplify` | Cut accidental complexity, no behavior change. |

**Sub-agents** *(auto-dispatched during review):*

- `adversarial-reviewer` — the in-process critic.
- `adversarial-reviewer-cross` — a cross-model second opinion (Gemini).
- `security-auditor` — boundary threat modeling.
- `test-engineer` — coverage audit.

Plus the **`evidence-tracker`** hook (fires in `/work`), the `cross-review.sh` script, and the `security-review` + `testing-strategy` skills.

![The code-review capability — an implementation of `good` applied to code — composes three surfaces (commands /code-review·/doubt·/simplify, the adversarial sub-agents incl. the cross-model variant, and the evidence-tracker /work-gate hook); the sub-agents are auto-dispatched by /review and the hook gates /work; every reviewer returns a falsifiable finding — failing test · file:line · NO ISSUES, prose rejected](diagrams/crickets-code-review.svg)

*Three operator-invoked commands + the auto-dispatched adversarial sub-agents + the `evidence-tracker` `/work` gate; every reviewer returns a falsifiable finding (prose rejected) — what `good` means concretely.*

## Design

### The commands

- **`/code-review`** — standalone adversarial review of a diff or PR (a commit range / branch / PR / URL, or the working-tree diff). It dispatches the cross-model reviewer first, then the in-process one for corroboration, and reports a failing test / `DEFECT file:line` / `NO ISSUES FOUND`; never fixes. *Invoked by the operator, on demand — a standalone command, not part of a workflow.*
- **`/doubt`** — in-flight review of a decision before it stands: CLAIM → EXTRACT → DOUBT → RECONCILE → STOP, with a hard 3-cycle cap. Catches a contract-misread or a wrong assumption *before* the code is written. *Invoked by the operator, on demand.*
- **`/simplify`** — cut accidental complexity (Chesterton's Fence — understand why code exists before removing it — + the Rule of 500); no behavior change; returns safe removals + Rule-of-500 flags for operator approval. *Invoked by the operator, on demand.*

### The sub-agents

- **`adversarial-reviewer`** — the in-process critic, framed "the code contains bugs, find them"; returns the three-form contract. *Invoked automatically as part of the `/review` workflow (in [development-lifecycle](crickets-development-lifecycle.md)), and by `/code-review`.*
- **`adversarial-reviewer-cross`** — a cross-model second opinion (Gemini, via `cross-review.sh`), graceful-fallback to the in-process reviewer when unavailable. *Invoked automatically by `/code-review` first, and by `/review` when a cross-model pass is available.*
- **`security-auditor`** — three-tier boundary threat modeling (LLM API / persistence / system execution) → `VULNERABILITY file:line`. *Invoked by the `security-review` skill, or automatically by `/review` when security review is requested.*
- **`test-engineer`** — Beyoncé-rule + prove-it coverage audit → `MISSING-TEST`. *Invoked by the `testing-strategy` skill, or automatically by `/review` when a coverage review is requested.*

### The contract — falsifiable findings only

Every reviewer returns one of three forms: **a failing test · a `DEFECT` / `VULNERABILITY` / `MISSING-TEST` at `file:line` · `NO ISSUES FOUND`.** **Prose-only critiques are rejected.** This is the discipline that makes the review trustworthy — it forces a finding you can act on or reproduce, not an opinion. It is also what `good` *means*, concretely.

### `evidence-tracker` — the verification gate

A PreToolUse hook (shipped here, enforcing [development-lifecycle](crickets-development-lifecycle.md)'s `/work`): it blocks a `[ ] → [x]` checkbox flip unless the task's verification evidence is present — default-fail, with a per-task `**Evidence:** none — <rationale>` opt-out. It keeps "done" honest. A plan is a file agentm lists among the project's plans — a task's `tasks/<name>/plan.md` in the vault — or a repo-local `.harness/PLAN(-slug).md`, which is gated by its shape alone. The hook asks agentm only when an edit would flip a checkbox, and fails closed when agentm is installed but gives no answer. *Invoked automatically — the hook fires on every `/work` checkbox flip.*

### Opinions it consumes

code-review **implements `good`** — the adversarial-review contract *is* what `good` looks like applied to code: a change has to survive a hostile read, and a finding has to be a falsifiable `file:line`, not an opinion. *(The standard is hardwired in the reviewers — `adversarial-reviewer.md` declares `opinions: [good]` frontmatter as a **self-provider** binding, per the locked [agentm opinion-registry consumer grammar](https://github.com/alexherrero/agentm/wiki/agentm-opinions-and-gates): code-review IS the `good` opinion's `implements:` artifact, so it stays hardwired with no interpolation, and `scripts/check-opinion-self-provider-drift.py` (PLAN-opinion-consumer-grammar task 3, 2026-07-07) flags agentm's `opinions/good.md` stub if it drifts from this file's own prose. Full request-by-name resolution — `opinion_request("good")` at runtime — remains future registry work.)*

## Dependencies

- **enhances [development-lifecycle](crickets-development-lifecycle.md)'s `review`** — `/review` dispatches the adversarial pass; the `evidence-tracker` hook gates `/work`.
- **implements the `good` opinion** ([agentm Opinions](https://github.com/alexherrero/agentm/wiki/agentm-opinions-and-gates)) — the adversarial-review contract *is* what `good` looks like.
- **composed by [diagnostics](crickets-diagnostics.md)** (hypothesis verification — *real bug, or an assumption?*) and **[maintenance](crickets-maintenance.md)** (a no-living-callers check on a removal).
- **composes [privacy](crickets-privacy.md)'s `pii-scrubber` on the cross-model path** — the raw diff sent to an external model (Gemini → Google) is scrubbed before shell-out, or a pre-flight re-confirm fires on scrub-positive material; opting into a second opinion is not consent to ship a secret to a third party. **`[PENDING-IMPL]`** — the scrub is not yet wired into `cross-review.sh`.
- Points up at the [crickets HLD](crickets-hld.md); the requires/enhances mechanics are in [crickets-composition](crickets-composition.md).

## Risks & open questions

- **The `good` opinion is hardwired today, now declared + drift-checked** — the three-form contract is embedded in the reviewers, and `adversarial-reviewer.md`'s `opinions: [good]` frontmatter (PLAN-opinion-consumer-grammar task 3, 2026-07-07) makes the binding explicit + monitored (`check-opinion-self-provider-drift.py`) rather than silently implicit; requesting `good` by name (`opinion_request`) at runtime is still future registry work (the [Opinions design](https://github.com/alexherrero/agentm/wiki/agentm-opinions-and-gates)). **`[PENDING-IMPL]`** — wire the request-by-name when the Opinion registry ships; until then the hardwired-but-declared contract *is* `good`.
- **The cross-model reviewer depends on an external CLI** (`agy`, serving Gemini — retargeted from the standalone `gemini` CLI in V8 proving Lane G, 2026-07-13, after Google discontinued it for individuals) — opt-in per invocation, pinned to the strongest Gemini `agy models` serves (`CROSS_REVIEW_MODEL` names another without editing the script; amendment 2026-10-16), and graceful-fallback to the in-process reviewer; not a hard dependency. **Its answers take time:** `agy`'s print mode waits 180 s, and a code-diff review over about 50 KB of material outruns it, so the script degrades such material before calling `agy` (amendment 2026-09-13). **`agy -p` is a full agent:** left alone it investigates the paths the material names instead of answering, so each call opens with a no-tools line and runs from a fresh empty folder whose hook denies every tool (amendment 2026-12-01). **It also crosses a trust boundary** — the raw diff goes to a third-party model with no redaction today; composing `privacy`'s `pii-scrubber` (Dependencies) closes it (`[PENDING-IMPL]`).
- **The `{domain}-review` family is future scope** — peer-review beyond code (`design-review`, `doc-review`) arrives as sibling plugins, not a bloated single one.
- **Re-audit triggers:** wire `opinion_request("good")` when the registry ships; add `{domain}-review` siblings when peer-review beyond code is needed.

## References

- crickets `src/code-review/` — commands (`/code-review`, `/doubt`, `/simplify`) · agents (`adversarial-reviewer`, `adversarial-reviewer-cross`, `security-auditor`, `test-engineer`) · `evidence-tracker` hook · `cross-review.sh` · skills (`security-review`, `testing-strategy`); declares `[adversarial-review]`
- **Up / composes:** [crickets HLD](crickets-hld.md) · [composition](crickets-composition.md) · [agentm Opinions](https://github.com/alexherrero/agentm/wiki/agentm-opinions-and-gates) (`good`)

## Amendment log

**2026-12-08 — a signed-out reviewer CLI stops the review (code-review 2.4.0, development-lifecycle 2.4.0).** On 2026-11-26 an Antigravity `/work` run met `agy` with no session: in print mode it started a browser sign-in, waited 60 s, printed "error: authentication failed or timed out" and exited 1. The `claude` CLI said "Not logged in · Please run /login". Each pass fell back to a same-model reviewer under a `CROSS-REVIEW-DEGRADED` line, the run went on, and the operator found out only by reading the transcript. A sign-in is something only the operator can do, so a fallback hides the one action that fixes it. `cross-review.sh` now reads those messages from a call that gave no review and exits 3 with one `CROSS-REVIEW-NEEDS-LOGIN: <CLI> signed out: <how to sign in>, then run the review again` line. `adversarial-reviewer-cross` relays it with no fallback, and `/build-it` and `/create-it` stop and ask, even mid-`/work`. On Antigravity a signed-out `agy` stops before the `claude` CLI, and `claude auth status` (no model call) adds the CLI to the same line when it is signed out too. *Why not review through the `claude` CLI and mention `agy` afterwards:* the operator would still need to read the transcript to learn of it, which is the failure being fixed. *Why not check both sign-ins before every review:* agy has no sign-in status command that cannot itself start a browser sign-in, and the failing call already says what is wrong. *Why not match agy's log line "not logged into Antigravity":* agy writes it at startup even on calls that then sign in silently. *Re-audit trigger:* `agy` or the `claude` CLI changes its sign-in wording, or a review falls back with a sign-in message on its stderr.

**2026-12-01 — the cross-model call answers from the material, with tools denied (code-review 2.3.2).** `agy -p` runs as a full agent with `run_command`, `read_file` and search, and print mode asks no permission. During agentm task 209 every cross-model review degraded: on a 12.8 KB direction review, Gemini 4 Neon (High) ran 66 agent steps (git log, git show and grep in the caller's worktree, reads of live files) and hit the 300 s print timeout without writing a word. Size was not the cause; the same material with a no-tools line, run from an empty folder, answered in one step in 89 s. Each call now does three things. The prompt opens with a line telling the model to answer from the material alone and call no tool. `agy` runs from a fresh `mktemp -d` folder, one per call and removed afterwards, so the caller's repo, `AGENTS.md` and `GEMINI.md` are out of reach. That folder holds `.agents/hooks.json`, whose `PreToolUse` hook (matcher `*`) answers `deny`, which `agy` 1.5.21 enforces as "tool call denied by pre-tool hook" (confirmed live for `run_command` and `read_file`). Measured live the same day (`high` tier, a shim that kept `agy`'s stream-json and counted tool steps): five calls on agentm review material of 14, 18, 33 (twice) and 72 KB made no tool step, each answering in one agent step. Four answered, in 105, 245, 269 and 202 s. One of the two 33 KB calls was still thinking when the 300 s timeout fired. So the tools are gone, but Gemini 4 Neon (High) now takes anywhere from about 100 s to over 300 s, and that does not follow material size; whether the tier wants another model or a longer timeout is a separate question. *Why not `--sandbox`:* it restricts only the terminal, so `read_file` and search still run. *Why not `--settings`:* nothing in `agy`'s embedded docs says it carries hooks or a tool list, while a workspace `hooks.json` is documented and was proven live. *Why not the prompt line alone:* it is a request, and the hook is what holds when the model ignores it. *Re-audit trigger:* `agy` changes where it loads workspace hooks or how it reads a `deny`, gains a flag that turns tools off for print mode, or a review's stream shows a tool step again.

**2026-10-30 — the cross-model call switches agentm's recall off (code-review 0.4.4).** agentm installs an `agy` plugin that runs its memory-recall hooks on every `agy` call, and `cross-review.sh` calls `agy -p`, so a review would have been handed the operator's vault and a recall for its own prompt, and spent plan quota on both. The call now runs with `AGENTM_AGY_RECALL=off`, which the plugin's handlers check. Why not leave the review to find its own isolation: `agy` has no flag that turns a plugin off for one run, and the review is meant to judge the material cold. Re-audit when `agy` gains a per-run plugin switch, or when agentm's switch changes name.

**2026-10-16 — a model `agy` rejects is named in the marker (code-review 0.4.2).** `agy` 1.4.0 prints its model-rejection error above a list of about 13 served models, and the script kept only the last five stderr lines, so the 0.4.0 retirement surfaced as `agy returned no output (exit 1 after 3s, ...)` with no error line in sight. The script now greps `agy`'s stderr for the rejection text and degrades with `agy does not serve model '<MODEL>' (see agy models; CROSS_REVIEW_MODEL names another)`, passing the error line and the model list to stderr. Exit 1, the marker shape and no-retry are unchanged. *Why not keep more stderr lines:* the reason would still say "no output", and a longer tail only moves the cutoff. *Why not check `agy models` before each call:* a network round trip on every review to catch a failure that already costs only 3 s. *Re-audit trigger:* `agy` changes its rejection wording or exit code, or a review degrades with "no output" in seconds while `agy models` doesn't list the pin.

**2026-10-16 — the cross-model pin moves to Gemini 4 Argon (High), and `CROSS_REVIEW_MODEL` overrides it (code-review 0.4.1).** `agy` 1.4.0 stopped serving "Gemini 3.1 Pro (High)" and now rejects the name in about 3 s with exit 1 and nothing on stdout. Every review since then took the same-model fallback, first seen in agentm task 191's `/bugfix` as `agy returned no output (exit 1 after 3s, ...)`. The pin is now "Gemini 4 Argon (High)", the strongest of what `agy models` lists (Gemini 4 Argon and Gemini 3.8 Flash, each Low/Medium/High). `CROSS_REVIEW_MODEL` names another model, so the next retirement can be worked around before a plugin update ships. Output contract, single retry, exit codes and the marker are unchanged. Verified live: a planted-bug diff came back as a real failing test from Gemini, exit 0, in 13 s. *Why not resolve the model from `agy models` at run time:* that costs a network round trip on every review, and nothing in the listing ranks models, so the script would need a ranking rule of its own that goes stale the same way a pin does. *Why not the agentm kernel config:* bash would need a JSON reader to get at it, and `CROSS_REVIEW_MAX_BYTES` already makes an environment variable this script's knob. *Re-audit trigger:* `agy models` drops or renames Gemini 4 Argon, or a review degrades with exit 1 within seconds.

**2026-09-22 — the evidence tracker gates a task's `plan.md` again (code-review 0.4.0; agentm-vault part 15, crickets task 100).** Since the projects migration on 2026-09-16, a plan has lived at `tasks/<name>/plan.md` in the vault. The hook only recognized `PLAN(-slug).md` directly under a `.harness` or vault harness directory, so no `[x]` flip in a task had been gated since the move. A file is now a plan when agentm lists it (`scripts/project_homes.py plans`, over agentm's `list-plans`). A repo-local `.harness/PLAN(-slug).md` stays gated by its shape. agentm is asked only once an edit would flip a checkbox, so an ordinary Write spawns nothing. An installed agentm that gives no answer blocks the flip, because the gate is default-fail. Without agentm, only the repo-local shape is gated. *Why not match `tasks/*/plan.md` by shape:* crickets composes no project layout, and where a project keeps its tasks is agentm's answer. *Re-audit* if the extra call on a flip shows up in hook latency.

**2026-09-13 — every fallback exit carries the marker, and material over a measured ceiling skips `agy` (code-review 0.3.4).** The agentm plan 07 review ran `cross-review.sh` five times on 67–216 KB of material. Each run hit `agy`'s 180 s print timeout, which `agy` meets by exiting 0 with nothing on stdout and a "print timeout" line on stderr. The script sent that stderr to `/dev/null` and printed no marker on that branch, so the review went same-model with nothing to relay. Every non-zero exit now goes through one `degrade()` that prints the marker as stdout's only line. A no-output reason carries `agy`'s exit code, the seconds it ran and whether the timeout fired, and a timed-out partial answer degrades rather than passing `validate()`. Material over `MAX_MATERIAL_BYTES` (50,000) degrades before `agy` is called; `CROSS_REVIEW_MAX_BYTES` overrides it. The number is measured: with the script's framing and model, one call at a time, code-diff reviews took 112 s at 34 KB, 154 s at 50 KB, 197 s at 67 KB and 239 s at 130 KB, and one of eleven runs at 67 KB or more finished inside 180 s. *Why not a ceiling at the smallest failure (67 KB):* 50–67 KB is unmeasured, and a false block costs the caller a split while a false attempt costs the whole timeout. *Why not raise the timeout instead:* every uncensored review from 67 to 130 KB finished in 197–304 s, so a longer timeout would have rescued these runs, but it lengthens the wait before every fallback that `/review` and `/code-review` callers sit through; that is the operator's call, left open here. *Re-audit trigger:* the print timeout, the model or `agy`'s timeout behavior changes, or a review under 50 KB runs out of time.

**2026-07-13 — cross-model transport retargeted from `gemini` to `agy` (V8 proving Lane G).** Google discontinued the standalone Gemini CLI for individuals ("migrate to the Antigravity suite of products"); `cross-review.sh`'s `call_gemini()` became `call_agy()`, invoking `agy -p ... --model "Gemini 3.1 Pro (High)" --print-timeout 180s`. One real behavioral adaptation: `agy -p` does not append piped stdin to the prompt the way `gemini -p` did (confirmed live), so the review material is now concatenated directly into the `-p` argument string instead, with `agy`'s own stdin explicitly closed. Architecture unchanged — output contract, single retry, exit-code semantics, and the `CROSS-REVIEW-DEGRADED` marker (now keyed on `command -v agy`) all carry over verbatim. Verified against a real cross-model review on a small planted-bug diff: `agy` returned a genuine failing test, exit 0, no degradation marker. *Re-audit trigger:* `agy`'s CLI surface changes (flags, stdin handling, model-name strings), or Google ships a general-availability replacement for the discontinued Gemini CLI.

**2026-07-07 — self-provider `good` binding declared + drift-checked (PLAN-opinion-consumer-grammar task 3).** `adversarial-reviewer.md` gained `opinions: [good]` frontmatter — a **self-provider** binding under the locked agentm opinion-registry consumer grammar (code-review IS the `good` opinion's `implements:` artifact, so it stays hardwired with no interpolation). `scripts/check-opinion-self-provider-drift.py` now flags agentm's `opinions/good.md` stub if it drifts from this file's own prose (never the reverse). Updated "Opinions it consumes" and the hardwired-opinion risk bullet to reflect that the binding is now explicit and monitored, not silently implicit — full `opinion_request("good")` runtime resolution is unchanged, still `[PENDING-IMPL]`. *Note for `crickets-composition.md` readers:* this does not move code-review off composition's "still hardwired" list — a self-provider binding stays hardwired by design; only cross-plugin bindings (e.g. `design`→`good`) move to "interpolated." *Re-audit trigger:* `opinion_request("good")` ships at runtime, or the drift check's anchor list needs revision as this file's prose evolves.

**2026-06-28 — lock-down sweep (operator review).** Converted the structure mermaid to a house-style hand-SVG (`diagrams/crickets-code-review.svg`). Confirmed code-review is *an implementation of `good` applied to code* and the falsifiable-findings-only invariant (failing test / `file:line` / `NO ISSUES`; prose rejected). The folded ADR 0009 record and the newest-first log are unchanged. Locked as a v5–v8 guidepost.

**2026-06-28 — compose `pii-scrubber` on the cross-model path (critique W9).** Named `privacy`'s `pii-scrubber` in Dependencies and flagged the trust-boundary in Risks: the raw diff shipped to the external model (Gemini → Google) is scrubbed before shell-out, or a pre-flight re-confirm fires on scrub-positive material — `[PENDING-IMPL]` in `cross-review.sh`. *Re-audit:* wire the scrub before the cross-model path ships on by default.

**2026-06-24 (re-homed 2026-06-25) — folded ADR 0009 (evidence-tracker hook) into this design.** Originally folded into developer-safety in AG Phase 4; re-homed here (the correct owner — the hook ships in `src/code-review/`) in the AG settle-sweep Group E.

**0009 — Evidence-tracker hook (2026-05-22).** `evidence-tracker` ships as a PreToolUse hook with a default-FAIL contract: the agent must demonstrably `Read` a spec/test/evidence file matching the task requirement before any `Write`/`Edit` flipping a PLAN.md checkbox `[ ]`→`[x]`. Hybrid evidence resolution: heuristic (test-dir/test-file patterns, code-ext only) + per-task `**Evidence:** <glob>` override + `**Evidence:** none — <rationale>` opt-out. Why not pure heuristic: rejects tasks with non-test-shaped evidence. Why not per-task-only: forces annotating every task. `features.json` gating rejected as redundant with `/release`-time adversarial review. *Re-audit triggers:* Antigravity gains a file-based hook surface; PLAN.md task-header shape changes; Bash-read evidence becomes common enough to warrant extending; verification-quality grading becomes needed.

**2026-06-23 — added the structure diagram (diagram backfill).** Per the every-design-carries-a-diagram rule.

**2026-06-23 — authored from the seeded stub (grounded against the live `src/code-review` plugin); revised on operator review.** All primitives delivered — three operator-invoked commands (`/code-review`, `/doubt`, `/simplify`), four auto-dispatched adversarial sub-agents (incl. the cross-model variant), the `evidence-tracker` `/work` gate, two skills, `cross-review.sh`. Named the central invariant — **falsifiable findings only** (a failing test / `file:line` defect / `NO ISSUES`; prose rejected) — which is what `good` means concretely; added an **Opinions-it-consumes** clause (implements `good`). Operator review: framed it as *an* implementation of `good` *applied to code*; listed the commands as a table + the sub-agents individually; and made **invocation plain** (operator-invoked commands vs auto-dispatched agents/hook, each naming its workflow). Kept the name (the `review-workflows` rename was rejected). **Designed-not-built:** the `good` request-by-name (Phase-3/4, `[PENDING-IMPL]`) and the `{domain}-review` family. **Re-audit:** wire `opinion_request("good")`; add review siblings when needed.

**2026-11-22 — pieces retired by plan 104; body not yet reconciled.**

crickets plan 104 (development-lifecycle 1.0.0–1.5.0, code-review 1.0.0) retired the `/review` phase and crickets' `/doubt`, `/code-review` and `/simplify` (with the `test-engineer` agent) in favour of `/build-it`'s passes and `/build-it --check`; took wiki updates and board sync out of `/plan`, `/work`, `/release` and `/bugfix` (`wiki-author`, `wiki-watch` and `report-board-drift` run them on request or on a schedule); and dropped the workflow-step personas, token-audit routed dispatch and fan-out announcements, `features.json`, and design Hooks 3, 4, 5 and 7. Where the body above says otherwise, the CHANGELOG's plan 104 entries are current. Why not reconcile the body now: these pages wait for the planned wiki migration, which rewrites them whole. Re-audit trigger: that migration.

**2026-11-22 — pieces retired by plan 105; body not yet reconciled.**

crickets plan 105 (`code-review` 2.0.0) retired the `security-review` and `testing-strategy` skills this page lists. `security-auditor` stays the security pass, and `testing-strategy`'s Prove-It, regression-proof and DAMP checks are now the "unproven tests" category in `cross-review.sh` and `adversarial-reviewer`'s checklist, which is `/build-it`'s correctness pass. Where the body above says otherwise, the CHANGELOG's plan 105 entries are current. Why not reconcile the body now: these pages wait for the planned wiki migration, which rewrites them whole. Re-audit trigger: that migration.
