<!-- mode: reference -->
# How crickets targets each host

The build and test detail behind [Compatibility](Compatibility), for people who change crickets.

## Emitting per host

Every customization declares `supported_hosts:` in its manifest, and the generator emits each plugin only for the hosts it supports. Destination paths per kind: [Per-Host Paths](Per-Host-Paths).

## How each host is checked

- **Claude Code:** the full gate battery runs on Linux, macOS and Windows (PowerShell 7+) on every pull request; a plain push to `main` only runs a light syntax check ([CI gates](CI-Gates)).
- **Antigravity:** CI installs into a scratch HOME with the real `agy` and checks what it loads, including `agy plugin validate`.

## Hook effectiveness

`agy` 1.4 runs plugin hooks from a `hooks.json` at the plugin root, and it speaks JSON: a hook answers with one JSON object on stdout (`{"decision": "deny"}` for a tool call, `{"injectSteps": [...]}` to add context). crickets hooks are written for Claude Code, which reads exit codes and plain stdout. So every hook on Antigravity runs through `hooks/_agy_hook_adapter.py`, which runs the original script unchanged and translates its answer. [Hook adapter and authoring](Hook-Adapter) has the translation table.

| Hook | Plugin | Claude Code | Antigravity | How it runs there |
|---|---|---|---|---|
| `kill-switch` | `developer-safety` | ✅ effective | ✅ effective | exit code 2 becomes `agy`'s deny, with the script's message as the reason |
| `push-guard` | `developer-safety` | ✅ effective | ✅ effective | its `ask` answer passes through as `agy`'s ask, with the reason |
| `commit-on-stop` | `developer-safety` | ✅ effective | ✅ effective | a side effect on `Stop`, no answer needed |
| `coauthor-guard` | `developer-safety` | ✅ effective | ✅ effective | `SessionStart`; its warning reaches the model as a system message |
| `harness-context-session-start` | `development-lifecycle` | ✅ effective | ✅ effective | `SessionStart`; the `.harness/` paths reach the model |
| `conflict-merger-session-start` | `obsidian-vault` | ✅ effective | ✅ effective | `SessionStart` |
| `session-cost-capture` | `tokens` | ✅ effective | ❌ Claude-only | reads `~/.claude/projects` transcripts; removed from Antigravity |
| `evidence-tracker` | `code-review` | ✅ effective | ❌ Claude-only | built around Claude's tool payloads; not ported |

Watched running inside `agy` 1.4.11 on 2026-10-30: `kill-switch` (blocks with its message when `.harness/STOP` exists, lets the call through when it doesn't) and `harness-context-session-start` (the `PLAN.md` path reaches the model). The other four are wired the same way and covered by the adapter's tests, but nobody has watched them run inside `agy` yet.

**A trap worth knowing:** `agy` reads a bare `{}` from a `PreToolUse` hook as a deny. A tool hook with nothing to say must print nothing at all. The adapter does this, and a test pins it.


## What differs on Antigravity

| On Claude Code | On Antigravity | Why |
|---|---|---|
| a command is `commands/<name>.md` | a command is a skill, `skills/<name>/SKILL.md` | `agy` plugins load no `commands/` folder |
| `/plan` runs the crickets command | `/plan` is `agy`'s own planning mode; the crickets one is `/development-lifecycle:plan` | `agy`'s built-in command wins a name clash |
| an agent lists its `tools:` and `model:` | the agent uses the session's tools and model | `agy` wants its own tool names and skips an agent with a Claude model tier |
| a rule just has a description | a rule has a `trigger:` (`always_on` for snippets, `model_decision` for rules) | `agy` never applies a rule without one |
| a skill can be any length | a skill body over about 24 KB is split: a short `SKILL.md` points at `references/` | `agy` loads only the first 24 KB |

## Snippet emission

The `snippet` kind is an instruction fragment. The generator emits it **as an Antigravity `rules/` file** (`<plugin>/rules/<name>.md`) and **drops it on Claude Code**, which has no instruction-file primitive to land it in. So `developer-safety`'s `commit-no-coauthor` and `worktrees-operator-initiated` conventions ship as Antigravity rules with no Claude Code form. See [Per-Host Paths](Per-Host-Paths).

## Related

- [Compatibility](Compatibility): the user page.
- [Hook adapter and authoring](Hook-Adapter): the adapter's translation table and how to write a portable hook.
- [Antigravity limitations](Antigravity-Limitations): the gaps, and how to record one ([Maintainer troubleshooting](Maintainer-Troubleshooting)).
