---
name: kill-switch
description: Operator emergency halt for long-running agent sessions. Fires on PreToolUse (matcher `.*`); if `.harness/STOP` exists in the project root, blocks the tool call with a stderr message. Touch the file to halt, remove it to resume.
kind: hook
supported_hosts: [claude-code, antigravity]
version: 0.1.2
---

# kill-switch — operator emergency halt

A PreToolUse hook that gives you precise control over a long-running agent session: touch a file to halt all tool execution, remove it to resume. No session restart needed.

## How it works

- **Trigger:** Claude Code's `PreToolUse` event with matcher `.*` (every tool call).
- **Check:** does `<project-root>/.harness/STOP` exist?
- **If yes:** print a halt message to stderr and exit with code 2. Claude Code surfaces the stderr to the agent and blocks the tool call.
- **If no:** exit 0 (no-op). The tool call proceeds normally.

The hook runs in the project root (the directory Claude Code was invoked from), so `.harness/STOP` is checked there.

## Operator usage

**To halt all tool execution:**

```bash
touch .harness/STOP
```

The next tool call sees the halt message and refuses to proceed. The agent learns the session is halted; further tool calls will keep failing until the file is removed.

**To resume:**

```bash
rm .harness/STOP
```

The next tool call proceeds normally.

**When to reach for it:**

- The agent is in a runaway iteration loop and you want to stop it without closing the session.
- The agent is about to do something destructive and you want to halt mid-thought.
- You need to take over manually for a step without ending the session.

## File location (v0.7.0)

Per-repo only: `<project-root>/.harness/STOP`. Device-scope (`~/.harness/STOP` halting all sessions globally) is deferred to a future `dev-machine-setup` plan.

## Failure modes

- **Hook script missing or not executable:** Claude Code logs the hook-call error but does not block the tool call. The agent proceeds normally. Re-run `bash crickets/install.sh --update <project>` to restore.
- **`.claude/settings.json` malformed:** Claude Code refuses to load any hooks. Validate JSON with `python3 -m json.tool .claude/settings.json`.
- **`.harness/STOP` is a directory or symlink:** `[[ -f ... ]]` only matches regular files. A directory or symlink at that path causes the hook to behave as if STOP is absent. Don't create non-file entries at `.harness/STOP`.
- **The hook runs out of time (5 seconds):** on Antigravity the call is refused with a reason, because the adapter answers a second before the limit. A very busy machine can refuse a good call this way; try it again.

## Host support — effective on both hosts

`kill-switch` is **fully effective on Claude Code**: the `PreToolUse` hook returns exit 2, which Claude honors by **blocking** the tool call.

It is **effective on Antigravity** too. `agy` 1.4 runs plugin hooks from the plugin's `hooks.json`, and the generated adapter turns exit 2 into `agy`'s deny, with the script's message as the reason. Watched inside `agy` 1.4.11 on 2026-10-30: the call is blocked while `.harness/STOP` exists and runs once it's gone. See [Compatibility](https://github.com/alexherrero/crickets/wiki/Compatibility).

## See also

- [`commit-on-stop`](../commit-on-stop/hook.md) — companion safety-branch hook.
- [How to use the base hooks](../../wiki/how-to/Use-The-Base-Hooks.md) — practical scenarios for all three.
- [developer-safety design — base operator hooks rationale](https://github.com/alexherrero/crickets/wiki/crickets-developer-safety) — design rationale.
