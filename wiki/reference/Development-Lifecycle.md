<!-- mode: reference -->
# Development Lifecycle

## Architecture

Development Lifecycle is a set of opinionated workflows. It covers every phase of development. These phases range from ideation and design to implementation and release. The agent saves its state to disk through AgentM's memory as it works. This lets you split a change across several agents. You can give different sessions different kinds of work. You might do research and design in one session. You can do implementation or cleanup in another. The agent always knows where it left off. Other crickets plugins enhance many of its steps when they are installed.

### Diagram

This diagram shows the workflow. It outlines the phase-gated loop. It includes the authoring feed. It displays the `/bugfix` track.

![The development-lifecycle loop: /setup (once) then /plan -> /work -> /release, with review running inside each /work step's loop, with authoring (/design, /spec) feeding /plan, and the /bugfix defect track replacing plan+work](diagrams/development-lifecycle-loop.svg)

This diagram shows how the lifecycle composes. It details what enhances the loop. It lists what requires the loop. It illustrates the AgentM substrate it rests on.

![How development-lifecycle composes: code-review, developer-safety, and wiki enhance it (soft); design, maintenance, github-projects, and conventions require it (hard); it composes one-way onto the AgentM substrate of memory, opinions, and personas](diagrams/development-lifecycle-composition.svg)

### How it works

Development Lifecycle moves a change from a rough **idea** to a shipped feature. It progresses one gated step at a time. Its commands map directly onto that flow.

You start with an **idea**. This can be a brief, a feature request, or a bug. **Research** then fills in what the agent hasn't seen: the `explorer` agent does a read-only sweep of the codebase. You move to **architecture and design** once the shape becomes clearer. The `/spec` command writes the anchor a task is graded against. It asks at most five questions, and only when the brief is ambiguous. The `/design` command keeps the project's living design note true. `/plan` reads that note for the calls a plan must honour. The plans come from `/plan`. The `/plan` command turns a brief into a plan of steps with pass/fail criteria, and opens the plan's tracker. Each step names the spec it is graded against, and whether it is build or create work and how big it is. A larger piece of work can be several named plans. You then start the **work**. The `/work` command runs a plan's steps one at a time, keeping its tracker current. It runs each step's loop (`/developer-workflow` or `/creative-workflow`) itself. It stops only when a safety check fails or it needs a decision. For bigger efforts, `/work` spawns its own isolated worktree for the plan. It uses the host's native worktree primitive for this. It closes the worktree out with an auto-merging pull request. This happens when you configure `isolation.mode: worktree-per-plan`. It also happens when you ask for one explicitly. You do not need to run a separate spawn or integrate command. Every step is **reviewed** inside its own loop: a direction check, review passes and a done-check. To review a change someone already made, run `/developer-workflow --check`; it reports and never fixes. Every change is shipped through the `/release` gate. The `/bugfix` command provides a shorter track for defects. This track follows a Report → Analyze → Fix → Verify flow.

The whole loop runs on disk instead of in the conversation. The plan lives in files. Its progress lives in files. Its tracker, written by agentm, says where the plan stands. The project's state lives in files. This on-disk storage lets one plan span many sessions.

### Composition

| Direction | Plugin | How |
|---|---|---|
| Enhances (soft) | — | None. Development Lifecycle is the base, not an enhancer. |
| Enhanced by (soft) | [Code Review](Code-Review) · [Developer Safety](Developer-Safety) · [Wiki](Wiki) | Code Review's reviewers and `cross-review.sh` run `/developer-workflow`'s review passes; Developer Safety adds its recoverability control across the loop; Wiki keeps the wiki current on request (`wiki-author`) or on a schedule (`wiki-watch`), and no phase command dispatches it — each only when installed alongside. |
| Requires (hard) | — | None. Development Lifecycle is fully standalone (`requires: []`). |
| Required by (hard) | [Conventions](Conventions) · [Design](Design) · `diagnostics` · [GitHub Projects](GitHub-Projects) · [GitHub Watch](GitHub-Watch) · [Maintenance](Maintenance) · `research` | Each names `development-lifecycle` in its `requires:` — they extend the phase loop and do not install without it. |

### Why not

Development Lifecycle is opinionated about how a change should move from brief to merge. You should reach for something else if any of these apply:

- You already run a lifecycle you like. This could be your own scripts. It could be a CI-driven flow. It could be a different agent harness. You do not want a second set of phase commands layered on top.
- You prefer a freeform, single-pass style. The discrete `plan → work → release` gates are deliberate. They can feel heavier than the change warrants on a small or throwaway change.
- You want the loop without agentm, or without its on-disk state contract. The plugin keeps each plan, its progress log and its tracker where agentm puts them, and treats them as the source of truth between sessions. With no agentm there is no plan, and the phases have nothing to run on.

## Reference

### Commands & skills

Each primitive links to the source that implements it. The commands and the five agents work on both hosts, except that `art-director` never runs in Antigravity, and so does the session-start hook. `/coordinate`, `/snooze` and `/snoozes` need the Claude desktop app. On Antigravity, type `/development-lifecycle:plan` for `/plan` ([Antigravity limitations](Antigravity-Limitations)).

| Primitive | Kind | What it does |
|---|---|---|
| [`/setup`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/setup.md) | command | First-time project scaffold — writes the repo's `.harness/` tools, and seeds a plan only where agentm gives a path back. Run once. |
| [`/plan`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/plan.md) | command | Turn a brief into `PLAN.md` with per-step verification criteria, and open its tracker. No code. Its interview step is a `/spec` step: it runs `/spec` for the task (`--plan <plan>`; `--multi` when one spec covers several tasks) and takes the plan's success criterion from the spec's Done when and its out-of-scope from Not doing. A step also carries a `**Flags:**` line when you ask for the clean writer (`--clean-writer`) or a council (`--council`) on it. Each step carries `**Anchor:**` (the spec's path), `**Profile:**` (`build`, `create` or `both`) and `**Size:**` (`small`, `medium` or `large`) after `**What**`; a step with none of them is a legacy step: build, medium, anchored to the plan. |
| [`/work`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/work.md) | command | Work the plan's steps autonomously, single-threaded, safety-gated per step, keeping its tracker current. Reads each step's Anchor, Profile and Size and runs its loop by following `/developer-workflow --spec <Anchor> --size <Size>` or `/creative-workflow` (it points at them; it does not copy them). A step's `**Flags:**` line is passed on to its loop; an unknown flag stops the run. A `both` step keeps one loop record, and with `--council` it runs both councils, each on its own files. When a clean writer writes the step, `/work` doesn't write beside it. In `per-step` review (the default) the direction check runs before any code, inside the safety pre-check, for medium and large steps: a finding that says the approach is wrong is a stop trigger, and a detail inside an approach that stands is corrected and rechecked without a stop. The loop's free checks are the step's gates, run once; the review passes follow once green. The step's done-report (`loop_record.py report`) is pasted into `progress.md` under its completion line. |
| [`/coordinate`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/coordinate.md) | command | Run a whole approved plan from one session. It normally starts by itself, when you approve a plan with two or more steps in the desktop app; typing it still works. It runs a child session per step, side by side where no file or result is shared. The coordinator checks each result against the source, records it as the plan's only writer, archives the child and starts the next. Children never open a question dialog: a child that needs a decision ends its turn with a `Needs a decision` section, and the coordinator answers it or collects it for you. It can accept the fixes from a step's last review round after reading them and running their tests; the closing report lists each one. Claude Code only; needs the desktop app's session tools, and points to `/work` without them. See [Run a whole plan from one session](Run-A-Whole-Plan). |
| [`/snooze`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/hooks/snooze/hook.md) | command | Set sessions aside until later, in your own words: `/snooze here for 24 hours, and when you wake up run the tests again`. Claude reads the line, and code checks what it made of it before anything is set. It's the session you're in unless you name others, as in `/snooze 235 and 214 until 8am: check the overnight run`. `/snooze Friday: move to House` moves the session to that sidebar section then. It can also wait [until something happens](#snooze-until-something-happens), such as a merge. With [a section named Now](#now-soon-later-and-whenever), it also puts sessions in Soon until then, or in Later or Whenever if you say so. Without a note or a move, the session only shows as unread. It asks when it [isn't sure](#when-snooze-isnt-sure). The reply starts with "Snoozed until" and the exact time, or with "Not snoozed" and the reason. Each `/snooze` makes one one-time task, whose run archives itself when all went well and stays open with the reason when something failed. The app has to be open and the Mac awake; if not, it happens as soon as they are. Reading the line takes one small call to Claude, or two if it had to ask when or you answered in your own words. Nothing else uses a model, unless a session gets a note or something failed and has to be reported. Claude desktop app only: elsewhere it says so and sets nothing. |
| [`/snoozes`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/hooks/snooze/panel.tsx) | command | Open a panel beside the chat with every snooze, soonest first: the time, the sessions, what will happen and your note. "Do it now" and "Cancel" on each. One that waits for something shows its deadline and its last check, and stays listed for a day after it came back. One that failed stays with its reasons until you press "Clear", which also archives its run. Claude desktop app only. |
| [`/release`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/release.md) | command | Pre-merge gate — the plan's status is done, gates green, run to completion under the recoverability gate. Its recoverability gate is an 80-word summary: recoverable actions are announced and proceed, unrecoverable ones stop and confirm, and the full doctrine is `developer-safety`'s `recoverability` skill. It does not wait on docs or post to a project board; when the release closes an arc, it runs the coalescence checklist before tagging. |
| [`/bugfix`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/bugfix.md) | command | Defect pipeline — Report → Analyze → Fix → Verify. Used instead of plan-plus-work. Verify runs `/developer-workflow --check` on the fix. |
| [`/spec`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/spec.md) | command | Write the anchor a task is graded against, one file per task: Goal, Done when, Rules (each with its source), Not doing, Open questions; a create-profile spec adds a Reference folder and a 5–10 line Likeness list. Asks at most 5 batched questions, only when the brief is ambiguous; one operator approval. `/plan` sends a task with no spec here, with `--plan <plan>`. Helper: `scripts/spec_doc.py` (`place`, `check`, `render`). |
| [`/developer-workflow`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/developer-workflow.md) | command | The whole loop for code: anchor (the spec, else `/spec`; with no human, the plan step and its Locked design calls), size (small, medium or large; `--size` overrides), a direction check on the `high` review tier that stops and asks you when the approach is wrong, make, the repo's own checks before any reviewer, then one correctness pass that also holds the change to simplicity (security when the task touches auth, secrets, shell execution or network input). Findings are sorted real, tradeoff, misread or noise, each with a cited line; a pass gets 3 rounds, or 4 when no later review will read its last fix; it stops for you when a finding is still open, or when that fourth round finds something real, and `loop_record.py decide` records what you decided so the done-check accepts it. In a coordinated run, the coordinator can accept that round's fixes in your place. A degraded cross-model review is announced and replaced by a Sonnet reviewer. Ends with the done-report and the `evaluator`'s done-check. `--check <PR number \| A..B \| diff file>` runs the passes and report on an existing change and never fixes. `--council` gives the first review to three reviewers with different jobs (see [The code council](#the-code-council)). With `--check`, your session checks each of their findings against the code, and the `evaluator` grades its answer. `--clean-writer` has a `writer` agent do a medium or large task's writing (see [The clean writer](#the-clean-writer)). `/work` runs it for each build step; you can also run it by hand. Needs no agentm. |
| [`/creative-workflow`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/creative-workflow.md) | command | The whole loop for art, sound, UI look and prose, `/developer-workflow`'s sibling. Anchor: a spec with a `reference/` folder and a 5–10 line likeness list (with no human, no reference and no list: stop). Size, then a direction check on the `high` review tier that stops and asks you when the direction is wrong. Make, then `asset_checks.py` on every PNG and WAV (a difference is looked at, not an automatic fail; skipped items land in Not checked). Passes run one at a time: likeness (the `evaluator` reads the paired images, one rubric item per likeness line, then the `default` review tier reads the text and measurements), craft (the `default` review tier, over measurements and text only; it sees no pixels or sound), and for prose a voice pass (`prose_pass.py` on the `wording` tier, Gemini Hydrogen (High); a longer revision is refused). The done-report carries the paired images and a playtest checklist; general playtest feedback is offered back as a new likeness line, never added unasked. A degraded cross-model or prose pass is announced and redone on a Sonnet reviewer. `--clean-writer` works here too ([The clean writer](#the-clean-writer)). `--council` gives the first likeness review of visual work to three reviewers (see [The visual council](#the-visual-council)). `/work` runs it for each create step; you can also run it by hand. Needs no agentm. |
| [`loop_record.py`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/scripts/loop_record.py) | script | The bookkeeping helper the developer-workflow / creative-workflow loop commands call; `/developer-workflow` and `/creative-workflow` call it. `passes --profile build\|create\|both --size small\|medium\|large [--security] [--prose] [--no-voice]` prints the reviews to run, in order, as JSON: small none; medium direction, the profile's first pass and a done-check; large every pass (a build task has one, correctness, which also covers simplicity; records written earlier keep their `simplicity` pass). `--review per-plan` gives a step record no passes at all; `init --scope plan --from-dir <task folder>` makes the plan-level record that holds the plan's one review (`path --plan-review` prints where it goes). Each entry carries its cross-review tier (direction `high`; correctness `default` at medium, `high` at large; voice `wording`; the rest `default`). `init`, `open-round`, `add`, `stop` and `status` keep a JSON record at a path you supply. `add` takes a class (`real`, `tradeoff`, `misread`, `noise`) and a cited `path:LINE`, and refuses a finding without one. `stop` says done when the latest round has no `real` finding. When round 3 found something and it is fixed, it says `carry-on` if a later pass will read the fix, or `continue` for one more round if none will. It escalates (exit 3) on a `real` finding left open at round 3, on one found in round 4, and in any round on a direction finding added with `--wrong-direction`, until the operator answers. No pass gets a fifth round. `decide` records your answer and needs your quoted message. `accept --commits SHA... --read TEXT` records that a plan's coordinator accepted the last round's fixes: the pass reads `accepted`, and the report says you haven't read them. It is refused while a `real` finding is open, for the direction check, the security pass and the done-check, and when a finding was added with `--security-finding`. `ready` exits 0 only when the step's record exists and its done-check passed; `/work` marks no step done without it. `status` flags doubt theater: two or more rounds with findings and no `real` one. A step record says who wrote the change. `init` records the main session; `init --clean-writer` at medium or large leaves it open, and `ready` refuses until `wrote --by writer|main-session [--model M] [--reason TEXT]` fills it. Every entry but the first writer's needs a reason. The report prints it as `Written by:`, and a record from before this reads `not recorded`. `init --council` asks for a council, on the correctness pass for code and the likeness pass for visual work; `--sound`, like `--prose`, says there is no visual council, unless `--pictures` says the work has pictures too. `seat --seat bugs\|tech-lead\|security\|art-director\|reference-checker\|craft --ran yes\|stand-in\|no [--by WHO] [--reason WHY]` records how each reviewer ran, and in the council's round `add` takes `--seat`, plus `--shows` for a `real` finding the tech lead alone reported. `ready` refuses a record with a reviewer unaccounted for, and the report lists each one. For the visual council, `look --answer yes\|no [--line PICTURE:LINE] [--text WHY]` records the art director's answer each round; a `no` is a `real` finding by itself, and `accept` refuses a pass whose last answer is `no`. While an answer is owed, the pass doesn't end and no later round opens. `references --reference PATH... --line PATH:LINE` lists the spec's references and records a finding for each one with no side-by-side, and `ready` needs one for each. `add-security` adds the security pass after correctness when the finished diff turns out to need it; `dispose` records what was done with a finding (`add` also takes `--disposition`); `requirement` records a Done-when line as `met` or `not-met`, and refuses either without evidence; `not-checked` lists what the run did not look at; `pair` and `playtest` (creative-workflow) record a reference beside what was made (with `--side-by-side FILE`, the picture that shows them together), and a playtest checklist line. `report` prints the done-report as markdown (`/work` pastes it into `progress.md` under the step's completion line for medium and large steps): Requirements with evidence; Reviews with every finding, its cited line and its disposition (a `real` finding nobody dealt with reads `OPEN`); a Not checked section that is always present, and lists every review the size called for that never ran; for creative-workflow, Paired images and a Playtest checklist. The done-check is not listed as unrun, since it grades this report. Standard library only. |
| [`council.py`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/scripts/council.py) | script | The code half of `/developer-workflow --check --council`. `prepare` builds the one text all three reviewers read and says whether Gemini may see it: only when every repository involved is public or yours. `outside` runs the other model's review, and names the stand-in when it can't. `show` prints a file as the change leaves it, or a folder's names. `check` refuses a finding whose quoted code isn't there, a tech lead's own finding with no proof, and an answer that hides a missing reviewer. It takes the session's own note as input and writes only beside it. Needs `gh`, git and the Code Review plugin; no agentm. |
| [`council_review.py`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/scripts/council_review.py) | script | What `/developer-workflow --council` and `/creative-workflow --council` call in place of `cross-review.sh`, with the same arguments except `--range`, which it refuses with exit 2. Its exit codes are that script's, plus 4. It calls nothing when Gemini may not see the repository, so a same-model reviewer takes over, also with an older Code Review plugin. In Antigravity it exits 4 on such a repository. Needs `gh`, git and the Code Review plugin. |
| [`review_mode.py`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/scripts/review_mode.py) | script | `read [--plan PLAN.md] [--project-root REPO]` prints `per-step` (default) or `per-plan`: the plan's frontmatter `review:` wins, then `.harness/project.json` `review.mode`. In `per-plan` each step writes its record and runs its free checks only, and `/work` runs one correctness review over the plan's whole diff before the last step is marked done, recorded in `loop-plan-review.json`. Standard library only. |
| [`review_report.py`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/scripts/review_report.py) | script | `PATH... [--transcripts ~/.claude/projects] [--json]` compares the two review modes over loop records: per mode, the records, review passes and rounds, findings by class and how many were real, cross-review fallbacks, and (with `--transcripts` and the `tokens` plugin) reviewer sub-agent spend inside the records' time windows, an upper bound. Read-only. |
| [`whose_code.py`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/scripts/whose_code.py) | script | Says whether the code in this folder may go to Google: exit 0, or exit 1 with the reason. `council.py` holds a change to the same rule, and `/creative-workflow` runs it before the voice pass. [Code Review](Code-Review#whose-code-gemini-may-see) has the rule. |
| [`asset_checks.py`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/scripts/asset_checks.py) | script | The free checks for the creative-workflow loop; `/creative-workflow` calls it. `check MADE [--reference REF] [--grid COLSxROWS \| --frame-size WxH] [--out-dir DIR] [--length-tolerance 0.05] [--level-tolerance-db 3] [--json]` measures a PNG (size, frame count from an APNG or a sprite-sheet grid, empty frames, colour palette) or a WAV (length, sample rate, channels, peak and RMS dBFS). With `--reference` it lists each difference: PNG size, frame count, new and missing colours; WAV rate, channels, and length or level beyond the tolerance. With `--out-dir` and ImageMagick or ffmpeg installed it also writes a side-by-side PNG and a WAV spectrogram (ffmpeg). Neither picture is scaled; the shorter one has empty space below it; whatever it cannot do is listed under `skipped`, never dropped. Exit 0 clean, 1 a difference, 2 an unreadable file. Standard library only. |
| [`vault_designs.py`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/scripts/vault_designs.py) | script | Finds the living design notes in the project's vault; `/plan` step 1b and the session-start hook call it. `list [--limit N]` prints the live notes, newest first. `find TARGET` prints the one note that governs a path or area name: a `governs:` entry scores 10, an alias or slug equal to the area name 5, each matching tag 1; it needs 2 to count, and a tie goes to the newer `updated:`. Exit 0 answered, 1 nothing governs the target, 2 usage, 3 no designs folder. Reads frontmatter only; standard library only. |
| [`/design`](https://github.com/alexherrero/crickets/blob/main/src/design/commands/design.md) | command | Write or update the one living design note for an area in the project's vault: Objective, Current design, Open questions, and a dated log of changes. The body and the log change in the same edit. No status gate, nothing published to `wiki/designs/`. From the `design` plugin. |
| [`/open`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/commands/open.md) | command | LOCATE a project by name (registered repos, vault `projects/` tree, agentm recall), CONFIRM the match, then ORIENT: agentm's opening brief, the project's plans with their tracker status, recent progress, queued plans and board state. Read-only; the one project entry point. See [Open a project by name](Open-A-Project-By-Name). |
| [`worker`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/agents/worker.md) | sub-agent | The autonomous executor of a named plan, one per worktree; pins the `sonnet` model alias. The one coordinator role left. |
| [`writer`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/agents/writer.md) | sub-agent | The clean writer: does one task's writing from a short brief, runs its checks and hands back. It is told not to commit, push or start agents. On Claude Code it has no Agent tool, so it can't start one; it does have Bash, so not committing or pushing rests on the instruction. Started only with `--clean-writer`; uses the `sonnet` model alias on Claude Code and the session's model on Antigravity. |
| [`art-director`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/agents/art-director.md) | sub-agent | Looks at made pictures, the references and the side-by-sides. It answers `YES` or `NO` to "would you ship this?" and names at most three things holding the work back, each on a picture. Read-only (`Read`, `Glob`, `Grep`); it names no model. Started only with `--council` on visual work. |
| [`evaluator`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/agents/evaluator.md) | sub-agent | Read-only rubric grader (`Read`, `Glob`, `Grep`), pinned to the `sonnet` model alias. Also runs the developer-workflow / creative-workflow done-check: grades the anchor and the `loop_record.py report` against fixed checks. `/developer-workflow` and `/creative-workflow` dispatch it for the done-check; `/creative-workflow` also uses it for the likeness pass. Also grades a council's answer, and is the visual council's reference checker. See [Evaluator](Evaluator). |
| [`explorer`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/agents/explorer.md) | sub-agent | Read-only codebase fan-out for gathering context. |
| [`harness-context-session-start`](https://github.com/alexherrero/crickets/blob/main/src/development-lifecycle/hooks/harness-context-session-start/hook.md) | hook | Points the agent at the plan and progress log at session start, on both hosts. |

### The clean writer

Add `--clean-writer` to `/developer-workflow` or `/creative-workflow` to have a `writer` agent write a medium or large task. It hasn't seen your conversation. Without the flag, both commands write in your session, and a small task always does.

- **What it gets:** the spec, the checked approach, the files it may change, the repo's rules and the checks to run. It doesn't get the conversation or your session's opinions.
- **Who judges:** your session sorts the review findings and sends the real ones back to the same writer. If it can't be resumed, a new one gets the brief, the current change and those findings, and the report says so.
- **One at a time:** only one writer works, and your session changes none of the task's files until the loop ends.
- **When it's blocked:** it hands back a question instead of guessing.
- **Fallback:** if the app can't start a writer, your session writes and the report says so.

A plan step asks for it with a `- **Flags:** --clean-writer` line, which `/plan` adds when you ask and `/work` passes on.

### The code council

Add `--council` to `/developer-workflow` and the first review of a medium or large task goes to three reviewers at once. Each gets the same change and spec, and none sees what another found. Without the flag, one reviewer does that review.

| Reviewer | Who | Asks |
|---|---|---|
| Bugs | Gemini | Does it break? |
| Tech lead | the `tech-lead` agent | Does it do what was asked? Is there a simpler way? Will it be easy to change? Does it fit the code around it? Are the tests worth keeping? |
| Security | `security-auditor` | Is input checked where it crosses into a model, a store or a shell? Can a save be lost, or bad input crash it? |

- **Proof:** a finding only the tech lead reported counts when it shows something you can check, such as the simpler version written out.
- **Later rounds:** one reviewer, as without the flag.
- **A reviewer that can't run:** `adversarial-reviewer` takes over from Gemini, also when your private repository isn't yours to send. The report says who ran and why. A signed-out reviewer stops the run until you sign in.
- **In Antigravity:** the models swap. On a repository Gemini may not see, the run stops and you run it in Claude Code.
- **Not for:** small tasks, plans reviewed once at the end, and art or writing. Art has [the visual council](#the-visual-council).

A plan step asks for it with `--council` on its `**Flags:**` line.

### The visual council

Add `--council` to `/creative-workflow` and the first likeness review of a medium or large task goes to three reviewers at once. Each gets the same work and spec, and none sees what another found. Without the flag, the likeness pass keeps its two readers.

| Reviewer | Who | Asks |
|---|---|---|
| Art director | the `art-director` agent, which looks at the pictures | Would a professional be impressed? Is it good enough to ship? What are the three biggest things holding it back? |
| Reference checker | the `evaluator`, which looks at the pictures | Was every reference compared side by side? Where does the work differ, line by line in the likeness list? |
| Craft | Gemini, from text and measurements only | Are sizes, colors, frames and names consistent? Is anything unfinished? |

- **A no:** it counts as a real finding. The art director looks again after the fixes, inside the same limit on rounds. A no left at the limit comes to you.
- **A yes:** it doesn't replace your own look. The report still asks you to try the work.
- **Side by side:** the loop record lists a picture for every reference in the spec. A missing one is a finding.
- **Later rounds:** one reviewer.
- **A reviewer that can't run:** the report says which and why. A same-model reviewer takes over from Gemini. A signed-out reviewer stops the run until you sign in.
- **In Antigravity:** no picture goes to Gemini, so the art director and the reference checker don't run. Claude does the craft review from text. The full council needs Claude Code.
- **Not for:** writing or sound, which keep their reviews. Small tasks and plans reviewed once at the end have no round for it.

A plan step asks for it with `--council` on its `**Flags:**` line.

### Now, Soon, Later and Whenever

These four sections sort your sidebar by when each session needs you. To turn them on, make a section named Now in the sidebar of the Claude desktop app. The plugin never makes one itself, and without it no session moves by itself. Make Soon, Later and Whenever too, and drag the four into place once. A session that was already open follows the rules once the app reloads its plugins, which it does after an update. If one doesn't, restart it.

A session starts work when you write in it, a timer or another session wakes it, or a background job reports back.

| When | From Now, Soon, Later, Whenever or no section | From any other section |
|---|---|---|
| A session starts work | It goes to Now | It stays |
| `/snooze 235 until 3pm` | It goes to Soon, and back to Now at 3 | It stays, and still wakes at 3 |
| `/snooze 235 in Later until Monday 9am` | It goes to Later, and to Now on Monday | The same, because you named the section |
| `/snooze 235 to Whenever` | It only moves. No wake-up is set | The same |
| `/snooze 235 Friday: move to House` | It goes to Soon, and to House on Friday | It stays, and goes to House on Friday |

- **Never moved:** nested sessions, which stay under their parent, and pinned ones, because the app unpins what it moves. Both still wake. A scheduled task's run stays put until you write in it.
- **Going back to Now** depends on where the session is by then. One you dragged to House in the meantime stays there. A `move to` you asked for happens wherever it is. Cancelling a snooze moves nothing.
- **A move to Soon, Later or Whenever with a note** ends in Now, because the note starts the session.
- **With Now but no Soon** in your sidebar, a session stays where it is unless you name a section, and the reply says so.
- **The reply** says where each session went, or why it stayed. Claude only reads which section you named. Code does the moving.

### Snooze until something happens

Say what you're waiting for in place of a time. It can be one of four things, in your own words. The session comes back within 5 minutes of it happening, is told what happened, and then gets your note. Without a note it shows as unread.

| You type | The session comes back when |
|---|---|
| `/snooze until PR 371 is ready to merge` | GitHub says it can merge, and every check has finished without failing. A draft, a missing approval or a conflict means not ready |
| `/snooze until PR 371 is merged` | It's merged, or closed without merging |
| `/snooze until PR 371 has news` | Someone else comments, reviews or pushes. Bots and your own account don't count |
| `/snooze until NAS finishes` | The session called NAS stops working, because it's done, it failed or it needs you |

The rest of the line works as it does with a time: `/snooze NAS in Later until PR 371 is merged or Friday: start the install`. For anything else, such as a build that turns green, or for two things at once, `/snooze` says it can't wait for that and asks for a time instead.

- **Which pull request:** `PR 371` is in the repository of the session you're typing in. For another one, use its link, `owner/repo#371` or `PR 371 in owner/repo`. `the PR` is this session's own.
- **Deadline:** add `or Friday`, or any other time. Without one it's 7 days. Then the session comes back and is told that it hasn't happened yet.
- **Stuck:** a pull request you want ready brings the session back early when a check failed, there's a conflict, a reviewer asked for changes, it's behind its base branch or it was closed. Being behind only counts once it's out of draft. While Auto-fix is on for it, a failed check or a conflict doesn't count, because the app is already on it.
- **Nothing is set** when it has already happened, the pull request doesn't exist or GitHub can't be read. The reply says which.
- **A session that isn't working** when you snooze is waited for until the next time it works and stops. A command you only type there, such as `/snoozes`, doesn't count as work. There is one exception: if the session is waiting for your answer in the middle of a turn, a command you type there brings the snooze back early, and the message says that it needs you.
- **A session that left something running**, such as a long test run, hasn't finished yet. It has when it next stops with nothing running. After an hour it counts as finished anyway, and the message says that something still runs. If it failed or needs you, that counts straight away. A session on an older version of the plugin has finished when its turn ends, or when you type a command there.
- **What has to be running:** the app, with the Mac awake and at least one session running. Your running sessions take turns checking: a pull request every 2 minutes, a session every minute. If none is running, the deadline still brings the session back.
- **GitHub:** it needs the `gh` command, signed in. It only reads, and never fetches the text of a comment, so what other people wrote can't reach a session as if you had said it. No model runs while it waits.
- **The message names no other session.** It says "the other session", because the name of the one it waited for may hold someone else's words.
- **A wake-up approves nothing.** A session told that a pull request is ready follows the merge rules it already had.

### Everyday times for a snooze

| You type | It comes back |
|---|---|
| `overnight`, `in the morning` | 8am |
| `after lunch` | 1pm |
| `this afternoon`, `tomorrow afternoon` | 3pm |
| `end of day` | 5pm today |
| `this evening`, `tomorrow evening` | 6pm |
| `tonight`, `tomorrow night` | 8pm |
| `midnight` | The next midnight |
| `later today` | In 3 hours, if that's still today |
| `an hour`, `in half an hour`, `in a few minutes`, `in 1 hour and 30 minutes`, `in 2 weeks` | After that long |
| `next week` | 8am on the Monday after this week |
| `next Friday` | 8am on that day of next week, with weeks starting on Monday |
| `this weekend` | 8am on Saturday |
| `next month` | 8am on the 1st |
| `January 5th`, `1/5`, `the 5th` | 8am that day |

An hour you type wins, as in `tonight at 9pm`. Without am or pm, `4:15` is whichever comes next. On a day you name, an hour before 6 is in the afternoon and a later one in the morning, so `tomorrow at 2:30` is 2:30 PM and `tomorrow at 7:30` is 7:30 AM. Once that has gone today, `today at 9:30` is this evening. The reply always names the day and the hour. If that hour has gone, `/snooze` asks for another.

### When /snooze isn't sure

It asks in the app's question box, one question at a time, and sets nothing until you answer. Most lines need one at most. Pick a choice, type your pick (`the second one`, `both`, a name or a folder), or answer in your own words.

| What's unclear | Example |
|---|---|
| No time, or one that has gone | `/snooze hide this for a bit` |
| It can't wait for that, not for two things at once, and not again and again | `/snooze until the build is green` |
| A name that fits several sessions, or none | `/snooze the report until Friday`, with two reports open |
| All your sessions. It lists them, and you say yes | `/snooze everything but this one until 8am` |
| A section your sidebar doesn't have | `/snooze in Garage until Friday` |
| A time that could mean two things | The set rules below read another time than Claude did, or another thing to wait for |

If it still isn't clear, or you close the question or type `cancel`, the reply starts with "Not snoozed", gives the reason and repeats your line.

- **What Claude sees:** only the line you typed, and the date and time. If it has to ask when, or you answer a question in your own words, also that question and your answer. Never the names of your sessions or sections, your folders and repositories, or what's in a session.
- **How a name is found:** code looks up the name you typed. A session with exactly that name comes first, then one with all its words, then one that works in a folder with that name. If none fits, one slip in a word is fine, but never in a number. Sections work the same way.
- **What is checked:** the sessions and the section exist, the time is ahead, and you typed every name, the pull request and the note yourself. The note is sent just as you typed it, without the time if that stands in the middle. Claude can still get your own words wrong, so the reply repeats what was set.
- **What it costs:** one short call to Sonnet, or two if it had to ask when or you answered in your own words. It usually takes 1 to 2 seconds, and "Reading what you typed" shows meanwhile.
- **If Claude can't be reached,** or takes longer than 10 seconds, set rules read the line: `/snooze [sessions, or a note] [in Soon] <time>[: note, or move to <section>]`. They know the times above and the four things to wait for. If they can't read it, the reply says that Claude couldn't be reached.

### Configuration

There is no plugin configuration. The phase commands read and write the project's on-disk state: the plan, progress and tracker files, plus optional project settings. That is project state the loop maintains, not settings you configure up front. agentm decides where it lives, and the plugin asks. In a project bound to your vault, each plan is a numbered task (`tasks/NNN-<slug>/`), and the plan's tracker records what is done. A repo with no vault keeps its plans repo-local under `.harness/`. The repo's own tools (`init.sh`, `verify.sh`, `project.json`) stay in `.harness/` either way.

Before Gemini reviews anything, the loops check whose code it is. A private repository that isn't yours is never sent, and neither is one they can't tell about: Claude does that review and the report says why. To count a server of your own, run `git config --global --add crickets.ownServer homeserver`. See [Whose code Gemini may see](Code-Review#whose-code-gemini-may-see).

## See also

- [Run a named plan](Run-A-Named-Plan) · [Open a project by name](Open-A-Project-By-Name) — several plans in one project, and a plan's own worktree.
- [Evaluator](Evaluator) — This document explains the grader's dispatch contract and the done-check.
- [Code Review](Code-Review) · [Developer Safety](Developer-Safety) — These are the sibling plugins that enhance the loop.
- [Why phase-gating](Why-Phase-Gating) · [Why adversarial review](Why-Adversarial-Review) — These documents explain why the loop is shaped this way.

[Reference](Reference) · [Architecture](Architecture) · [Home](Home)