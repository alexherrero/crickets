---
name: developer-workflow
description: "Build a piece of code against its anchor and prove it is done: anchor, size, direction check, make, the repo's own checks, one correctness review pass that also covers simplicity, a done-report. `--check <PR, range or diff>` runs the passes and report on a change someone already made. `--council` gives the first review to three reviewers: bugs, tech lead and security. Use for any code task, or let /work call it."
---

**Usage:** `/developer-workflow <task, or a plan step>  |  --spec <file>  |  --size small|medium|large  |  --clean-writer  |  --council  |  --check <PR number | A..B | diff file>`

You are running **developer-workflow**: the whole loop for code, in one place. `/work` calls it for each step; you can also run it on a task by hand. The loop is: **anchor → size → direction → make → free checks → focused passes → done-report.**

**Task from the user:** <what the user typed after /developer-workflow>

> **Model:** keep the session's model. The reviewers below pick their own models; you never choose them by hand.

Judgment is yours: what the task needs, how big it is, what a finding means, what to fix. Everything a script can settle is one of these helpers, and you call them rather than redo them:

| Helper | Where | Does |
|---|---|---|
| `spec_doc.py` | this plugin's `scripts/` | where a spec goes, whether it is well formed |
| `loop_record.py` | this plugin's `scripts/` | the passes to run, each round's findings, when a pass stops, the done-report |
| `review_material.py`, `cross-review.sh` | the `code-review` plugin | what a reviewer is shown; the cross-model review itself |

Reach the `code-review` scripts with `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/sibling_plugin.py" code-review scripts/review_material.py` and the same call for `scripts/cross-review.sh`; each prints the path to run. **Exit 1** means `code-review` is not installed: carry on with the fallback in step 6, and say so. None of this needs agentm or a vault.

**Whose code it is.** `cross-review.sh` checks it (not in Antigravity): **run it from the repository's folder.** When the repository is private and isn't yours, or that can't be told, Gemini isn't called and the `CROSS-REVIEW-DEGRADED:` line says why.

## Process

### 0. Set up

Slug: a short name for the task. The record lives beside the spec: `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/spec_doc.py" place --slug <slug> --plan <plan.md>` prints where the spec goes (add `--project-root <repo>` when there is no plan); the record is `loop-<slug>.json` in that same folder, and `loop_record.py path --slug <slug> --plan <plan.md>` (or `--project-root <repo>`) prints that exact path: use it as `<record>`. **Never keep the record in the scratch folder**: `/tmp` is cleared, and a record kept there is lost with the history it holds. Scratch files (review material, the approach note) go in `${TMPDIR:-/tmp}/developer-workflow-<slug>/`.

**The design.** `review_material.py` finds the repo's own governing designs (`wiki/designs/`, by their `governs:`) by itself. A living design kept in the vault is passed in: `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/vault_designs.py" find <a path the task changes> --cwd <repo>`; on exit 0, add `--design <the path it prints>` to every `review_material.py` call. On exit 1 or 3 there is none to add.

**The clean writer.** With `--clean-writer`, read `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/reference/clean-writer.md` and follow it: at medium and large, a `writer` sub-agent does the Make step and every later fix, and you change none of the task's files until the loop ends. A small task is written here even with the flag. Without the flag, you write. `--check` ignores the flag: say so in one line.

**The council.** With `--council` and no `--check`, read `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/reference/code-council.md` now, before any reviewer is called, and follow it. At medium and large, three reviewers, started together, take round one of the correctness pass in place of step 6's one reviewer. Every `cross-review.sh` call of this run, the direction check included, goes through `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/council_review.py"`. Without the flag, nothing changes.

With `--check`, jump to **Check mode** at the end. With `--check` and `--council`, go to **Council** instead, and do nothing of step 0.

### 1. Anchor

The anchor is what the work is graded against. In order: `--spec <file>`; the spec the plan step links or that sits beside the plan; otherwise run **`/spec`** and let the operator approve it once. In a run with no human (a spawned worker, `/loop`), `/spec` cannot ask: use the plan step and the plan's Locked design calls as the anchor, and say that you did. Run `spec_doc.py check <spec>` first; a spec that does not pass is fixed before anything is built.

### 2. Size

Decide it and state it in one line, with the reason. **small**: a few lines in one place, no new behaviour (a typo, a rename, a config value). **medium**: one feature or fix across a few files. **large**: a new module, a changed contract, data or migration work, or roughly 300 changed lines or 8 files. `--size` overrides you. Then:

`loop_record.py init --record <record> --profile build --size <size> [--security] [--review <mode>] [--council] [--clean-writer]`

Add `--security` when the task touches auth, secrets, shell execution or network input. `loop_record.py passes --profile build --size <size>` shows the order it will run: small runs no review at all; medium and large run the direction check, one correctness pass and the done-check.

**Review mode.** `/work` reads the plan's mode (`review_mode.py read`) and passes it as `--review per-step|per-plan`; run by hand, it is `per-step`. In `per-plan` the record has no passes: skip steps 3 and 6 and the done-check in step 7, still write the record, run the free checks (step 5) and the requirements, and say in the report that the plan's own review covers this step. Add `--security` as usual: the plan-level review reads it from the records.

### 3. Direction check (medium and large, `per-step` only)

Before writing code, write the approach in at most 10 lines: the files you will change and what each change does. Write what you will do, not why you think it is right. Save it as `approach.md` in the scratch folder, then write the material with `review_material.py --files approach.md --contract-file <spec> --anchor <spec> --tier high` into `<scratch>/direction.txt` and run `cross-review.sh --tier high --pass direction` on it (`< <scratch>/direction.txt`). A `high` review may take 8 minutes, and one asked again takes as long a second time, so run it in the background (or with the longest timeout the tool allows) and wait for it. On Antigravity, invoke `cross-review.sh` standalone (resolved literal path, no pipes or chains) with `BypassSandbox: true` because the terminal sandbox blocks Keychain and network access. Record how it ran under the pass `direction`, as in step 6 (`loop_record.py cross-review --record <record> --pass direction --ran cross-model --reviewed-by "<model>"`, or `self-review` with the degraded reason).

The reviewer says whether the approach would satisfy the anchor. Sort each finding (step 6's classes), record it (`open-round`, `add`) under the pass `direction`. Then tell the two kinds of real finding apart:

- **A wrong direction** says the approach would not meet the anchor: the wrong files, the wrong mechanism, a Done-when line it cannot reach. **Stop and ask the operator**, even in the middle of `/work`: revise the approach, go ahead anyway, or stop. Record it with `add --wrong-direction`, which holds the pass at `escalate` until they answer. When they say revise, dispose the finding with their words (`dispose ... --operator-quote "<their message, quoted>"`) and open the next round.
- **A detail** is a mistake inside an approach that otherwise stands: an edge case it misses, two steps in the wrong order. Correct the approach, dispose the finding, and open the next direction round. No stop.

Do not start making until the direction is settled. `loop_record.py stop --pass direction` says when this check is done: at `done` or `carry-on` start making (the correctness pass reads the finished code), and at `escalate` the operator decides. When the operator goes ahead with a real finding still standing, record their words with `loop_record.py decide --record <record> --pass direction --decision "<what they decided>" --operator-quote "<their message, quoted>"`; `decide` is refused without their quoted message, and you never close a round yourself: until they answer, the pass stays at `escalate`.

### 4. Make

Build it, or with `--clean-writer` have the writer build it. Stay inside the spec: its Not doing is a hard edge, and an Open question that blocks you is a stop, not a guess. Tests first when the repo works that way. If the change grows past the size you stated, say so and re-size before going on.

When the diff exists, look at it once for security triggers. If it touches auth, secrets, shell execution or network input and the record has no security pass, `loop_record.py add-security --record <record>`.

### 5. Free checks

Run the repo's own checks (the commands in `AGENTS.md`, `init.sh`, or the CI config): tests, linters, type checks, build. **They pass before any reviewer is called.** With the clean writer, a failed check's full output goes back to it. A reviewer's time is never spent on something a script would have caught. For each Done-when line in the spec, once you have seen it hold, record it with the evidence you saw (a test name, a command and its exit code, a line number):

`loop_record.py requirement --record <record> --text "<the Done-when line>" --status met --evidence "<what you saw>"`

A line that does not hold is recorded `--status not-met` with what you saw, not hidden. Anything you could not run goes in with `loop_record.py not-checked --record <record> --text "<what and why>"`.

A small task stops here: skip to step 7.

### 6. Focused passes

Run each pass in the order `loop_record.py passes` printed after `direction`: `correctness`, and `security` when it is in the record. **One at a time, never in parallel.** Correctness is one pass with one reviewer; it also covers simplicity.

For one pass, a round is:

1. `loop_record.py open-round --record <record> --pass <name>`.
2. Build the material into `<scratch>/<name>.txt`: `review_material.py --worktree --contract-file <contract> --anchor <spec> --tier <tier>` (use `--range <base>..HEAD` once the work is committed). The tier is the one `passes` gave: `high` for correctness on a large task, `default` otherwise. The material is the change, what it was for and the rules it is held to; never your reasoning, and never your guess at the bug. For correctness, `<contract>` is the spec plus one more rule, so the one reviewer covers simplicity too: "Code, options, branches or files that the spec's Done-when lines (or the plan step's What) do not need, where a smaller change would meet them, are a defect: cite the line."
3. Run `cross-review.sh --tier <tier> --pass <name>` on `<scratch>/<name>.txt` (`< <scratch>/<name>.txt`). On Antigravity, run this standalone (resolved literal path, no pipes or chains) with `BypassSandbox: true` because the sandbox blocks Keychain and network auth. The answer is one or more findings, each a failing test or a `DEFECT file:line`, or `NO ISSUES FOUND`. Then say how the review ran: `loop_record.py cross-review --record <record> --pass <name> --ran cross-model --reviewed-by "<model>"` when the script's second model answered (its stderr says `reviewed by <model>`), or `--ran self-review --reason "<the CROSS-REVIEW-DEGRADED reason>"` when it printed `CROSS-REVIEW-DEGRADED:` (or the `adversarial-reviewer-cross` agent relayed it), or `--ran none --reason "..."` when no review ran at all.
4. Sort every finding and record it with its cited line: `loop_record.py add --record <record> --pass <name> --class <class> --line <path:LINE> --text "<finding>"`. **real** is a defect you can show with a case that fails, or code the spec does not need that a smaller change would replace; **tradeoff** is a real cost the spec accepts (its Rules or Not doing say so); **misread** is a reviewer that misunderstood the code or the rule (check the line before saying so); **noise** is true and not worth acting on. A finding you cannot tie to a line is not recorded as real. Add `--security-finding` to a real one about security (auth, secrets, shell execution, network input): a coordinator may not accept its fix.
   In the correctness pass, a behaviour change with no test that would catch its regression is a real finding, whether or not the reviewer named it.
5. Fix every real finding (with the clean writer, send them back to it), re-run the free checks, and note what you did: `loop_record.py dispose ...`. A finding you did not fix gets no disposition: it reads OPEN, and it stops the loop.
6. `loop_record.py stop --record <record> --pass <name>`: **done** moves to the next pass; **continue** opens another round; **carry-on** also moves to the next pass: round 3 found something, you fixed it, and that pass will read the fix. When no later pass will, round 3 reads **continue** and you run one more round. **escalate** (exit 3: a real finding still open at round 3, or a real finding in that extra round) stops everything and hands the operator the findings to decide. When they decide (accept the last fix, say, or go on without one), record it with `loop_record.py decide --record <record> --pass <name> --decision "<what they decided>" --operator-quote "<their message, quoted>"`; `decide` is refused without their quoted message, and you never close a round yourself: until they answer, the pass stays at `escalate`; the pass then reads `decided` and the done-check accepts it.

**When a coordinator runs the plan** (your brief says so), it may accept the last round's fixes in the operator's place. When `stop` says `escalate`, commit the fixes with the free checks green and end your turn with `Needs a decision`: the pass, the record's path, each finding, and the commits that hold the fixes. Never run `loop_record.py accept` yourself: it is the coordinator's, and you never close your own round. Once the coordinator says it accepted them, `stop` reads `accepted` and you carry on. A finding you could not fix, a wrong direction, a security finding and a done-check at `escalate` still go to the operator. With no coordinator, the operator decides, as above.

If `cross-review.sh` prints a `CROSS-REVIEW-NEEDS-LOGIN:` line (exit 3), `agy` or the `claude` CLI is signed out (if on Antigravity and not already run unsandboxed, rerun `cross-review.sh` with `BypassSandbox: true` first). **Stop and ask the operator to sign in**, even in the middle of `/work`: quote the line, which names the CLI and the command to run in a terminal, and wait. Do not fall back to another reviewer, because a fallback hides a sign-in only the operator can do. When they say it is done, run the same round again.

If `cross-review.sh` prints a `CROSS-REVIEW-DEGRADED:` line, or the `code-review` scripts are absent, say so in one line, record it with `loop_record.py cross-review ... --ran self-review --reason "<the line's reason>"` (the same call for the direction check), then run that pass with a fresh read-only reviewer, given the same material: the `adversarial-reviewer` agent when installed, otherwise a plain read-only agent told to find defects and to report every defect it can support, each as a failing test or a `DEFECT file:line`, or `NO ISSUES FOUND`. The same rounds apply.

The `security` pass is a dispatch of the `security-auditor` agent over the diff and the spec's Rules; record its findings the same way. If that agent is not installed, record `not-checked` for it.

If `loop_record.py status` flags doubt theater (two or more rounds brought findings and none was real), say so in the report rather than running more rounds.

### 7. Done-report

`loop_record.py report --record <record>` prints the report: requirements met or not with evidence, every finding with what was done about it, and a Not checked list. Then the done-check: dispatch the `evaluator` agent with the changed files under `ARTIFACT:`, the spec under `ANCHOR:` and the record or the printed report under `RECORD:`. It grades PASS or NEEDS_WORK. **Record every verdict**, once it is back: `loop_record.py open-round --record <record> --pass done-check`, left empty for a PASS; for NEEDS_WORK, `add` each failed item as a real finding. Then fix what it names (or send it to the clean writer), `dispose` it, and ask again; the same rounds apply. A step whose done-check has no passing verdict cannot be marked done (`loop_record.py ready`).

Print the report again, now with the done-check in it, and show it to the operator with the verdict. State plainly what was not checked. Never write "done" over a NOT MET requirement or an OPEN finding.

## Check mode: `--check <PR number | A..B | diff file>`

Reviews a change someone already made. It never edits the code and never fixes: it only reports. Skip steps 3 and 4; there is no direction check and no make.

1. **Anchor.** A spec beside the plan if one exists; else the PR description or commit messages are the contract and the anchor is the repo's own `AGENTS.md` rules. Say which. A missing anchor gives an empty RULES block with the reason, and that is stated in the report.
2. **Size** from the diff, as in step 2, then `loop_record.py init`.
3. **Free checks.** Run what can be run at that revision; what cannot goes in `not-checked`.
4. **Passes**, one round each, material from `review_material.py --pr <N>`, `--range <A..B>` or `--files <diff file>`. Sort and record every finding. No fix loop: a real finding stays OPEN in the report. `cross-review.sh` checks the folder, not the change. For a range, give it `--range <A..B>` and never drop that. For a diff file, or a pull request of a repository this folder isn't a copy of, don't call it in Claude Code: use step 6's same-model reviewer and say why.
5. **Report** (step 7's `report`; the done-check is optional here).

## Council: `--check <PR | A..B | diff file> --council`

Three reviewers with different jobs (bugs, tech lead, security) look at the same change, each on its own. You judge what they found, and a grader who saw none of it reads your answer. It takes the place of Check mode's steps, only when both flags are given. It uses `council.py` in this plugin's `scripts/` and the `code-review` plugin; no loop record, no AgentM, no vault. You change nothing, run none of the change's code and post nothing.

1. **Prepare.** Write `council.txt` with the change on its first line: the pull request's link or number, `A..B`, or the full path of a diff file. A read-only session writes it straight in its notes folder; any other uses a new, empty scratch folder. Then run, as one plain command:

   `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/development-lifecycle}/scripts/council.py" prepare < "<folder>/council.txt"`

   Every `council.py` call ends in that same `< note`, and writes only beside it. On exit 2 or 4, say what it printed and stop. In Antigravity, run each call by itself with `BypassSandbox: true`: it needs the network and the Keychain.
2. **Start all three together**, exactly as `prepare` printed them. **Bugs:** the outside reviewer (Gemini, or Claude in Antigravity), in the background. When `prepare` says it doesn't take part, the `adversarial-reviewer` agent takes the seat (name no model: it runs on the session's). **Tech lead:** the `tech-lead` agent (name no model). **Security:** the `security-auditor` agent. Each agent gets the printed text word for word. In Antigravity the agents run on Gemini. Add nothing: not what you think, not what someone wrote about the change, and never what another reviewer found. The tech lead looks around the repository with `council.py show`, one file or folder at a time.
3. **Wait for all three.** `council.py outside` exits **3** when a sign-in is needed: ask the operator to do what it says, then run it again. The review isn't finished until then, and nothing takes that reviewer's place. On exit **1** it couldn't run, and it prints the `adversarial-reviewer` text to start in its place. An agent that fails is started once more; if it fails again, its seat didn't run.
4. **Judge.** Check each finding against the code yourself, with `council.py show <path> <first-last> < note` for anything the change's text doesn't show. It is **true** only when you can point at the line that shows it. Drop the rest, whoever said it and however sure they sound. A finding only the tech lead reported also has to show one of these, named in its `shows`: `simpler` (the simpler version), `hard-to-change` (a likely change the code makes hard), `spare-test` (a test that could go with nothing lost), `weak-test` (a test that still passes when the code is broken) or `not-as-asked` (the line that doesn't do what was asked or claimed). Put two reports of one fault together. Points someone else made about the change (a comment you were asked to test) are judged the same way, as `claim`. Where one reviewer found a fault and another says that same thing is fine, settle it from the code; if it matters and the code doesn't settle it, the answer tells the reader both sides.
5. **Write two files beside the note.** `council-findings.json` holds every finding, the dropped ones too; `council.py check` prints its form when it isn't there. Under `also`, list any other line the answer rests on, in a file the change didn't touch too: the grader sees only those lines and the change. `council-answer.md` is what the operator will read: what you recommend or what they must decide first, then each true problem, worst first, with its file, line and fix, then what couldn't be checked. Say what the pull request's own checks showed and that none of its code was run. Write it in plain words, with no finding numbers and no reviewers' names, except to say that one didn't run and why and, if the stand-in ran, `Claude looked for bugs instead` (`Gemini` in Antigravity). If the request that called you sets rules for the answer, they apply too. When it sets a length that the true problems don't fit in, give the worst ones a sentence or two and each of the others one short line, and leave none out.
6. **Check it:** `council.py check < note`. It refuses a finding whose code isn't there, an answer that leaves out a true finding or keeps a dropped one, and an answer that doesn't say who didn't run or who stood in. On exit 1, fix what it names and run it again. Never call a dropped finding true to get past it.
7. **Grade it.** Dispatch the `evaluator` agent with the text `check` printed, word for word. On NEEDS_WORK, fix the answer, run `check` again and ask again. After a third NEEDS_WORK, show the answer and say what the grader still faults.
8. **Show the answer** as it stands in the file.
