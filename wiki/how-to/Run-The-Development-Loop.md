# How to run the development loop

> [!NOTE]
> **Goal:** Take a change from a rough brief to a shipped feature with `/plan`, `/work` and `/release`, one checked step at a time, across as many sessions as it takes.
> **Prereqs:** the Development Lifecycle plugin and [AgentM](https://github.com/alexherrero/agentm), which keeps your plans and their progress between sessions ([Install crickets](Install-Crickets-Plugins)). Without AgentM, `/plan`, `/work`, `/coordinate`, `/setup`, `/release` and `/bugfix` stop and say so; `/developer-workflow` and `/creative-workflow` still work.

Each phase does one job and then stops. The plan and its progress are saved as files, so you can pick a change back up in a later session. Run the phases in order. For a bug, use the shorter `/bugfix` instead.

## Steps

1. **Plan.** Run `/plan <brief>`. It turns your brief into a list of steps, each with a check that says when it is done, and writes no code. Each step names three things: its **Anchor**, the spec it is graded against (`/plan` runs `/spec` to write one when there is none); its **Profile**, `build` for code or `create` for art, sound, a UI look or prose; and its **Size**, `small`, `medium` or `large`. To keep more than one change going at once, give each plan a name: see [Run a named plan](Run-A-Named-Plan).

2. **Work.** In the Claude desktop app, a plan with two or more steps starts by itself once you've approved its spec, with a session for each step: see [Run a whole plan from one session](Run-A-Whole-Plan). Otherwise run `/work`. It works through the steps in order, running `/developer-workflow` or `/creative-workflow` for each one and logging its progress. It stops only when a step fails a safety check or needs a decision from you. Review happens inside each step: a check of the approach before any code, the repo's own tests, review passes that assume the code has bugs, and a final done-check. You can also have `/work` give each plan its own git worktree and land it through a pull request that merges when its checks pass: [Run a named plan](Run-A-Named-Plan) says how.

3. **Release.** Run `/release`. It checks for a clean working tree, passing checks and an updated changelog before the change ships.

## Start from an idea, not a brief

When the change is still fuzzy, start here. Both feed `/plan`:

- `/spec` writes what the work is graded against: the goal, what done means, the rules and where each comes from, what is out of scope, and open questions. If the brief is unclear it asks you up to five questions first. You approve the spec once.
- `/design`, from the Design plugin, records the decision in that part of the project's design note, so the plan follows it.

## Build and check one piece of code

`/developer-workflow <task>` runs the whole loop for one piece of code: the spec, a size, a check of the approach, the code, the repo's own checks, review passes and a done-report. `/developer-workflow --check <PR, A..B or diff file>` reviews a change someone already made and never edits it ([Review a change](Use-Code-Review)). `/work` runs `/developer-workflow` for each code step, so you run it yourself for a one-off or a review. Details: [Development Lifecycle](Development-Lifecycle).

To have the code written by a sub-agent that hasn't seen your conversation, add `--clean-writer`. Your session still judges the review findings. It works on `/creative-workflow` too, and a plan step can ask for it: see [the clean writer](Development-Lifecycle#the-clean-writer).

To have three reviewers with different jobs look at the first version of your code, add `--council`. A plan step can ask for it too: see [the code council](Development-Lifecycle#the-code-council).

## Make and check art, sound, UI look or prose

`/creative-workflow <what to make>` runs the same loop for work graded against something that already exists. Its spec has a `reference/` folder and a short list of what the result must match. It measures every PNG and WAV it makes, and its done-report shows each result beside its reference with a checklist for you to try. `/work` runs it for each create step. Details: [Development Lifecycle](Development-Lifecycle).

For pictures, `--council` has three reviewers with different jobs look at the first version, one of them an art director who says whether it would ship it. See [the visual council](Development-Lifecycle#the-visual-council).

## Fixing a bug

For a bug, use `/bugfix <report>` instead of `/plan` and `/work`. It reports, analyzes, fixes and verifies one bug, and its verify step runs `/developer-workflow --check` on the fix.

## Verify

After `/plan`, the plan is saved and `/work` names it when it starts. As `/work` runs, each finished step is ticked in the plan and logged in its progress file. Close the session and start a new one: `/work` picks up at the first step that isn't ticked.

## See also

- [Development Lifecycle](Development-Lifecycle): every command in the plugin.
- [Run a named plan](Run-A-Named-Plan): several plans at once.
- [Author a design](Author-A-Design): the design note `/plan` follows.
- [Why phase-gating](Why-Phase-Gating): why each phase stops, and why the plan lives in files.
