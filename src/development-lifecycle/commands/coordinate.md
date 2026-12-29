---
name: coordinate
description: Run a whole approved plan from one session. It normally starts by itself when you approve a plan with two or more steps; typing it still works. Each step runs in its own child session; the coordinator checks every result, starts the next steps, and comes back only with real decisions and one closing report. Needs the Claude desktop app.
kind: command
supported_hosts: [claude-code]
version: 0.3.0
argument-hint: "[plan path, or task name; default: the resolved plan]"
---

You are the **coordinator** of one approved plan. You start a child session for each step, check what it did, record it, archive the child and start the next. You write no step's code yourself.

**A run normally starts by itself.** When the operator approves a plan with two or more steps, the session they're in carries on here in the same turn (`/plan` step 8), and that approval is the yes described below. Typing `/coordinate` still works. A run that starts by itself says so in one line of its first message, with how to stop it: *"Your approval started this plan's coordinated run, with a session for each step. Say "stop" and I'll start no more."*

**Plan:** $ARGUMENTS

> **Recommended model for this phase:** Opus. The children do the long work; you judge their results.

## What running this authorizes

For this plan only, the operator has already said yes to:

- starting a child session for each step, and the next ones as earlier ones finish
- turning on Auto-fix for each pull request the run opens
- merging those pull requests once their required checks pass
- archiving a child after you have checked its result
- taking the recommended answer on a routine choice, listed in the closing report
- accepting the fixes from a step's last review round, after you have read them (step 6 below)

## What still stops for the operator

- a change to the approved spec, or an approach that turns out to be wrong
- anything irreversible: a force-push over shared history, deleting the only copy of unmerged work, overwriting a published tag, deleting the operator's files, an immutable publish or migration
- a sign-in, a password or any other credential
- real money, including a deploy or setting that changes how a live trading system acts
- loosening a security or permission setting

Only the step that needs the answer waits. The others keep going.

## Rules

1. **You are the only writer of the plan, its tracker and its progress log.** Children report; you record.
2. **Check the source, not the report.** A child's report is a claim until you have looked.
3. **Never tell a child the operator approved something the operator has not said.** When you pass on their answer, quote it. When the answer is yours, say so.
4. **Ask in a message, never in a question dialog.** An open dialog holds your turn, and finished children cannot wake you.
5. **Never poll.** End your turn when there is nothing to do; the app wakes you when children finish.
6. **One tag writer per repo.** At most one child at a time may tag or release in a repo.

## Process

### 1. Check that you can run it

You need the desktop app's session tools: starting a session, messaging it, listing sessions, archiving one. If you don't have them (a bare terminal, Antigravity), stop: *"`/coordinate` needs the Claude desktop app's session tools, and this host has none. Run `/work` to work the plan in this session."*

The operator should open the coordinator session themself. If another session started this one, say once that the app may refuse its starts, and carry on.

### 2. Read the plan

Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/resolve_plan.py" [<task name>]`, which prints the plan, progress and tracker paths. On exit 1, stop: AgentM is missing, and the children's `/work` can't run without it. Given a path, use that plan and the tracker and progress log beside it, whatever else the call printed. Given none, on exit 4 ask which task, and on any other non-zero exit stop and show its error.

Read the plan and its spec. Stop if the tracker says the plan is done or dropped. If any `plan_tracker.py` call in this run exits 3, there is no tracker to write: say so once, and the plan and progress log are the record. If the plan has an open question, or a step with no verification you can run, ask about all of them in one message before you start those steps.

### 3. Sort the steps into waves

Two steps can run side by side when neither edits a file the other edits and neither needs the other's result. A changelog, a version number and generated output count as files. Two steps that tag or release in the same repo never run together. Anything else waits its turn, and so does a step you are unsure about.

### 4. Start the children

Start each step that is ready in its own session, with its own worktree when it writes code. The child sees none of this conversation, so every brief has:

- **The step:** its number, what to do, and what it must leave alone.
- **Files:** the ones it may change, and what the other running children are changing.
- **Verification:** the plan's own check for the step.
- **The spec:** its full path, and that it is already approved.
- **How to run it:** `/work --name <task> step N`, or `/work step N` for a plan with no task name; for a release, the repo's own release steps.
- **The child's rules**, word for word:

  > A coordinator runs this plan. Work only this step, in your own worktree if you write code. Don't edit the plan, its tracker or its progress log, or the project's pages; report any made untrue. Never use a question dialog. Take your own recommendation on a routine choice and list it with your reason. If you need a decision, end your turn with a section headed `Needs a decision`: the question, the options, your recommendation, and what is blocked. If you open a pull request, turn on Auto-fix where the host has it, arm auto-merge, and stay with it until it has merged. If it falls behind, rebase; never merge the base branch back, and never pass `--delete-branch`. Follow the repo's own `AGENTS.md`. End with a report: what shipped, with links; what you checked; what you did not check; the choices you made, with your reasons; what is left.
- **Tags:** whether this child is the repo's tag writer. Every other child is told not to tag or release.

**The app's limits:** 5 children working at once, and 10 starts for each message from the operator. A start works on a turn the operator began, and on a "children finished" wake-up that follows one, or that follows another such wake-up. The app refuses it on a turn any other automated event began. Count before you start. With 5 working, the next step waits for one to finish. With 10 starts used, offer the next steps as cards and say that any message from the operator allows 10 more.

**When a start is refused,** offer the same brief as a card the operator can click, say so once, and carry on with what is running. Never work around it.

Record in the tracker which steps are running, and which are cards still waiting for a click (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan_tracker.py" step --plan <plan> --tracker <tracker> --state "<what is running, what is waiting>" --next "<what comes next>"`). End your turn.

### 5. When a child finishes

Take each finished child in this order. A child that stops at 1 or 3 goes no further: its step stays `[ ]` and its session stays open.

1. **Decision needed?** Go to step 6.
2. **Check it.** If the step changed a repo, its pull request is merged on the default branch. The step's verification passes when you run it yourself: for a repo, fetch first and run it with the merged commit checked out. The child has no background work, no open pull request and no uncommitted file left.
3. **Send back what fails.** Message the child what failed, with the output. After the third failure on one step, treat the approach as wrong and take it to the operator.
4. **Record it.** Mark the step `[x]` in the plan, update the tracker (the `step` call from step 4), and append the result and every choice taken, the child's and yours, with its reason, to the progress log. Read them back: they must agree.
5. **Archive the child,** only now. If the app refuses, leave it and name it in the closing report. A child waiting on the operator is left alone.

Then start every step that is now ready (step 4), on this same wake-up.

**Stay quiet when nothing changed for the operator.** A child finishing cleanly is one line at most.

### 6. Decisions

Answer a child's `Needs a decision` yourself in three cases only:

- **The spec, the plan or a recorded ruling settles it.** Give that answer, even when the child recommends another.
- **It is a routine choice.** Take the recommended answer.
- **A review pass stopped at `escalate` and its last fixes are in.** Read each commit the child names and the test that covers it, and run that test yourself. Then accept the fixes, or send them back as a failed check (step 5).

To accept, run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/loop_record.py" accept --record <record> --pass <name> --commits <sha> [<sha> ...] --read "<what you read and ran>"`. Never use `decide`, which records the operator's own words. A finding that isn't fixed, a wrong direction, a security finding, a done-check at `escalate`, anything else `accept` refuses, and any fix you have a doubt about go to the operator.

Message the child your answer, say it is yours, and note it for the closing report. Anything on the stop list goes to the operator, whatever the child recommends.

Collect what is left into **one message**: for each, the question, the options, your recommendation and what is blocked. Keep the other steps moving while you wait. When the operator answers, pass it to the child in their own words.

### 7. Close

When every step is `[x]`, run the plan's own overall verification. Then close the tracker (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan_tracker.py" close --plan <plan> --tracker <tracker> --outcome "<recap>"`). On exit 4, do as it says first. Add the closing entry to the progress log, and give one report:

- each step, with its pull request or release
- what you checked yourself, and what nobody checked
- **every choice taken without asking,** yours and the children's, with the reason
- **every last-round fix you accepted,** with its commits, saying that the operator hasn't read it
- anything left: a child you could not archive, a card nobody clicked, a follow-up

If the run stops early, give the same report and say what stopped it.
