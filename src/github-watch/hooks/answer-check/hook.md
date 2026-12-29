---
name: answer-check
description: "Stop and PostToolUse hook that holds an answer to the writing rules. It acts only in a session that AgentM's event watcher gave one of this plugin's prompts. An answer of 300 words or more, or whose first sentence agentm's plain-English check flags, goes back once with what to change. It writes nothing, and lets the answer through when anything goes wrong."
kind: hook
supported_hosts: [claude-code]
version: 0.1.0
---

# answer-check: hold an answer to the writing rules

The prompts in `watch.yaml` are fixed, so none of them can tell a session to check its answer. This hook does it instead.

## When it runs

| Moment | What it looks at |
|---|---|
| `Stop`: the session is about to show its answer | That answer |
| `PostToolUse`: `council.py check` has passed the council's answer | `council-answer.md`, before the `evaluator` grades it |

It acts only when the saved conversation holds a prompt that ends in the writing rules. Once you write to the session yourself, your own conversation isn't checked, and neither is a council you ask for. While a review is still running in the background, it waits.

## What it checks

- **Length.** Under 300 words, the number the writing rules give. When the prompt asked for a draft, what stands under a heading such as "Draft reply" or "Review to post" isn't counted.
- **First sentence.** agentm's `plain_check.py`, the same check it uses on memory cards.

An answer that fails goes back once. After that it is shown however it reads, so the check can't keep an answer from you. The council's answer, sent back once at its own step, isn't sent back again at the end, even with a line or two added. An answer the session writes after it, once it has made the fixes, gets its own look.

**The council reports every true problem,** and many of them can't fit in 300 words. The message then asks for a sentence or two for the worst ones and one short line for each of the others. No true problem is left out to save words.

## What it can't do

- It writes no file and starts nothing but `python3`.
- With no agentm it checks the length only. The watcher can't run then either.
- Antigravity doesn't run it. GitHub events open in Claude.

`CRICKETS_HOOKS=off` turns it off, like every other hook here.
