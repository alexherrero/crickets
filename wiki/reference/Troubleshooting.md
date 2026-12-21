<!-- mode: reference -->
# Troubleshooting

Find what you're seeing, then follow the steps.

## ⚡ Quick Reference

| What you see | Start at |
|---|---|
| A plugin isn't loading, or a command is missing | [A plugin isn't loading](#a-plugin-isnt-loading-or-a-command-is-missing) |
| A plugin shows `✘ failed to load` after an update | [Failed to load after an update](#failed-to-load-after-an-update) |
| A hook didn't fire | [A hook didn't fire](#a-hook-didnt-fire) |
| A crickets agent has none of its tools | [An agent has none of its tools](#an-agent-has-none-of-its-tools) |
| The wiki watcher did nothing | [The watcher did nothing](#the-wiki-watcher-did-nothing) |

## A plugin isn't loading, or a command is missing

1. Check the plugin is installed: `claude plugin list` on Claude Code, `agy plugin list` on Antigravity.
2. Run `crickets-update --check`. It prints one line per host and exits 1 if a plugin is missing or out of date on either.
3. Run `crickets-update` to bring both hosts to the current release. If you installed one plugin by name, run `claude plugin update <plugin>@crickets` instead.
4. Still missing on one host only? Some commands are Claude Code only. [Compatibility](Compatibility) lists them per plugin.

## Failed to load after an update

`✘ failed to load` after an update usually means a plugin was renamed. Claude Code 2.1.193 and later follow the rename for you. On an older Claude Code, uninstall the old name and install the new one:

```bash
claude plugin uninstall <old>@crickets
```

```bash
claude plugin install <new>@crickets
```

[Plugins](Plugins) lists every current name.

## A hook didn't fire

- **On Claude Code:** check the plugin shows in `claude plugin list`, then run `crickets-update`. An old install runs old hooks.
- **On Antigravity:** check [Compatibility](Compatibility). Two hooks are Claude Code only.
- **The stop switch or the auto-save snapshot:** [Developer Safety](Developer-Safety) says when each one acts and when it stays quiet on purpose.

## An agent has none of its tools

You start a crickets agent, such as `development-lifecycle:explorer`, and it reports none of the tools it lists. It sees only the connectors attached to your session, such as Slack or Jira. A built-in agent like `Explore` or `general-purpose` works in the same session.

This is a Claude Code issue, and the agent files are fine. It has been seen in sessions with many connectors attached, and Claude Code's tracker has open reports of plugin agents not getting their tools (anthropics/claude-code issues 13605 and 30280).

Until it's fixed, use the built-in `Explore` or `general-purpose` agent in that session instead of a crickets agent.

## The wiki watcher did nothing

That's usually right. The watcher only runs where you've turned it on, and it waits a while between runs. Check, in order: it's turned on for this machine, it's turned on for this repo, `gh` is installed and signed in, and the wait since the last run has passed. [Wiki watch config](Wiki-Watch-Config) has the settings, and [Run the wiki watcher](Run-The-Wiki-Watcher) walks through it.

## Related

- [Compatibility](Compatibility): what's meant to work on each host.
- [Antigravity limitations](Antigravity-Limitations): what Antigravity can't do yet, and what to do instead.
- [Install crickets plugins](Install-Crickets-Plugins): install, update, go back to an earlier release, and uninstall.
