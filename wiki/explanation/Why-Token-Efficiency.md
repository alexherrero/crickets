# Why token efficiency

Crickets is built so you can code with an agent all day on a smaller Claude plan. On a small plan, tokens run out before the day does, so every session either keeps its costs down or uses the day up early. Development Lifecycle bakes a few cheap habits in, so you don't have to remember them, and each one saves tokens on every turn of every session.

## The habits

- **The right model for each step.** Each command opens with the model it recommends. `/plan`, `/spec` and `/design` recommend Opus, because a wrong call there costs the most later. `/work` and `/bugfix` recommend `opusplan`, where Opus plans and Sonnet does the long stretch of work. `/developer-workflow` and `/creative-workflow` recommend Sonnet for the making. Switch any time with `/model`.
- **Quiet between steps.** The `terse` output style keeps the agent from narrating between tool calls, which costs tokens and tells you little. The report at the end of a task stays in full. It's off until you pick it as your output style in Claude Code's settings.
- **Small edits, not whole files.** A rule has the agent change a file with `Edit`, which sends only the changed lines, instead of `Write`, which sends the whole file again. Output costs about five times as much as input, so this adds up.
- **Clear, don't compact, between phases.** Your plan and progress are saved on disk, so a fresh session can pick up from them. `/clear` starts fresh. `/compact` writes a summary of the old conversation, which costs tokens to make and again on every later turn.

## Why habits and not switches

A plugin can only suggest these. It can't switch your model or clear your session for you.

That's on purpose. The recommended model is a default you can override, and the rule and the output style shape what the agent does without taking anything out of your hands. You stay in charge of the session, and a habit costs nothing on the days it doesn't apply.

## See also

- [Tokens](Tokens): see what a session costs, and hand the rest of the work to a fresh one.
- [Why phase-gating](Why-Phase-Gating): why plans are kept on disk, which is what makes clearing safe.
- [Development Lifecycle](Development-Lifecycle): the commands.
