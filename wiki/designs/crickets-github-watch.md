---
title: github-watch — design
status: launched
kind: design
scope: feature
area: crickets/github-watch
governs: [src/github-watch/]
parent: crickets-hld.md
seeded: 2026-12-29
approved: 2026-12-29
---

# github-watch

## Objective

Have a session ready when something on GitHub needs the operator, with a prompt written once and approved, and an answer in plain words.

## Overview

The work is split in two, and each half stays in its own repository. **AgentM owns the watcher:** `agentmwatch` asks GitHub, remembers what it handled, starts and wakes sessions, and holds the read-only ones to reading. It knows nothing of crickets. **This plugin owns the list:** which six events matter, which prompt each one gets, and the writing rules at the end of every prompt.

| Part | What it is |
|---|---|
| `watch.yaml` | The list, at the top of the installed plugin, where the watcher looks for it |
| `hooks/answer-check/`, `scripts/answer_check.py` | The check on each answer's length and first sentence |
| `scripts/watch_status.py` | One line that says whether the watcher can run here, and why not |

[GitHub Watch](GitHub-Watch) has the six events and how to switch the watcher on.

## Design

### The words are fixed

The prompts and the writing rules are the operator's, approved word for word. `test_github_watch.py` writes them out again and compares. It also gives AgentM's real program saved GitHub answers for each event, with hostile text in them, and compares the finished prompt. So a change to the list or to how the watcher fills it in is caught here.

### Who may wake a session

Event 6 is the only one that wakes a session, and a woken session can change code and push. Only people with access to the repository may wake one. Everyone else's comment gets the read-only prompt. The rule is AgentM's and not this list's, so that no list can loosen it, and AgentM tests it. The list keeps its two prompts as they were.

### What a read-only session may run

AgentM holds these sessions to reading until the operator types a message in one. What follows is about the time before that.

The list names one script, `council.py`. A session chooses a script's arguments, so a script belongs in the list only when no argument can make it change something. No argument of `council.py` names a place to write. It writes beside its own note only, and runs none of the change's code. The watcher also lets a session put `bash` in front of a listed script, so `council.py` exits at once there. `cross-review.sh` must never be listed: an environment variable names the command it runs.

### The answer check is a hook

The prompts can't ask a session to check itself, because their words are fixed. A hook needs no words and no permission from the watcher. It runs outside the session, so it adds nothing to what a read-only session may run, and it writes nothing.

- **It acts only after one of these prompts.** It looks for the writing rules in the saved conversation, in something said to the session and not in a file it read. Once the operator writes, the conversation is theirs.
- **It asks once.** Claude Code saves what a hook said, with the hook's name. The check reads that back, so it keeps no record of its own.
- **The council's answer is checked before it is graded.** The `evaluator` grades `council-answer.md`. A rewrite after that would undo the grade, so the hook also runs when `council.py check` passes. At the end of the turn, that same answer isn't sent back again. An answer written later, such as prompt E's after its fixes, gets its own look.
- **It fails open.** Any error lets the answer through.

### 300 words, and every true problem

The rules ask for under 300 words, and `council.py check` refuses an answer that leaves out a true problem. Both hold by shortening each problem, not by dropping any: the worst get a sentence or two, the others one line each with file, line and fix. If that still runs over, the answer is shown long.

### When AgentM is missing or too old

crickets installs as it always did. The installer ends with the line from `watch_status.py`. Nothing else in crickets needs the watcher.

## Dependencies

- **`development-lifecycle`, `code-review`, `maintenance`** (hard): the prompts call `/developer-workflow --check --council`, `/bugfix` and `/dependabot-fixer`.
- **AgentM 10.36.0** (hard, for watching): `agentmwatch`, its list format and its read-only hook. The limit on who may wake a session needs a release after 10.37.0. With an older one, anyone who can comment can. Giving orders in a read-only session needs a release after 10.39.0. With an older one, it stays read-only for good.
- **AgentM's `plain_check.py`** (soft): without it, only the length is checked.

## Risks

- **Claude Code changes how it saves a conversation.** The check would stop finding its prompts, or its own earlier message, and go quiet or lean on `stop_hook_active`. It can't loop: Claude Code sets that after the first send-back.
- **An answer can pass both checks and still be hard to follow.** They read its length and its first sentence only. The `evaluator` reads the whole of a council's answer.
- **The list grows.** Each event costs sessions, and no daily limit holds them back. A new event has to be worth a session each time.

## References

- AgentM's [event watcher reference](https://github.com/alexherrero/agentm/blob/main/wiki/internals/Event-Watcher.md) and [runner design](https://github.com/alexherrero/agentm/wiki/agentm-runner)
- [Composition](crickets-composition), "The toolbox composes onto agentm": crickets may depend on AgentM, never the other way round
- [Code review](crickets-code-review), for the council

## Amendment log

**2026-12-31 — the operator's first message makes a read-only session theirs (github-watch 0.1.4, task 123, step 14).** A session stayed read-only for as long as it existed, so the operator couldn't tell it to merge what it had just reviewed. AgentM now ends the limit at their first message in the app, for the session and the sub-agents it starts after that. The list and its prompts stay as they were. The answer check was already meant to stop at that message, but the app puts a reminder in front of it, and the check took the two for something Claude Code wrote. *Why the list can't set this:* it would let a list loosen the limit. *Re-audit trigger:* the app changes how it saves a message.

**2026-12-31 — no daily limit on new sessions (github-watch 0.1.3, task 123, step 13).** The list asked for at most 3 a day. The user asked for the limit to go: each event is handled once anyway, so the limit only made real events wait for the next day. *Why not a larger number:* it would delay work in the same way, only less often. *Why an older AgentM still stops at 3:* it uses 3 when a list names no limit. *Re-audit trigger:* a day with more sessions than the user can read, or a seventh event.

**2026-12-30 — only people with access may wake a session (task 123, step 11).** Anyone could wake the session that has a pull request by commenting on it. AgentM's watcher now goes by how GitHub says the person stands to the repository. Here only the saved answers in the tests and the pages changed. *Why not a setting in the list:* a list could then switch it off. *Why `watch_status.py` doesn't ask for the newer AgentM:* the watcher still works with 10.36.0, and the page says what is missing. *Re-audit trigger:* a second event that wakes a session.

**2026-12-29 — first version (github-watch 0.1.0, task 123).** The list, the answer check and the status line. *Why a plugin of its own and not part of `development-lifecycle`:* a list can start sessions by itself, so it should be something you install or remove on its own, and its prompts need three plugins that `development-lifecycle` doesn't. *Why a hook and not a second script in the list:* a script in the list is one more thing a read-only session may run, and only a prompt could tell it to. *Why the watcher's status comes from the installer:* a plugin has no install step of its own that could print it. *Re-audit trigger:* AgentM reads lists from Antigravity, a second list needs the same answer check, or the format moves past 1.
