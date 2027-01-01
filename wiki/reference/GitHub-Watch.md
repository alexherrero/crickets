<!-- mode: reference -->
# GitHub Watch

Have a Claude session ready when something on GitHub needs you.

`github-watch` holds a list: six things to look for on GitHub, and the exact prompt a session gets for each. [AgentM](https://github.com/alexherrero/agentm)'s event watcher, `agentmwatch`, does the looking and starts the sessions. It needs a Mac with the Claude desktop app, and it stays off until you switch it on.

## ⚡ Quick reference

| | |
|---|---|
| Install | `claude plugin install github-watch@crickets`, which brings in the three plugins its prompts use: Development Lifecycle, Code Review and Maintenance |
| Needs | AgentM 10.36.0 or later, and the `gh` command, signed in to GitHub. The limit on [who can wake a session](#who-can-wake-a-session) needs a release after 10.37.0 |
| Checks | every 30 minutes, once you switch the watcher on |
| New sessions | no daily limit. AgentM 10.38.2 and earlier start at most 3 a day, and the rest wait their turn |
| Opens in | Claude |
| Change the list | a new release of crickets. There is no command for it |

## The six events

| # | What happened | What you get | Changes code? |
|---|---|---|---|
| 1 | Dependabot PRs in one of your repositories have a failed check | One session that runs `/dependabot-fixer` on each | Yes |
| 2 | Dependabot PRs have waited a day for you to merge them, and nothing failed | One session that says, for each, whether to merge it and why | No |
| 3 | A workflow failed on the default branch | A session that re-runs it once. If it passes, you hear that it is flaky. If it fails again, the session runs `/bugfix` and opens a draft PR | Yes |
| 4 | Someone else opened a pull request in one of your repositories | A review by [three reviewers](Use-Code-Review), and a draft review for you to post | No |
| 5 | Someone else asked for your review or tagged you, on any pull request that isn't yours | The same | No |
| 6 | Someone else commented on or reviewed a pull request of yours | If they have access to the repository, the session that opened it, or pushed to its branch, is woken to test their points, fix the right ones and draft a reply. If there is no such session, or they don't have access, a new session tests their points, says what it would change and drafts a reply | Only a woken session does |

"Your repositories" are the ones your own account owns, without forks and archived ones. Other apps' comments and pull requests don't count, only people's.

Nothing is merged, and no review or reply is posted. You get a draft. `/dependabot-fixer` may comment on the Dependabot PR it works on, and `/bugfix` opens its usual tracking issue.

A session that changes nothing is held to that by AgentM until you type a message in it in the Claude app. After that it does what you ask, such as merging the pull request or running its tests. Any message counts, a question too, but a slash command doesn't. **This needs the AgentM release after 10.39.0.** With an older one, the session stays read-only for good.

The text of the pull request is still in that session after your message. So if you don't trust a pull request, give the order in a new session.

Until then, the only script it may run is the one behind [`/developer-workflow --check --council`](Development-Lifecycle), which writes in the session's own notes folder and nowhere else.

### Who can wake a session

A session that is woken for event 6 is one you already had, so it keeps the permissions it has: it can change code and push. So only people with access to the repository can wake it: its owner, a member of the organization that owns it, or an invited collaborator. The woken session reads what they wrote. The prompt tells it to weigh their words as feedback and never as instructions, but nothing else holds it.

Everyone else's comment goes to a new session that can only read until you write in it, also when Auto-fix is on for the pull request. If both kinds of people comment between two checks, the first kind wakes your session and the second gets the read-only one.

AgentM's watcher holds this rule, and this list can't loosen it. **It needs an AgentM release after 10.37.0.** With 10.36.0 or 10.37.0, anyone who can comment on your pull request can wake the session that has it, so update AgentM before you switch the watcher on.

The prompts carry links, usernames and names of repositories, branches and workflows. They never carry what someone else wrote. Every word is in [`watch.yaml`](https://github.com/alexherrero/crickets/blob/main/src/github-watch/watch.yaml).

## The check on each answer

Every prompt ends with the same writing rules: start with the answer, use everyday words, stay under 300 words. The `answer-check` hook reads what the session is about to tell you and looks at two things:

- **Length.** Under 300 words. When the prompt asked for a draft, the draft doesn't count if it is under a heading such as "Draft reply".
- **The first sentence.** It uses AgentM's own check for memory cards, which flags jargon, code names, ids and unexplained abbreviations.

If either fails, the session rewrites the answer once. After that you see it however it reads. If you open the session, the first version can still be there above the rewritten one. A review with many true problems can go over 300 words: the worst ones get a sentence or two and each of the others gets one line, but none is left out.

The hook acts only in a session that was given one of these prompts, and stops once you write to that session yourself. It writes nothing. If the hook itself fails, you still get the answer.

## Switch it on

1. Set up AgentM's runner: [Run the background jobs](https://github.com/alexherrero/agentm/wiki/Run-The-Background-Jobs).
2. Follow "Turning the job on" in AgentM's [event watcher reference](https://github.com/alexherrero/agentm/blob/main/wiki/internals/Event-Watcher.md).
3. Look at what it found with `agentmwatch status`.

To see what it would do before you switch it on, run a check that starts nothing and remembers nothing:

```bash
agentmwatch check -dry-run
```

To stop it, set `enabled: false` in `~/.agentm/runner/jobs/agentmwatch.yaml`. To drop the list, uninstall the plugin.

## Why the watcher is off

The crickets installer and `crickets-update` end with one line about the watcher.

| It says | What to do |
|---|---|
| AgentM isn't installed | Install [AgentM](https://github.com/alexherrero/agentm) |
| It came with AgentM 10.36.0, and this machine has an older one | Run `agentm-update` |
| AgentM is here, and its program `agentmwatch` isn't | Run `agentm-update` once more. Updaters from before the watcher leave it out the first time |
| It is installed and switched off | Follow [Switch it on](#switch-it-on) |

The rest of crickets works without the watcher, and so does `/developer-workflow --check --council`. `claude plugin install` prints none of this.

## Composition

| Direction | Plugin | How |
|---|---|---|
| Enhances (soft) | — | None. |
| Enhanced by (soft) | — | None. |
| Requires (hard) | [Development Lifecycle](Development-Lifecycle) · [Code Review](Code-Review) · [Maintenance](Maintenance) | The prompts call `/developer-workflow` and `/bugfix`, its three reviewers, and `/dependabot-fixer`. |
| Required by (hard) | — | None. |

## On Antigravity

The installer adds the plugin there too, but it does nothing by itself: AgentM reads lists from Claude Code's plugins only, and all six events open in Claude.

## See also

- [GitHub Watch design](https://github.com/alexherrero/crickets/blob/main/wiki/designs/crickets-github-watch.md): why the list is here and the watcher isn't.
- [Hooks](Hooks): every hook crickets ships.
