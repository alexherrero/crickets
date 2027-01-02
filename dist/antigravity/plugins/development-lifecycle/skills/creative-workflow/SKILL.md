---
name: creative-workflow
description: "Make art, sound, a UI look or prose against a reference and prove it matches: spec with a reference folder and likeness list, size, direction check, make, measured asset checks, likeness then craft then voice passes, a done-report with paired images and a playtest checklist. `--council` gives the first likeness review of visual work to three reviewers. Use for any asset or writing task graded against something that already exists."
---

**Usage:** `/creative-workflow <what to make>  |  --spec <file>  |  --size small|medium|large  |  --prose  |  --clean-writer  |  --council`

You are running **creative-workflow**: the whole loop for art, sound, UI look and prose, in one place. The loop is: **anchor → size → direction → make → free checks → focused passes → done-report.** It is `/developer-workflow`'s sibling; where the two do the same thing this file says so and does not repeat it.

**Task from the user:** <what the user typed after /creative-workflow>

> **Model:** keep the session's model. The reviewers below pick their own models.

Judgment is yours: whether it looks, sounds or reads like the reference, what a finding means, what to redo. Everything a script can settle is one of these helpers:

| Helper | Where | Does |
|---|---|---|
| `spec_doc.py` | this plugin's `scripts/` | where the spec goes, whether it is well formed |
| `asset_checks.py` | this plugin's `scripts/` | measures a PNG or WAV and compares it to its reference |
| `loop_record.py` | this plugin's `scripts/` | the passes to run, each round's findings, when a pass stops, the done-report |
| `review_material.py`, `cross-review.sh` | the `code-review` plugin | what a reviewer is shown; the cross-model review |
| `prose_pass.py` | the `design` plugin | the cross-model voice pass over prose |

Reach another plugin's script with `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/sibling_plugin.py" <plugin> scripts/<file>`, for `code-review` (`review_material.py`, `cross-review.sh`) and `design` (`prose_pass.py`); it prints the path to run. **Exit 1** means that plugin is not installed: use the fallback named in the step, and say so. None of this needs agentm or a vault.

**Whose code it is.** In Claude Code, `cross-review.sh` checks it before every review, from the folder you run it in: **run it from the repository's folder.** When the repository is private and isn't yours, or that can't be told, Gemini isn't called and the `CROSS-REVIEW-DEGRADED:` line gives the reason. Handle it as any other degraded review.

**The clean writer.** With `--clean-writer`, read `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/reference/clean-writer.md` and follow it: at medium and large, a `writer` sub-agent does the Make step and every later fix, and you change none of the task's files until the loop ends. A small task is written here even with the flag. Without the flag, you write.

**The council.** With `--council`, read `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/reference/visual-council.md` at step 0, before any reviewer is called, and follow it. For visual work at medium and large, three reviewers, started together, take round one of the likeness pass in place of step 6's two readers, and each later round has one. Every `cross-review.sh` call of this run, the direction check included, goes through `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/council_review.py"`. Writing and sound get today's reviews. Without the flag, nothing changes.

## Process

### 0. Set up

Slug: a short name. The record is `loop-<slug>.json` in the folder `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/spec_doc.py" place --slug <slug> --plan <plan.md>` prints for the spec (add `--project-root <repo>` when there is no plan). `loop_record.py path --slug <slug> --plan <plan.md>` (or `--project-root <repo>`) prints that exact path: use it as `<record>`. **Never keep the record in the scratch folder**: `/tmp` is cleared, and a record kept there is lost. Scratch files go in `${TMPDIR:-/tmp}/creative-workflow-<slug>/`.

**The design.** `review_material.py` finds the repo's own governing designs (`wiki/designs/`, by their `governs:`) by itself. A living design kept in the vault is passed in: `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/vault_designs.py" find <a path the task changes> --cwd <repo>`; on exit 0, add `--design <the path it prints>` to every `review_material.py` call. On exit 1 or 3 there is none to add.

### 1. Anchor: the spec, the reference and the likeness list

The anchor is a spec with profile `create`: a **Reference** (the `reference/` folder the work is graded against) and a **Likeness list** of 5 to 10 likeness lines, each one thing that must look, sound or read like the reference ("the outline is one pixel and dark", "the walk cycle has 8 frames", "sentences stay under 20 words"). Use `--spec <file>` if given, else the spec beside the plan, else run **`/spec`** and let the operator approve it once. In a run with no human, `/spec` cannot ask: stop and say the reference folder and likeness list are missing; there is nothing to match without them. Run `spec_doc.py check <spec>`; fix every line it prints before making anything.

### 2. Size

State it in one line with the reason. **small**: one touch-up to one asset. **medium**: one new asset. **large**: a set of assets, a new style, or a long piece of prose. `--size` overrides you. Then:

`loop_record.py init --record <record> --profile create --size <size> [--prose] [--council] [--sound] [--pictures] [--clean-writer]`

Add `--prose` when the work is prose: it turns the voice pass on (`--no-voice` keeps it off). `loop_record.py passes --profile create --size <size> [--prose]` shows the order; small runs no review.

**Review mode.** `/work` passes the plan's mode as `--review per-step|per-plan` (`review_mode.py read`); by hand it is `per-step`. In `per-plan` the record has no passes: skip steps 3 and 6 and the done-check, still write the record, run the free checks and keep the pairs, requirements and playtest list; the plan-level review covers the likeness.

### 3. Direction check (medium and large, `per-step` only)

Before making, write in at most 10 lines what you will make and which likeness lines each part answers. Save it as `direction.md` in the scratch folder, then write `review_material.py --files direction.md --contract-file <spec> --anchor <spec> --tier high` to `<scratch>/direction.txt` and run `cross-review.sh --tier high --pass direction` on it (`< <scratch>/direction.txt`; in the background, because it may take 8 minutes; on Antigravity, run `cross-review.sh` standalone with a literal path and `BypassSandbox: true`). Sort each finding (step 6's classes) and record it under the pass `direction`. A real finding that says the plan would not match the reference (the wrong likeness lines, the wrong medium or size) is a wrong direction: record it with `add --wrong-direction`, then **stop and ask the operator**, even in the middle of `/work`; when they say revise, dispose it with their words (`dispose ... --operator-quote "<their message, quoted>"`) and open the next round. A real finding that is a detail inside a plan that otherwise stands: correct the plan, dispose the finding, and open the next direction round, with no stop. Do not start making until `loop_record.py stop --record <record> --pass direction` says `done` or `carry-on`. When the operator goes ahead with a real finding still standing, record it with `loop_record.py decide --record <record> --pass direction --decision "<what they decided>" --operator-quote "<their message, quoted>"`; `decide` is refused without their quoted message, and you never close a round yourself: until they answer, the pass stays at `escalate`. If `code-review` is absent, run the check yourself against the likeness list and say so.

### 4. Make

Make it, or with `--clean-writer` have the writer make it. Keep every file in the folder the spec names. The spec's Not doing is a hard edge. Do not copy the reference: it is what the work is held to, not material. If the work grows past the size you stated, say so and re-size.

### 5. Free checks

For each made PNG or WAV: `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/asset_checks.py" check <made> --reference <ref> --out-dir <scratch>/checks` (add `--grid 8x1` or `--frame-size 32x32` for a sprite sheet). It measures and lists differences; **exit 1 is a difference to look at, not an automatic fail**: a new colour may be what the spec asked for. Fix what is wrong (with the clean writer, send it back), and record what is right.

- Record each pair: `loop_record.py pair --record <record> --reference <ref> --made <made>`.
- Record each Done-when line you have seen hold, with the evidence (the measurement, the file, the count): `loop_record.py requirement --record <record> --text "<line>" --status met --evidence "<what you saw>"`; `--status not-met` when it does not.
- Whatever `asset_checks.py` prints under `skipped` (a tool not installed, a format it does not read, a prose file it measured nothing of) goes in with `loop_record.py not-checked --record <record> --text "<what and why>"`. A prose file has no measurements: check the spec's countable lines (length, headings, required terms) yourself and say so.
- Add what only a person can judge to the playtest list, one line each: `loop_record.py playtest --record <record> --text "<what to try>"` (the walk loops without a hitch, the sound is not harsh on speakers, the page reads well on a phone).

A small task stops here: skip to step 7.

### 6. Focused passes

Run each pass in the order `loop_record.py passes` printed after `direction`: `likeness`, `craft`, then `voice` for prose. **One at a time, never in parallel.** Each pass is rounds: `loop_record.py open-round --record <record> --pass <name>`, review, sort and record each finding with its cited line (`loop_record.py add --record <record> --pass <name> --class <class> --line <path:LINE> --text "<finding>"`), fix (with the clean writer, it fixes), note what you did (`loop_record.py dispose --record <record> --pass <name> --round <n> --finding <i> --disposition "<what you did>"`), then `loop_record.py stop --record <record> --pass <name>`. **done** moves on; **continue** opens another round; **carry-on** also moves on: round 3 found something, you fixed it, and the next pass will read the fix. When no later pass will, round 3 reads **continue** and you run one more round. A finding you did not fix gets no disposition: it reads OPEN, and it stops the loop. **escalate** (exit 3: a real finding still open at round 3, or a real finding in that extra round) stops everything and hands the operator the findings; record what they decide with `loop_record.py decide --record <record> --pass <name> --decision "<what they decided>" --operator-quote "<their message, quoted>"`; `decide` is refused without their quoted message, and you never close a round yourself: until they answer, the pass stays at `escalate`. The classes: **real** is a place the work does not match, shown by a pair or a measurement; **tradeoff** is a difference the spec accepts; **misread** is a reviewer that got the reference or the line wrong (look again before saying so); **noise** is true and not worth changing. Add `--security-finding` to a real one about security (auth, secrets, shell execution, network input): a coordinator may not accept its fix.

**When a coordinator runs the plan** (your brief says so), it may accept the last round's fixes in the operator's place. When `stop` says `escalate`, commit the fixes with the free checks green and end your turn with `Needs a decision`: the pass, the record's path, each finding, and the commits that hold the fixes. Never run `loop_record.py accept` yourself: it is the coordinator's, and you never close your own round. Once the coordinator says it accepted them, `stop` reads `accepted` and you carry on. A finding you could not fix, a wrong direction, a security finding and a done-check at `escalate` still go to the operator. With no coordinator, the operator decides, as above.

Whenever a pass or the direction check goes through `cross-review.sh`, record how it ran: `loop_record.py cross-review --record <record> --pass <name> --ran cross-model --reviewed-by "<model>"` (its stderr says `reviewed by <model>`), or `--ran self-review --reason "<the CROSS-REVIEW-DEGRADED reason>"` when it printed that line, or `--ran none --reason "..."` when no review ran. The likeness pass has one too: its second reader, below.

**likeness** has two readers in each round. The first is Claude looking at the pictures. Dispatch the `evaluator` agent (read-only) with the paired images and the side-by-side image under `ARTIFACT:` (it can read images) and one rubric item per likeness-list line, "the made asset matches the reference on: <line>". Each FAIL is a finding; cite the likeness-list line (`<spec>:LINE`). Sound is judged from the spectrogram images and the measurements only: nobody has listened, so record that with `not-checked`, and the playtest list carries it to the operator.

The second reader is the cross-model one, on what can be read as text: the made prose or interface text itself, or an asset's measurements. Save `review_material.py --files <made files> --contract-file <contract> --anchor <spec> --tier default` to `<scratch>/likeness.txt` (`<contract>` is the spec's Likeness list plus the measurements) and run `cross-review.sh --tier default --pass likeness` on it. It never sees a pixel or hears a sound; a likeness line it could not check is not a finding. A fallback or a sign-in is handled as for craft, below.

**craft** is the technical quality: palette discipline, clean loops, clipping, frame consistency, file naming, or for UI and prose the structure. Write a contract file from the spec's Goal and Done-when plus the `asset_checks.py` output, save `review_material.py --files <made files> --contract-file <contract> --anchor <spec> --tier default` to `<scratch>/craft.txt`, and run `cross-review.sh --tier default --pass craft` on it (on Antigravity, invoke `cross-review.sh` standalone with a literal path and `BypassSandbox: true`). This reviewer reads text and measurements, never pixels or sound, so say so in the report (`not-checked`). If it prints `CROSS-REVIEW-DEGRADED:`, or `code-review` is absent, say so in one line and run the pass with a fresh read-only reviewer and the same material. If it prints `CROSS-REVIEW-NEEDS-LOGIN:` (exit 3), at any pass or at the direction check, `agy` or the `claude` CLI is signed out (if on Antigravity and not already run unsandboxed, rerun `cross-review.sh` with `BypassSandbox: true` first): **stop and ask the operator to sign in**, quoting the line, even in the middle of `/work`. Do not fall back; when they say it is done, run the same round again.

**voice** is for prose only, and runs on the `wording` tier. In Claude Code, `prose_pass.py` doesn't check whose code it is, so first run `python3 -I "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/whose_code.py"` from the repository's folder. **On a non-zero exit, don't run `prose_pass.py`:** do the pass yourself, with the same fact guards, and record what it printed as the reason (`loop_record.py cross-review --record <record> --pass voice --ran self-review --reason "<what it printed>"`). Otherwise: `python3 "$(python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/sibling_plugin.py" design scripts/prose_pass.py)" <prose file> --fact-guard-text "<a truth the rewrite must not change>" -o <scratch>/voice.md`, with one fact-guard line per fact, number and name in the text and per spec Rule. Read the diff before accepting any of it. **A revision that comes back longer than the original is not accepted**; ask again or keep the original. Each change is a finding (cite the original's line): apply the ones that fix the voice (with the clean writer, send it those edits), and record a rewrite that changed a fact as `misread`. If the script prints `PROSE-PASS-DEGRADED:`, or `design` is absent, say so in one line and do the pass yourself, with the same fact guards. If it prints `PROSE-PASS-NEEDS-LOGIN:` (exit 3), `agy` is signed out: **stop and ask the operator to sign in**, quoting the line, even in the middle of `/work`. Do not fall back; when they say it is done, run the voice pass again.

If `loop_record.py status` flags doubt theater, say so in the report rather than running more rounds.

### 7. Done-report

`loop_record.py report --record <record>` prints it: requirements met or not with evidence, every finding with what was done about it, Not checked, **Paired images** and a **Playtest checklist**. Then dispatch the `evaluator` agent as the done-check, with the made files under `ARTIFACT:`, the spec under `ANCHOR:` and the record under `RECORD:`. **Record every verdict**, once it is back: `loop_record.py open-round --record <record> --pass done-check`, left empty for a PASS; for NEEDS_WORK, `add` each failed item as a real finding. Then fix what it names (or send it to the clean writer), `dispose` it, and ask again; the same rounds apply. A step whose done-check has no passing verdict cannot be marked done (`loop_record.py ready`).

Print the report again, now with the done-check in it, show it to the operator with the verdict, and ask them to play it through the checklist. **Feedback that is general** ("it feels floaty", "too clean") is not a finding: offer it as one new bullet for the spec's Likeness list, in the same one-thing-to-check style, and ask. If they agree, add it, keep the list at 10 lines or fewer (ask which line to swap when it is full), and run `spec_doc.py check <spec>` again. Never write "done" over a NOT MET requirement or an OPEN finding.
