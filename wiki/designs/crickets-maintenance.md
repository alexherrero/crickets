---
title: maintenance — design
status: launched
kind: design
scope: feature
area: crickets/maintenance
governs: [src/maintenance/]
parent: crickets-hld.md
seeded: 2026-06-23
approved: 2026-06-23
---

> [!NOTE]
> **LAUNCHED (lifted 2026-06-24, AG Phase 3; originally approved 2026-06-23) · locked 2026-06-28 (final AG design sweep).** child-design — **the `maintenance` capability** (keep an already-shipped codebase healthy: dependency repair + currency, security patching, tech-debt inventory). `status: launched` (lifted into tracked `wiki/designs/` 2026-06-24, AG Phase 3). Points *up* at the [crickets HLD](crickets-hld.md).

> [!WARNING]
> **Partly out of date (2026-11-22):** crickets plan 104 retired pieces this page still describes as current; see the amendment log. The later wiki migration reconciles the body.

# maintenance

## Objective

`maintenance` is the capability that **keeps an already-shipped codebase healthy** — the repair and currency work on a live repo: dependency updates that broke, dependencies that have drifted out of date, security advisories that need patching, and accumulated tech-debt that needs inventorying. It is the executing arm of the **Maintainer** persona ("keep the house clean — deps, docs, drift"). It **diagnoses by composing [diagnostics](crickets-diagnostics.md)** and **acts by editing the repo** under bounded, never-merge, never-disable-checks guarantees — analysis stays in diagnostics; the act of fixing lives here.

## Overview

`maintenance` covers four concerns — all delivered as of Wave C (2026-07-07) — plus the optional scheduled **content-refresh** (also delivered) and the one still-greenfield primitive, the **model-drift-detector**:

| Primitive | What it does |
|---|---|
| **`dependabot-fixer`** *(delivered)* | Repair a broken dependency update — a red Dependabot PR fixed under a bounded loop. |
| **`deps-currency`** *(delivered)* | Keep dependencies current — surface drifted-but-not-yet-failing deps *before* CI goes red. |
| **`cve-security-patch`** *(delivered)* | Patch a vulnerable dependency on a security advisory, before it fails CI. |
| **`tech-debt-inventory`** *(delivered)* | A standing, recallable, classified debt backlog — not an ad-hoc one-shot pass. |
| **`content-refresh`** *(delivered · optional · scheduled)* | Periodically refresh the harness's external-sourced content against a checklist — model pricing (`pricing.py`), the **model+effort routing chart** (re-pin on model releases), adapted-skill upstreams, other pinned snapshots. |
| **`model-drift-detector`** *(greenfield)* | Catch a model release before our pins go stale — a weekly CI job that diffs the live Claude + Gemini model lists against our pinned set and opens an issue to run `content-refresh`. |

![How maintenance's primitives relate: maintenance fans out to dependabot-fixer (delivered) plus deps-currency, cve-security-patch, tech-debt-inventory, content-refresh, and model-drift-detector (greenfield); dependabot-fixer calls the diagnostics diagnose engine, cve-security-patch is privacy's reactive sibling, tech-debt-inventory leans on agentm memory, content-refresh re-pins token-audit's pricing, and the model-drift-detector triggers content-refresh on a model release](diagrams/crickets-maintenance.svg)

*The repair lives here, the analysis in diagnostics (`dependabot-fixer` calls the diagnose engine); `cve-security-patch` is privacy's reactive sibling; `tech-debt-inventory` leans on memory; `content-refresh` re-pins token-audit's pricing, and the `model-drift-detector` triggers `content-refresh` on a model release; one delivered + five greenfield.*

## Design

### `dependabot-fixer` — repair a broken dependency update *(delivered)*

- *Entry:* a `dependabot/*` branch with red CI (or `/dependabot-fixer [pr]`); preconditions: `gh` authed, clean tree, `verify.sh` executable.
- *Exit:* the PR's CI green or an honest abort — commits pushed to the Dependabot branch, a PR comment with the summary + a **residual-risks** section; never merged (a human merges).
- *Automated:* gather the failing CI + upstream CHANGELOG → **call the [diagnostics](crickets-diagnostics.md) engine** to classify the failure + confidence → consult `.harness/known-migrations.md` recipes first → a bounded loop (≤3 iterations: Edit → `verify.sh` → re-diagnose) → comment + abort honestly on low confidence.
- *Composes:* [diagnostics](crickets-diagnostics.md) — the **recast**: it calls the diagnose engine for the failure category instead of parsing CI logs inline; the repair loop stays here.
- *Artifacts:* git commits on the Dependabot branch; a PR comment; an optional `.harness/progress.md` line.

### `deps-currency` — keep dependencies current *(delivered)*

- *Entry:* scheduled or on-demand — the *before-CI-goes-red* gap (drifted-but-not-failing deps), distinct from native Dependabot auto-merge (green PRs) and `dependabot-fixer` (red PRs).
- *Exit:* an inventory of installed-vs-latest + a surfacing of what's drifted, as a **passive report / recall entry** — not a PR (it stays advisory, to avoid competing with native Dependabot and the blast-radius of auto-opened PRs); a PR-emitting mode is a later option.
- *Automated:* read the repo's manifests, compare installed vs latest, surface the drift; optionally record a depends-on / version-constraint memory entry so currency state is recallable.
- *Composes:* [diagnostics](crickets-diagnostics.md) (the currency check is an analysis the engine can host; maintenance owns curating the update) + optionally the agentm memory engine (a depends-on kind).

**Delivered** (`src/maintenance/scripts/deps_currency.py` + `scripts/test_maintenance_deps_currency.py`, PLAN-wave-c-maintenance / [PR #157](https://github.com/alexherrero/crickets/pull/157)) — the installed-vs-latest inventory + the passive drift report/recall surfacing.

### `cve-security-patch` — patch a vulnerable dependency *(delivered)*

- *Entry:* a security advisory **handed to it** (advisory-as-input) for a dependency **not yet failing CI** — the gap `dependabot-fixer` (CI-red only) and `privacy` (static patterns) both miss.
- *Exit:* the vulnerable dependency patched, under the same repair guarantees as `dependabot-fixer`.
- *Automated:* take the advisory → identify the affected dependency + a safe version → patch → `verify.sh` → comment.
- *Composes:* [privacy](crickets-privacy.md) — its **reactive sibling**: privacy owns proactive static-pattern secret/PII scanning, this acts on advisories. Two halves of supply-chain / secret hygiene, opposite triggers.

**Delivered** (`src/maintenance/scripts/cve_security_patch.py` + `scripts/test_maintenance_cve_security_patch.py`, PR #157) — the advisory-as-input patch workflow. A real GHSA/NVD polling integration remains a later, service-shaped build.

### `tech-debt-inventory` — a standing, recallable debt backlog *(delivered)*

- *Entry:* on-demand capture, or fed by a [code-review](crickets-code-review.md) / `/simplify` pass that surfaces debt.
- *Exit:* a classified debt entry in memory (taxonomy: refactoring · performance · security-debt · documentation · friction-metrics), recallable and prioritizable over time.
- *Automated:* capture + classify debt into a `debt`/`friction` memory kind; optionally a CI gate enforcing inventory discipline (the `check-no-pii` analogue for debt).
- *Composes:* the agentm memory engine (a new `debt` entry-kind — a convention over the existing append/search/recall, no schema change) + [code-review](crickets-code-review.md) (the episodic `/simplify` + adversarial passes populate and draw from the standing inventory).

**Delivered** (`src/maintenance/scripts/tech_debt_inventory.py` + `scripts/test_maintenance_tech_debt_inventory.py`, PR #157) — the classification + surfacing; the `debt` kind is a **memory convention** (no schema change), and the taxonomy + the optional CI gate are maintenance's.

### `content-refresh` — refresh external-sourced content *(delivered · optional · scheduled)*

- *Entry:* an **opt-in scheduled task** (the agentm runner, fired by the host scheduler), or on-demand. Optional per install — like `wiki-watch`, off unless turned on. For the **model-release case**, the `model-drift-detector` (below) is the trigger on CI cron, so that case needs nothing from the agentm runner.
- *Exit:* the harness's pinned external content re-checked against a **refresh checklist** and surfaced as a report — safe mechanical re-pins applied under the repair guarantees, judgment-bound drift surfaced for operator review.
- *Automated:* walk the checklist, and for each source fetch the current upstream, diff against the pinned snapshot, then re-pin or flag. Two classes:
    - **mechanical re-pins** (a renamed model-version string in `pricing.py` or the [model+effort routing chart](https://github.com/alexherrero/agentm/wiki/agentm-model-effort-routing) on a model release) auto-apply under the bounded / never-merge guarantees;
    - **judgment-bound drift** (an adapted skill's upstream changed, or a genuinely new model that needs a *tier* placement and a *price* — `adapt-don't-import`, tier-assignment, and the price number [from the pricing docs page, which the model-list API doesn't carry] are human calls) surfaces to the watchlist instead of auto-editing.
- *Composes:* [token-audit](crickets-token-audit.md) (re-pins `pricing.py` — the standing mitigation for its pricing-drift risk) + the [model+effort routing chart](https://github.com/alexherrero/agentm/wiki/agentm-model-effort-routing) (re-pins its model strings on a model release) + the **`model-drift-detector`** (the trigger for the model-release case, on CI cron) + the agentm **runner** (runs the non-model checklist items on schedule).
- *Distinct from `deps-currency`:* currency tracks **package versions** drifting in the manifests; content-refresh tracks **pinned external-content snapshots** (pricing tables, adapted upstream text) going stale. Different sources, same keep-current spirit.

**Delivered** (`src/maintenance/scripts/content_refresh.py` + `scripts/test_maintenance_content_refresh.py`, PR #157) — shipped as a **primitive within maintenance**, resolving the tentative own-capability-vs-primitive question by building it here (a generic, consumer-agnostic re-pin engine; agentm's own checklist + delegator ride it via `scripts/model_effort_routing_refresh.py`). The checklist + the mechanical-re-pin/judgment-flag split are as-built.

### `model-drift-detector` — catch a model release before our pins go stale *(greenfield)*

- *Entry:* a **weekly GitHub Actions cron** (plus `workflow_dispatch` for an on-demand run), in crickets. It runs only on that cron, so a model release never reddens an unrelated contributor's PR.
- *Exit:* on drift, an **opened-or-updated GitHub issue** — "run `content-refresh`" — naming the per-provider diff, the mechanical-or-judgment class of each item, and the file:line to edit; a clean run is silent. The job exits 0 either way, so the schedule stays green and the drift travels through the issue.
- *Automated:* query the two providers' read-only model-list endpoints (Anthropic `/v1/models`, Gemini `…/models` — ids only, no generation, no token cost), normalize the ids, and set-diff them per provider against the in-repo known set. A live id we never pinned is a **new model**; a pinned id the provider has dropped is a **removed model**; a shifted class default is a **changed default**. Each item is classified along `content-refresh`'s split — a missing `pricing.py` row or a renamed version string is **mechanical** (content-refresh can re-pin it), a new model needing a tier or a changed default is **judgment-bound** (surfaced, never auto-edited).
- *Composes:* [token-audit](crickets-token-audit.md)'s `pricing.py` (known-set input one — the Claude wire-ids) + the [model+effort routing chart](https://github.com/alexherrero/agentm/wiki/agentm-model-effort-routing) (known-set input two — the distinct Gemini model names it pins in prose) + `content-refresh` (the action it triggers). It reads both pins and writes neither; the re-pin belongs to `content-refresh`.

**The known set and the signal — four calls:**

- **Source of truth.** `pricing.py` is canonical for the Claude axis (it is already machine-readable, the one place a price lives); the chart is canonical for the Gemini side, where the known set is the **distinct** prose model names it pins (the same name repeats across tier rows). A single **wire-id ↔ prose-name** map, kept with the detector, is the join key — it collapses the chart's repeated prose names and matches them to the live wire-ids.
- **Signals on its own cron.** The detector is absent from `check-all.sh` and from the push path; it exits 0 even on a drift, so the drift travels through the issue. A provider API that is unreachable, rate-limited, or missing its secret logs "could not fetch the live model list — skipping this run" and exits 0, so a transient outage stays distinct from drift.
- **Emit a deduped issue.** Drift opens-or-updates one issue keyed by a stable title/label, so a standing drift reuses its issue across runs; a CI step-summary line is the secondary surface.
- **Home and secrets.** The detector, its cron workflow, and the `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` Actions secrets live in **crickets** (with `pricing.py`, `content-refresh`, and this design); it reads the agentm chart cross-repo.

**Two honest limits.** The Models API returns ids and capabilities but **no** per-MTok prices, so the detector catches model-*set* drift; a silent price change to an already-pinned model is a separate source (the pricing docs page) and stays out of scope. And a **removed** model is never auto-deleted from `pricing.py` — token-audit still needs old prices to cost past transcripts, so a removal is surfaced for review and any deletion goes through the repair guarantees.

**`[PENDING-IMPL]`** — build the weekly cron workflow (the first scheduled workflow in either repo) + the detector script (the `check-*.py` idiom: stdlib, fail-soft, pure-diff-vs-IO split) + the wire-id ↔ prose-name map. It delivers value before `content-refresh` is built: until then a human acts on the issue.

### The repair guarantees

maintenance is the one side that **edits the repo**, so every primitive acts under the guarantees `dependabot-fixer` already enforces: **bounded** (a capped fix loop) · **never merge** (a human merges) · **never disable a check or weaken a test to pass** (a test that encodes the dependency's old behaviour may be updated, and the fix says so) · **never pin to an older version** · **residual-risk-honest** (never claims "fully verified" — it reports what it tried and what's still risky). Analysis is diagnostics' job; the *act* of fixing is maintenance's, always gated.

### The boundary

- **vs [development-lifecycle](crickets-development-lifecycle.md) (`/ci-cd`)** — `/ci-cd` is pipeline *authoring* (gate ordering, shift-left); it stays in the loop. maintenance acts on an *existing* repo's deps/debt/advisories. One writes the workflow; the other reacts to it going red or to deps drifting.
- **vs [diagnostics](crickets-diagnostics.md)** — diagnostics is the analysis-only diagnose engine; it never edits. maintenance is the only side that applies a fix. The `dependabot-fixer` recast (caller, not re-implementer) is the clearest instance of that split.
- **vs [privacy](crickets-privacy.md)** — privacy = proactive static-pattern scanning; maintenance's `cve-security-patch` = the reactive advisory-driven sibling. Same domain, opposite trigger.
- **vs [code-review](crickets-code-review.md)** — code-review = ad-hoc `/simplify` (episodic, diff-scoped); maintenance = the standing recallable backlog those passes feed and draw from.
- **`model-drift-detector` vs `content-refresh`** — the detector **detects and signals**; `content-refresh` **refreshes** (it owns every write). Two halves of one detect-then-act pair.
- **`model-drift-detector` vs [token-audit](crickets-token-audit.md)** — the detector reads `pricing.py` as known-set input; token-audit owns it, and the re-pin write is `content-refresh`'s.
- **`model-drift-detector` vs [model+effort routing](https://github.com/alexherrero/agentm/wiki/agentm-model-effort-routing)** — the detector reads the chart and flags that a model changed; routing owns the tier scale, and a new model's tier placement stays judgment-bound. The detector never assigns a tier.

### First slice — the rename, nothing else

Rename `github-ci` → `maintenance` *in place*: `group.yaml` name + `capabilities: [maintenance]`, the directory, the `R-dependabot` detection rationale in agentm's `detect_project.py`, and the cross-links — with **zero behavior change** to `dependabot-fixer` (pure rename, gates stay green). The three greenfield primitives + the diagnostics recast sequence after, and depend on `diagnostics` existing as a named capability first.

### Opinions it consumes

maintenance's `dependabot-fixer` applies its **own** local completion criterion — a repair is not finished until `verify.sh` passes and the residual risks are stated honestly — philosophically in the spirit of `done`, and composes **`good`** when it leans on code-review / diagnostics. *(Not a grounded `done` binding: a 2026-07-07 grounding pass, PLAN-opinion-consumer-grammar task 4, found no citation of `done`'s actual prose — the `check-all.sh`/`PLAN.md`/`progress.md` triad — anywhere in `src/maintenance/`; `verify.sh`-exit-0 is `dependabot-fixer`'s own standalone criterion, not a shared standard. See [composition](crickets-composition.md)'s Amendment log for the full finding. Wiring a real `done` binding would require the standard's prose to be authored here first — out of scope until a future change does that.)*

## Dependencies

- **requires `development-lifecycle`** (hard) — the `verify.sh` / `.harness` contract `dependabot-fixer` runs against.
- **composes [diagnostics](crickets-diagnostics.md)** (soft) — calls the diagnose engine to classify failures (the `dependabot-fixer` recast; `deps-currency` too); maintenance applies the fix, diagnostics never edits.
- **pairs with [privacy](crickets-privacy.md)** — the reactive (advisory) half of supply-chain / secret hygiene to privacy's proactive (static) half.
- **leans on the agentm memory engine** — a `debt`/`friction` entry-kind (tech-debt inventory) + an optional depends-on/version kind (currency), via the existing append/search/recall.
- **feeds + draws from [code-review](crickets-code-review.md)** — the standing inventory behind the episodic `/simplify` passes.
- **the executing arm of the Maintainer persona** ([agentm Personas](https://github.com/alexherrero/agentm/wiki/agentm-personas)).
- Points up at the [crickets HLD](crickets-hld.md); the requires/enhances mechanics are in [crickets-composition](crickets-composition.md).

## Migrations

The rename is **in place**: the plugin directory `github-ci` → `maintenance`, `group.yaml` name + `capabilities: [ci-repair]` → `[maintenance]` (with `dependabot-fixer` now a *primitive within* maintenance rather than its own capability noun), the `R-dependabot` detection rationale in agentm's `detect_project.py`, and the wiki cross-links. `dependabot-fixer`'s behavior does not change in the rename. Consumers that named `github-ci` / `ci-repair` keep resolving because the merged group **declares both the old and new capability names** at the v6.0 rename (the [composition](crickets-composition.md) rename mechanism), so existing `requires:` resolve.

## Risks & open questions

- **Sequencing — diagnostics before the recast.** The `dependabot-fixer` recast (caller, not re-implementer) needs `diagnostics` to exist as a named capability to call; until then it keeps its inline CI-log parsing. Rename first (zero-behavior), recast once diagnostics ships.
- **The repair guarantees must hold across every primitive.** `deps-currency`, `cve-security-patch`, and any future repairer edit the repo, so they inherit `dependabot-fixer`'s bounded / never-merge / never-disable / never-pin-older / residual-risk-honest contract. A greenfield primitive that edits *without* them is the risk.
- **Advisory by decision — the honest limitation.** `deps-currency` surfaces a passive report (not a PR), and `cve-security-patch` takes an advisory as input (no polling). So a drifted dep nobody reviews, or a vuln nobody feeds it, isn't acted on. A PR-emitting / polling mode is a deliberate later escalation, not a silent gap.
- **The concern is host-neutral; the flagship is github-bound.** `dependabot-fixer` is github-specific (`gh`, `dependabot/*`, GHSA) — a permanent property of *that primitive* under a host-neutral concern (the `github-projects` → `board-sync`, `obsidian-vault` → `storage-backend` pattern). Non-github primitives (renovate, plain manifest scanning) are an open door, not planned. The plugin declares the umbrella `[maintenance]` capability, `dependabot-fixer` a primitive within it (the bare `[ci-repair]` noun is dropped).
- **`content-refresh` shipped as a primitive within maintenance** (Wave C, PR #157). The tentative own-capability-vs-primitive question is resolved: it's a primitive here — an opt-in scheduled task on the agentm runner, with the mechanical-re-pin (auto) / judgment-bound-drift (surfaced, not auto-edited) split as-built.
- **Re-audit triggers:** recast `dependabot-fixer` onto the diagnose engine when diagnostics' engine is called (the rename + all four greenfield primitives + `content-refresh` have shipped); flip `model-drift-detector`'s `[PENDING-IMPL]` when its weekly cron + detector script + wire-id↔prose-name map land — the one primitive still greenfield.

## References

- **Delivered:** crickets `src/maintenance/skills/dependabot-fixer/SKILL.md` (the bounded fix loop) · `src/maintenance/scripts/{deps_currency,cve_security_patch,tech_debt_inventory,content_refresh}.py` (the four greenfield primitives, Wave C / PR #157) · agentm `scripts/detect_project.py` (the R-dependabot detection rule) · `.harness/known-migrations.md` (per-project recipes, consulted first)
- **Composes:** [diagnostics](crickets-diagnostics.md) (the diagnose engine) · [privacy](crickets-privacy.md) (proactive static / this reactive advisory) · [code-review](crickets-code-review.md) (the episodic `/simplify` passes) · the agentm memory engine (the `debt` + depends-on kinds) · [token-audit](crickets-token-audit.md) + the agentm scheduler (`content-refresh`)
- **Up:** [crickets HLD](crickets-hld.md) · [composition](crickets-composition.md) · [agentm Personas](https://github.com/alexherrero/agentm/wiki/agentm-personas) (Maintainer — the persona this is the executing arm of)

## Amendment log

**2026-12-22 — dependabot-fixer may update a test the dependency made wrong (task 116; maintenance 0.5.0).** The skill forbade any test change, which left it stuck whenever an upgrade changed behaviour a test had pinned. It now follows the same rule as `/work`: update such a test, say so, and never weaken one to pass. The command is `/dependabot-fixer` everywhere; one spelling was wrong. Why not keep the ban: it contradicted the rule the rest of the plugins follow. *Re-audit trigger:* a fix lands with a loosened assertion.

**2026-12-13 — the adapt-skills watchlist left the composition lists (agentm #840).** agentm retired skill discovery and its watchlist on 2026-12-12. This page listed the watchlist among what `content-refresh` composes, though no maintenance code ever read it. The two composition lists drop it. Adapted-skill upstreams stay on the content-refresh checklist: a skill adapted from an upstream still drifts when that upstream changes, whatever found it. *Re-audit trigger:* `content-refresh` gains a reader for a skill-candidate list.

**2026-09-13 — debt and content-refresh entries file under `memory`, not the retired `personal` (maintenance 0.2.8).** `agentm_bridge.py`'s two writers defaulted to `group="personal"`, and agentm files a note under the group it is handed, so every `debt` and `content-refresh-watchlist` entry landed in `personal/`, the memory space's name before stage 2. Both now default to agentm's own default group, `memory`. Entries already written under `personal/` are not moved. The bridge also runs every load of and call into `save.py` inside `_agentm_names`, as the research and diagnostics bridges do, because `save_entry()` imports `fingerprint` inside the call when no fingerprint is passed and the diagnostics plugin ships a `fingerprint.py`. *Why not omit the group and let agentm choose:* the explicit default keeps the destination visible where the entry is written. *Re-audit trigger:* agentm changing its default group, or retiring `memory/` as one.

**2026-07-07 — the four greenfield primitives shipped; body flipped designed→as-built (G12 AG close-out sweep).** `deps-currency`, `cve-security-patch`, `tech-debt-inventory`, and `content-refresh` all landed in Wave C (`src/maintenance/scripts/{deps_currency,cve_security_patch,tech_debt_inventory,content_refresh}.py` + their `test_maintenance_*` suites, PLAN-wave-c-maintenance / [PR #157](https://github.com/alexherrero/crickets/pull/157)), but this design's body still marked each `[PENDING-IMPL]` — the plan's close-out shipped the code without reconciling the design, and the intervening 2026-07-07 opinion-grounding entry below touched only the `done`-binding wording. Flipped the Overview count line, the primitives table, the four section headers, the four `[PENDING-IMPL]` body notes, the References "Delivered" list, and the `content-refresh`-is-tentative Risks bullet to as-built. `content-refresh`'s tentative own-capability-vs-primitive question is resolved by the ship: it's a primitive within maintenance (a generic re-pin engine; agentm's checklist rides it). **Still greenfield:** `model-drift-detector` — no cron workflow or detector script exists on disk — so its `[PENDING-IMPL]` stays. *Re-audit trigger:* flip `model-drift-detector` when its weekly cron + detector script + wire-id↔prose-name map land.

**2026-07-07 — corrected the `done` binding claim; no real prose site exists (PLAN-opinion-consumer-grammar task 4 grounding pass).** A grounding pass across `src/maintenance/` for any real prose stating the `done` standard found none — `dependabot-fixer/SKILL.md`'s `verify.sh`-exit-0 criterion is philosophically similar but not a citation of `done`'s actual prose (which names development-lifecycle's `check-all.sh`/`PLAN.md`/`progress.md` triad, a mismatch for a skill that runs standalone). Reworded "Opinions it consumes" above from "requests `done` ... hardwired today" (implying a real, undeclared binding waiting on request-by-name plumbing) to state plainly that no grounded binding exists yet. *Why not author the missing prose here:* out of this plan's scope (the consumer grammar, not net-new opinion-standard content) — deferred to whoever next substantively touches maintenance. *Re-audit trigger:* if `dependabot-fixer` (or a future maintenance primitive) is changed to cite `done`'s actual prose, reclassify this as a grounded binding and wire it via the now-proven markdown-prose consumer grammar ([composition](crickets-composition.md)).

**2026-06-28 — lock-down sweep (operator review).** Resized the primitives diagram to the house ~1.3× convention (`diagrams/crickets-maintenance.svg`). Confirmed maintenance keeps a shipped codebase healthy (deps repair + currency · CVE patching · tech-debt inventory; `dependabot-fixer` delivered, the rest greenfield) and its composition (calls `diagnostics`, pairs with `privacy`, `content-refresh` re-pins `token-audit` pricing, `model-drift-detector` triggers it). No content change. Locked as a v5–v8 guidepost.

**2026-06-28 — scheduler → runner rename (Bucket-B / critique W1).** Renamed the agentm background-job primitive **scheduler → runner** in the current-state `content-refresh` prose (it rides the host scheduler; the [agentm Runner design](https://github.com/alexherrero/agentm/wiki/agentm-runner) owns it). Also corrected the imprecise "resolver aliasing" rename wording to the merged-group-declares-both-names mechanism (ruling 11). Historical entries keep their original wording. *Re-audit:* flip the runner's `[PENDING-IMPL]` to as-built when it ships.

**2026-06-26 — added `model-drift-detector` as the trigger arm of `content-refresh` (operator, design-critique #5).** A weekly CI cron job that queries the live Anthropic + Gemini model-list APIs and set-diffs them per provider against the in-repo known set (`pricing.py` for Claude ids; the model+effort chart for the Gemini column), opening a deduped "run `content-refresh`" issue on a new / removed / changed-default model. It gives the P8 principle a real gate and **rides CI cron, so it carries no agentm-runner dependency**. Calls: known-set source of truth = `pricing.py` (Claude) + the chart (Gemini) joined by a wire-id ↔ prose-name map; signal-never-block (its own cron, absent from `check-all.sh`, exits 0 even on drift); deduped issue as the signal; crickets hosts the cron + the `ANTHROPIC_API_KEY`/`GEMINI_API_KEY` secrets, reading the agentm chart cross-repo; weekly cadence + `workflow_dispatch`. Honest limits: it validates model-*set* drift, not price numbers (the Models API has no prices), and never auto-deletes a removed model's pinned row (token-audit needs it for historical costing — surfaced for review). `content-refresh`'s model-release trigger is reconciled from the agentm scheduler to this detector. `[PENDING-IMPL]`. **Re-audit:** build `content-refresh` as the consumer; revisit the known-set source if the chart's prose table proves brittle to parse; add a price-number re-verification source if the Models API gains prices.

**2026-06-23 — added `content-refresh` as a tentative fifth primitive (operator flag, AG token-audit review).** An optional, scheduled (opt-in, agentm-scheduler) primitive that periodically refreshes the harness's external-sourced content against a checklist — model pricing (`pricing.py`, the standing mitigation for token-audit's pricing-drift risk), the model+effort routing chart (re-pinned on model releases), adapted-skill upstreams, other pinned snapshots — with **mechanical re-pins auto-applied** under the repair guarantees and **judgment-bound drift surfaced** to the watchlist (never auto-edited). Distinct from `deps-currency` (package versions vs pinned content snapshots). `[PENDING-IMPL]` + tentative: own-capability-vs-primitive is a post-docs-review decision.

**2026-06-23 — added the primitives + engine/caller diagram (diagram backfill).** Per the every-design-carries-a-diagram rule.

**2026-06-23 — added an Opinions-it-consumes clause (portfolio backfill).** Made explicit which opinions maintenance leans on (`done` — the repair guarantees; `good` via code-review/diagnostics) — a standard Design clause adopted across the capability designs.

**2026-06-23 — authored, reviewed, and finalized.**

`maintenance` keeps an already-shipped codebase healthy — the renamed-in-place, broadened `github-ci`, the executing arm of the Maintainer persona. Four primitives, one delivered (`dependabot-fixer`) + three greenfield (`deps-currency`, `cve-security-patch`, `tech-debt-inventory`). The key line: **the repair lives here, the analysis in [diagnostics](crickets-diagnostics.md)** — `dependabot-fixer` is recast as a *caller* of the diagnose engine, and every repairer acts under the named **repair guarantees** (bounded · never-merge · never-disable · never-pin-older · residual-risk-honest). `cve-security-patch` is [privacy](crickets-privacy.md)'s reactive advisory-driven sibling; `tech-debt-inventory` turns the episodic `/simplify` pass into a standing memory-backed backlog (a `debt` memory-kind convention). `/ci-cd` stays in development-lifecycle (pipeline authoring).

Operator decisions (2026-06-23): rename **in place** first (zero behavior change, gates green), recast `dependabot-fixer` after diagnostics ships; `deps-currency` surfaces a **passive report** (not a PR); `cve-security-patch` is **advisory-as-input** (a skill, no polling); the `debt` kind is a **memory convention** (taxonomy + optional CI gate maintenance's); the plugin declares an umbrella **`[maintenance]`** capability (drop `[ci-repair]`, `dependabot-fixer` a primitive within); the github binding is a **permanent property** of the flagship primitive under a host-neutral concern. **Built-vs-designed:** `dependabot-fixer` delivered; the three greenfield primitives + the recast designed. **Re-audit triggers:** rename first; recast on the diagnose engine when diagnostics ships; flip `[PENDING-IMPL]` as each primitive lands; reconcile the composition map + HLD + chart at this approval.

**2026-11-22 — pieces retired by plan 104; body not yet reconciled.**

crickets plan 104 (development-lifecycle 1.0.0–1.5.0, code-review 1.0.0) retired the `/review` phase and crickets' `/doubt`, `/code-review` and `/simplify` (with the `test-engineer` agent) in favour of `/build-it`'s passes and `/build-it --check`; took wiki updates and board sync out of `/plan`, `/work`, `/release` and `/bugfix` (`wiki-author`, `wiki-watch` and `report-board-drift` run them on request or on a schedule); and dropped the workflow-step personas, token-audit routed dispatch and fan-out announcements, `features.json`, and design Hooks 3, 4, 5 and 7. Where the body above says otherwise, the CHANGELOG's plan 104 entries are current. Why not reconcile the body now: these pages wait for the planned wiki migration, which rewrites them whole. Re-audit trigger: that migration.

**2026-11-22 — pieces retired by plan 105; body not yet reconciled.**

crickets plan 105 (`maintenance` 0.3.0, `development-lifecycle` 2.0.0) deleted the four primitives this page describes as delivered, `content_refresh`, `cve_security_patch`, `deps_currency` and `tech_debt_inventory`, along with the `agentm_bridge.py` only they used, and retired `/ci-cd`. `dependabot-fixer` is the plugin's remaining skill. Where the body above says otherwise, the CHANGELOG's plan 105 entries are current. Why not reconcile the body now: these pages wait for the planned wiki migration, which rewrites them whole. Re-audit trigger: that migration.
