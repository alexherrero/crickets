# How to run the wiki watcher

> [!NOTE]
> **Goal:** Keep a repo's wiki in step with its code: the watcher looks for changes worth documenting and has the agent write the wiki update, as a pull request by default.
> **Prereqs:** the Wiki plugin ([Install crickets](Install-Crickets-Plugins)); AgentM with a vault, which keeps the watcher's place between runs; `git`, and `gh` signed in for pull requests.

Each run of `/wiki-watch` checks once and stops. It remembers where it got to, and it waits 15 minutes between runs, so running it again and again on a schedule never misses a change or writes one twice. [Wiki watch config](Wiki-Watch-Config) has every setting.

## Steps

1. **Turn it on for this machine.** In `~/.claude/.agentm-config.json`, set `{"wiki_watch": {"enabled": true}}`.

2. **Turn it on for the repo.** Create `.harness/wiki-watch.json` in the repo. The file being there is what turns it on. Set `watch_sources`, the paths to watch, and `dispatch_mode`: `"pr"` to get a pull request, or `"direct"` to commit to the branch you have checked out and push it.

3. **Register the repo with AgentM,** so the watcher knows which wiki to write:

   ```bash
   python3 ~/.local/share/agentm/current/scripts/repo_registry.py register <name> --root /path/to/repo --wiki /path/to/repo/wiki
   ```

   Leave out `--wiki` if the wiki is the repo's own `wiki/` folder.

4. **Run it once.** In a session in the repo, run `/wiki-watch`, or `/wiki-watch --repo <name>` from anywhere. It looks at what changed since its last run, picks what's worth documenting (docs always, code sometimes, tests and CI never), has the agent write the update, and prints a short report.

5. **Review what it wrote.**
   - **`pr`:** it opens a pull request. Read it and merge it.
   - **`direct`:** it commits to the branch you have checked out and pushes it. Read the commit.

6. **Run it on a schedule.** On Claude Code, `/loop /wiki-watch` keeps it going in a session. For a schedule without a session, use cron:

   ```bash
   */30 * * * * cd /path/to/repo && claude -p "/wiki-watch"
   ```

   Antigravity can't schedule a plugin, so there run `/wiki-watch` yourself, or from cron ([Antigravity limitations](Antigravity-Limitations)).

## Troubleshooting

- **It did nothing.** That's usually right: it only runs where both switches are on, and it waits 15 minutes between runs. Check both, then that `gh` is signed in.
- **It skipped with "no desk".** It found no AgentM vault to keep its place in. Set one up with AgentM, then run it again.

## Related

- [Wiki watch config](Wiki-Watch-Config): every setting, and what's watched.
- [Update a wiki page](Update-A-Wiki-Page): the same writer, when you ask for a page.
- [Antigravity limitations](Antigravity-Limitations): why there's no schedule on Antigravity.
