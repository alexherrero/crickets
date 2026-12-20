# How to turn on the status-line meter

> [!NOTE]
> **Goal:** Show the Tokens plugin's meter under the prompt in Claude Code: how full the context window is, and what the session has cost so far.
> **Prereqs:** Claude Code with the Tokens plugin installed ([Install crickets](Install-Crickets-Plugins)), and `python3`.

Claude Code runs one command for its status line, named in your settings, so installing a plugin can't turn the meter on for you. You do it once: save a small script that finds the meter, then name that script in your settings. The script always runs the newest installed copy, so updates don't break it.

## Steps

1. **Save the script** as `~/.claude/crickets-status-line.sh`:

   ```bash
   #!/bin/bash
   # Run crickets' status-line meter from the newest installed Tokens plugin.
   dir=$(ls -d "$HOME"/.claude/plugins/cache/crickets/tokens/*/ 2>/dev/null | sort -V | tail -1)
   [ -n "$dir" ] && exec python3 "${dir}scripts/status_line_meter.py"
   ```

   Then make it runnable:

   ```bash
   chmod +x ~/.claude/crickets-status-line.sh
   ```

2. **Name it in your settings.** Add this to `~/.claude/settings.json` for every project, or to a project's `.claude/settings.json` for that project only:

   ```json
   {
     "statusLine": {
       "type": "command",
       "command": "~/.claude/crickets-status-line.sh"
     }
   }
   ```

   Only one status line can be set. If you already have one, this replaces it.

3. **Send a message.** The meter appears under the prompt after Claude's next reply.

4. **Optional: show spending against a budget.** Set `CRICKETS_BUDGET_5H` and `CRICKETS_BUDGET_WEEKLY` to a dollar amount in your shell before you start Claude Code. The meter then shows what you've spent in the last five hours and the last week against each one.

## Verify

The meter shows `▌42%`, how full the context window is. Once Claude has replied, it adds `⌊18%⌋`, the share of the session's cost spent on what loads at the start of every turn, and `$0.14`, the session's cost so far.

If nothing appears, run the script by hand:

```bash
echo '{"context_window": {"used_percentage": 42}}' | ~/.claude/crickets-status-line.sh
```

It should print `▌42%`. If it prints nothing, the Tokens plugin isn't installed: `claude plugin list` shows what is. If it prints the meter but Claude Code doesn't, check that `settings.json` is valid JSON.

## See also

- [Tokens](Plugins#tokens): the plugin, with `/token-audit` and `/handoff`.
- [Compatibility](Compatibility): the meter is Claude Code only.
