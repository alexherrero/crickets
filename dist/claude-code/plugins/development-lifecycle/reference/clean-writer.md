# The clean writer

This is the main session's side of `--clean-writer`. A clean writer is a `writer` agent that hasn't seen your conversation. It writes from a short brief. You judge what the reviewers find.

## When it applies

- **Medium and large tasks.** A small task is written in the main session, even with the flag. `loop_record.py init --clean-writer` records that for you.
- **All the writing:** the Make step and every later fix. That means failed checks, real findings in every pass, the voice pass's accepted edits, and what the done-check faults.
- **Not `--check`.** It never writes, so it ignores the flag. Say so in one line.

## The brief

Save it as `brief.md` in the task's scratch folder, so a new writer can get the same one. It has five parts:

1. **The spec:** its path. For a plan step, also the step's What and Verification. For create work, also the reference folder and likeness list the spec names.
2. **The approach**, as the direction check left it. In `per-plan` review there is no direction check: still write the approach, and say in the brief that nobody checked it.
3. **The files the writer may change.**
4. **The repo's rules.**
5. **The checks to run.**

Leave out the conversation, your opinions, your reasons and your guesses.

## Starting it

1. Note `HEAD` (`git rev-parse HEAD`). Note it again each time before you resume a writer or start a new one, because your own commits move it.
2. Start one `writer` with the brief, word for word. In Claude Code, use the Agent tool with `development-lifecycle:writer`, on Sonnet unless you're told otherwise. In Antigravity, use `invoke_subagent`; it keeps the session's model. Note the `conversationId` it gives.
3. Record it: `loop_record.py wrote --record <record> --by writer --model <model>`. For a step with profile `both`, the two loops share one record, so the second loop's writer needs a reason: `loop_record.py wrote --record <record> --by writer --model <model> --reason "the second loop's writer"`.

If the app can't start a writer, you write. Record why with `loop_record.py wrote --record <record> --by main-session --reason "<why>"`. The done-report then says so.

## While it works

- **One writer at a time.** Start another only when the old one has stopped. If it may still be running, stop it first. For a step with profile `both`, the second loop's writer never works while the first one does.
- **Change none of the task's files until the loop ends.** The scratch folder and the loop record are still yours.

## Each time it hands back

1. **Compare `HEAD`** with what you noted before this turn. If it moved, the writer committed: say so in your report.
2. **A question** is a hand-back whose first line starts with `QUESTION:`. Answer it from the spec, the plan or the code, and resume the same writer. When none of them settles it, it's the operator's to answer: stop, as you do for an open question that blocks.
3. **Run the free checks yourself.** The evidence in the record is what you saw. You make the commits.

## Fixes

Resume the same writer. In Claude Code, use `SendMessage` to its name or ID. In Antigravity, use `send_message` to its `conversationId`; it keeps what it knew.

Send it only the findings you sorted `real`, each with its cited line, or the full output of a failed check. Don't tell it about misreads, tradeoffs or noise. If it thinks a finding is wrong, it hands back a `QUESTION:`. You still record each finding's disposition yourself.

## When it can't be resumed

Make sure the old writer has stopped. Start a new one with the saved brief, the current change (the diff and any new files) and those findings. Record it with `loop_record.py wrote --record <record> --by writer --model <model> --reason "<why the first couldn't be resumed>"`. The done-report then says so.

If no new writer can start, you take over: `loop_record.py wrote --record <record> --by main-session --reason "<why>"`.
