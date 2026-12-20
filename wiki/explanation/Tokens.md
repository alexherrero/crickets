<!-- mode: explanation -->
# Tokens

The Tokens plugin shows what a Claude Code session costs, and helps you spend less. It works only on Claude Code.

## What it gives you

- **`/token-audit`** breaks the current session's cost down: the total, how much came cheaply from the cache and how much was billed in full, the cost by five-hour window, and the cost of each message. Add `--session <id>` for an earlier session, or `--by-phase` to split the cost by step of your workflow.
- **A status-line meter** under the prompt shows how full the context window is and what the session has cost so far, updated after every reply. You turn it on once ([Turn on the status-line meter](Wire-The-Status-Line)).
- **`/handoff`** saves an expensive session's results, then writes a ready-to-paste prompt for each step that's left, so each can start in a fresh, cheaper session.

## Why the numbers can be trusted

Every figure comes from the usage numbers Claude Code records for each message, priced from a fixed table in the plugin. No model guesses at any of it. Where the meter can't work a number out, it leaves that part off rather than show a wrong one.

## Why cost by window, and why the cache matters

Plan limits reset on a rolling five-hour clock, so `/token-audit` adds up cost the same way, and the sums line up with what you're actually charged against.

Most of a long session's cost is what loads at the start of every turn: instructions, tool lists, earlier messages. When that comes from the cache it is cheap; when it's sent fresh it costs full price. The audit and the meter both show that share, so you can see when a session has grown expensive to carry on and it's time to start fresh, which is what `/handoff` is for.

## With AgentM

`/handoff` saves into your AgentM project. Without AgentM, it asks where to save.

## When not to use it

- You use Antigravity only. None of this runs there.
- You don't pay attention to cost, and a meter under the prompt would be clutter.

## See also

- [Turn on the status-line meter](Wire-The-Status-Line): the one-time setup.
- [Tokens](Plugins#tokens) in the plugin list.
- [Why token efficiency](Why-Token-Efficiency): the habits that keep a session cheap.
