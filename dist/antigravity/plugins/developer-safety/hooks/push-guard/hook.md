---
name: push-guard
description: PreToolUse hook that asks before a Bash `git push` that deletes a ref, forces, mirrors or prunes. Covers the cases the settings permission rules cannot express (refspec starts with `:` or `+`, `--force-with-lease`, combined short flags, `git -C`, chains).
kind: hook
supported_hosts: [claude-code, antigravity]
version: 0.1.3
---

# push-guard — ask before a destructive push

A `PreToolUse` hook on `Bash`. It parses every `git push` in the command and, when one is destructive, answers `ask` with a one-line reason; the host then prompts the operator. Everything else gets no decision (exit 0, no output), so the normal permission flow runs unchanged.

## Why it exists

Permission rules match command prefixes, so they cannot say "a refspec that starts with `:`". The rule `Bash(git push origin :*)` matches every `git push origin …`, and the force rules miss `--force-with-lease`, `git push origin --force`, `+branch` and `-d`. The hook reads the push the way git does.

## What it asks about

| Hazard | Matches |
|---|---|
| Deletion | a refspec starting with `:`; `--delete`; `-d` (also in `-df`) |
| Bare force | `--force`; `-f` (also in `-fu`, `-uf`); a refspec starting with `+` |
| Lease force to a protected target | `--force-with-lease[=…]` or `--force-if-includes` to `main`, `master`, `stable`, `rc`, `release*`, `refs/heads/<those>`, or a tag. With no refspec it resolves the current branch with `git -C <cwd> rev-parse --abbrev-ref HEAD` (3 s timeout); unresolvable means ask |
| Mirror or prune | `--mirror`, `--prune` |
| Parse failure | a command that will not parse (bad quoting) and contains `git` and `push`; so does a `$(…)` or backtick pair inside a here-doc |
| Too deep | a `git push` of any kind inside more than six shells, `eval`s or `env -S`, one in another |

Long options match by unique prefix, as git does (`--forc`, `--del`).

## What it lets through

Plain pushes, `-u` / `--set-upstream`, `HEAD:<branch>` (including `HEAD:main`, which the operator's settings allow for release commits), `--tags`, a `--force-with-lease` push to any other branch (force-pushing your own un-shared branch is recoverable), non-push git commands, non-Bash tools, malformed stdin, and text that only mentions `git push` inside an argument (`echo "git push origin :x"`, `git log --grep push`, `gh pr create --body "…"`).

## What it reads

Separators `&&`, `||`, `;`, `|`, `&` and newlines; `git -C <path>` and `git -c k=v`; `VAR=1` and `env` prefixes; `sudo`, `command`, `time` and similar wrappers; `bash -c '…'`, also with options after the `-c` (`bash -c -- '…'`, `bash -co errexit '…'`); `env -S '…'`, split the way `env` splits it; `eval`, `$(…)` and backticks. Comments are skipped. So are here-doc bodies, except the `$(…)` and backticks in one whose end word is unquoted, because the shell runs those. Quotes and a lone backtick in such a body are plain text. A here-string (`<<< "text"`) is one word, read as a script when a shell gets it, and the lines after it are read.

## Limits

- It is a text parse, not an interpreter: a push built at run time (`$cmd`, `git $verb`, an alias such as `git -c alias.p=push p`, `find -exec`) is not seen.
- A command with no `push` in it exits at once, so a verb spelled `pu""sh` is not seen.
- It asks; it never denies, except on Antigravity when it runs out of time (see Hosts). `kill-switch` is the hook that blocks.

## Hosts

- **Claude Code:** `permissionDecision: "ask"` prompts the operator. Per the permissions docs, a hook `ask` still prompts in auto mode; the docs do not say outright whether it prompts under `bypassPermissions`, so check it once after installing (see below). In a headless `-p` run an `ask` with nobody to answer is a denial and the reason goes back to Claude.
- **Antigravity:** registered through the same fragment; the hook adapter passes `ask` through to the host. If the hook hasn't answered a second before its 10-second limit, the adapter refuses the call and says why; Antigravity would otherwise let it through unchecked. This covers every shell command, since the hook never got to read it. Trying again is safe.

## Verify after installing

In a throwaway repo with a throwaway remote (never a real one), run `git push origin :scratch-branch` through Claude Code in your usual permission mode. A prompt naming the hazard means the hook works; no prompt means the mode ignores hook asks and the settings rule should stay.

## Output

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": "push-guard: deletes a remote ref (:x)"}}
```

## Retiring the settings rules

Once the plugin is installed and the check above passes, delete `Bash(git push origin :*)` from `~/.claude/settings.json`. It is the rule that matched every push to origin.
