<!-- mode: reference -->
# Antigravity Limitations

Antigravity (`agy`) is missing a few things crickets would use. Each one is listed here with what it changes for you, what crickets does about it, and what would close it. [Compatibility](Compatibility) has the short version per plugin. The [agy CLI plugin docs](https://antigravity.google/docs/cli-plugins) say what the host offers today.

## ⚡ Quick Reference

| # | What's missing | What it affects | What to do | Status |
|---|---|---|---|---|
| 1 | A way for a plugin to schedule itself | `/wiki-watch` | Start it by hand, or from cron | 🟡 worked around |
| 2 | Plugin hooks that can block or add context | the crickets hooks | Nothing: `agy` 1.4 added them | ✅ resolved 2026-10-30 |
| 3 | A way for a plugin to decide when sub-agents start | the crickets agents | Nothing: the agent in charge starts them | 🟡 worked around |
| 4 | Scheduled tasks that survive a restart | anything you schedule inside Antigravity | Use cron or launchd for anything that must run | 🟡 worked around |
| 5 | Per-agent tool lists and models | every crickets agent | Nothing: agents use the session's tools and model | 🟡 worked around |
| 6 | Plugin commands that can share a built-in's name | `/plan` | Type `/development-lifecycle:plan` | 🟡 worked around |
| 7 | Skills longer than 24 KB | `/work` | Nothing: crickets splits the long ones | 🟡 worked around |

## 1. Scheduling

A plugin can't register a scheduled task in Antigravity. Antigravity's triggers are Python code an agent sets up when it's created, and there's no file a plugin could ship instead.

`/wiki-watch` checks your repo once and stops, so something has to run it again and again. On Claude Code that's `/loop` or cron. On Antigravity, start it yourself, or from cron or launchd. The watcher itself works the same on both hosts.

This closes when `agy` lets a plugin ship a scheduled task.

## 2. Hooks (resolved 2026-10-30)

Before `agy` 1.4, Antigravity ran plugin hooks but ignored what they answered. The stop switch couldn't stop anything, and nothing could add context at the start of a session.

`agy` 1.4 reads a `hooks.json` from each plugin and acts on a hook's answer. crickets runs every hook through a small adapter that translates between the two hosts. Two hooks are still Claude Code only: `session-cost-capture` reads Claude Code's own session files, and `answer-check` serves sessions that AgentM's watcher opens in Claude.

## 3. Starting sub-agents

In Antigravity, the agent you're talking to decides when to start a sub-agent. A plugin can ship the sub-agents, but it can't say when to use them.

crickets ships its agents, and Antigravity's agent starts them when it judges it should. This closes when `agy` lets a plugin set that.

## 4. Scheduled tasks don't survive a restart

If Antigravity closes or your machine sleeps while a scheduled task is waiting, the task is cancelled. It doesn't run late when Antigravity comes back.

Use Antigravity's scheduled tasks only for work that can wait while the app stays open. For anything that must run, such as a nightly job, use cron or launchd. This closes when `agy` runs a missed task on its next start.

## 5. Agent tools and models

A crickets agent lists the tools it may use and, sometimes, a Claude model. `agy` wants its own tool names and skips an agent that names a Claude model.

So the Antigravity copy of each agent leaves both out, and the agent uses the session's tools and model. A read-only agent such as `adversarial-reviewer` stays read-only only because its instructions say so. This closes when `agy` publishes its tool names.

## 6. Name clashes

A built-in Antigravity command wins over a plugin skill with the same name. `/plan` starts Antigravity's own planning mode. Type `/development-lifecycle:plan` to run the crickets one. Other names may clash too: `/help` lists the built-ins.

This closes when `agy` keeps plugin skills apart from its own commands, or stops reserving the name.

## 7. Long skills

`agy` reads only the first 24 KB of a skill. `/work` is longer than that. For a long skill, crickets keeps the full text in a `references/` folder, behind a short skill that tells the agent to read it first. This closes when `agy` lifts the limit.

## Related

- [Compatibility](Compatibility): what works on each host, per plugin and per hook.
- [Hooks](Hooks): every hook crickets ships.
- [Run the wiki watcher](Run-The-Wiki-Watcher): how to run the watcher in limitation 1.
