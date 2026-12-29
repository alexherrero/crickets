<!-- mode: reference -->
# Hooks

A **hook** is a script that runs at a fixed point in a session: when it starts, before each tool call, or when a turn ends. crickets uses hooks to stop a session, save your work and catch risky pushes. Installing a plugin installs its hooks, and they run straight from the plugin. There's nothing to set up.

## ⚡ Session hooks

| Hook | Plugin | When it runs | What it does | Hosts |
|---|---|---|---|---|
| `kill-switch` | `developer-safety` | before each tool call | stops the call while `.harness/STOP` exists | both |
| `push-guard` | `developer-safety` | before a shell command | asks you first before a `git push` that deletes a branch or tag, forces, mirrors or prunes | both |
| `commit-on-stop` | `developer-safety` | at the end of each turn | saves uncommitted work to a snapshot under `refs/auto-save/`, without touching your branch | both |
| `coauthor-guard` | `developer-safety` | when a session starts | warns, in one line, if the machine-wide git hook below is broken or out of date; silent otherwise | both |
| `harness-context-session-start` | `development-lifecycle` | when a session starts | points the agent at the project's plan and progress log, so it reads the plan first | both |
| `conflict-merger-session-start` | `obsidian-vault` | when a session starts | lists sync-conflict copies in your vault, such as `note (conflicted copy).md` | both |
| `session-cost-capture` | `tokens` | at the end of each turn | records the session's token cost on this machine | Claude Code |
| `answer-check` | `github-watch` | at the end of each turn, and after a council's answer passes its check | sends an answer that is too long or opens in jargon back once, only in a session that AgentM's watcher gave a prompt | Claude Code |

On Antigravity, each hook runs through a small adapter that translates between the two hosts. [Compatibility](Compatibility) shows which hooks run on each host.

## Git hooks you add yourself

Two `developer-safety` hooks are git hooks. They run on every commit, whichever tool makes it, so you add them yourself.

| Hook | What it does | How to add it |
|---|---|---|
| `coauthor-guard` | removes an AI agent's `Co-Authored-By:` line from every commit message | once per machine, with its `install-global.sh` |
| `commit-msg-gate` | rejects a commit subject that uses an internal code name | copy it into one repo's `.git/hooks/` |

[Developer Safety](Developer-Safety) says more about both.

## Turning a hook off

A hook belongs to its plugin, so uninstalling the plugin removes it. To pause every tool call for a moment, create `.harness/STOP` in the project. Delete it to carry on.

## See also

- [Developer Safety](Developer-Safety): the stop switch, the snapshot and the push check, and when each one stays quiet.
- [Compatibility](Compatibility): which hooks work on each host.
- [Antigravity limitations](Antigravity-Limitations): what Antigravity's hooks could and couldn't do.
