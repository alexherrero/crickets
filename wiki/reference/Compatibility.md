# Compatibility

What crickets runs on, and what each host and operating system gets.

## Hosts

| | Claude Code | Antigravity (`agy`) |
|---|---|---|
| Every plugin installs | ✅ | ✅ |
| Every command and skill works | ✅ | ⚠️ most; the gaps are in the table below |
| Hooks act on what they see | ✅ | ✅ through a small adapter |
| Install only the plugins you choose | ✅ by name | ❌ the installer installs all of them |
| Checked on every pull request | ✅ | ✅ a real install with `agy` |

crickets is built for `agy` 1.4 and checked with 1.6. Codex and Gemini CLI aren't supported. Antigravity's own CLI, `agy`, took Gemini CLI's place.

## Operating systems

macOS and Linux are fully supported. Windows is **experimental**.

| | macOS | Linux | Windows (experimental) |
|---|---|---|---|
| The one-line installer | ✅ | ✅ | ❌ on Claude Code, install each plugin by name; there's no Windows install for Antigravity yet |
| Hooks on Claude Code | ✅ | ✅ | ✅ they need `bash` on your PATH, such as Git Bash |
| Tests on every pull request | ✅ | ✅ | ✅ |

[Install crickets plugins](Install-Crickets-Plugins) has both ways to install.

## Plugins on Antigravity

Every plugin works fully on Claude Code. On Antigravity:

| Plugin | On Antigravity | What's missing |
|---|---|---|
| `development-lifecycle` | ⚠️ Partial | type `/development-lifecycle:plan`, because a bare `/plan` starts `agy`'s own planning mode; `/coordinate`, `/snooze` and `/snoozes` are Claude Code only and need the desktop app; to wake one open conversation on Antigravity, use its own `/schedule` |
| `developer-safety` | ✅ Supported | — |
| `code-review` | ⚠️ Partial | the reviewers use the session's tools and model |
| `wiki` | ⚠️ Partial | `/recent-wiki-changes` is Claude Code only; `/wiki-watch` runs only when you start it ([scheduling limits](Antigravity-Limitations#1-scheduling)) |
| `tokens` | ❌ Claude Code only | `/token-audit`, `/handoff`, the status-line meter and the cost hook all need Claude Code |
| `maintenance` | ✅ Supported | — |
| `privacy` | ✅ Supported | — |
| `design` | ✅ Supported | — |
| `github-projects` | ✅ Supported | — |
| `github-watch` | ❌ Claude Code only | AgentM's watcher reads lists from Claude Code's plugins, and its GitHub events open in Claude |
| `obsidian-vault` | ✅ Supported | — |
| `conventions` | ✅ Supported | — |
| `diagnostics` | ✅ Supported | — |
| `research` | ✅ Supported | — |

## Hooks on each host

| Hook | Plugin | Claude Code | Antigravity |
|---|---|---|---|
| `kill-switch` | `developer-safety` | ✅ | ✅ |
| `push-guard` | `developer-safety` | ✅ | ✅ |
| `commit-on-stop` | `developer-safety` | ✅ | ✅ |
| `coauthor-guard` | `developer-safety` | ✅ | ✅ |
| `harness-context-session-start` | `development-lifecycle` | ✅ | ✅ |
| `conflict-merger-session-start` | `obsidian-vault` | ✅ | ✅ |
| `session-cost-capture` | `tokens` | ✅ | ❌ |
| `answer-check` | `github-watch` | ✅ | ❌ |

[Hooks](Hooks) says what each one does.

## What else differs on Antigravity

| On Claude Code | On Antigravity |
|---|---|
| `/plan` runs the crickets plan command | type `/development-lifecycle:plan` |
| an agent keeps its own tool list and model | an agent uses the session's tools and model |
| the `commit-no-coauthor` and `worktrees-operator-initiated` conventions aren't loaded | they load as Antigravity rules |

[Antigravity limitations](Antigravity-Limitations) explains each gap and what would close it.

## See also

- [Troubleshooting](Troubleshooting): when something that should work doesn't.
- [Antigravity limitations](Antigravity-Limitations): what Antigravity can't do yet.
- [Hooks](Hooks): every hook crickets ships.
- [Install crickets plugins](Install-Crickets-Plugins): install, update and uninstall.
