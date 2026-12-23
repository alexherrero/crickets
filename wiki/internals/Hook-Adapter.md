<!-- mode: reference -->
# Hook adapter and authoring

How crickets hooks are wired on each host, and how to write one that works on both. The user page is [Hooks](Hooks).

## Events and effects

- **Events.** A hook registers on one host event: `SessionStart`, `PreToolUse`, `UserPromptSubmit` or `Stop`. The host fires every hook registered on that event.
- **Effect.** A `PreToolUse` hook can block the call (exit 2, as `kill-switch` does) or answer `ask` (as `push-guard` does). A `UserPromptSubmit` hook can add context by printing `{"additionalContext": "<text>"}`; none ships today. A `Stop` hook runs for its side effect, and a `SessionStart` hook adds context.
- **Ordering.** Hooks that share an event run in the order the plugin's `hooks.json` lists them.
- **Declaration.** Each plugin declares its hooks in one `hooks.json`: `<plugin>/hooks/hooks.json` on Claude Code, `<plugin>/hooks.json` on Antigravity.

## Antigravity

- **Per-host effectiveness.** Both hosts honour a block and an inject, in different words. On Antigravity each hook is registered as `python3 ./hooks/_agy_hook_adapter.py <Event> --limit <seconds> <the original command>`. The adapter rebuilds Claude's stdin payload from `agy`'s, runs the script from the workspace root the way Claude Code does, and turns the result into `agy`'s JSON. See [Compatibility](Compatibility) for which hooks were watched running.
- **The adapter's translation.**

  | Claude hook event | `agy` event | A hook that exits 2 | A hook that prints text or `additionalContext` |
  |---|---|---|---|
  | `PreToolUse` | `PreToolUse` | `{"decision": "deny", "reason": <stderr>}` | — |
  | `PostToolUse` | `PostToolUse`, then `PreInvocation` | its output reaches the next model call | its output reaches the next model call |
  | `SessionStart` | `SessionStart` | ignored | a system message that stays in the conversation |
  | `UserPromptSubmit` | `PreInvocation`, once per user message | stops the turn and shows the user the message | a one-turn message |
  | `Stop` | `Stop` | keeps the agent going (`"decision": "continue"`) | — |

  `agy` rejects any answer but `{}` from a `PostToolUse` hook, so the adapter queues the text per conversation and a second handler (`_agy_hook_adapter.py PostToolUseFeedback`, which the emitter adds on `PreInvocation`) hands it over once. Each message keeps its last 8,000 characters.

  With nothing to say, a `PreToolUse` hook prints nothing (`agy` reads `{}` there as a deny); every other event answers `{}`. If the adapter itself breaks, it answers the same "nothing to say" and exits 0, so a broken hook never stalls the agent. That also means a broken guard fails open, so the adapter's tests are what keep `kill-switch` honest.
- **Running out of time.** `agy` stops a hook at the `timeout` in `hooks.json`, and lets the call through when that hook was a `PreToolUse` guard. The emitter passes the same number as `--limit`, and the adapter stops the script, with everything it started, one second earlier. `kill-switch` and `push-guard` are also registered with `--refuse-on-timeout <name>`, so the adapter answers with a deny and a reason. Any other hook has "nothing to say". To make a new guard refuse too, add its name to `_REFUSE_ON_TIMEOUT` in `scripts/emit_antigravity.py`.
- **Matchers.** `agy` names tools differently (`run_command`, `view_file`). The adapter hands the script Claude's names (`Bash`, `Read`) and the emitter rewrites a hook's matcher to match.
## Writing a hook

- **Authoring a portable hook.** The two hosts invoke hooks differently — Claude Code runs them at the project root (and sets `$CLAUDE_PROJECT_DIR`); Antigravity runs them in the *plugin* dir and passes the workspace only as stdin JSON (`{"workspacePaths":["<root>"]}`). A portable hook reads stdin, parses it with a real JSON parser (top-level keys only — a `sed`/regex parser mismatches nested payloads), resolves the root as `workspacePaths[0]` → stdin `cwd` → `$CLAUDE_PROJECT_DIR` → `cwd`, then `cd`s in before any relative logic. The shipped `developer-safety` hooks do this (`scripts/test_developer_hooks_workspace.py` for the `.sh` twins, `scripts/test_developer_hooks_workspace_ps1.py` for the `.ps1` twins).
- **On-disk layout.** Each hook lives in its own `hooks/<name>/` dir in the plugin: the script as both `<name>.sh` (POSIX) and `<name>.ps1` (PowerShell), its `hook.md` spec, and `settings-fragment-{bash,pwsh}.json` (the event registration merged into the host config). The host runs the script from `${CLAUDE_PLUGIN_ROOT}/hooks/<name>/…` per the manifest. ([Per-host paths](Per-Host-Paths) carries the manifest location per host.)

## Related

- [Hooks](Hooks): the hooks crickets ships.
- [How crickets targets each host](Host-Support): which hooks were watched working on Antigravity.
- [Per-host paths](Per-Host-Paths): where each host keeps the manifest.
- [Modify a plugin](Modify-A-Plugin): edit a hook and try it.
