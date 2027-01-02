# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [v11.3.0] — 2027-01-01 — Minor: /snooze understands your own words

In the Claude desktop app, `/snooze` now understands your own words. Type it as you'd say it, and Claude reads the line before anything is set. If you name no section, the session now goes to Soon; it was Later. On Windows, the plugins' scripts also no longer run a `git` or `gh` that sits in the repository they work in. A session that was already open keeps the old plugins until it restarts.

### Changed

- **`/snooze` understands your own words** (`development-lifecycle` 2.24.0; task 125). Type it as you'd say it, such as `/snooze here for 24 hours, and when you wake up run the tests again`. Claude reads the line with one small call, and code checks the sessions, the section, the time and the note before anything is set. If something is missing or unclear, it asks, one question at a time, and you can answer in your own words too. If Claude can't be reached within 10 seconds, the old matching reads the line. Claude sees only the line you type, and the date and time. If it asks you something, it may also get that question and your answer. It never sees the names of your sessions or sections: code finds the ones you typed.
- **`/snooze` puts a session in Soon when you name no section** (`development-lifecycle` 2.24.0; task 125). It was Later. Say `in Later` or `in Whenever` for the others.
- **Shorter replies from `/snooze`** (`development-lifecycle` 2.24.0; task 125). Each one starts with "Snoozed until" and the time, or "Not snoozed" and the reason.

### Fixed

- **On Windows, a repository can no longer supply its own `git` or `gh`.** The plugins' scripts ran a `git.exe` or `gh.exe` that sat in the folder they worked in, so a hostile repository could run its own program. They now use the installed ones (`code-review` 3.3.1, `conventions` 1.1.3, `design` 2.3.1, `developer-safety` 0.10.10, `development-lifecycle` 2.24.1, `github-projects` 0.6.10, `obsidian-vault` 0.4.12, `wiki` 1.8.2). One limit: with Python older than 3.12, `agy`, `magick` and `ffmpeg` can still be picked up from the repository.

### Internal

- **CI uses `actions/setup-go` 7.1.0** (#407).

## [v11.2.0] — 2027-01-01 — Minor: every Gemini review checks whose code it is

In Claude Code, every review that goes to Gemini now checks whose code it is first, not only a `--council` run. A private repository that isn't yours is never sent, and neither is one crickets can't tell about: Claude does that review and the report says why. A session that was already open keeps the old plugins until it restarts.

### Added

- **You can name Git servers of your own** (task 124). Run `git config --global --add crickets.ownServer homeserver`, and a copy on that server counts as yours. Without it, a server other than GitHub still means crickets can't tell, and Gemini isn't called.

### Changed

- **`/developer-workflow`, `/creative-workflow` and `/work` check whose code it is before every Gemini review** (`code-review` 3.3.0, `development-lifecycle` 2.23.0; task 124). The `adversarial-reviewer-cross` agent and the voice pass check too. For a range of commits, the range's own commits are checked (`cross-review.sh --range A..B`). This needs git, and `gh` signed in for a repository on GitHub. A review without `--council` in Antigravity runs as before.
- **A remote whose address is only a word, such as `DISABLED`, is ignored** (task 124).

### Fixed

- **Reviewers no longer report generated files as missing** (task 124). Their text says which generated files also changed and are left out.
- **Pictures of different heights can be put side by side with ffmpeg** (task 124). Neither is scaled; the shorter one has empty space below it.
- **The commands name the `development-lifecycle` plugin** where they still used its old name (`github-projects` 0.6.9; task 124).

## [v11.1.1] — 2027-01-01 — Patch: current versions of the build steps

Four of the tools that run crickets' checks and publish its wiki moved to newer versions. One of them also reaches you: the wiki publishing file that `wiki-init` writes into your project now uses the current checkout step. A project that already has the file keeps the old one until you change it.

### Changed

- **The publishing file `wiki-init` writes uses `actions/checkout` 7.0.1** (`wiki` 1.8.1). It used version 4, which GitHub now warns about.
- **PyYAML 6.0.5 is the oldest version `requirements.txt` accepts.**

### Internal

- **CI uses `actions/checkout` 7, `actions/setup-python` 7.1.0 and `gitleaks-action` 3.0.0** (#382, #383, #385). A `config-path` setting that `gitleaks-action` ignored is gone; it finds `.gitleaks.toml` by itself.

## [v11.1.0] — 2027-01-01 — Minor: give orders in a read-only session, and no daily limit

`github-watch` opens some sessions to read only, because what they look at was written by other people. Once you type a message in one, it now does what you ask. New sessions are no longer limited to 3 a day. A session that was already open keeps the old plugins until it restarts.

Paired with [AgentM v10.40.0](https://github.com/alexherrero/agentm/releases/tag/v10.40.0), which ships first and is what lets your message end the limit. It also has what [AgentM v10.39.0](https://github.com/alexherrero/agentm/releases/tag/v10.39.0) changed, which removed the daily limit.

### Changed

- **`github-watch` no longer limits new sessions to 3 a day** (`github-watch` 0.1.3; task 123). The limit only made events wait for the next day. This needs AgentM v10.39.0: an older one still starts at most 3 a day.
- **You can give orders in a read-only session that `github-watch` opened** (task 123). Once you type a message in it in the Claude app, it can merge, test and change things. This needs AgentM v10.40.0. With an older one, the session stays read-only for good.

### Fixed

- **The answer to your first order isn't sent back to be shortened** (`github-watch` 0.1.4; task 123). The check on answers stops once you write in a session, but it missed your first message in the Claude app.

### Internal

- **Sessions in this repository read AgentM's rules from the installed release** (task 124), not from a clone that could be out of date. This needs AgentM v10.38.1. `check-no-clone-path` now reads `CLAUDE.md` and `AGENTS.md` too.

## [v11.0.0] — 2026-12-31 — Major: new names for the two loops, and reviewers with different jobs

`/build-it` is now `/developer-workflow`, and `/create-it` is now `/creative-workflow`. Both can also have a fresh sub-agent do the writing (`--clean-writer`), and have three reviewers with different jobs look at the first version (`--council`). **Both flags are optional and on trial**: without them, the commands work as before. In Antigravity the council for visual work has only its craft reviewer, so the full one needs Claude Code. `/snooze` can now wait for a draft that's behind its base branch. A session that was already open keeps the old plugins until it restarts.

Major because the commands have new names. The old ones still work in this release, and go in a later one.

Paired with [AgentM v10.38.0](https://github.com/alexherrero/agentm/releases/tag/v10.38.0), which ships first. Its rules let the new `writer` edit files, and it wakes a session only for people with access to the repository.

### Added

- **`--clean-writer` has a new sub-agent do the writing** (`development-lifecycle` 2.20.0; task 124). On `/developer-workflow` and `/creative-workflow`, a `writer` agent that hasn't seen your conversation writes a medium or large task from a short brief: the spec, the checked approach, the files it may change, the repo's rules and the checks to run. Your session sorts the review findings and sends the real ones back to the same writer. A plan step can ask for it with a `Flags` line, and `/work` passes that on. Each loop record now says who wrote the change, and older records still read and report. A small task is still written in your session. Without the flag, both commands work as before.
- **`--council` has three reviewers with different jobs look at your code** (`development-lifecycle` 2.21.0, `code-review` 3.2.0; task 124). On `/developer-workflow`, round one of a medium or large task goes to Gemini, which looks for bugs, a new `tech-lead` agent and `security-auditor`. Each gets the same change and spec, and none sees what another found. The tech lead asks whether it does what was asked, could be simpler, will be easy to change, fits the code around it and has tests worth keeping, and its findings need proof. In the council, `security-auditor` also looks for lost saves and crashes on bad input. If Gemini can't run, or may not see your code, `adversarial-reviewer` looks for bugs instead and the report says so. The loop record says how each one ran and what it reported. `--check --council` uses the same three, and writes no loop record. A plan step can ask for it with its `Flags` line. It is optional: without the flag, the command works as before.
- **`--council` has three reviewers with different jobs look at your pictures** (`development-lifecycle` 2.22.0; task 124). On `/creative-workflow`, round one of the likeness pass on a medium or large task goes to a new `art-director` agent, the `evaluator` as reference checker, and Gemini, which checks craft from text and measurements and is shown no picture. The art director answers whether it would ship the work and names at most three things holding it back. A no is a real finding, and it looks again after the fixes. A no left at the limit comes to you, and a yes doesn't replace your own look. The loop record lists a side-by-side picture for every reference in the spec, and a missing one is a finding. On writing or sound, the flag says it is for visual work and today's reviews run. A plan step that builds both code and pictures runs both councils. In Antigravity the art director and the reference checker don't run, so the full council needs Claude Code. Without the flag, the command works as before.

### Changed

- **`/build-it` is now `/developer-workflow`, and `/create-it` is now `/creative-workflow`** (`development-lifecycle` 2.19.0; task 124). Both work as before. The old names still work in this release: each says the new name in one line, then runs it. `/work`, the other commands, the wiki and `github-watch`'s prompts use the new names. `/token-audit` counts the new names and still reads old transcripts. A new check, `check-old-loop-names`, fails when a file uses an old name.
- **The session-start lines say `[development-lifecycle]`** (`development-lifecycle` 2.19.0; task 124), not the plugin's old name.
- **The prompt for a comment on your pull request no longer says you have no session for it** (`github-watch` 0.1.2; task 123). That can be untrue: from AgentM v10.38.0, a comment from someone without access to the repository goes to a new session that can only read, even when one of your sessions has the pull request.

### Fixed

- **`/snooze` can wait for a draft that's behind its base branch** (`development-lifecycle` 2.22.1; task 122). `/snooze until PR 371 is ready to merge` was refused with "it's behind its base branch", and one already set came back early for it. In a busy repository that happened whenever another pull request merged. Now the snooze waits until the pull request is out of draft. From then on, being behind counts as stuck again.

### Internal

- **The test for a list that hangs no longer fails on a busy Mac** (#395). Its one second starts when the list hangs, not before it starts.

## [v10.7.0] — 2026-12-29 — Minor: watch GitHub, and three reviewers for one change

Crickets can now tell AgentM's event watcher what to look for on GitHub, such as a failed workflow or a request for your review, and what a Claude session should do about it. **The watcher stays off until you switch it on**, so this update starts nothing by itself. `/build-it --check` can also ask three reviewers about one change, and closing a plan now updates the project's pages first. Two problems with `/snooze` are fixed. A session that was already open keeps the old plugins until it restarts.

Two AgentM releases go with this one. [AgentM v10.36.0](https://github.com/alexherrero/agentm/releases/tag/v10.36.0) is the first with the watcher. [AgentM v10.37.0](https://github.com/alexherrero/agentm/releases/tag/v10.37.0) lists the project pages that have fallen behind in the morning note.

### Added

- **`/build-it --check --council` has three reviewers look at one change** (`development-lifecycle` 2.17.0; task 123). They are Gemini, the bug reviewer and the security reviewer. Each works alone and never sees what another found. Your session then checks every finding against the code, drops the ones it can't show to be true, and writes one answer in plain words, which the `evaluator` grades. If a reviewer didn't run, the answer says which one and why. Gemini never sees a private repository that isn't yours. Nothing is posted and none of the change's code is run. It works without AgentM. Without `--council`, `/build-it` works as before.
- **`github-watch`: a Claude session is ready when something on GitHub needs you** (`github-watch` 0.1.0; task 123). This new plugin lists six things to look for: Dependabot PRs that fail, Dependabot PRs that wait for you, a failed workflow, a pull request from someone else, a request for your review or a tag, and a comment or review on a pull request of yours. Each has a fixed prompt. AgentM's event watcher does the looking, every 30 minutes, and starts at most 3 new sessions a day. The sessions never merge, and never post a review or a reply: they give you a draft. Before you see an answer, a hook checks its length and its first sentence, and sends it back once if it is too long or opens in jargon. **Nothing starts until you switch the watcher on.** It needs AgentM 10.36.0 or later, a Mac and the Claude desktop app. Without AgentM, or with an older one, crickets installs as before and the installer says the watcher is off and why. [GitHub Watch](https://github.com/alexherrero/crickets/wiki/GitHub-Watch) has the details.

### Changed

- **Closing a plan now updates the project's pages** (`development-lifecycle` 2.18.0). Before `/work` or `/coordinate` closes a plan, it reads the project's charter and any blueprint, `docs/` or system page that covers what the plan changed, and corrects what is no longer true. `plan_tracker.py close` changes nothing in a vault project until it is told which pages were updated, or why none needed it, and keeps that line in the tracker's Outcome. Nothing asked for this before, so these pages fell weeks behind the work.
- **A council's answer with a set length keeps every true problem** (`development-lifecycle` 2.18.1; task 123). The worst ones get a sentence or two, and each of the others one short line.
- **`council.py` does nothing when `bash` runs it** (`development-lifecycle` 2.18.1; task 123). AgentM's watcher lets a read-only session put `bash` in front of the script, and `bash` then ran words of its description as commands.

### Fixed

- **Code can't hide from the reviewers behind a stray carriage return** (`code-review` 3.1.1; task 123). A line in someone's code could pass for the start of a generated file, so the code after it was left out of the review. This affected every review that uses `review_material.py`, not only the council.
- **A snooze that waits for a session no longer ends because you typed a command there** (`development-lifecycle` 2.18.2; task 122). `/snooze until NAS finishes`, typed in the NAS session while it wasn't working, came back within minutes. The app counts a typed command as activity, and the snooze took that for work. Now the session itself notes when it starts and ends a turn, and between turns only that counts. One case is left: type a command in a session that is waiting for your answer in the middle of a turn, and the snooze still comes back early, saying that it needs you.
- **A session can be snoozed again, and can have several snoozes at once** (`development-lifecycle` 2.18.2; task 122). A second `/snooze` for the same session could fail with "Choose a different title", even after the first was over. The app allows no two scheduled tasks with the same title, and a finished one stays on its list. Each snooze's task now has a title of its own.

### Internal

- **The test for slow git hooks no longer fails on a busy Mac** (#390). It counts what the hooks start during a rebase, not the seconds the rebase takes.

## [v10.6.0] — 2026-12-29 — Minor: snooze a session until something happens

`/snooze` can now wait for something to happen, not only for a time: a pull request that is ready to merge, is merged or has news, or another session that finishes. It also understands everyday times such as `tonight` and `in half an hour`. Like all of `/snooze`, this needs the Claude desktop app. A session that was already open picks this up once the app reloads its plugins, which it does after an update. If one doesn't, restart it.

### Added

- **`/snooze` can wait for something to happen** (`development-lifecycle` 2.16.0; task 122). Until now it could only wait for a time. Type `/snooze until PR 371 is ready to merge`, `/snooze until PR 371 is merged` or `/snooze until PR 371 has news`, or `/snooze until NAS finishes` for another session. The session comes back within 5 minutes of it happening, is told what happened and then gets your note. A session that stops while a command it started still runs hasn't finished yet, for up to an hour. Add `or Friday` for a deadline; without one it's 7 days. If a pull request you want ready gets stuck, the session comes back early with the reason. If it has already happened or GitHub can't be read, nothing is set and the reply says why. No model runs while it waits. Your running sessions do the checking, so the app has to be open, the Mac awake and at least one session running. Pull requests need the `gh` command, signed in to GitHub. It only reads there, and never fetches the text of a comment.
- **`/snooze` understands everyday times** (`development-lifecycle` 2.16.0; task 122). `tonight`, `this afternoon`, `end of day`, `after lunch`, `in half an hour`, `an hour`, `next week`, `next Friday`, `this weekend`, `January 5th` and `the 5th` used to be refused. The reply names the day and the hour it picked. `next Friday` is the Friday of next week, with weeks starting on Monday.

### Changed

- **`/snoozes` shows what a snooze waits for** (`development-lifecycle` 2.16.0; task 122). You see its deadline and its last check, with the reason if GitHub couldn't be read. One that came back stays listed for a day, with what brought it back.
- **When `/snooze` can't use a line, it repeats it** (`development-lifecycle` 2.16.0; task 122). You can see what was missed and correct it, instead of typing it again.

### Internal

- **The tag check no longer fails when your local `main` is behind** (#380). It accepts a release tag that is on local `main` or on `origin/main`, and still fails one that is on neither.
- **Dependabot proposes updates once a month** (#381), for the Python packages and the GitHub Actions. Nothing merges by itself.

## [v10.5.0] — 2026-12-25 — Minor: sessions go to Now when they start work

Your sidebar in the Claude desktop app can now keep itself sorted by when each session needs you. Make four sections: Now, Soon, Later and Whenever. A session goes to Now by itself when it starts work, and `/snooze` puts it in one of the others until you want it back. Also, a plan you approve now starts its own coordinated run, and that run waits for you less often. A session that was already open when you update may need a restart to pick this up.

### Added

- **Sessions go to Now by themselves when they start work** (`development-lifecycle` 2.14.0; task 119). This needs a section named Now in the sidebar of the Claude desktop app. A session in Soon, Later, Whenever or no section then moves to Now when you write in it, a timer or another session wakes it, or a background job reports back. A session in any other section never moves by itself, and neither does a pinned or nested one. Without a section named Now, nothing moves by itself. No model is involved.
- **`/snooze` puts sessions in Soon, Later or Whenever** (`development-lifecycle` 2.14.0; task 119). With a section named Now, `/snooze 235 until Monday 9am` puts the session in Later straight away and brings it back to Now on Monday. `/snooze 235 in Soon until 3pm` names the section, and `/snooze 235 to Soon` only moves it. A session in any other section stays there unless you name a section for it. The reply says where each session went, or why it stayed.

### Changed

- **An approved plan starts its own coordinated run** (`development-lifecycle` 2.13.0; task 121). `/coordinate` used to run only when you typed it. Now, in the Claude desktop app, when you approve the spec and the plan has two or more steps, `/plan` carries on as the coordinator and starts a session for each step. Its first message says so, and saying "stop" keeps it from starting more. Activating a staged plan with `/plan --activate` follows the same rule. `/plan` still stops as before for a plan with one step, a plan staged for later, a spec you haven't approved, a terminal or Antigravity, and a session that a coordinator started. Typing `/coordinate` still works, and `/work` is unchanged.
- **A coordinator can accept the fixes from a step's last review round** (`development-lifecycle` 2.15.0; task 121). When the last allowed round still found a bug, the step used to wait for you even after the bug was fixed and tested. In a coordinated run, the coordinator now reads each fix, runs its test, and accepts it or sends it back. The review record and the closing report say the coordinator accepted it and that you haven't read it. A finding that isn't fixed, a wrong direction, a security finding, a done-check that keeps failing and any fix it has doubts about still come to you. With no coordinator, you still decide every case. The new command is `loop_record.py accept`; `decide` still needs your quoted words.

## [v10.4.3] — 2026-12-25 — Patch: the push guard reads past a here-string

One fix. `push-guard` now reads what comes after a here-string, so a destructive push there gets the question.

### Fixed

- **`push-guard` reads the lines after a here-string** (`developer-safety` 0.10.9; task 120). After a line such as `cat <<< "hi"`, it ignored the rest of the command, so a forced push on a later line went through without a question. Ordinary pushes there still pass without one.

## [v10.4.2] — 2026-12-24 — Patch: the push guard catches five more ways to force a push

One fix. `push-guard` now asks before a destructive push that is wrapped in one of five ways it used to miss.

### Fixed

- **`push-guard` asks about five more ways of writing a destructive push** (`developer-safety` 0.10.8; task 120). A forced push went through without a question when it was written as `bash -c -- '…'`, `bash -co errexit '…'` or `env -S '…'`, inside `$(…)` in a here-document that also had a stray quote or backtick, or inside more than six shells. Ordinary pushes still pass without one, unless they sit more than six shells deep, where the guard can't read them.

## [v10.4.1] — 2026-12-24 — Patch: `/snooze` uses the session you're in

One fix. `/snooze` now looks for another session only when you name one.

### Fixed

- **`/snooze` no longer takes your note for a session's name** (`development-lifecycle` 2.12.1; task 118). `/snooze wait for input in 10 minutes` said that no session matched "wait for input". Words before the time are now a note for the session you're in, unless they name another one. A full name, a number or a name in quotes picks a session. If the words are only part of a name it asks, and "None, it's a note for this session" is one of the choices. You can also say `this session` or `here`, and `in the morning` for 8 o'clock. If the words look like half a time, as in `next Friday`, it sets nothing and says how to type it. A name with a note after the time, as in `/snooze garden shed until 8am: check it`, still asks when it fits no session.

## [v10.4.0] — 2026-12-23 — Minor: snooze sessions until later

You can now set a session aside until a time you choose. `/snooze overnight` brings it back at 8 in the morning; with a note, it starts on that note by itself. `/snoozes` opens a panel with everything you've snoozed. Both need the Claude desktop app.

### Added

- **`/snooze` sets sessions aside until later** (`development-lifecycle` 2.12.0; task 118). Type `/snooze overnight` and the session shows as unread at 8 in the morning. Add a note and it gets that note and starts on it. It can also move to another section of the sidebar. One command can cover several sessions, open or closed: `/snooze 235 and 214 until 8am: check the overnight run`. It uses no tokens unless a session gets a note or something fails. It needs the Claude desktop app; anywhere else it says so and sets nothing. On Antigravity the reply also points to `/schedule`, which wakes the conversation you type it in. Claude Code may not run code from plugins on every account yet; `/snooze` was only tried on one where it does.
- **`/snoozes` shows them in a panel** (`development-lifecycle` 2.12.0; task 118). It lists every snooze with its time, its sessions and your note. You can do one now or cancel it. One that failed stays with the reason until you clear it.

### Internal

- **A plugin can carry code that Claude Code runs itself** (task 118). A hook folder with a `register.tsx` is built into the Claude Code plugin, without its tests. `scripts/check-plugin-code.py` validates it and runs the tests, here and in CI.

## [v10.3.1] — 2026-12-23 — Patch: on Antigravity, a slow guard refuses the call

One fix for Antigravity. A guard that ran out of time there said nothing, and the call went ahead. `push-guard` and `kill-switch` now refuse instead. Claude Code is unchanged.

### Fixed

- **On Antigravity, a slow guard now refuses the call instead of letting it through** (`developer-safety` 0.10.7, `development-lifecycle` 2.11.1, `obsidian-vault` 0.4.11; agentm task 235). `push-guard` and `kill-switch` have 10 and 5 seconds to answer. When they took longer, Antigravity ran the call anyway, so a push that needed your OK could go out without it. They now refuse a second before the limit and say why. On a very busy machine that can refuse a good call; trying again is safe. Other hooks still say nothing when they run out of time.

## [v10.3.0] — 2026-12-23 — Minor: run a whole plan from one session

You can now approve a plan once and have one session run it. `/coordinate` gives each step its own session, checks what comes back, and returns to you only with real decisions and one closing report. It needs the Claude desktop app. Two always-on rules also make sense on Antigravity now.

### Added

- **`/coordinate` runs a whole plan from one session** (`development-lifecycle` 2.11.0; task 117). You approve the plan once. It gives each step its own session, checks each result, archives that session and starts the next. It comes back only with real decisions and one closing report. It still stops for a change to the spec, anything that can't be undone, a sign-in, real money, or a looser security setting. It needs the Claude desktop app; anywhere else it points you to `/work`.

### Changed

- **A session with a coordinator sends its questions there** (`development-lifecycle` 2.11.0; task 117). `/work` and the `worker` agent never open a question dialog in a coordinated run. They end the turn with a `Needs a decision` section, turn on Auto-fix for their pull request, and finish with a report. `/work` on its own works as before.

### Fixed

- **Two always-on rules now make sense on Antigravity** (`development-lifecycle` 2.10.1; agentm task 235). The edit-over-write rule names Antigravity's own edit and write tools, and the terse rule no longer describes a Claude Code setting as if it applied there.

## [v10.2.0] — 2026-12-22 — Minor: pages for newcomers, and everyday reviews on Helium

The wiki plugin can now write for someone who is new. A getting-started page may say why before how, and the prose pass can add a few words to explain a term. Everyday reviews run on Gemini Helium, which found more of the known defects than Neon did. This also finishes the work that lets the wiki plugin restructure a wiki, most of which shipped in v9.6.0 and v10.1.0.

### Added

- **A page for newcomers can say why before how.** Mark it `<!-- mode: getting-started -->`. It is checked like a how-to, but a `## Why`, `## Background`, `## Context` or `## Rationale` section may come before its first step. `wiki-author` has a template for it. (`wiki` 1.7.0)
- **The prose pass can write for newcomers.** `prose_pass.py --newcomer` lets a revision be up to 25% longer than the original, to explain a term or say why a step matters. Without the flag, a revision still can't be longer. (`design` 2.3.0)

### Changed

- **Everyday reviews now run on Gemini Helium** (`code-review` 3.1.0; agentm task 235). On ten past changes that held 54 known defects, Helium caught 15 and Neon caught 10. Expect more findings per review, and more of them not worth acting on. If Helium isn't being served, Neon takes the review. Direction checks and large tasks stay on Neon.
- **`check-wiki` no longer warns about long reference pages** (`wiki` 1.8.0). A page is judged by its shape, not its length, as in agentm since August.
- **The cross-repo check compares what the wiki rules do, and blocks.** It runs crickets' and agentm's `check-wiki.py` on the same 14 small wikis and fails when they disagree. It used to compare rule letters and never fail.

### Fixed

- **The `wiki` plugin's own docs describe what it does now.** The documenter, `/wiki-init` and the templates no longer mention retired phases, sections or tools, and the design page is rewritten to match.

## [v10.1.0] — 2026-12-22 — Minor: the rules match the rulings, and wiki pages can be moved in one go

A session now stops where you ruled it should stop, and carries on everywhere else. `/work` has one rule for a failing test and tells you everything it left undone, and `ship-release` cuts a release without asking you to confirm steps that can be undone. A wiki can keep its Home in step with the README, and its pages can be moved and renamed in one approved change.

### Added

- **The wiki Home can be built from the README.** Name your repo under `home_from_readme` in `wiki/wiki.json`, and `home-from-readme.py` fails when Home and the README drift. `--fix` rebuilds Home and shows what changed. (`wiki` 1.5.0)
- **Wiki pages can be moved and renamed in one go.** Give `wiki-restructure.py` a list of moves. It shows one preview of every link, sidebar and front page that would change, and makes the change only when you give back the preview's approval code. `wiki-author` runs it when you ask to move pages. (`wiki` 1.6.0)
- **A test holds the gate table to the battery** (`conventions` 1.1.0; task 116). The table of checks was missing ten of the checks `check-all.sh` runs. It lists all of them now, and a check added without a row fails the suite.

### Changed

- **`/work` has one rule for a failing test** (`development-lifecycle` 2.10.0; task 116). It used to give three different answers. Now it fixes the code first, updates a test only when the approved change makes that test wrong, and says so. It never weakens, skips or deletes a test to pass. `dependabot-fixer` (`maintenance` 0.5.0) follows the same rule, where before it could not touch a test at all.
- **`/work` reports everything it left undone** (`development-lifecycle` 2.10.0; task 116). The closing report was capped at five bullets. It now names every failure, assumption and unchecked thing, at whatever length that takes, and the `worker` agent does the same. `/plan` and `/setup` lose their caps too.
- **`ship-release` shows the release and carries on** (`conventions` 1.1.0; task 116). It stops to ask only when you gave a smaller size than the commits call for, when versions disagree, or when a step can't be undone. It tags the merged commit after the release pull request lands, and in this repo it then moves `rc` and `stable` with `promote.py`.
- **On Antigravity, commands say to keep the session's model** (`development-lifecycle` 2.10.0, `design` 2.2.2; task 116). They used to recommend Claude models, which could move a Gemini session onto Claude. Claude Code keeps its advice.

### Removed

- **Two helper scripts nothing used** (`code-review` 3.0.1; task 115). `project_homes.py` and `agentm_home.py` served the `evidence-tracker` hook that v10.0.0 removed. Other plugins that need them keep their own copies.
- **The session-start model hint** (`development-lifecycle` 2.10.0; task 116). It compared your model with a hint that `/plan` stopped writing in November. The line that says an advisor model is available stays.

### Fixed

- **Stale instructions across nine plugins** (task 116). Skills and commands pointed at steps, paths, variables and a persona that don't exist, `/dependabot-fixer` was misspelled in places, and the Antigravity `evaluator` claimed limits its host doesn't enforce. `privacy` 1.0.8, `obsidian-vault` 0.4.10, `tokens` 0.13.1, `github-projects` 0.6.8 and `developer-safety` 0.10.6 carry only these corrections.

## [v10.0.0] — 2026-12-22 — Major: reviews stop only when something needs you, and the evidence-tracker hook retires

Reviews stop for you only when something needs you: a finding left open, a wrong direction, or a fix that fails its last review. A step is marked done only when its done-check has passed, on both hosts. That check replaces the `evidence-tracker` hook, and removing a working hook is what makes this a major release. You don't need to change anything.

### Added

- **`/work` marks no step done without a done-check that passed** (`development-lifecycle` 2.9.0; task 115). Every done-check verdict is now kept in the step's loop record, a pass included, and `loop_record.py ready` refuses a step whose check never ran or did not pass. It works on Claude Code and Antigravity.

### Changed

- **A review no longer stops for you over a finding it already fixed** (`development-lifecycle` 2.9.0; task 115). At round 3, 29 of 98 reviews stopped for the operator, and 27 of those had been fixed. Now the loop carries on when a later review will read the fix, and runs one more round when none will. It still stops for a finding left open, for a real finding in that extra round, and for a wrong direction, which only your own words clear.
- **The cross-model reviewer reports every defect it can support** (`code-review` 3.0.0; task 115). It used to report only the worst one, so a pass found one bug a round.
- **The Claude fallback reviewer thinks harder on hard reviews** (`code-review` 3.0.0; task 115). It runs at high effort on the `high` tier and medium otherwise.

### Removed

- **The `evidence-tracker` hook** (`code-review` 3.0.0; task 115). It blocked marking a step done until some files had been read, which didn't show that the step was right, and it ran on Claude Code only. The done-check replaces it. An `**Evidence:**` line in an old plan does nothing now.

## [v9.6.0] — 2026-12-22 — Minor: prices for the new Claude models, and reviews that follow the models being served

Opus 5.6 and Sonnet 5.6 have prices, and work routes to them. Hour-long cache writes now cost what Anthropic charges for them, so **main-session totals step up by about 7% to 19% from this release on**. Reviews and prose passes choose their Gemini model from what is being served, and read changes twice as large in one call. A wiki can say which folders it has and who reads them, and the wiki skill works without AgentM.

### Added

- **A wiki can say which folders it has and who reads them.** `wiki/wiki.json` names each folder and marks it `user`, `contributor` or `unpublished`. `check-wiki`, `/wiki-init` and the publish workflow all read it. An unpublished folder stays in the repo and off the published wiki. A repo with no `wiki.json` sees no change. (`wiki` 1.3.0)
- **The insider-words check ships in the `wiki` plugin.** `check-insider-words.py` lists project shorthand on the README and user-facing wiki pages, from a word list you keep in `wiki/wiki.json`. It also warns about sentences of more than 40 words, and about pages that use one of your listed terms without explaining it. (`wiki` 1.4.0)
- **`/wiki-init` no longer recreates an architecture page you moved.** If a component's page already sits in another folder, it leaves it there.
- **`cross-review.sh --tiers`** (`code-review` 2.6.0; task 113) prints which model families each tier prefers, one line per tier, for agentm's daily model check to read.

### Changed

- **The cross-model review reads changes twice as large in one go** (`code-review` 2.7.0; agentm task 235). Every tier takes 160 KB, up from 80 KB (130 KB on `high`), with 300 seconds to answer, or 480 on `high`. In 63 timed reviews, Neon and Helium caught every bug planted across two distant files at that size. `agy` cuts a prompt at about 190 KB without telling the caller, so a longer one is now never sent.
- **Each review is told what kind it is** (`code-review` 2.7.0, `development-lifecycle` 2.8.0). `cross-review.sh --pass direction|correctness|likeness|craft` changes what the reviewer is asked. Before, a plan was reviewed as code that "likely contains bugs". `/create-it` now says the likeness pass gets a cross-model read too, as its records already showed.
- **A loop record says which model reviewed** (`development-lifecycle` 2.8.0). `cross-review.sh` names it on stderr and `loop_record.py cross-review --reviewed-by` keeps it.
- **Main sessions cost more on paper, because they were priced too low** (`tokens` 0.13.0; task 114). A main session keeps its cache for an hour, and an hour-long cache write costs twice the input price. It was charged at the five-minute rate, 1.25 times. Daily totals for main sessions rise by about 7% to 19% from this release on; sub-agents don't change. The cost log gains `cache_write_1h`, the hour-long part of `cache_write`. Costs already logged stay as they are.
- **Work routes to Opus 5.6 and Sonnet 5.6** (`tokens` 0.13.0; task 114). `routing_table.py` names each family's current model once, and everything else reads it from there. The done-check grader is listed at medium effort, which is what it runs at.
- **Commands recommend "Opus" or "Sonnet", with no version** (`development-lifecycle` 2.8.1, `design` 2.2.1; task 114), so a model release no longer leaves them out of date.
- **Reviews and prose passes choose their Gemini model from what `agy` serves** (`code-review` 2.6.0, `design` 2.2.0; task 113). `cross-review.sh` and `prose_pass.py` read `agy models` first and ask for the first family they prefer, newest version first, so a renamed or retired model no longer stops them. Wording and prose now use Helium (High), with Hydrogen second; ordinary and high-tier reviews stay on Neon. When no preferred family is served, the `DEGRADED` line lists the models that are. The list costs about 3 seconds a run. `CROSS_REVIEW_MODEL`, `PROSE_PASS_MODEL` and `--model` work as before and skip the list.

### Fixed

- **A good review is no longer thrown back over its formatting** (`code-review` 2.7.0). A `DEFECT` or `NO ISSUES FOUND` in bold, in a list or under a heading passes; each one used to cost a second full review. A `DEFECT` with no line number still fails, and so does a code block with no test path, which a heading could hide. When the script does ask again, it shows the reviewer the rejected answer and what was wrong with it.
- **Opus 5.6 and Sonnet 5.6 have prices** (`tokens` 0.13.0; task 114). Their sessions were logged at $0. Both cost what the 5.5 models do.
- **The review comparison says what it could not price** (`development-lifecycle` 2.8.1; task 114). `review_report.py` counted reviewers on an unknown model as free. It now prints how many messages it left out, by model.
- **`/handoff` says what the hand-off tool can't do** (`tokens` 0.13.0; task 114). `start_session` can lower a new session's model or effort but not raise it above the current one, so `/handoff` names the steps you have to switch yourself.
- **`wiki-author` works in a repo with no AgentM** (`wiki` 1.2.6; task 109 step 1). A new script, `wiki_context.py`, finds the vault's voice lessons, the project's design records and the registered repos. When AgentM or its vault is missing it says "no vault" and the page is written from the repo alone. Before, the skill ran an empty path, and with AgentM installed it called a command that always failed (alexherrero/agentm#814).

## [v9.5.1] — 2026-12-21 — Patch: crickets is ready for people who have never seen it

Someone who has never heard of crickets can now tell from the README which plugins they want and which need AgentM, install them, and run a first useful command in ten minutes. The wiki is rewritten in plain English for a release install, and the maintainer's pages are off it. Every plugin takes a patch, for clearer words in its README and docs; no plugin command works differently. Finishes the work v9.5.0 began.

### Added

- **A ten-minute first run** (task 108 step 5, #331). First Ten Minutes goes from the install to a real finding: a small repo with a planted bug, `/build-it --check`, the fix, and a second review. It replaces the first-code-review tutorial.
- **A plugin can say which of its commands need something else** (task 108 step 5, #331). A `needs:` entry in `group.yaml` takes `only: [/commands]`, so the plugin table reads "Partly: `/plan`, `/work` and `/setup` need AgentM" instead of a plain no. The linter rejects a malformed one.

### Changed

- **The README is a short front door** (task 108 step 5, #331). It covers what crickets adds, a table of the plugins with a "Works alone?" column, the install and a command to try. The wiki Home carries the same body. `generate.py` writes the table from each plugin's own description, and `generate.py check` fails on a hand edit. The latest-release note is gone from both pages; the release badge covers it.
- **How crickets fits together, and what AgentM adds** (every plugin that names AgentM; task 108 step 6, #333). One architecture page covers the build, the two hosts and how plugins add to each other. What AgentM Adds lists each plugin with AgentM and without it, generated from the plugins' `needs:`, which now say what happens without AgentM.
- **Guides, why pages and reference read true for a release install** (`conventions`, `design`, `development-lifecycle`, `developer-safety`, `maintenance`, `privacy`, `tokens`, `wiki`; task 108 step 7, #335, #336, #337). The how-tos start from an installed release instead of a clone. The why pages take the plugins' own names, and each plugin's README links to its page. Compatibility, Troubleshooting, Hooks and Antigravity Limitations are rewritten.
- **Maintainer pages moved to Internals, and the insider-words check blocks** (task 108 step 8, #338). 21 more pages leave the published wiki for `wiki/internals/`. `check-insider-words.py --strict` now fails `check-all.sh` and CI on internal vocabulary in the README or a published page.

### Fixed

- **`/wiki-init`'s help names its real default sections** (`wiki` 1.2.4; #335), and lists `--visibility` and `--no-ci`, which it already accepted.
- **Two hook docs said a hook doesn't work on Antigravity when it does** (`developer-safety` 0.10.3 and 0.10.4; #336, #337): `kill-switch` stops a tool call there, and `coauthor-guard`'s install check runs there when a session starts.
- **The release check finds the Completed-Features page again** (`conventions` 1.0.6). agentm moved its timeline page from `wiki/reference/` to `wiki/internals/`, and `coalescence_checks.py` looked only in the old folder, so its narrative-row check skipped on every crickets release instead of checking that the release has a row. It now looks in `wiki/internals/` first and `wiki/reference/` second, both in the project and in agentm. An installed agentm release carries no wiki, so the skip line and `ship-release` now say to point `AGENTM_SCRIPTS_DIR` at an agentm clone.

### Internal

- **A social preview picture for the repository** (task 108 step 9, #339), rendered from `assets/social-preview.html` by `scripts/regenerate-banner.sh`.

## [v9.5.0] — 2026-12-19 — Minor: Gemini answers again, a one-command uninstall, and plugins that explain themselves

Cross-model review and the prose pass reach Gemini again after `agy` 1.6.1 renamed its models, and now follow a version-only rename on their own. Crickets uninstalls from both hosts with one command and checks its prerequisites before it installs. Every plugin's README and the plugin catalog are generated from the plugin's own description.

### Added

- **`crickets-update --uninstall` removes crickets from both hosts** (task 108 step 4, #328). It removes crickets' plugins from Claude Code and Antigravity, then its own files, only once `install_check.py leftovers` finds nothing left on either host. An Antigravity plugin counts as crickets' only when its `plugin.json` names this repo. `bootstrap.sh` now reports every missing prerequisite before it fetches anything, and CI installs from GitHub on Antigravity against the real `agy`, then uninstalls.
- **Plugins explain themselves** (every plugin a patch; task 108 step 3, #327). Each `group.yaml` carries a plain-English description plus what the plugin adds, what it needs (AgentM, a vault or a GitHub project board) and its docs. `generate.py` writes a README into each plugin on both hosts and the wiki's plugin catalog, with a Works alone? column, from them.

### Changed

- **Designs and an Internals home stay off the published wiki** (`wiki` 1.2.0; task 108 step 1, #325). `check-wiki` and the publish step take an opt-in list of unpublished folders (`--unpublished designs,internals`): a user-facing sidebar may not link into them, and the publish step drops them and points links at the file in the repo. An insider-words check runs report-only.
- **What ships no longer names the maintainer** (task 108 step 2, #326). Plugin descriptions and bundled scripts drop personal references. The PII scanner's built-in allowlist no longer carries the maintainer's handle, and the scanner now reads the `pii-scrubber` skill too, whose example path is a placeholder (`privacy` 1.0.5).

### Fixed

- **`/create-it`'s voice pass follows the next model rename too** (`development-lifecycle` 2.7.4). It passed `--model "Gemini Hydrogen (High)"` to `prose_pass.py`, and a model passed by name is asked for exactly as given, never renamed. The voice pass now passes no model, so the prose pass asks for its own default, the `wording` tier, and follows `agy`'s next rename of it.
- **Cross-model review and the prose pass reach Gemini again** (`code-review` 2.5.4, `design` 2.1.4, `development-lifecycle` 2.7.3). `agy` 1.6.1 dropped the "4" from its Gemini names and rejected "Gemini 4 Neon (Medium)", "Gemini 4 Neon (High)" and "Gemini 4 Hydrogen (High)", so every second-model review fell back to the same model and every prose pass to Claude only. `cross-review.sh`'s tiers and `prose_pass.py`'s default now use the new names. When `agy` rejects a pinned name later, both scripts look in the model list it prints for the one name that matches once version numbers are ignored, ask once more under it, and say so on stderr. A model you name in `CROSS_REVIEW_MODEL`, `PROSE_PASS_MODEL` or `--model` is used as given. New tests in `test_cross_review_degradation.py` and `test_prose_pass.py` cover the retry, a named model, two candidates and a renamed family; the fake `agy` in both now serves agy 1.6.1's list.
- **`crickets-update --check` stops reporting plugins that are already current.** Claude Code keeps a plugin's installed copy, and the commit it recorded, when a release leaves that plugin's version alone. The check compared only that commit, so after v9.4.0 it named eight up-to-date plugins and told you to run `crickets-update` again, which changed nothing. `install_check.py` now counts a plugin as current when its installed files match the release's, apart from Claude Code's `.in_use` markers and Python bytecode caches, and the summary line says how many it counted that way. A changed file, a different version or a plugin the release does not hold is still reported. New tests in `test_install_check.py` cover both cases.

## [v9.4.0] — 2026-12-13 — Minor: a slimmer review stack, loop records that stay, and gates that warn

A build step's review is now one correctness pass that also covers simplicity, and a plan can choose one review over its whole diff instead of one per step, with a report to compare the two. Every loop step keeps its record beside the spec, says whether cross-review fell back, and `/work` won't mark a step done without it. Planning phases recommend Opus. `dependabot-fixer` gets one attempt on a confident cold start, and the commit-message gate warns on voice words instead of blocking. Pairs with agentm's cross-review fallback row, which reads these records (agentm tasks 231, crickets tasks 111 and 112).

### Changed

- **The review stack slims, and a per-plan review mode joins it** (`development-lifecycle` 2.7.0, `design` 2.1.2, `tokens` 0.12.1; audit D1, D6 and U13, task 112). `/build-it` runs one correctness pass that also holds the change to simplicity, in one reviewer dispatch, instead of correctness then simplicity: medium and large steps are the direction check, correctness and the done-check, and small steps keep their free checks only. `loop_record.py` drops the separate pass from its list; records written earlier keep theirs and still read and report. New: a `review` switch, `per-step` (default) or `per-plan`, set by `review: per-plan` in a plan's frontmatter or `review.mode` in `.harness/project.json` and read by `review_mode.py`. In `per-plan` a step still writes its record (no direction check, no passes), and `/work` runs one correctness review over the plan's whole diff before the last step is marked done, recorded in `loop-plan-review.json` (`loop_record.py init --scope plan --from-dir <task folder>`, `path --plan-review`). `review_report.py` compares the modes over loop records (passes, rounds, findings and how many were real, cross-review fallbacks, and reviewer sub-agent spend in each record's time window when given `--transcripts`; `period_spend.collect` now returns each message's timestamp and a sub-agent's type). `/plan`, `/spec` and `/design` recommend Opus 5.5 instead of Sonnet, and `/build-it` no longer pins sonnet for its fallback reviewer. The padding goes: the Common Rationalizations tables, the Failure-modes lists that only restated constraints, the "Nothing happens here" stub steps and the checklists in `/work`, `/plan`, `/bugfix`, `/setup`, `/release`, `/spec`, `/build-it` and `/create-it`; `/work` states the safety pre-check once, and the two plan failure modes that were rules (the invocation is the authorization; close-out is autonomous) moved into `/plan`'s constraints. The tokens routing table follows: `classify_work_type.py` resolves `plan`, `design` and `spec` to Opus. Tests changed on purpose: the large-build pass lists in `test_loop_record.py` no longer include `simplicity` (tests that need a `simplicity` pass build a legacy record); the Sonnet nudge tests for plan, design and spec (`test_dw_model_routing.py`, `test_command_routing_nudge.py`) now expect Opus; `test_build_it_wiring.py` expects the fallback reviewer to name no model; the "Nothing happens here" stub assertions in `test_developer_workflows_specs.py` and `test_docs_out_of_pipeline.py` now check the constraints that carry the rule, and two section-end markers moved to step 7b.

- **`dependabot-fixer` makes one attempt on a confident cold start** (`maintenance` 0.4.0; audit U42, task 111). A failure with no similar prior incident used to abort every time. Now, when the top `/diagnose` hypothesis is high-confidence (the log names an API the bumped package changed, backed by the upstream CHANGELOG or a known-migrations recipe), the skill gets exactly one fix attempt, and low confidence still aborts. It never merges.
- **`commit-msg-gate` blocks codenames only; voice hits warn** (`developer-safety` 0.10.0; audit U43, task 111). Codename hits in a commit subject still reject the commit. A subject that only trips the slop-pack vocabulary prints a warning on stderr and the commit goes through. The gate's tests that asserted voice rejection were updated on purpose, since the contract changed; new tests cover the warn path and the codename-plus-voice block.

### Fixed

- **Every loop record is kept beside the spec, and `/work` checks it** (`development-lifecycle` 2.6.3; agentm task 231). Seven days of `/work` runs left no loop record in the vault: `build-it` and `create-it` derived the record's path from where the spec goes, in the same paragraph as the scratch folder, and runs kept it in `/tmp/build-it-<slug>/`, which is cleared. `loop_record.py path --slug <slug> --plan <plan.md>` now prints the record's path (`--project-root <repo>` with no plan), both commands say never to keep it in scratch, and `/work` runs `path --must-exist` before it marks a loop step `[x]`, `small` steps included (their record is written at `init`, before the small stop). The three golden done-reports under `scripts/fixtures/loop_record/` changed on purpose: the report now has a `## Cross-review` section.

### Added

- **The loop record carries the cross-review outcome** (`development-lifecycle` 2.6.3). `loop_record.py cross-review --record F --pass NAME --ran cross-model|self-review|none [--reason ...]` sets it per review pass (a fallback needs its `CROSS-REVIEW-DEGRADED` reason); the record's `cross_review` is the weakest pass's `{ran, reason}`. `build-it` and `create-it` tell the loop to fill it after each `cross-review.sh` run, the direction check included. A record written before the field loads as before and reports "not recorded".

## [v9.3.0] — 2026-12-12 — Minor: the status line records your quota, and Antigravity reaches parity

The status-line meter now records the weekly and 5-hour quota Claude Code reports, which agentm uses to keep its nightly dreaming run to a share of your week. Every crickets hook skips when `CRICKETS_HOOKS=off`, and every unattended `agy -p` call sets it. Cross-review caps were re-measured, Antigravity's read-only agents keep their promise in prose, and `prose-pass` says to run unsandboxed on Antigravity. Pairs with [agentm v10.17.0](https://github.com/alexherrero/agentm/releases/tag/v10.17.0).

### Added

- **The status-line meter records the weekly and 5-hour quota** (`tokens` 0.12.0; agentm task 227). Claude Code puts `rate_limits.five_hour` and `.seven_day` (used percentage and reset time) in the status-line payload for Pro and Max subscribers, and nowhere else. The meter now appends a timestamped snapshot with the session's cost to a small bounded file, `~/.local/state/crickets/rate-limits.jsonl` (`CRICKETS_RATE_LIMITS_LOG` overrides it), when a percentage moved or five minutes passed, and trims it past 400 KB. A payload with no rate limits, or a file that cannot be written, changes nothing and prints nothing. agentm reads it to work out how many dollars one percent of the week costs and to budget its nightly dreaming run.

### Changed

- **Cross-review caps re-measured, the reviewer told its limits, the anchor's rules kept** (`code-review` 2.5.2; plan 225). On Neon (Medium) 80 KB answered in 90 s, on Neon (High) 130 KB in 208 s, on Hydrogen (High) 80 KB in 74 s, so the material ceilings are 80, 130 and 80 KB (were 50, 80 and 50), with the same 180, 300 and 180 s timeouts. The reviewer's prompt says it has no repo access and how many seconds it has. `review_material.py` keeps the anchor's own rules when the artifact is over the ceiling instead of emptying RULES.
- **Every crickets hook skips when `CRICKETS_HOOKS=off`, and every `agy -p` call sets it** (`developer-safety` 0.9.1, `development-lifecycle` 2.6.2, `obsidian-vault` 0.4.6, `tokens` 0.11.2, `code-review` 2.5.2, `design` 2.1.1). agy has no flag that turns hooks off. `cross-review.sh` and `prose_pass.py` set it on their `agy` calls; agentm sets it on its own.
- **Antigravity read-only agents keep the promise as prose** (`development-lifecycle` 2.6.2). The emitter drops `tools:`, so `explorer` and `evaluator` now say after their frontmatter that the host does not enforce read-only and the rule is theirs to keep.
- **`prose-pass` says to run unsandboxed on Antigravity** (`design` 2.1.1). A sandboxed `agy` looks signed out; the skill (0.4.0) says to run the script with `BypassSandbox: true`, and the exit-3 path prints a hint.

## [v9.2.0] — 2026-12-11 — Minor: a push guard, honest spend counts, and guardrails that work

A new `push-guard` hook asks before a git push that deletes a branch, forces without a lease, or forces onto `main`, a release branch or a tag, and lets a lease push to your own branch through. The Stop hook now counts sub-agent spend and books each message on its own day. Three guardrails that did nothing now work or are gone: the evidence gate fires, a review round closes only on your quoted word, and the dead `steer` and `compact-nudge-resume` hooks are removed. Stale text from retired phases is cleared. Pair it with agentm 10.16.0, whose digests read the new spend fields; older agentm reads them too and shows the sub-agent share as not captured yet.

### Added

- **`push-guard` asks before a destructive push** (`developer-safety` 0.9.0, task 110, audit U35). A `PreToolUse` hook on Bash parses every `git push` in a command (chains, `git -C`, `git -c`, `env` and `VAR=1` prefixes, `bash -c`, `$(…)`) and answers `ask` with a one-line reason for a refspec deletion (`:ref`, `--delete`, `-d`), a bare force (`--force`, `-f`, `+refspec`, also in combined flags), a `--force-with-lease` or `--force-if-includes` aimed at `main`, `master`, `stable`, `rc`, `release*` or a tag (a bare lease resolves the current branch from the hook's `cwd`; unresolved asks), `--mirror`, `--prune`, or a command that will not parse and mentions git push. Plain pushes, `-u`, `HEAD:<branch>`, `--tags`, a lease push to any other branch and text that only mentions `git push` get no decision. Permission rules cannot say "a refspec starting with `:`": `Bash(git push origin :*)` matched every push to origin and the force rules missed `--force-with-lease`, `origin --force`, `+branch` and `-d`. Registered on Claude Code and Antigravity (the adapter passes `ask` through). After installing, the operator removes the `origin :*` rule from `settings.json`. Ask only, never deny.
- **Spend is counted by period, and sub-agents are counted** (`tokens` 0.11.0). `parent_id` was null in all 22,466 telemetry events because the Stop hook read only the main transcript, so every sub-agent's spend was missing. The hook's writer now also reads the session's `subagents/` transcripts and appends one `session-cost` event per agent and model, `parent_id` the session. Every event also carries `by_day`, its cost booked to the day of each message's own timestamp, so a reader no longer has to treat a session's lifetime total as one period's spend. New `scripts/period_spend.py` recomputes period spend from transcripts, read-only, counting a message once across forked and resumed files. Old events stay valid; agentm's reader accepts both shapes, so the two repos can release in either order. Backfilling the old events is not part of this change.

### Changed

- **Stale text cleared** (`wiki` 1.1.1, `privacy` 1.0.4, `tokens` 0.11.1, `development-lifecycle` 2.6.1; task 224). The documenter's four per-phase contracts for retired phase hooks collapse into one, wiki prompts reach their scripts through `${CLAUDE_PLUGIN_ROOT}` or `agentm_home.py` instead of the working directory, and the retired `_meta/repos.json` path and two broken wiki links are gone. `pii-scrubber` stops pointing at a `.gitleaks.toml` allowlist the scanner never reads. `token-audit` prints the analyzer's report as-is, names the real pricing path, and the analyzer tracks `/spec`, `/build-it` and `/create-it` instead of the retired `/review`. `handoff` offers `start_session` and falls back to `spawn_task`. `terse` asks for a line between tool calls only when something changes. `AGENTS.md` and `CLAUDE.md` stop describing the retired install layout, and the squash-merge and worktree doctrine moves here from the global `CLAUDE.md`.
- **The evidence gate now fires** (`code-review` 2.5.1). The `evidence-tracker` hook looked for its helper at `.claude/hooks/evidence_tracker.py`, relative to the project, so it exited 0 on every call and never blocked a `[ ]` to `[x]` flip. It now finds the helper beside itself. A flip with no evidence read is blocked (exit 2) until a test or spec file is read, or the step says `**Evidence:** none`. `/work` keeps resetting its read state at each step. Test: `TestEvidenceTrackerFires`, which runs the real dist hook from a project with no `.claude/`.
- **`loop_record.py decide` needs the operator's quoted message** (`development-lifecycle` 2.6.0). The agent was closing its own review rounds: 23 of 26 `decide` passes had no operator behind them. `decide` now requires `--operator-quote` and refuses without it, so round 3 escalates to the operator as designed; the quote shows in the done-report. `/build-it` and `/create-it` say so. The existing `decide` tests changed on purpose to pass a quote (D3).
- **`/work` states the escalation tripwire as a plain rule and drops the retired branch check** (`development-lifecycle` 2.6.0). "Three failures on one step: stop and report" replaces instructions to call `escalation_tripwire.py`, which has no CLI, hook or caller. The duplicate guard no longer asks origin about `worker/<slug>`, a branch convention that retired.
- **`adversarial-reviewer-cross` falls back to a self-review** (`code-review` 2.5.1). It told itself to dispatch the in-process reviewer, but its tools are `Read, Glob, Grep, Bash`. The fallback is now a self-review under the `adversarial-reviewer` contract, led by the `CROSS-REVIEW-DEGRADED` line.
- **`terse` carries `keep-coding-instructions: true` in its frontmatter** (`development-lifecycle` 2.6.0). It sat in the body, where it did nothing.
- **One Antigravity `PreInvocation` hook can no longer silence the others** (`developer-safety` 0.7.7, `development-lifecycle` 2.5.1, `obsidian-vault` 0.4.5). The hook adapter ran each `UserPromptSubmit` hook once per user message by recording the message under the conversation alone, so the first hook to run marked it seen for every hook after it, and at most one of them answered. The record is now kept per plugin and per hook as well as per conversation. Found by the agentm unhobbling audit (agentm task 220); agentm vendors the adapter and takes this change in its own pull request.

### Removed

- **The `compact-nudge-resume` hook** (`development-lifecycle` 2.6.0). It read `CLAUDE_SESSION_ID`, which Claude Code does not set, so it always exited 0, and it printed a top-level `additionalContext` that Claude Code ignores. Hook, registration, tests and docs are gone on both hosts.
- **The `steer` hook** (`developer-safety` 0.8.0). It started bash and Python on every prompt to look for `.harness/STEER.md`; none exists anywhere, and on Claude Code its output key was ignored. Type guidance into the prompt instead. The Antigravity adapter's once-per-message test now uses a stub hook.

## [v9.1.0] — 2026-12-09 — Minor: a signed-out reviewer stops and asks you to sign in

When `agy` or the `claude` CLI is signed out, a cross-model review or prose pass now stops and asks you to sign in, instead of quietly falling back to a pass by the same model. Before this, the only sign of it was in the transcript. On Antigravity, cross-reviews also run outside the terminal sandbox, which had made both CLIs look signed out even when they were not.

### Changed

- **A signed-out `agy` stops the prose pass and asks you to sign in** (`design` 2.1.0, `wiki` 1.1.0, `development-lifecycle` 2.5.0). Until now a signed-out `agy` made `prose_pass.py` print `PROSE-PASS-DEGRADED: agy call failed`, and the `wiki` documenter, the `prose-pass` skill and `/design` ran a Claude-only pass instead, so you never heard that `agy` needed a sign-in. `prose_pass.py` now reads `agy`'s sign-in timeout from a call that gave no answer (the first call, the retry, or a section of the truncation fallback) and exits 3 with one `PROSE-PASS-NEEDS-LOGIN: agy is signed out: run `agy` in a terminal and finish the sign-in it opens, then run the pass again` line. The documenter stops before its preview, and the skill, `/design` and `/create-it`'s voice pass stop too, even mid-`/work`; each asks you to sign in and runs the pass again once you have. Nothing falls back. It reads the same phrases as `cross-review.sh` in `code-review` 2.4.0, and not the "not logged into Antigravity" line `agy` logs at startup even on calls that then sign in.
- **Antigravity cross-reviews run standalone outside the terminal sandbox** (`code-review` 2.5.0, `development-lifecycle` 2.4.1). Antigravity's sandbox blocks network and Keychain access, causing both `agy` (60 s OAuth timeout) and the `claude` CLI (`Not logged in`) to fail auth even when signed in. New Antigravity-only rule `cross-review-unsandboxed` (`supported_hosts: [antigravity]`), `adversarial-reviewer-cross` (0.4.1), `/build-it`, and `/create-it` now write `review_material.py` output to a scratch file inside the sandbox and invoke `cross-review.sh` standalone with `BypassSandbox: true`, while `cross-review.sh`'s `needs_login()` adds an Antigravity-only stderr hint and leaves Claude Code output unchanged.
- **A signed-out reviewer CLI stops the review and asks you to sign in** (`code-review` 2.4.0, `development-lifecycle` 2.4.0). On 2026-11-26 an Antigravity `/work` run found both `agy` and the `claude` CLI signed out. Every review pass fell back to a same-model reviewer and the run carried on, so the only sign of it was in the transcript. `cross-review.sh` now exits 3 with one `CROSS-REVIEW-NEEDS-LOGIN: <CLI> signed out: <how to sign in>, then run the review again` line when `agy`'s sign-in times out or the `claude` CLI says it is not logged in. `adversarial-reviewer-cross`, `/build-it` and `/create-it` stop on it, even mid-`/work`, ask you to sign in, and run the round again once you have; nothing falls back. On Antigravity, a signed-out `agy` stops the run before the `claude` CLI is tried, and the line names both CLIs when `claude auth status` says the CLI is signed out too. agentm's machinery doctor gains a matching `cross-review-logins` row.
- **Docs: how to try a change and release it.** A new how-to, *Try a change and release it*, follows a crickets change from a dev session through a candidate on `rc` to the release on `stable`, with the rollback. *Install crickets plugins* loses its note that `stable` still cloned crickets, which v9.0.0 fixed (agentm task 211, close-out).

### Internal

- **The real-agentm tests find agentm the way the runtime does.** `test_project_homes` and `test_agentm_bridge_tracker` looked for agentm in the `~/Antigravity/agentm` clone. They now use `$AGENTM_SCRIPTS_DIR`, then `$AGENTM_HOME`, then the installed release, and never a clone. The mixed-version CI job had failed on every pull request since agentm v10.12.0 became the latest release: `test_project_homes` skipped because it could not find agentm, and the job counts that skip as a failure (agentm task 211, close-out).

## [v9.0.0] — 2026-12-05 — Major: install from stable, with no clone

Paired with [agentm v10.12.0](https://github.com/alexherrero/agentm/releases/tag/v10.12.0), which ships first. crickets installs from the `stable` branch and nothing it runs looks for a clone: every plugin finds agentm through `AGENTM_HOME`, then agentm's installed release, and a new blocking gate, `check-no-clone-path`, keeps it that way (agentm task 211). Token spend is counted once and every served model has a price, the cross-model reviewer answers from the review material, and a `PostToolUse` hook's output reaches the model on Antigravity. Major because the clone lookups are gone: a machine that ran crickets against an agentm clone needs agentm 10.12.0 or later installed from a release.

### Removed

- **No plugin looks for a clone of agentm or crickets** (agentm task 211; `code-review` 2.3.4, `conventions` 1.0.4, `design` 2.0.4, `developer-safety` 0.7.6, `development-lifecycle` 2.3.5, `diagnostics` 0.1.11, `github-projects` 0.6.5, `obsidian-vault` 0.4.4, `privacy` 1.0.3, `research` 0.3.2, `tokens` 0.10.4, `wiki` 1.0.3). `agentm_home.py` finds agentm through `AGENTM_HOME`, then `~/.local/share/agentm/current`, and nothing else; the clone recorded in agentm's install state and `~/Antigravity/agentm` are no longer tried. Outside a crickets checkout, the commit-message gate reads the slop rule pack from the installed wiki plugin instead of a sibling `../crickets` checkout. To run against a working copy of agentm, name it in `AGENTM_HOME`.

### Added

- **`check-no-clone-path`, a blocking gate** in `check-all.sh` and CI. It fails on any line under `src/` or in `bootstrap.sh` that names a development clone, `crickets-live`, `source_clones` or `installer_source`, unless the line carries `clone-path-ok: <reason>`. agentm carries the same gate.

### Fixed

- **Claude Opus 5 and Claude Fable 5.1 have prices** (`tokens` 0.10.3). Both are still served, but `pricing.py` had no row for `claude-opus-5` or `claude-fable-5-1`, so agentm's cost rollup counted their sessions at $0 and its digests listed them as unpriced: 126 `claude-opus-5` sessions up to 2026-11-21 and 34 `claude-fable-5-1` sessions up to 2026-10-31. Those totals now land in the windows where they were spent. They are now $5/$25 per MTok with cache reads at $0.50, and $10/$50 with cache reads at $0.25, from the Claude API reference.
- **The cross-model reviewer answers from the review material instead of investigating the repo** (`code-review` 2.3.2). `agy -p` is a full agent, and print mode asks no permission, so on agentm task 209 it spent every review's 300 s print timeout running git and reading files in the caller's worktree, and every cross-model pass degraded to a same-model reviewer. `cross-review.sh` now opens each prompt with a line saying to answer from the material alone and call no tool, and runs `agy` from a fresh empty temp folder, removed afterwards. That folder holds a `.agents/hooks.json` whose `PreToolUse` hook denies every tool, which `agy` enforces, so the line is backed by a real block. Live on agy 1.5.21, five `high`-tier reviews of 14 to 72 KB made no tool call. Four answered in 105 to 269 s; one ran out the 300 s timeout while still thinking, which is the model's time, not tool use.
- **Token spend is counted once, and an unknown price is no longer free** (task 208; `tokens` 0.10.0 and 0.10.1, `3d465b41`). Claude Code writes one transcript line per content block and repeats the message's usage on each, so `analyzer.py` counted about twice the tokens; it now counts each `message.id` once, and so does the status-line meter. `pricing.py` strips a `-YYYYMMDD` suffix and can answer "no price" instead of $0. `session_cost_reader.py` returns one record per session with its tokens, so `fanout_cost_gate.py` can leave unpriced sessions out of its average; a model with no price and no priced session now asks for confirmation instead of passing as $0.
- **A session in a worktree has its cost captured** (`tokens` 0.10.1, `development-lifecycle` 2.3.3). Claude Code names a transcript folder by replacing every character but letters and digits; `session-cost-capture` (both scripts) and `compact-nudge-resume` replaced only some of them.
- **A `PostToolUse` hook's output reaches the model on Antigravity** (`developer-safety` 0.7.5, `development-lifecycle` 2.3.3, `obsidian-vault` 0.4.2). `agy` rejects the answer that carried it. The hook adapter queues the text and hands it to the next model call. The adapter also maps `agy`'s write and edit tools to `Write` and `Edit`.

### Removed

- **`session-cost-capture` on Antigravity** (`tokens` 0.10.0). It reads `~/.claude/projects`, so it never captured anything there.

## [v8.2.0] — 2026-11-26 — Minor: Antigravity cross-review and workflow support, and design-governed reviews

Cross-model review on Antigravity asks Claude through `agy` and falls back to local `claude -p`, reviewers read the designs governing each changed file, and Antigravity plugins rewrite `${CLAUDE_PLUGIN_ROOT}` to a `$HOME/.gemini/config/plugins/<slug>` fallback and support `read_file` alongside `view_file`. Minor because `code-review` 2.2.0 and 2.3.0 add new user-visible capabilities: `code-review` 2.3.1, `development-lifecycle` 2.3.2, `design` 2.0.2, `developer-safety` 0.7.4, `diagnostics` 0.1.9, `github-projects` 0.6.3, `maintenance` 0.3.1, `obsidian-vault` 0.4.1, `privacy` 1.0.1, `tokens` 0.9.2, and `wiki` 1.0.1. Lands in [PR #295](https://github.com/alexherrero/crickets/pull/295), [#296](https://github.com/alexherrero/crickets/pull/296), [#297](https://github.com/alexherrero/crickets/pull/297), and task 106 (`ced019e4`, `7514160c`).

### Added

- **On Antigravity, the cross-model reviewer is Claude, with your Claude Code quota as the fallback** (`code-review` 2.3.0, [PR #297](https://github.com/alexherrero/crickets/pull/297)). There the host model is Gemini, so `cross-review.sh` now asks Claude through `agy` first. When `agy` gives no review, because its small Claude quota is spent, it timed out or it is missing, the script runs the local `claude -p` in safe mode with no tools, stopped at the tier's timeout. Only when both fail does it print the `CROSS-REVIEW-DEGRADED` line, naming both. The host is detected from `ANTIGRAVITY_AGENT` (without `CLAUDECODE`), or set with `CROSS_REVIEW_HOST`; `CROSS_REVIEW_CLAUDE_MODEL` picks the CLI's model. Claude Code hosts are unchanged.
- **A reviewer is held to the design that governs the change** (`code-review` 2.2.0, `development-lifecycle` 2.3.1, [PR #296](https://github.com/alexherrero/crickets/pull/296)). The plan-1 re-test missed bugs whose deciding rule lived in a design page, which `review_material.py` never read. RULES now also take the Locked design calls and up to 8 paragraphs from the `Design` (or a living design's `Current design`) section of each design that governs a changed file. These are the repo's live `wiki/designs/` pages, matched by `governs:`, with only the most specific design counting for each path, so a design that claims the whole tree speaks only where nothing narrower does. A design kept elsewhere is passed with the new `--design FILE`, which `/build-it` and `/create-it` now do for the vault's living design.

### Fixed

- **Antigravity workflow plugins resolve script paths and handle `read_file` alongside `view_file`** (task 106; `ced019e4`, `7514160c`). Antigravity does not export `CLAUDE_PLUGIN_ROOT`, so `emit_antigravity.py` now rewrites path-bearing `${CLAUDE_PLUGIN_ROOT}` references across emitted skills, references, agents, and rules to `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/<slug>}`, and `check-agy-plugin-shape.py` and `check-dist-references.py` enforce and validate the fallback. `emit_antigravity.py` maps `Read` matchers to `read_file|view_file` and drops the hardcoded `view_file` name from long-body stubs, while `agy_hook_adapter.py` maps both `read_file` (`Path`) and `view_file` (`AbsolutePath`) to `Read` (`file_path`). Bumps all 11 affected groups (`development-lifecycle` 2.3.2, `code-review` 2.3.1, `design` 2.0.2, `developer-safety` 0.7.4, `diagnostics` 0.1.9, `github-projects` 0.6.3, `maintenance` 0.3.1, `obsidian-vault` 0.4.1, `privacy` 1.0.1, `tokens` 0.9.2, `wiki` 1.0.1).
- **A working tree whose new folder is its own git repository is reviewable** (`code-review` 2.1.1, [PR #295](https://github.com/alexherrero/crickets/pull/295), closes [#288](https://github.com/alexherrero/crickets/issues/288)). `review_material.py --worktree` listed such a folder but `git diff --no-index` read nothing from it, so a change made only of it stopped with "nothing to review". It now shows the folder as the gitlink `git add` would stage (`Subproject commit <sha>`), built in a throwaway copy of the index so the real one is untouched. A folder that is a repository with no commit still gives nothing, as it does in git.

## [v8.1.0] — 2026-11-24 — Minor: the loop's tools close the gaps its first real run found

The first real run of `/spec` and `/build-it` on a small fix, plus `/build-it --check` on an existing PR, found six places where the loop's own tools got in the way. They are fixed here. The loop record can hold the operator's decision, the direction check stops only for a wrong approach, reviewers no longer read the generated `dist/` copies, and the commit hook finds its rules again. It also fixes the file-name reading behind reviewers' rule matching and the leftovers from v8.0.0. Minor because `loop_record.py decide` is new: `development-lifecycle` 2.3.0, `code-review` 2.1.0, `developer-safety` 0.7.3, `conventions` 1.0.2 and `tokens` 0.9.1. Lands in [PR #292](https://github.com/alexherrero/crickets/pull/292), [#293](https://github.com/alexherrero/crickets/pull/293) and [#294](https://github.com/alexherrero/crickets/pull/294).

### Fixed

- **Shipped prose no longer names the retired `/spawn-worker` and `/integrate-worker`** (`developer-safety` 0.7.2, `development-lifecycle` 2.2.1, `conventions` 1.0.2). The worktree snippet, `/plan`, `preflight_reconcile.py`, `ship-release` and `version-bump-required` name `/work`'s worktree opt-in instead, and say each plan's PR bumps the groups it changes, since there is no integrator. A test keeps the names out of `src/` and both hosts' `dist/`.
- **`pricing.py`'s Sonnet 5 note matches the current rate** (`tokens` 0.9.1). The reference lists `claude-sonnet-5` at $2 / $10, so the note predicting a $3 / $15 rate from 2026-09-01 is gone. The rates themselves were already right.
- **The loop record can hold the operator's call** (`development-lifecycle` 2.3.0). `loop_record.py decide` records a decision on a pass that still has a real finding: a go-ahead past a direction finding, or an accepted round-3 fix. The pass then reads `decided` and the done-check accepts it, where before it read `continue` or `escalate` and the done-check could never pass. Recording a Done-when line again now replaces its earlier entry, so the report counts each line once.
- **The direction check stops only for a wrong approach** (`development-lifecycle` 2.3.0). A detail inside an approach that stands is corrected and rechecked without asking you; a finding that the approach can't meet the spec still stops the run.
- **Reviewers no longer read generated copies** (`code-review` 2.1.0). `review_material.py` leaves out files marked `linguist-generated` in `.gitattributes`, and says which on stderr. crickets marks `dist/` and the root marketplace file, which about halves a typical review's material. It also pins git's output, so your own `diff.noprefix` or `core.quotePath` can't change what it reads.
- **The commit hook finds its rules again** (`developer-safety` 0.7.3). An installed `commit-msg-gate` was a snapshot still looking for the pre-v8 rule pack, so it skipped its banned-words check. Its shim now runs the gate from a crickets checkout when it finds one.
- **Reviewers' rule matching sees files whose names have a space or a non-ASCII character** (`code-review` 2.0.1, #288). `review_material.py` read file names from the `diff --git` header, which can't hold a space and which git quotes for other characters, so those files never reached the rules match. It now reads each file's name from the lines git writes for it and turns quoted names back into real ones.
- **Seven wiki links point to where the files live now.** The GitHub-CI, Releasing-Conventions, Status-Line-Meter and Token-Audit pages linked to group folders that were renamed before this release.

## [v8.0.0] — 2026-11-23 — Major: crickets ships only what someone uses

Plan 3 of 3 from the build-it / create-it design, and the last. The recoverability doctrine lives in one place, the `recoverability` skill, and `/work`, `/bugfix` and `/release` carry a short summary pointing to it. Twenty commands, agents and skills nobody had used since June retire. `privacy-review` merges into `pii-scrubber`, and the wiki group comes down to `wiki-author` and its commands. Scripts with no caller go, and the model ids crickets names are the current Claude 5.x ones. Shipped commands, agents and skills go from 52 to 32. Major because commands, agents and skills go away: `development-lifecycle` 2.2.0, `code-review` 2.0.0, `design` 2.0.1, `conventions` 1.0.1, `privacy` 1.0.0 and `wiki` 1.0.0. Paired with [agentm#986](https://github.com/alexherrero/agentm/pull/986), which renames agentm's `diataxis-author` references to `wiki-author`.

### Changed

- **The recoverability doctrine has one home** (`developer-safety` 0.7.0, `development-lifecycle` 1.6.0; step 1 of the dead-weight plan). `/work`, `/bugfix` and `/release` no longer each carry the same 405-word doctrine block. Each has an 80-word "Recoverability gate" summary that works without `developer-safety` installed. The summary says recoverable actions are announced and proceed, unrecoverable ones stop and confirm, and an unresolved decision stops and asks. It also says the worktree, PII and co-author rules are unchanged, and points to the `recoverability` skill. That skill is now the full doctrine, down from 1,400 words to about 790.
- **`privacy-review` merges into `pii-scrubber`** (`privacy` 1.0.0, a major bump because a skill goes away; step 4). `pii-scrubber` has a "Privacy review of a diff (on request)" section. It keeps the ten-practice table, the Semgrep pre-pass and the `PRIVACY-RISK` / `NO PRIVACY ISSUES FOUND` contract. The push-time scan is unchanged.
- **`testing-strategy`'s checks join the correctness pass** (`code-review` 2.0.0; step 4). `cross-review.sh` and `adversarial-reviewer` now check for unproven tests. One is a claimed behaviour with no test that fails if the claim is false. Another is a bug-fix regression test never shown to fail on the pre-fix code in the real failure's shape. The third is an assertion too generic to name the behaviour. `security-auditor` stays the security pass.
- **The wiki group is one skill and its commands** (`wiki` 1.0.0, `developer-safety` 0.7.1; step 5). `wiki-author` (0.2.0) now ships on both hosts. It carries:
  - the six-section rules and the page templates;
  - the voice files, and the scripts `check-wiki`, `check-slop`, the voice-floor gate and `commit-msg-gate` read.

  `/wiki-watch` (0.2.0) carries the watcher's cycle and ships on both hosts. On Antigravity, reinstall `wiki` from `dist/antigravity/plugins/`. Installed copies of the `commit-msg-gate` hook skip their slop check until the plugin is updated. Paired with alexherrero/agentm#986, which renames agentm's `diataxis-author` references to `wiki-author`.
- **Current model ids** (`tokens` 0.9.0, `development-lifecycle` 2.2.0, `design` 2.0.1; step 7). The routing table and the recommended-model lines name Claude Opus 5.5, Sonnet 5.5, Haiku 5.5 and Fable 5.2. The `worker` and `evaluator` agents pin the `sonnet` alias. `pricing.py` adds their rates and keeps the older rows so old transcripts still price. Haiku 5.5's cache-read rate is derived at 0.1× input, because it isn't published.

### Removed

- **Unused development-lifecycle commands and agents** (`development-lifecycle` 2.0.0, a major bump; step 2). `/ci-cd`, `/launch`, `/deprecate`, `/observe`, `/orient` and `/queue-status-lite` are gone, with `queue_status.py`. So are the `project-manager`, `tech-lead` and `researcher` agents. `/open` is the one way to open a project, and `worker` is the one coordinator role. Nothing had used any of them since June.
- **`/document-decision`, the `adr` skill, `agentic-engineering` and `testing-conventions`** (`design` 2.0.0, `conventions` 1.0.0; step 3). Decisions now amend a living design's log. The conventions rules point at agentm's `AGENTS.md` and `harness/principles.md` instead of `agentic-engineering`. The `testing-conventions` capability goes, along with the `conventions_domain.py` resolver.
- **`diataxis-author`, the `wiki-watch` skill, `diataxis-evaluator` and `style-scope-evaluator`** (`wiki` 1.0.0; step 5). The `/diataxis` sub-commands go with them: migrate, classify, relocate, repair, capture, promote, author and check. Voice lessons are edited in the vault by hand.
- **Scripts nothing called** (`development-lifecycle` 2.1.0, `maintenance` 0.3.0; step 6). Gone:
  - `fanout_announcement.py` and `check-plan-grounding.py`;
  - the bridge's `workflow-persona` verb;
  - maintenance's `content_refresh`, `cve_security_patch`, `deps_currency` and `tech_debt_inventory`, and the `agentm_bridge.py` only they used.

  Scripts that still have a caller stay, and a test names them.

### Internal

- **What the cleanup took out** (step 8). The shipped commands, agents and skills went from 52 to 32, and their listing descriptions from 2,562 to 1,426 words. `/work` went from 4,795 to 4,473 words, `/release` from 1,815 to 1,493 and `/bugfix` from 1,827 to 1,505. `scripts/test_dead_weight_retired.py` checks that every retired piece is gone from `src/` and both hosts' `dist/`.
- **The wiki says what replaced each retired piece** (step 8). The how-tos for `/launch`, `/observe`, `/ci-cd`, `/deprecate` and `/queue-status-lite` are gone, and so is the style-learning-loop reference. Live pages point to `wiki-author`, `/open`, `worker`, `pii-scrubber` and `/build-it`. Pages under `wiki/designs/` get an amendment-log entry; their bodies wait for the wiki migration.
- **CI's `aggregate` job lists a PR's files through the paginated files API.** `gh pr diff` is refused by GitHub once a PR touches more than 300 files, which this plan's PR did.

## [v7.0.0] — 2026-11-22 — Major: the pipeline lets go of what the loop replaced

Plan 2 of 3 from the build-it / create-it design. The phase commands keep only what the loop still needs: the `/review` phase, `/doubt`, crickets' `/code-review` and `/simplify` and the `test-engineer` agent retire into `/build-it`'s passes and `/build-it --check`; wiki updates and board sync leave `/plan`, `/work`, `/release` and `/bugfix` and run on request or on a schedule; personas, routed dispatch, fan-out announcements, `features.json` and the design-divergence hooks go. The phase commands get 15–32% shorter (`/work` 5,708 → 4,795 words, `/plan` 3,301 → 2,458, `/release` 2,652 → 1,815, `/bugfix` 2,207 → 1,827). Major because commands go away: `development-lifecycle` 1.5.0 and `code-review` 1.0.0. Plan 3 (dead-weight cleanup) follows.

### Changed

- **Board sync leaves the pipeline** (`development-lifecycle` 1.2.0, `github-projects` 0.6.2; step 3 of the let-go plan). `/plan`, `/work`, `/release` and `/bugfix` no longer probe for the board plugin, post a kickoff, progress or closeout, write `board-items.json` or run `planner-maintain`. A project that keeps a board runs the `report-board-drift` cycle on a loop or cron and `planner-maintain` to fix what it finds. `/work` logs an out-of-scope finding as a `FOLLOW-UP:` line in `progress.md`. `/release`'s arc coalescence checklist still checks that the issues a release names are closed, and `/setup` still offers to create a board once. `development-lifecycle` no longer declares an enhance onto `github-projects`' board sync.
- **Wiki updates leave the pipeline** (`development-lifecycle` 1.1.0, `wiki` 0.13.6; step 2 of the let-go plan). `/plan`, `/work`, `/release`, `/bugfix` and `/setup` no longer dispatch the `documenter` or probe for the wiki plugin, and `/release` no longer waits on docs. Docs are an opt-in pass: run `wiki-author` when a page should change, let `wiki-watch` catch up on a schedule in a repo that keeps a wiki, and run `/wiki-init` to start one. `/work` edits `wiki/` only when a step names the page. The constraints and steps that did the dispatch keep their numbers as one-line notes, so references such as "constraint 4" still hold.

### Removed

- **`/doubt`, crickets' `/code-review` and `/simplify` retire, and the `test-engineer` agent goes** (`code-review` 1.0.0, a major bump because commands go away; `development-lifecycle` 1.5.0; step 6 of the let-go plan). `/build-it --check <PR number | A..B | diff file>` reviews a change someone already made, and `/build-it`'s simplicity pass does what `/simplify` did; Claude Code's built-in `/code-review` and `/simplify` stay for ad hoc use. The missing-test lens moves into the correctness pass: `cross-review.sh`'s prompt and `adversarial-reviewer`'s checklist ask for a behaviour change with no test that would catch its regression, and `/build-it` counts one as a real finding. `security-auditor` stays the conditional pass. On Antigravity, reinstall `code-review` from `dist/antigravity/plugins/` to drop the old skills.
- **`features.json` and the design-divergence hooks retire** (`development-lifecycle` 1.4.0, `conventions` 0.12.4; step 5 of the let-go plan). `/plan`, `/release` and `/setup` no longer read, seed or write `features.json`; the plan's tracker records what is done. Hook 3 (`/plan`'s `check-plan-grounding.py` self-check), Hook 4 (`/work`'s design-divergence note), Hook 5 (`/release`'s locked-call reconciliation) and Hook 7 (`/release`'s `touches_architecture` prompt) are gone, and the plan template drops `touches_architecture`: each step's anchor, direction check and done-report cover the same ground, and every review pass already reads the plan's locked design calls. `/plan` still resolves the governing design (and then the vault) and records `parent_design_doc`. `ship-release`'s checklist, the `coalescence-gate` rule and the `features.json` reference say the same.
- **Personas, token-audit routed dispatch and fan-out announcements leave the phase commands** (`development-lifecycle` 1.3.0, `conventions` 0.12.3, `tokens` 0.8.4; step 4 of the let-go plan). `/work`, `/plan` and `/bugfix` no longer ask agentm for a workflow-step persona. The `explorer` dispatch in `/work` and `/bugfix` names `sonnet` (the model the routing table gave it) instead of probing token-audit and printing a fan-out announcement line, and `/plan`'s step template drops the `Work-type` and `Tier hint` fields; the build-it / create-it loop names a model for each pass. A plan that still carries those fields keeps parsing. `/work`'s stop after three consecutive failures on one gate stays. `coordinator-dispatch` and `/token-audit`'s routing section now say the phase commands no longer print the announcement.
- **The `/review` phase retires** (`development-lifecycle` 1.0.0, a major bump because a command goes away; `wiki` 0.13.5, `conventions` 0.12.2; step 1 of the let-go plan). Review now runs inside `/work`: each step's loop runs its direction check, review passes and done-check. To review a change someone already made, run `/build-it --check <PR number | A..B | diff file>`; it reports and never fixes. `/bugfix`'s Verify runs `/build-it --check` on the fix, and `/release` no longer asks for "`/review` resolved". On Antigravity, reinstall `development-lifecycle` from `dist/antigravity/plugins/` to drop the old skill.

### Internal

- **The wiki says what replaced each retired piece** (step 7 of the let-go plan). The how-to for crickets' `/code-review` now covers `/build-it --check` (same page name, so links hold), the first-review tutorial runs `/build-it --check`, and the `/doubt` and `/simplify` how-tos are gone. Reference, how-to, explanation and architecture pages and six diagrams no longer show `/review`, the documenter or board sync at phase boundaries, personas, routed dispatch, `features.json` or the design hooks as current. Pages under `wiki/designs/` wait for the later wiki migration.

## [v6.0.0] — 2026-11-21 — Major: the build-it / create-it loop, and the old design standard retired

**MAJOR.** Every task now runs one loop: anchor it to a spec, size it, check the direction, make it, run the repo's own checks, then review passes until nothing real is left, and end with a done-report. `/build-it` runs that loop for code and `/create-it` for art, sound, UI look and prose, graded against a reference. `/spec` writes the anchor, `/plan` tags every step with its anchor, profile and size, and `/work` runs the loop for each step. Cross-model review picks its Gemini model by tier, and the prose pass refuses a revision longer than the original. Major because commands go away: the old design standard is retired (`design` 1.0.0), `/design` now writes one living design note, and the six-section `/spec` and `/interview-me` are gone. The release also makes crickets load and run on Antigravity 1.4, gives read-only agents a `tools:` allowlist, keeps agentm's memory recall out of cross-model review, stops hashes and LFS pointers tripping the PII scan, and retires `learn-forward` and `codebase-improvement`.

### Added

- **`vault_designs.py` finds a project's living designs in its vault, and `/plan` and the session-start hook use it** (`development-lifecycle` 0.58.0; step 12 of the build-it / create-it loop plan). `vault_designs.py find <target>` prints the live note (`status:` `active` or `launched`) that governs a repo path or an area name: a `governs:` entry that is the target or a folder above it scores 10, the area name equal to the note's slug or an alias scores 5, each matching tag scores 1 (the generic tag `design` never counts), and a note needs 2 to match; a tie goes to the newer `updated:`, so the same notes always give the same answer. `list` prints the live notes, newest first. It reads only frontmatter and writes nothing; exit 3 means no designs folder (agentm absent or no vault). `/plan` step 1b tries it when agentm's resolver finds no `wiki/designs/` page, and the session-start hook prints up to four vault design paths beside the repo's launched pages, with a 3-second timeout so boot never waits on agentm. `scripts/test_vault_designs.py` (29 tests) and `scripts/test_session_start_vault_designs.py` (14, driving the real `.sh` and `.ps1` hooks against a stub `project_homes.py`).
- **`/create-it`: the loop for art, sound, UI look and prose** (`development-lifecycle` 0.56.0; step 9 of the build-it / create-it loop plan). It runs `/build-it`'s shape against something that already exists. The anchor is a spec with a `reference/` folder and a 5 to 10 line likeness list; a run with no human and no reference stops instead of guessing. Then size, a direction check on the `high` tier that pauses on a wrong direction, make, and `asset_checks.py` on every PNG and WAV (a difference from the reference is looked at, not an automatic fail; whatever the tool skipped lands in Not checked). The passes run one at a time: likeness (the `evaluator` on Sonnet reads the paired images, one rubric item per likeness line, each failure cited to its line in the spec), craft (the `default` review tier over the measurements and text, stated plainly as not seeing pixels or sound) and, for prose only, voice (`prose_pass.py` on the `wording` tier, with a fact guard per fact; a revision that comes back longer than the original is not accepted). The done-report carries the paired images and a playtest checklist, and general playtest feedback is offered back as one new likeness line, never added unasked. A degraded cross-model or prose pass is announced and redone on a Sonnet reviewer. No agentm call is on the required path. `scripts/test_create_it_wiring.py` (26 tests) checks every helper, verb and flag the command names, that the likeness-list size and section names are the spec's, that the report headings it promises are the ones `loop_record.py report` writes, and that the voice model is the wording tier's.
- **`asset_checks.py`, the free checks for create-it** (`development-lifecycle` 0.55.0; step 8 of the build-it / create-it loop plan). `asset_checks.py check MADE [--reference REF]` measures a PNG or WAV with the standard library alone and compares it to its reference. For a PNG: width and height, frame count (an APNG's own count, or a sprite sheet cut by `--grid 8x1` or `--frame-size 32x32`), how many frames are empty, and every distinct colour; against a reference it names a size mismatch, a frame-count mismatch, new colours and missing colours. For a WAV: length, sample rate, channels, peak and RMS in dBFS; against a reference it names a rate or channel mismatch, a length off by more than 5% and a level off by more than 3 dB (both adjustable). With `--out-dir` and ImageMagick (or ffmpeg) installed it also writes a side-by-side image; with ffmpeg it writes a spectrogram for each WAV. Anything it cannot do (an interlaced or very large PNG's palette, a float WAV, a JPEG, a missing tool) is listed under `skipped` rather than dropped. Exit 0 is clean, 1 is a difference, 2 is an unreadable file. `scripts/test_asset_checks.py` (50 tests) builds every PNG and WAV inside the test (all five PNG filters, colour types 0, 2, 3, 4 and 6, bit depths 1 to 16, APNG, 8 to 32-bit WAV, stereo, silence), runs the tool-missing and tool-failed paths against a fake runner, and, where ffmpeg is installed, one real spectrogram.
- **`/build-it`: the whole loop for code, in one command** (`development-lifecycle` 0.54.0; step 7 of the build-it / create-it loop plan). Anchor (the spec, else `/spec`; with no human to ask, the plan step and its locked design calls), a size call (small, medium or large, `--size` overrides), a direction check on the `high` review tier that pauses and asks the operator when the approach is wrong, make, the repo's own checks (which must pass before any reviewer runs), then correctness and simplicity passes, plus a security pass when the task touches auth, secrets, shell execution or network input. Each pass builds its material with `review_material.py`, reviews it through `cross-review.sh --tier`, sorts every finding (real, tradeoff, misread, noise) with a cited line, fixes the real ones and repeats up to three rounds before handing the operator the open findings. It ends with the done-report and the evaluator's done-check. A degraded cross-model review is announced and falls back to a Sonnet reviewer. `/build-it --check <PR number | A..B | diff file>` runs the same passes and report on a change someone already made; it never edits or fixes. No agentm call is on the required path. `loop_record.py add-security` adds the security pass once the finished diff shows it is needed. `scripts/test_build_it_wiring.py` (23 tests) checks that every helper, verb and flag the command names exists, that every dispatch names a model, and that both hosts get it (a Claude Code command and an Antigravity skill).
- **The done-report, and a done-check grader pinned to Sonnet** (`development-lifecycle` 0.53.0; step 6 of the build-it / create-it loop plan). `loop_record.py report` prints the record as markdown: each requirement met or not with the evidence for it (`requirement` refuses either status without evidence), every pass with its findings, cited lines and dispositions (a real finding nobody has dealt with reads OPEN and is counted in the result line; `dispose` records what was done), a **Not checked** section that is always present (your own `not-checked` items plus every review the size called for that never ran), and, for create-it, the paired reference and made images (`pair`) and a playtest checklist (`playtest`). The `evaluator` agent (0.2.0) now takes `ANCHOR:` and `RECORD:` beside `ARTIFACT:` for a done-check, builds its rubric from the anchor's Done-when lines plus four fixed checks (no open real finding, no escalated or unrun pass, a Not-checked list that hides no requirement, likeness lines accounted for), and carries `model: claude-sonnet-5`; its tools stay read-only. `scripts/test_loop_record.py` grows to 72 tests with golden reports for a build-it, a create-it and a clean-run record under `scripts/fixtures/loop_record/`; `scripts/test_evaluator_done_check.py` pins the manifest, the model and the shared wording.
- **`loop_record.py` keeps the loop's books** (`development-lifecycle` 0.52.0; step 5 of the build-it / create-it loop plan). `loop_record.py passes --profile build|create|both --size small|medium|large` lists, in order, the reviews a task runs: small runs none (free checks only); medium runs direction, the profile's first pass and the done-check; large runs direction, every pass and the done-check. `--security` adds the security-auditor after correctness, `--prose` turns on create-it's voice pass (`--no-voice` turns it off). Each review carries its `cross-review.sh` tier: direction `high`, correctness `default` at medium and `high` at large, voice `wording`, the rest `default`. The record is one JSON file at a path the caller gives: `init`, `open-round`, `add` (a class of real, tradeoff, misread or noise, and a cited `path:LINE`; a finding with no line is refused), `stop` and `status`. `stop` answers per pass: done when the latest round has no real finding, escalate (exit 3) when round 3 still has one, otherwise continue; a fourth round is refused. `status` also flags doubt theater: two or more rounds that came back with findings while the record holds no real one. Standard library, no agentm. `scripts/test_loop_record.py` has 52 tests.
- **`review_material.py` builds what a reviewer is shown** (`code-review` 0.6.0; step 3 of the build-it / create-it loop plan). `review_material.py --range A..B | --worktree | --pr N | --files PATH...` prints `=== ARTIFACT ===`, `=== CONTRACT ===` and `=== RULES ===`, in that order, ready to pipe into `cross-review.sh` (which takes it unchanged). `RULES` is drawn from the anchor first (a spec's Rules with their sources; else a plan's Locked design calls and Constraints; plus any Likeness list), then from the `AGENTS.md` / `CLAUDE.md` paragraphs that share the most terms with the changed paths and identifiers, rarer terms counting more. It stops at 40 lines (`--max-rule-lines`) and at the tier's byte ceiling (`--tier`, pinned to `cross-review.sh`'s table by a test). The same inputs give the same `RULES`. It reads no reasoning and takes no suspected bug as input; with no anchor, `RULES` is empty and says why. Standard library, no agentm. `scripts/spec_doc.py` ships in `code-review` as a byte-identical copy (a cross-plugin import cannot work at runtime), pinned by `test_spec_doc.py`. `scripts/test_review_material.py` (31 tests) runs against a fixture git repo, including a run through `cross-review.sh` with a stubbed `agy`.
- **`/spec` writes the anchor every task is graded against** (`development-lifecycle` 0.51.0, `design` 0.12.0; step 2 of the build-it / create-it loop plan). One spec per task, in the same sections every time: Goal, Done when, Rules (each quoted with its source), Not doing, Open questions; a create spec adds a `reference/` folder and a 5–10 line likeness list. It asks at most 5 batched questions and only when the brief is ambiguous, proposes (never writes) a line for the living design when the task settles something, and takes one operator approval. `scripts/spec_doc.py` (standard library, no agentm) renders and parses the file, computes where it goes (`spec.md` beside the task's `plan.md`; `spec-<slug>.md` in the project when one spec covers several tasks; `.harness/spec-<slug>.md` with no vault), and checks the shape: every Done-when line names something to look at, every rule names its source, and Open questions lists blocking questions only. `scripts/test_spec_doc.py` (34 tests) covers the round trip, all three placements and each shape rule; `scripts/test_spec_wiring.py` pins the command's prose against the helper and the removal below; `scripts/wiring_checks.py` holds the unguarded-agentm-call and dispatch-names-a-model checks the later loop commands reuse.

### Changed

- **`/plan` tags every step and `/work` runs the loop** (`development-lifecycle` 0.57.0; step 11 of the build-it / create-it loop plan). `/plan`'s interview step is now the spec step: it runs `/spec` for the task (`--plan <the plan>`, `--multi` for a spec shared by several tasks), takes the plan's success criterion from the spec's Done when and its out-of-scope from Not doing, and no longer points to `/interview-me` or the old six-section `/spec`. Each step gains `**Anchor:**` (the spec's path), `**Profile:**` (`build`, `create` or `both`) and `**Size:**` (`small`, `medium` or `large`, with the size rules written once). `/work` reads the tags and runs the step's loop by pointing at `/build-it` or `/create-it` rather than copying them: the direction check runs before any code, inside the safety pre-check, for medium and large steps (a real finding is a stop trigger like any other); the loop's free checks are the step's gates, run once; the review passes follow once those are green; and the step's done-report is pasted into `progress.md` under its completion line. A step with none of the tags is a legacy step and runs as `build`, `medium`, anchored to the plan. `/work` grew by 161 words. `scripts/test_work_loop_wiring.py` (20 tests) pins the template fields and their order, `/plan`'s call to `/spec`, `/work`'s pointer, the legacy default in both commands, that `/work` stays under 300 words of growth, and that none of the loop's own mechanics are copied into it; `test_plan_steps_heading_parity.py` gains five tests showing the four plan parsers read a tagged step exactly as an untagged one.
- **The prose pass no longer accepts a longer revision, and asks Gemini 4 Hydrogen (High) by default** (`design` 0.13.0; step 10 of the build-it / create-it loop plan). `prose_pass.py` counts the words after the frontmatter: a revision with more than the original is a contract violation, so it gets the one retry (the retry prompt now says "cut, never add" beside the named violation) and then the `PROSE-PASS-DEGRADED` exit, like a broken heading or a leaked fact guard. The task header states the rule from the first call, and the section-by-section fallback applies it per section. The default model moves from Gemini 4 Argon (High) to Gemini 4 Hydrogen (High), the `wording` tier of `cross-review.sh`; `scripts/test_prose_pass.py` pins the two together so they cannot drift, and `--model` and `PROSE_PASS_MODEL` still win. The tests gain the length rule's unit cases, a stubbed pass that comes back longer (retry, then exit 2) and one that cuts on the retry (exit 0), and the fake `agy`'s served-model list now includes Hydrogen.
- **Cross-model review picks its model by tier** (`code-review` 0.5.0; step 1 of the build-it / create-it loop plan). `cross-review.sh` takes `--tier default|high|wording` (or `CROSS_REVIEW_TIER`; the flag wins). `default` asks Gemini 4 Neon (Medium) with the 180s print timeout and 50 KB ceiling; `high` asks Neon (High) with a 300s timeout and an 80 KB ceiling, for direction checks and large-task correctness; `wording` asks Gemini 4 Hydrogen (High), for wording and voice only. Gemini 4 Argon (High) is no longer the default. `CROSS_REVIEW_MODEL` still wins over any tier, and the new `CROSS_REVIEW_TIMEOUT_SECS` joins `CROSS_REVIEW_MAX_BYTES` as an override (a malformed value is ignored with a note on stderr). An unknown tier or argument exits 2 before `agy` is called. The `high` ceiling is set from the Argon timing curve and is not yet measured on Neon; the plan's model re-test confirms or moves it. `test_cross_review_degradation.py` gains `TierTests` (each tier's model and timeout through a stubbed `agy`, flag over environment, overrides, malformed values, unknown tier) and its tier-ceiling stand-ins now redefine the new `tier_defaults` function.

- **The `vault-git` design now records what runs, and the plugin it proposed is closed as not needed** (operator ruling of 2026-11-03). [`crickets-vault-git`](wiki/designs/crickets-vault-git.md) proposed a plugin that made a private GitHub repo the vault's transport; it was never built. The page now describes the setup in use: the AgentM daemon commits `~/Vault` to its own git repository, a launchd job pushes it to a private Gitea remote on the home NAS every four hours and verifies each push, and Google Drive mirrors the folder as files. `status: proposed` → `launched` with `governs: []`. The Designs index, Architecture page and Obsidian vault backend page now describe it the same way. Docs only, no plugin version change.

### Removed

- **The old design standard is retired, and `/design` does one job** (`design` 1.0.0, a major bump because commands go away; `development-lifecycle` 0.58.0; step 12 of the build-it / create-it loop plan). `/design` now writes or updates one living design note in the project's vault: objective, current design, open questions, amendment log, found through `project_homes.py` (or `.harness/design-<slug>.md` with no vault), with the body and the amendment entry changed in the same edit. Gone: the template walk, the draft → review → final status gate, the `author`, `translate`, `sequence` and `finalize` verbs, and publishing to `wiki/designs/`; the three templates (`design-doc.md`, `abbreviated-design.md`, `architecture-hld.md`); the five scripts only they used (`design_doc.py`, `design_template.py`, `design_finalize.py`, `design_sequence.py`, `architecture_rung.py`) and the `design` plugin's copy of `sibling_plugin.py`, which only `design_sequence.py` called; and their tests (`test_design_doc.py`, `test_design_template.py`, `test_design_finalize.py`, `test_design_sequence.py`, `test_design_architecture_rung.py`, `test_design_command.py`, the frontmatter-regex parity test, two cases in `test_no_harness_dir.py`). Before deleting each script its callers were checked: `preflight_reconcile.py` kept its own frontmatter regex and list parser (only comments pointed at the old helpers), and the sibling-plugin call-site test dropped the two sites that belonged to `design_sequence.py`. The ADR skill, `/document-decision` and the prose pass stay. Existing `wiki/designs/` pages stay where they are until the wiki migration. `scripts/test_design_retired.py` (16 tests) pins the removals in `src/` and both built hosts, greps every live surface for a removed name, checks the slimmed command's wiring, and shows a design is still found two ways.
- **The six-section `/spec` and `/interview-me` leave the `design` plugin** (`design` 0.12.0). `/spec` had one owner under a different job (a PRD in `<desk>/briefs/`); the new `/spec` replaces it and asks its own questions, so `/interview-me` has no caller left. `/plan` now sends a task with no spec to `/spec`. `scripts/generate.py build` does not delete a file a host no longer emits, so this change was built with `generate.py clean` first; the two stale `dist/claude-code` commands and two `dist/antigravity` skills are gone.

- **`learn-forward` and `codebase-improvement` retire with agentm's forward learning** (`research` 0.3.0, `wiki` 0.13.1; closes [#268](https://github.com/alexherrero/crickets/issues/268)). The operator scrapped forward learning on 2026-10-02, and agentm [#841](https://github.com/alexherrero/agentm/pull/841) deleted `forward_learning.py` and `watchlist_review.py` and archived `resources/watchlist/`. A weekly field brief replaces it. `learn-forward` had no engine left: the bridge found agentm's scripts dir and then raised `FileNotFoundError` on the missing file, so `check-all`'s unit-test gate failed on any machine with a current agentm checkout (CI has none, so it skipped and stayed green). `codebase-improvement` would have recreated the archived folder, and nothing read its findings once `watchlist_review.py` went.
  - `research`: `learn_forward.py`, `codebase_improvement.py` and their tests are gone. `agentm_bridge.py` loses `load_forward_learning_module()`, `run_forward_learning()` and their cache, and keeps only the recall load behind `idea-search`.
  - `wiki`: diataxis-author's `vault_layout.py` drops `watchlist_dir()` and `FEATURE_PROJECT`, which nothing called.
  - The research and reporting designs and the Plugins page drop the scheduled half. The research design's diagram is redrawn without it.

### Fixed

- **Three defects the review of the build-it / create-it loop found** (`code-review` 0.6.1, `development-lifecycle` 0.58.1; [#287](https://github.com/alexherrero/crickets/issues/287)). `review_material.py --worktree` built its artifact from `git diff HEAD`, which never lists an untracked file, so `/build-it`'s passes on a task that adds a new module sent the reviewers an empty artifact; it now adds each untracked, non-ignored file as a new-file diff, and an empty artifact from `--worktree`, `--range` or `--pr` exits 2 with "nothing to review" rather than reaching a reviewer. `vault_designs.py` ranked a bare date (`2026-04-10`) above a same-day timestamp (`2026-04-10T15:30:00Z`), so `list` and `find`'s tie-break picked the older note; it now sorts by date descending with undated notes last. `cross-review.sh` let `CROSS_REVIEW_TIMEOUT_SECS=00` through as a 0-second timeout; it is ignored with a note, as `0` is. Regression tests: four in `scripts/test_review_material.py`, one in `scripts/test_vault_designs.py`, and two more values in `scripts/test_cross_review_degradation.py`.

- **Read-only agents are read-only to Claude Code, not just in their instructions** (`development-lifecycle` 0.50.1, `wiki` 0.13.3). `evaluator`, `diataxis-evaluator` and `style-scope-evaluator` each describe themselves as read-only, but none had a `tools:` line, so Claude Code gave them every tool, `Edit` and `Write` included. A Fable memory-quality sweep found it on 2026-11-20 (AgentM task 206). Each now carries the allowlist its body already stated: `Read, Glob, Grep` for `evaluator` and `style-scope-evaluator`, plus `WebFetch` for `diataxis-evaluator`. The same audit of all 13 shipped agents found `documenter` without a `tools:` line too; its body lists `Read, Write, Edit, Glob, Grep, Bash` and rules out the network, and it now carries exactly that list. The other nine agents already matched their bodies.
  - On Antigravity nothing changes: the emitter still drops `tools:` (Antigravity-Limitations #5), so there these limits remain instructions only.
  - To pick it up, run `claude plugin marketplace update crickets`, then `claude plugin update development-lifecycle@crickets` and `claude plugin update wiki@crickets`. Until then the installed copies still grant these agents every tool.
- **Cross-model review and the prose pass no longer carry agentm's memory vault into `agy`** (`code-review` 0.4.4, `design` 0.11.3). agentm now installs an `agy` plugin that runs its recall hooks on every `agy` call (the session-start brief and a recall before each message). `cross-review.sh` and `prose_pass.py` both shell out to `agy -p`, so with that plugin installed a reviewer judging a diff, and the simplifier rewriting a design doc, would have been handed the operator's always-load set and a recall for their own prompt, and each call would have spent plan quota on it. Both now run `agy` with `AGENTM_AGY_RECALL=off`, the switch agentm's plugin checks; it does nothing when the plugin is absent.
- **crickets works on Antigravity 1.4 again** (`code-review` 0.4.3, `conventions` 0.12.1, `design` 0.11.2, `developer-safety` 0.6.5, `development-lifecycle` 0.50.0, `diagnostics` 0.1.8, `github-projects` 0.6.1, `obsidian-vault` 0.4.0, `privacy` 0.6.6, `tokens` 0.8.3, `wiki` 0.13.2). The Antigravity build was still written for `agy` 1.0.2. On `agy` 1.4.11, `agy plugin validate --strict` failed on 10 of the 13 plugins, and `agy` quietly skipped what it could not read:
  - **Commands never loaded.** `agy` plugins have no `commands/` folder, so `/plan`, `/work`, `/review`, `/release`, `/bugfix`, `/design` and 18 more were dead. Each now ships as `skills/<name>/SKILL.md`. A body over `agy`'s 24 KB skill limit (`/work`, `/design`, and the wiki plugin's `diataxis-author`) keeps its whole text in `references/` behind a short `SKILL.md` that says to read it first. Relative links in a moved body gain the `../` they need.
  - **13 rules never applied.** `agy` ignores a rule with no `trigger:`. Snippets and output styles now get `always_on`, rules get `model_decision`.
  - **Nine agents were skipped.** Their `tools: Read, Glob, Grep` line is not the YAML list `agy` wants, and two named a Claude model tier `agy` rejects. The Antigravity copy drops both lines, so the agent uses the session's tools and model.
  - **Two plugins lost every hook.** `developer-safety` and `tokens` wrote `Stop` as a matcher group; `agy` wants a flat list, and skipped the whole `hooks.json`, `kill-switch` included.
- **Hooks now work on Antigravity instead of running blind.** `agy` 1.4 has a file-based hook surface with a JSON answer contract; crickets hooks speak Claude's (exit codes, plain stdout). A new adapter, `hooks/_agy_hook_adapter.py`, sits between them in every plugin that has hooks and runs the original script unchanged. `kill-switch` now blocks on `agy` (exit 2 becomes a deny carrying its message), `steer` delivers its note on `agy`'s `PreInvocation` once per message, and `coauthor-guard`, `harness-context-session-start` and `conflict-merger-session-start` run on `SessionStart`, which the old build skipped. The last two now list `antigravity` in `supported_hosts`.
  - Watched running inside `agy` 1.4.11: the `kill-switch` block and pass-through, the `steer` delivery, the `PLAN.md` path from `harness-context`, `/queue-status-lite`, and `/development-lifecycle:plan`. The other four hooks are covered by the adapter's tests but not yet watched inside `agy`.
  - A tool hook with nothing to say must print nothing. `agy` reads a bare `{}` from a `PreToolUse` hook as a deny, which the first live run showed by refusing every tool call.
  - `evidence-tracker` and `compact-nudge-resume` stay Claude-only. The PowerShell twins are not wired for `agy`.
  - On `agy`, a bare `/plan` is its own planning mode and wins over the crickets skill. Type `/development-lifecycle:plan`.
  - To pick it up: `bash bootstrap.sh`, or `agy plugin install dist/antigravity/plugins/<name>` for each plugin. The old plugin names (`developer-workflows`, `pii`, `github-ci`, `token-audit`, `wiki-maintenance`, `status-line-meter`) are not removed by an install; `agy plugin uninstall` each one.

- **A model `agy` no longer serves is named in the cross-review marker** (`code-review` 0.4.2). When `agy` 1.4.0 rejects a model, it prints `error: invalid model selection (...): model X is not recognized as a known model ...`, then a list of about 13 models it does serve, and exits 1. `cross-review.sh` kept only the last five lines of `agy`'s stderr, so its stderr showed model names without the error, and the marker said `agy returned no output (exit 1 after 3s, ...)`. That is how the retirement of "Gemini 3.1 Pro (High)" on 2026-10-16 went unexplained until agentm task 191's `/bugfix`. The marker now reads `CROSS-REVIEW-DEGRADED: agy does not serve model '<MODEL>' (see agy models; CROSS_REVIEW_MODEL names another), using same-model reviewer`, and stderr carries `agy`'s error line and its model list.
  - Exit code 1, the marker's shape and the fallback are unchanged, and a rejected model is still not retried. Other failures keep their reasons. `adversarial-reviewer-cross` 0.3.2 lists the new reason in Step 4.
  - To pick it up, run `claude plugin marketplace update crickets`, then `claude plugin update code-review@crickets`. Until then the installed copy reports a retired model as `agy returned no output`.
- **The prose pass reaches Gemini again** (`design` 0.11.1). `prose_pass.py` asked `agy` for "Gemini 3.1 Pro (High)". `agy` 1.4.0 no longer serves that model and rejects the name in about 3 seconds with exit 1. So from 2026-10-16, every `/design` and wiki documenter prose pass printed `PROSE-PASS-DEGRADED: agy call failed` and ran Claude-only. The fallback was announced as designed, but the stderr line said only `agy exited 1 with empty result`. The script now asks for "Gemini 4 Argon (High)", the strongest model `agy models` lists, the same pin `code-review` 0.4.1 gave `cross-review.sh`. A live run on a one-paragraph doc came back simplified by Gemini, exit 0, in 25 seconds, with both fact-guards held.
  - `PROSE_PASS_MODEL` names another model, as `agy models` prints it, without editing the script. An empty value keeps the default, and `--model` beats the variable.
  - When `agy` fails, the stderr line now names the model and quotes the first line of `agy`'s error, such as `is not recognized as a known model`. Exit codes, the single retry and the `PROSE-PASS-DEGRADED` marker are unchanged.
  - To pick it up, run `claude plugin marketplace update crickets`, then `claude plugin update design@crickets`. Until then the installed copy keeps the old model, and every prose pass degrades to Claude-only.

- **Cross-model review reaches Gemini again** (`code-review` 0.4.1). `cross-review.sh` asked `agy` for "Gemini 3.1 Pro (High)". `agy` 1.4.0 no longer serves that model and rejects the name in about 3 seconds with exit 1, so from 2026-10-16 every cross review printed `CROSS-REVIEW-DEGRADED: agy returned no output (exit 1 after 3s, ...)` and ran on the same model. agentm task 191's `/bugfix` found it. The script now asks for "Gemini 4 Argon (High)", the strongest model `agy models` lists. A live run on a planted-bug diff came back as a failing test from Gemini, exit 0, in 13 seconds.
  - `CROSS_REVIEW_MODEL` names another model, as `agy models` prints it, without editing the script. An empty value keeps the default. Set it in your environment or in the `env` block of `~/.claude/settings.json`.
  - Output contract, single retry, exit codes and the `CROSS-REVIEW-DEGRADED` marker are unchanged.
  - To pick it up, run `claude plugin marketplace update crickets`, then `claude plugin update code-review@crickets`. Until then the installed copy keeps the old model and every cross review degrades.
- **A digit run inside a hash, a decimal or a longer number no longer trips the PII scan as a phone number** (`privacy` 0.6.5). `check-no-pii.sh`'s `phone-us` pattern matched any ten digits that started with 2–9, wherever they sat. On pixelton's townsfolk spike it reported 1,215 findings, and none of them was a phone number. They were runs inside sha256 digests and `Cargo.lock` checksums, the digits after a decimal point, such as `1.5828730059`, and long integers, such as `18205000000`. A match now counts only when it stands alone. One that starts with a digit can't follow a hex digit or a dot, and none can be followed by a hex digit or by a dot and a digit. `grep -E` has no look-around, so the scan checks the characters on either side of each match. The spike drops to one finding: a ten-digit seed written alone in a C# array, which can't be told from a phone number.
  - Formatted numbers still fail: `(NNN) NNN-NNNN`, `NNN-NNN-NNNN`, `NNN.NNN.NNNN` and `NNN NNN NNNN`, with or without `+1` in front, `1.NNN.NNN.NNNN`, and ten bare digits, alone or after `+1`. A full stop after a number ends a sentence, so it doesn't stop the number counting.
  - Three shapes stop counting. Eleven bare digits that start with `1` can't be told from a large integer. A number whose only separator is one dot, such as `NNN.NNNNNNN`, is a decimal. And only a space, a dot or a hyphen separates the groups now: the old `[ -.]` was a range from space to dot, so a compact JSON array such as `[NNN,NNN,NNNN]` matched.
  - To pick it up, run `claude plugin marketplace update crickets`, then `claude plugin update privacy@crickets`. The `pre-push` hook runs the scanner from a crickets clone, so pull that clone too.
- **A Git LFS pointer file no longer trips the PII scan as a phone number** (`privacy` 0.6.4). A clone without the LFS objects holds each LFS file as a short pointer, and the pointer's `oid sha256:` line carries the file's digest, so about one pointer in six tripped `phone-us` the same way. That happens in a clone made with `GIT_LFS_SKIP_SMUDGE=1`, which pixelton's AGENTS.md suggests when LFS complains, or in one that can't reach the LFS server; in a cloud clone of pixelton, four art files' pointers were flagged. The line-level allowlist now passes a line that is exactly `oid sha256:` and 64 lowercase hex characters, the form the LFS spec gives it. Like the `sha256` entry below, it must match the whole line. A pointer's `size` line could only match for a file of 2 GB or more, so it is left alone.
- **A sha256 digest no longer trips the PII scan as a phone number** (`privacy` 0.6.3). `check-no-pii.sh`'s `phone-us` pattern matches any run of ten digits that starts with 2–9, and about one random sha256 digest in six holds such a run. It flagged line 7 of pixelton's `art/anchors/street-night.json` on 2026-10-06, and every pixelton art record carries a sha256. The line-level allowlist now passes a line that holds only a `sha256` key and exactly 64 lowercase hex characters, in JSON, YAML or `key = value` form, as it already passed a SHA-pinned `uses:` line. The entry must match the whole line, so it hides nothing else: a phone number on another line, beside other hex, or beside the digest in one-line JSON is still reported. From 0.6.5 a digest written any other way, such as a pip `--hash=sha256:` argument, passes too.
- **A `/handoff` pack's copies no longer answer to their notes' names** (`tokens` 0.8.2). A snapshotted note drops `aliases:` and `slug:` as well as its kind, and `prompts.json`'s `snapshot_kinds` records them. agentm's vault growth audit of 2026-10-03 found pixelton's four charter copies in `desk/` each carrying `slug: _index` and the project's aliases, so a question naming the project could find a stale copy as readily as the charter.
- **A push from a Git LFS repo uploads its objects again** (`developer-safety` 0.6.4). git-lfs installs its hooks into the directory `core.hooksPath` names. With `coauthor-guard`'s machine-wide install active it found the dispatcher there and wrote nothing, so a repo cloned or created on the machine had no LFS `pre-push` hook: `git push` sent the pointer files, left the objects in the local clone, and exited 0. The dispatcher now runs git-lfs's four hooks (`pre-push`, `post-checkout`, `post-commit`, `post-merge`) itself, for a repo that uses LFS and has no hook of its own under that name.
  - A repo uses LFS when its LFS store holds an object. A read-only query such as `git lfs env` stores none, so it does not count. A repo without LFS pays one shell glob per commit and never starts git-lfs. Its push also reads the root `.gitattributes` and makes one `git config` call.
  - A repo whose own `pre-push` never calls git-lfs gets a warning on each push instead of leaving its objects silently.
  - Re-run `install-global.sh` to pick it up: the installed hooks are copies. From now on the SessionStart check warns when the install is older than the plugin.
  - Never run `git lfs update --force` or `git lfs install --force` inside a repo while the global hooks path is set. Either overwrites the dispatcher for every repo on the machine. The dispatcher's first lines, which git-lfs prints when it refuses, now say so; if it happened, re-run the installer.
  - A repo that pushed while the hook was missing needs `git lfs push --all <remote>` once. Later pushes do not go back for the objects an earlier push left behind.
  - `--uninstall` now says that an LFS repo cloned or created under the install needs `git lfs install` before its next push.

### Internal

- **The new loop scripts write UTF-8 and read a float WAV safely on every OS** (CI on the PR for the build-it / create-it loop plan). `loop_record.py`, `asset_checks.py`, `vault_designs.py`, `review_material.py` and `spec_doc.py` (both copies) switch their stdout and stderr to UTF-8 when they start, because a Windows console's cp1252 cannot encode the arrows and dots they print (`loop_record.py report` would have crashed there). `asset_checks.py` reads the WAV `fmt ` chunk to decide whether a file is integer PCM, rather than trusting the `wave` module: Python 3.15 opens a float file and returns its raw bytes, which would have been read as integers and reported as wrong levels. Four tests that assumed POSIX paths, LF newlines or a UTF-8 console now compare paths and newlines as the OS writes them; three tests pin the new behaviour.
- **`lint_src` checks agent tool allowlists.** Every agent must carry a `tools:` line unless its description says "Full tool access" (`tech-lead`, `worker`). An agent that calls itself read-only, in its description or as "read-only by contract" / "a read-only <agent>" in its body, must not grant `Edit`, `Write`, `NotebookEdit`, `MultiEdit` or `*`. It runs wherever `lint_src` already runs: `check-all.sh` and all three CI OSes. Against the old `src/` it reports the four agents above. `scripts/test_lint_src.py` gains 13 tests, including the documenter's shape (a writer that calls its `Bash` read-only is not a read-only claim). `src/SCHEMA.md`, Manifest-Schema and CI-Gates document the `tools` field, and the build-system design records the rule in its amendment log. `test_emit_claude.py` follows the `wiki` bump.
- `scripts/test_cross_review_degradation.py` and `scripts/test_prose_pass.py` each gain an `AgentmRecallTests` case: a fake `agy` (or a patched `subprocess.run`) records `AGENTM_AGY_RECALL` and the test asserts it is `off` even when the caller's environment says `on`. Each fails against the script without the fix.
- **`scripts/check-agy-plugin-shape.py`, a new gate in `check-all.sh` and `tests-linux.yml`.** `agy plugin validate` cannot run in CI (`agy` is not npm-distributed), so this checks the rules it enforces: no `commands/` folder, a valid `trigger:` on every rule, list-style or absent agent `tools:`, no agent `model:`, skill names matching their folder, bodies under 24,000 bytes, and a well-formed `hooks.json` with matcher groups for tool events and flat lists for the rest. Run against the old `dist/antigravity/`, it reports 32 problems; it is clean on the new one.
- `scripts/emit_antigravity.py` rebuilds each plugin folder from nothing, so a folder it stops writing (the old `commands/`) cannot linger in the committed `dist/`.
- `scripts/test_agy_hook_adapter.py` (24 tests) runs the real `kill-switch.sh` and `steer.sh` through the adapter with `agy`'s documented payloads. `scripts/test_emit_antigravity.py` gains tests for commands as skills, long bodies, rule triggers, agent frontmatter, stale folders and link rewriting, and its hook, command and design-opinion tests move to the new shape. `scripts/test_developer_workflows_specs.py`, `test_src_model.py` and `test_emit_claude.py` follow the new skill path, the hook's host list and the two bumped versions.
- `wiki/reference/Antigravity-Limitations.md` strikes the hooks row as resolved and adds three rows: agent tool allowlists, built-in name clashes (`/plan`), and the 24 KB skill limit. It was already over the reference-page word ceiling and stays so; the new sections are the load-bearing record of what was measured. `Compatibility`, `Hooks` and `Per-Host-Paths` are rewritten to match.

- `scripts/test_research_agentm_bridge.py`: the sibling-swap tests load and call a stand-in `recall.py` instead of a stand-in `forward_learning.py`, so the swap stays covered without an agentm checkout. A new test checks that without agentm, recall comes back `None` and a query returns no results, without raising an error.
- `scripts/test_cross_review_degradation.py`: `ModelTests`' retired-model test asserts the whole new marker, `agy`'s error line and its model list on stderr, and no retry; it fails against `code-review` 0.4.1. A new test checks that a failure whose stderr only mentions a model keeps the `agy returned no output` reason.
- `scripts/test_cross_review_degradation.py`: `ModelTests` runs `cross-review.sh` against a fake `agy` 1.4.0 that serves only the models the real one listed on 2026-10-16 and rejects any other name the way it does. It checks that the default model gets an answer, that `CROSS_REVIEW_MODEL` overrides it and an empty one doesn't, and that a retired name degrades with the marker and no retry. Three of the four fail against `code-review` 0.4.0.
- `scripts/test_prose_pass.py`: `ModelTests` runs `prose_pass.py` against the same fake `agy` 1.4.0. It checks that the default model gets an answer, that `PROSE_PASS_MODEL` overrides it and an empty one doesn't, that `--model` beats the variable, and that a retired name exits 1 with the marker, `agy`'s reason on stderr and no retry. Four of the five fail against `design` 0.11.0.

- `scripts/test_developer_safety_global_git_hooks.py`: the pwsh tests run `install-global.ps1` from the filesystem root, not from the checkout. Inside a repo `-Check` also reads that repo's `core.hooksPath`, and the Claude desktop app writes one into every worktree it creates, so two tests failed in those worktrees and passed in CI and in the primary clone. The root is outside any repo, and pwsh starts as fast there. A new test fails when the helper's directory is inside a repo, so CI catches a move back.
- A run of the unit suite leaves nothing in the temporary directory. Five test files made a directory or file there and never removed it, 42 entries a run: `opinion-drift-*` from `test_check_opinion_self_provider_drift.py`'s three red-then-green classes, a `tmp*.md` per plan `test_task_isolation.py` wrote, and anonymous `tmp*` directories from `test_evidence_tracker_tasks.py`, `test_privacy_scrub_text.py` and `test_check_wiki_sections.py`. The last one did register a cleanup, but on a path one level inside the directory it made. Each now removes what it makes; no assertion changed. agentm's half was [agentm#858](https://github.com/alexherrero/agentm/pull/858).

## [v5.1.0] — 2026-10-02 — Minor: the agent co-author strip covers every repo on the machine

**MINOR.** One install now keeps AI agents' `Co-Authored-By` trailers out of every repo on the machine. `developer-safety`'s `coauthor-guard` sets a global git hook that strips them on every commit, from any tool that commits through git, while each repo's own hooks keep running; a human co-author's trailer stays. Run `install-global.sh` once (or `install-global.ps1` on Windows) from the plugin's `hooks/coauthor-guard/`. The release also makes `check-wiki` fail a broken image, restores ten explanation pages' diagrams, and keeps `/handoff` copies as handoff-artifact records.

### Added

- **The agent co-author strip now covers every repo on the machine** (`developer-safety` 0.6.3). `coauthor-guard` only ever ran in a repo where someone had copied it into `.git/hooks` by hand, which on the operator's machine meant two repos out of sixteen. The new `install-global.sh` (and its pwsh twin) points git's global `core.hooksPath` at `~/.config/crickets/git-hooks/`, so the strip runs on every commit in every repo, from Claude Code, Antigravity, an IDE or a terminal. A dispatcher there hands each git hook on to the repo's own `.git/hooks`, so repo hooks such as `privacy`'s `pre-push` keep running. The strip also runs on `applypatch-msg`, so `git am` and `git rebase --apply` are covered. The dispatcher finds a repo's hooks with shell builtins and leaves out the per-ref `reference-transaction` and per-index `post-index-change` hooks, so git stays fast. `--check` compares every installed file with the shipped copy, `--uninstall` never deletes a directory a config still names, and a read-only SessionStart check warns when an install breaks. It cannot reach commits made elsewhere (cloud sessions, collaborators), or a repo that sets its own `core.hooksPath`. It refuses to override a `core.hooksPath` that any config sets, `[includeIf]` files included. (`developer-safety` 0.6.1–0.6.3 carry three rounds of adversarial-review fixes made before release.)
- **`check-wiki` rule (r): every image a page embeds resolves to a file** (`wiki` 0.13.0), relative to the page, the way the publish step resolves it. Hard under `--strict`; external images, code spans and fences are exempt. It would have caught the broken diagrams below on the day their pages moved.

### Changed

- **`coauthor-guard` strips AI agents only.** A `Co-Authored-By` trailer is removed when it names an agent by vendor email domain (`anthropic.com`, `openai.com`, `cursor.com`, …), a `[bot]` identity, or an agent product name in the name part (Gemini, Copilot, Codex, Claude Opus/Sonnet/…), and the key may have spaces before its colon as git allows. A human co-author's trailer now survives, including one at a product-named domain such as `gemini.com`; before, every `Co-Authored-By` line was removed. The pattern is kept identical in the `.sh` and `.ps1` twins by a test.

### Fixed

- **A `/handoff` pack's copies no longer pass as the notes they copy** (`tokens` 0.8.1). A snapshotted note whose frontmatter carries `kind:` or `type:` lands as `kind: handoff-artifact`, and `prompts.json`'s new `snapshot_kinds` records what each one was. pixelcity's packs had copied task 001's `kind: tracker` into its `desk/` six times, and agentm's tracker-schema gate failed each copy as a tracker outside a tracker's place; three copies also carried the unregistered `kind: backlog`. The bodies are copied unchanged.
- **Ten explanation pages show their diagrams again.** The pages moved from `reference/` to `explanation/` in the Consolidation arc (CONS-3, 2026-07-10) and kept linking `diagrams/…` beside themselves, while the diagrams stayed in `reference/diagrams/`. The publish step turned each broken path into a raw asset URL that answered 404: seventeen images were broken on the published wiki, and the "[W] Update Wiki" job's render check failed on every publish since 2026-09-23. The links now point at `../reference/diagrams/`, and each rewritten URL answers 200.

### Known issues

- The guard runs only on this machine. A commit made in a claude.ai/code cloud session or on a collaborator's machine, or text GitHub adds to a squash merge, is out of its reach.
- A person writing from an agent vendor's own domain (for example `anthropic.com`) is treated as that vendor's agent, and their trailer is stripped.
- A trailer whose name is only punctuation counts as named, so it isn't judged by its email.
- An include path written `~user/…` is read from the current user's home, not that user's.


## [v5.0.1] — 2026-09-26 — Patch: the watchlist lives in agentm's reference library

**PATCH.** The crickets side of agentm's [v10.1.0](https://github.com/alexherrero/agentm/releases/tag/v10.1.0), Plan A of the AgentKV layout convergence. agentm moved its forward-learning watchlist out of `projects/agentm/_watchlist/` into the vault's new shared reference library, `resources/watchlist/`, and the two crickets readers of that folder follow it. They read the new home first while the move was pending, and the reference library only once agentm's first forward-learning run had written there. A vault that has not had agentm's move keeps its watchlist unread by these two readers until it does.

### Changed

- **The watchlist resolves to agentm's reference library** (agentm task 176 step 8, the operator's rulings of 2026-09-24).
  - `research` 0.2.8: `codebase_improvement.watchlist_dir()` answers `resources/watchlist/` at the vault root. A leftover `projects/agentm/_watchlist/` or memory-space copy is never chosen, so it cannot fork the watchlist.
  - `wiki` 0.12.2: diataxis-author's `vault_layout.watchlist_dir()` does the same.
  - The learn-forward test seeds agentm's source list in `projects/agentm/desk/`, where agentm reads it since its project roots were locked to five files; the test had been failing against agentm `main` since agentm retired the project-root copy.
  - The issue template points at the roadmap's new home, `projects/agentm/docs/roadmap.md`.

## [v5.0.0] — 2026-09-23 — Major: development-lifecycle keeps its plans through agentm alone

**MAJOR.** The second and last crickets landing of agentm-vault part 15. development-lifecycle now reads and writes plans only where agentm puts them. It composes no plan layout of its own, and the tracker is a plan's only status. After this release no crickets plugin names the retired vault harness directory, and `check-no-harness-paths` enforces that with no exemption list. It pairs with [crickets v4.0.0](https://github.com/alexherrero/crickets/releases/tag/v4.0.0), which moved every other plugin, and with agentm task 172, whose readers take the tracker first.

### Breaking

- **development-lifecycle keeps its plans through agentm, and nowhere else** (crickets task 101).
  - **Without agentm there is no plan.** `resolve_plan.py` exits 1, and `/plan`, `/work`, `/review`, `/release` and `/bugfix` say so. The standalone `.harness/` pair and the vault-reachability probe are gone. So is a vault that never moved to the projects layout: its plans in a vault harness directory are no longer found.
  - **A repo with no vault still plans.** agentm answers it a repo-local `.harness/PLAN.md` or `.harness/PLAN-<slug>.md`, each with a tracker, and the commands follow that answer.
- **`queued-plans/` is gone.** Only a task stages, and a queued task is its `queued` tracker; `/plan --activate` moves that tracker to `active` in place. `stage_plan.py` refuses a flat answer with exit 2.
- **The Status line is gone.** A plan carries no `**Status:**` line.
  - `plan_tracker.py status` reads the tracker, else prints `none`.
  - `step` and `close` never write the plan file.
  - `/release` needs a tracker at `done`: a plan that has never had a tracker waits until `/work` opens one.
- **Flat archives are gone for tasks.** A task never moves at close-out. Only a repo-local plan archives, to `.harness/archive/`, and its tracker stays in `.harness/` at `done`.
- **Removed flags.** `--harness-dir` is gone from `/queue-status-lite` (`queue_status.py`), which is now a pure bridge to agentm's reader. `coalescence_checks.py` keeps its `--harness-dir`, because the repo-local archive check still reads `.harness/`.

### Changed

- `development-lifecycle` 0.49.0:
  - **Commands.** A bare `/plan`, `/work` or `/review` follows agentm's answer: exit 4 asks for a task, exit 0 is a repo with no vault, and exit 1 is no agentm. The close-out paragraph in `/work`, `/release` and `/bugfix` says a task never moves.
  - **`features.json`** lives in the project's `desk/`, found through development-lifecycle's own `project_homes.py`, the sixth byte-identical copy. `/plan` names the board ledger by github-projects' own items path.
  - **`/open` and `/orient`** list plans through agentm, by checkout, or by slug for a project with no checkout (`agentm_bridge.py plans --project`). `--note` writes `<desk>/orientation-note.md`, and the gloss is the charter's What line alone. The "no _harness/ found" line is gone, and one line says when agentm lists no plans. For a project with no checkout, each task's status waits on an agentm verb, `resolve-active-plan --project`; until it ships, those rows list the plan without a status.
  - **`/setup`** asks agentm first. On exit 4 it seeds no plan and puts `features.json` in the desk. On exit 0 (a repo with no vault) it seeds the repo-local plan, with no Status line. On exit 1 it seeds nothing and says why.
- `conventions` 0.12.0: the gate inventory lists `no-harness-paths`, and `coalescence-gate` item 5 says a task never moves at close-out. The `agentic-engineering` skill puts `features.json` in the desk.

### Internal

- Deleted: `harness_root_drift.py`, which nothing called, with its test and dist copies. Also gone: `orient_render.py`'s harness-directory reads, `resolve_project.py`'s `_extract_gloss`, and `plan_tracker.py`'s Status-line mirror.
- `scripts/check-no-harness-paths.py` loses its `EXEMPT` list and stale-exemption check. Every remaining literal carries a `harness-deprecation:` marker.
- `scripts/no_harness_fixture.py`:
  - its stub `process_seam.py` answers `state-path`, exiting 4 on a bare call;
  - its stub `harness_memory.py` answers `resolve-active-plan`, by checkout or by slug;
  - a stub `tracker.py` is new, with `new`, `show` and `transition`.
- `test_no_harness_dir.py` covers every development-lifecycle writer: the plan tracker, staging, setup and the features seed, the resolver, and the orientation note.
- Tests rebuilt on the task layout, with repo-local pairs for a repo with no vault: `test_queue_status`, `test_resolve_plan`, `test_stage_plan`, `test_plan_tracker`, `test_orient_render`, `test_resolve_project`, `test_agentm_bridge_plans`, and `test_developer_workflows_specs` (new pins: no command names `queued-plans` or the vault harness directory, and none writes a Status line).
- Wiki:
  - rewritten for tasks: Named plans, Run a named plan, See every active plan and Open a project by name;
  - the Development Lifecycle reference;
  - the development-lifecycle design body, with a 2026-09-23 amendment entry.

## [v4.0.0] — 2026-09-23 — Major: the other plugins find a project's homes through agentm

**MAJOR.** The first crickets landing of agentm-vault part 15, the retirement of the vault harness directory. Every plugin except development-lifecycle now asks agentm where a project keeps its tasks, designs and machine files, through one small module pinned identical in each (`project_homes.py`), and none composes, probes or creates a harness directory. Four things that had quietly stopped working since the projects migration of 2026-09-16 work again: the evidence tracker gates a task's `plan.md`, depth maintenance finds the project's plans, `/design` runs on a project that keeps tasks, and wiki-watch keeps real cursors. It is major because a vault that never moved to the projects layout loses these, and three script flags and verbs are gone. It needs agentm with `process_seam.py project-path` and `list-plans --project` ([agentm #681](https://github.com/alexherrero/agentm/pull/681)). The development-lifecycle half follows in the next release.

### Breaking

- **Every plugin but development-lifecycle now reads a project's plans and homes only where agentm puts them** (agentm-vault part 15, crickets task 100). crickets serves other vaults from its installed copies. On a vault that never moved to the projects layout, whose plans still sit in a vault harness directory, these stop working until it migrates:
  - the evidence tracker's gate on those plans;
  - depth maintenance's plan index;
  - confidential `/design` docs and parts, and `/design sequence`;
  - wiki-watch's cycle;
  - `/handoff`'s default destination.

  Without agentm, each of these writes nothing and says why; none falls back to a directory of its own. Also gone: `depth_maintain.py` and `planner_maintain.py`'s `--harness-dir` (use `--project-root`), `design_doc.py harness-root` (use `designs-home`, `design-path` or `parts-dir`), and `wiki_watch_detect.py state-dir --local`.

### Changed

- **One way to ask agentm where a project keeps things.** `scripts/project_homes.py` is new in code-review 0.4.0, design 0.11.0, github-projects 0.6.0, wiki 0.12.0 and tokens 0.8.0, byte-identical in each and pinned by a test. `home {tasks|designs|desk}` runs agentm's `process_seam.py project-path`, and `plans` runs `harness_memory.py list-plans`. It creates nothing and composes no path. It needs agentm with those verbs (agentm #681).
- `code-review` 0.4.0 — the evidence tracker gates a task's `plan.md` again. No `[x]` flip in a task had been gated since the projects migration on 2026-09-16. A file is a plan when agentm lists it, or when it is a repo-local `.harness/PLAN(-slug).md`. agentm is asked only once an edit would flip a checkbox, and an installed agentm that gives no answer blocks the flip.
- `github-projects` 0.6.0 — depth maintenance and the planner cycle match the plans agentm lists for `--project-root`, not a directory scan that had found nothing since the migration. A task matches a Feature by its full name or its verb-slug. The schema's `items_source` examples name the project's `desk/`; the default beside `project.json` is unchanged.
- `design` 0.11.0 — confidential designs go to `<designs>/<slug>.md` and every design's parts to `<designs>/<slug>/parts/`, in the project's own `designs/`, where agentm names it. `/design sequence` opens each part as a new numbered task with a `queued` tracker (`design_sequence.py check-names` and `place`); none is activated and nothing goes to `queued-plans/`. `/spec` writes `<desk>/briefs/<slug>-spec.md`. `design_doc.py` no longer loads development-lifecycle's `resolve_plan.py` at import.
- `wiki` 0.12.0 — wiki-watch keeps its cursors, pending set and audit log in `<desk>/wiki-watch/`. It had been falling back to the repo's `.harness/wiki-watch/`, because the agentm verb it asked (`vault-state-path`) was deleted in V5-3. With no desk, a cycle skips.
- `tokens` 0.8.0 — `/handoff` puts a pack in `<desk>/<handoff-slug>/` when no destination is named (`handoff_pack.default_destination`); with no desk it asks.
- `obsidian-vault` 0.3.4 — the conflict-merger hook's example and `storage_vault.py`'s locator example show a task's `plan.md`.

- `tokens` 0.7.0 — `/handoff-pack` is now **`/handoff`**, and it hands each downstream step to a fresh session instead of leaving that to the operator. Where the host exposes a background-task chip surface (`mcp__ccd_session__spawn_task`, Claude Code's desktop app), the command spawns one chip per prompt in the manifest, so starting a handed-off step costs a click rather than opening a session and pasting into it. A host without that surface skips the step silently; `PROMPTS.md` is unchanged and remains the fallback everywhere. A chip carries no `model`/`effort` parameter, so each entry's label is also written into the chip's prompt body as a plain line and the close-out names the chips whose model needs switching on open — `prompts.json` stays the machine-readable source. Each chip's prompt carries agentm's handoff marker for the same reason `PROMPTS.md` does: a chip's prompt lands as the new session's first *user* turn, so without it the reflect miner would mine agent-authored text as the operator's own words.
- `development-lifecycle` 0.48.1 — `work.md`'s escalation-tripwire paragraph and `escalation_tripwire.py`'s docstring name the renamed `/handoff` (and `tokens`, not the long-retired `token-audit`).

### Internal

- `scripts/check-no-harness-paths.py` (new, in `check-all.sh` and `tests-linux.yml`): fails on any `_harness` literal in `src/`, `scripts/`, `templates/`, `.github/` or `bootstrap.sh`, tests included. It uses agentm's pattern and its `harness-deprecation:` marker. Its `EXEMPT` list names the 25 development-lifecycle files task 101 clears; a listed file with no hits left fails the gate.
- `scripts/no_harness_fixture.py` + `scripts/test_no_harness_dir.py` (new): a task-layout scratch project with a stub agentm, and one case per writer this release moved, each asserting no harness directory appears.
- `scripts/test_resolve_plan.py`, `test_stage_plan.py`: the two real-agentm cases for the flat pair are removed, since agentm #680 no longer answers one.
- `scripts/test_sibling_plugin.py`: design's call sites are now development-lifecycle's `resolve_plan.py` and `plan_tracker.py`, not `stage_plan.py`.
- Wiki: the code-review, github-projects, design, wiki and token-audit designs each carry an amendment entry. Author a design, Sync a project board, GitHub Projects, Wiki-watch config, Named plans (its `/design` rows) and CI gates are reconciled.
- `scripts/test_obsidian_vault_{backend,conflicts,discovery,doctor}.py`: each one now puts agentm's `scripts/` first on `sys.path` in `setUpClass` through `agentm_isolation`, which takes it back in a class cleanup, instead of inserting it for the rest of the run. The unit suite is one process, so an entry left behind shadows every later test module whose bare name agentm's `scripts/` also carries — the leak that, at import time in the conformance suite, stopped a full local run at discovery before any test ran ([#254](https://github.com/alexherrero/crickets/pull/254)). The doctor suite also takes back what `doctor_vault._kernel_on_path` adds while the checks run, under whatever spelling it was handed.
- `scripts/test_obsidian_vault_sys_path.py` (new): pins the run-time half of that hygiene the way `ImportLeavesTheKernelOffSysPath` pins the import-time half — runs the four suites in a fresh interpreter and asserts agentm's `scripts/` is off `sys.path` after **each** one (a later suite tidying up must not cover for an earlier one's leak), and that each suite really ran rather than skipping. Joins the conformance trio in the `obsidian-vault-conformance` job on both CI OSes.

## [v3.39.0] — 2026-09-15 — Minor: the commands write and read agentm's tracker

**MINOR.** A plan written or worked after this release carries a tracker that says where it stands. Every phase command reads status from it before the plan's `**Status:**` line. `/plan` opens the tracker at `queued`, and `/work` keeps its State and Next current and writes the Outcome at close. `/review`, `/release` and `/bugfix` read its status, and `/orient` opens with agentm's brief and lists the project's plans through agentm. Only agentm's `tracker.py` writes a tracker: crickets reaches it through a new bridge verb and one helper, `plan_tracker.py`. The commands work in today's flat `_harness/` pairs and in the numbered task directories agentm's plan 10 moves every project into. On a project that keeps tasks, a bare call asks for or proposes a task name. This release needs agentm's tracker rewrite ([#646](https://github.com/alexherrero/agentm/pull/646)) and ships ahead of agentm-vault plan 10's move. development-lifecycle 0.48.0.

### Internal

- `development-lifecycle/scripts/agentm_bridge.py`: three new verbs — `tracker` (proxies agentm's `tracker.py`, passing its exit codes and stderr through, 3 when it is missing), `project-brief` (0 with a brief, 3 with none) and `plans` (every active plan with its progress log and tracker, in both layouts). In-process callers get `run_tracker`, `run_project_brief` and `run_list_plans`, and `process-seam state-path` accepts `tracker`.
- `development-lifecycle/scripts/resolve_plan.py`: prints a third field, the tracker path agentm names (empty from the standalone fallback and from a seam before the tracker). On a bare call in a project that keeps tasks, it passes exit 4 on.
- `development-lifecycle/scripts/plan_tracker.py` (new): `name`, `status`, `open`, `step` and `close` for a plan's tracker. Every write goes through the bridge, and the helper keeps the plan's existing Status line in step with the tracker.
- `development-lifecycle/scripts/stage_plan.py`: tells the layouts apart by the plan path agentm returns. A flat plan stages in `queued-plans/`; activating it refuses a tracker that isn't `queued`, then moves a queued one to `active`. A numbered task is its own staging tier and activates by its tracker's move.
- `development-lifecycle/commands/plan.md`, `setup.md`: `/plan` opens the tracker after the board step, proposes a task name on exit 4 and points an arc-sized brief to `/design`. Both plan templates write `## Steps`.
- `development-lifecycle/commands/work.md`: reads three fields, asks which task on exit 4, runs the duplicate guard on the tracker's status, gives the worktree marker the task's directory name, and writes the tracker at the start, after each step, at a safety stop and at close. `step N` joins `task N` as a step selector.
- `development-lifecycle/commands/review.md`, `release.md`, `bugfix.md`: read the tracker's status. `/release` resolves its plan the way `/work` does and requires `done`. `/bugfix` resolves its plan instead of naming `.harness/PLAN.md`. The recoverability block in `work.md`, `bugfix.md` and `release.md` says a flat plan's tracker stays in `_harness/` at close-out and a task directory never moves.
- `development-lifecycle/scripts/orient_render.py`, `resolve_project.py`, `commands/open.md`, `orient.md`: `/orient` opens with agentm's brief and lists plans through agentm. `--note` never creates a harness directory, and the project gloss reads the charter's What line first.
- `scripts/test_obsidian_vault_conformance.py`: puts agentm's `scripts/` on `sys.path` only for its kernel imports, and first again only while its classes run, through `agentm_isolation`. Left in place, it let agentm's `test_recent_wiki_changes` shadow crickets' own, so a full local run beside an agentm checkout stopped at discovery before any test ran.
- Wiki: the development-lifecycle design records the tracker commands in its body and amendment log. The Named plans, Run a named plan, See every active plan, Development Lifecycle and Open a project by name pages are reconciled, and Named plans' line links into `stage_plan.py` are re-pointed.

## [v3.38.1] — 2026-09-13 — Patch: the project space resolves under either spelling of its root, lowercase first

**PATCH.** Eleven fixes across six plugins, most of them the follow-on to agentm's memory-root trims and the first half of its root casing. The project space resolves under either spelling of its root, lowercase first, so the rename agentm lands next can go ahead without breaking a crickets command on either side of it. Nothing in crickets writes to agentm's retired memory-space homes any more, and every bridge hands agentm its own modules for every call, which is what had let four test suites pass on the wrong module. The wiki, design and research plugins read the trims' new homes, the vault-content tests find the voice kernel where the trims put it and run in CI on five scratch layouts, the rule pack reads the global voice overlay from `standards/voice/` first, and a cross-review that runs out of time says so instead of passing off a same-model review as the cross-model one. Paired with agentm's root casing (agentm-vault plan 08), whose PR merges after this release is installed.

### Patch: the project space resolves under either spelling of its root, lowercase first

agentm's root casing (agentm-vault plan 08) renames the vault's root spaces lowercase: `Projects/` becomes `projects/`. Four scripts here witness or compose that space with a Title Case literal, and they run from the installed plugin copies, so crickets ships first and must keep working on a vault on either side of the rename. The project-space rungs now list `projects` and `../projects` ahead of `Projects` and `../Projects`; the lowercase flat rung is also the V4-era spelling, so one rung serves both and needs no witness; the Title Case flat rung is admitted under a witness that reads the memory root's listing case-folded. A rung's path is handed back spelled as the directory is listed — on a case-insensitive disk `projects` opens a vault still spelled `Projects`, and the path a caller composes or compares by string must name what is there, on any disk. The research plugin's watchlist probes both spellings the same way and defaults new state to the lowercase space.

### Internal

- `development-lifecycle/scripts/resolve_project.py`: `PROJECT_SPACE_SEGMENTS` lists both spellings, lowercase first; `flat_root_space_present` folds case; `as_listed` spells a rung's path as the disk lists it, keeping a leading `..`; `vault_projects_dirs` returns that spelling, still one entry per directory.
- `design/scripts/prose_pass.py` and `wiki/skills/diataxis-author/scripts/vault_layout.py`: the same rungs, witness and spelling, duplicated per plugin as before.
- `research/scripts/codebase_improvement.py`: `_project_watchlist_candidates` probes `projects` then `Projects` at the sibling and inside the root; `watchlist_dir` returns the first that exists as listed, else the lowercase default.
- Tests: the exact-case tests became the new contract (a lowercase `projects/` is the root space and needs no witness), with a test per plugin that a Title Case vault resolves under its own spelling and a lowercase one under its own, nested and flat, and that the reported spelling is the disk's.

### Patch: nothing in crickets writes to agentm's retired memory-space homes, and the bridges hand agentm its own modules for every call

The watchlist moved to `Projects/agentm/_watchlist` with the memory-root trims, and `personal/` became `memory/` in stage 2. Three crickets writers still reached the old homes, and the learn-forward test accepted a scan writing there so that an older agentm could still run it. A write to a retired home is now a failure. The patch below keeps agentm's call-time imports on agentm's own modules inside the real-bridge test suites; the bridges now do the same for every call they make, in any process.

### Fixed

- `research` 0.2.5 — `codebase_improvement.py` always writes to `Projects/agentm/_watchlist`. It had fallen back to an existing `memory/`, `personal/` or `personal-private/` watchlist, and to `memory/_watchlist` on a vault with none. A `standards/` dir beside the root now marks the vault root, as it does in agentm's `vault_layout`.
- `maintenance` 0.2.8 — `debt` and `content-refresh-watchlist` entries file under agentm's default group, `memory`. The bridge passed `personal`, so agentm filed every entry in `personal/`. Entries already there are not moved.
- `research` 0.2.5, `diagnostics` 0.1.7, `maintenance` 0.2.8 — each `agentm_bridge.py` runs every load of and every call into agentm inside `_agentm_names`: agentm's scripts dir goes first on `sys.path`, same-named modules loaded from other files are set aside and put back, and agentm's own copies are reused from one call to the next. `recall.query` imports `lifecycle` inside the call and `lifecycle` imports `vault_layout`; `save_entry()` imports `fingerprint` when none is passed. `learn_forward.py` runs its scan through the research bridge's new `run_forward_learning()`.

### Internal

- `test_research_learn_forward.py` allows writes only under `Projects/agentm/_watchlist`, and writes the sources whitelist to `Projects/agentm/`.
- `test_research_codebase_improvement.py` and `test_vault_layout.py` check that a retired memory-space watchlist is passed over even when it exists, and that a `standards/` dir marks the vault root.
- `test_maintenance_tech_debt_inventory.py` and `test_maintenance_content_refresh.py` look for entries under `memory/` and fail if a `personal/` dir appears.
- `test_research_agentm_bridge.py` gains call-time checks, and the new `test_diagnostics_agentm_bridge.py` and `test_maintenance_agentm_bridge.py` cover each bridge call against a stand-in agentm, so all three run in CI.

### Patch: agentm's lazy imports in the real-bridge suites get agentm's own siblings

Four real-bridge suites handed agentm the wiki plugin's `vault_layout` and passed anyway: the bugfix and dependabot diagnose wiring tests, the diagnostics e2e test and research's idea_search test. agentm's `recall.py` imports `lifecycle` inside a function, so lifecycle's own `import vault_layout` runs after the research bridge's load-time swap has put the suite's modules back (#249 covers the load only), and the diagnostics bridge has no swap at all. It got the wiki's module, which has no `sidecar_path`, and none of those tests asserts on lifecycle's sidecar. A hook on `__import__` over the real-bridge suites found the four; with this change it finds none, and with the helper disabled all four come back.

### Internal

- `scripts/agentm_isolation.py`: `isolate_agentm_imports(cls, scripts_dir)` sets aside every loaded module named like a script in agentm's scripts dir but loaded from another file, and puts that dir first on `sys.path`, for the life of a test class. A class cleanup restores both after the class's own purge. It does nothing when no agentm checkout resolves.
- The eight real-bridge suites other than `test_research_learn_forward.py` call it in `setUpClass`, before their first agentm load, with the scripts dir their bridge already resolves. `test_research_learn_forward.py` stays on the bridge's own swap, so its real-bridge tests keep exercising that swap end to end.
- `test_agentm_isolation.py` runs in CI against a stand-in agentm whose `recall` imports `lifecycle` inside a function. Without the helper that import gets the stand-in wiki module; with it, agentm's. The class cleanup gives back the suite's module and `sys.path`.

### Patch: the research bridge hands agentm its own `vault_layout` in any process

The patch below set same-named modules aside in `test_research_learn_forward.py`, which protected that one test class. The clash belongs to the bridge: any process that already holds another `vault_layout` hands it to agentm's `forward_learning.py`. This moves the set-aside into the bridge, and lets the learn-forward tests run against an agentm from before the memory-root trims again.

### Fixed

- `research` 0.2.4 — `agentm_bridge.py` loads an agentm module with agentm's scripts directory first on `sys.path`. Any module held under the name of one of that directory's scripts, but loaded from another file, is set aside for the load and put back after it. A process that already holds another `vault_layout` keeps it, and agentm gets its own.

### Internal

- `test_research_agentm_bridge.py` loads a stand-in agentm scripts directory, so it runs without an agentm checkout, in CI too. One test caches a foreign `vault_layout` before the load, and another puts a directory holding one ahead of agentm's on `sys.path`. Both fail against the 0.2.3 bridge. A third checks that agentm's directory stays on `sys.path` for the imports it makes later.
- `test_research_learn_forward.py` drops its own set-aside, so its tests go through the bridge's. The no-writes test names the watchlist's homes, `Projects/agentm/_watchlist` and the memory-space spellings, and `setUp` writes the whitelist at `SOURCES_CONFIG_REL`. The test had asked agentm's `watchlist_root()` and `sources_config_path()`, which only exist since agentm #602, so it errored against any older agentm. The content snapshot and the wrote-nothing guard stay, and a write outside those homes still fails the test.

### Patch: the learn-forward tests hand agentm its own `vault_layout` and find the watchlist where agentm writes it

`test_research_learn_forward.py` turned the `unit tests` gate in `check-all.sh` red two ways. CI never saw either, because those tests skip wherever no agentm checkout resolves. In the full suite all three tests errored: discovery loads the wiki plugin's `vault_layout.py` under that bare name before any test runs, and agentm's `forward_learning.py`, which has imported its own `vault_layout` since the memory-root trims, was handed the wiki's module. Run alone, the no-writes test failed a correct scan, because agentm-vault plan 05 moved the watchlist to `Projects/agentm/_watchlist` and the test allowed only memory-space paths.

### Fixed

- `research` 0.2.3 — the docstrings in `learn_forward.py`, `agentm_bridge.py` and `codebase_improvement.py` stop naming the retired `personal/_watchlist/` and `_meta/forward-learning-cache/`. `agentm_bridge.py` says when a process can hand agentm the wrong `vault_layout`: only a shared test process, since each research CLI runs in its own.

### Internal

- `test_research_learn_forward.py` sets aside every loaded module named like a script in agentm's memory scripts directory before it loads agentm, and restores them after the class. It takes the watchlist from agentm's `watchlist_root()` and the sources whitelist's home from `sources_config_path()`, compares file contents as well as names, and fails when a scan writes nothing. The CLI smoke test stubs agentm's default fetcher instead of sending a real GET.
- The research design names those resolvers where it named paths, and logs the change.

### Patch: the vault-content tests find the voice kernel where the memory-root trims put it

agentm-vault plan 05 moved the voice kernel into the `## Voice` section of `<vault>/standards/user-preferences.md` and deleted `voice-kernel.md`. `prose_pass.py` already read the new home. `test_voice_kernel.py` still searched the memory space for the old file, so three of its tests failed against the migrated vault and the `vault-content tests` gate in `check-all.sh` went red. CI never saw it, because the suite skips wherever no vault resolves.

### Fixed

- `design` 0.10.7 — a prose pass that finds no voice kernel names `user-preferences.md` in its degraded message, not the deleted `voice-kernel.md`. The `--voice-kernel` help text, the resolver's docstring, the prose-pass skill and the Run-A-Prose-Pass how-to name the kernel's current home, and `standards/voice/` as the overlay store.

### Internal

- `test_voice_kernel.py` finds the kernel through `vault_layout`, in the same order as `prose_pass.py`: `standards/user-preferences.md` first, then `voice-kernel.md` anywhere in the memory space for a vault that never migrated. The 25-line budget counts only the `## Voice` section, since the rest of that file is the operator's own. The always-load tier is `standards/` plus the retired pen, and a demoted genre file there is caught under its dated name as well as its bare slug.
- `test_voice_kernel_layouts.py` runs that suite in CI against scratch vaults on five layouts: `standards/` beside a nested memory root, `standards/` inside a flat vault, the retired pen, the dated tree the kernel once graduated into, and a migrated vault with a pen copy left behind. A healthy vault passes on every layout with nothing skipped. A 30-line voice section, a dated genre file in `standards/` and a vault with no kernel each fail the test written for that defect.
- `test_prose_pass.py` pins the file name the degraded message gives.

### Patch: a cross-review that runs out of time says so

`cross-review.sh` promises a `CROSS-REVIEW-DEGRADED` line on stdout whenever it gives up on the cross-model review. It broke that promise when agy ran into its 180-second print timeout. agy exits 0 with nothing on stdout and says "print timeout" on stderr, which the script sent to `/dev/null`. The script then wrote only `cross-review: agy call failed (exit 0)` to stderr and exited 1. The agentm plan 07 review on 2026-09-13 ran it five times on 67–216 KB of material, about 196 seconds each, and fell back to a same-model review with no marker to relay.

### Fixed

- `code-review` 0.3.4 — every fallback exit prints exactly one `CROSS-REVIEW-DEGRADED: <reason>, using same-model reviewer` line on stdout, and nothing else there. A call that ends without an answer reads `agy returned no output (exit 0 after 196s; its 180s print timeout fired)`. The reason gives agy's exit code and the seconds it ran, and says whether the print timeout fired, may have fired, or came after. agy's own stderr now reaches the script's stderr. A timeout that returns part of an answer degrades instead of passing a cut-off review through `validate()`. A failed retry and empty stdin carry the marker too.
- `code-review` 0.3.4 — `/code-review`, `/doubt` and the `/doubt` how-to still said `gemini` or "agy unavailable" for every fallback. They name `agy` and tell the caller to relay the marker's reason.

### Changed

- `code-review` 0.3.4 — review material over 50,000 bytes degrades before agy is called, instead of spending the timeout. The number is measured. With the script's framing and model, one call at a time, code-diff reviews took 112 seconds at 34 KB, 154 at 50 KB, 197 at 67 KB and 239 at 130 KB. Of eleven runs at 67 KB or more, one finished inside 180 seconds. `CROSS_REVIEW_MAX_BYTES` sets another ceiling, and `0` turns the check off. The marker names the size and the ceiling, and the stderr line says to send the material in parts under it.

### Internal

- `test_cross_review_degradation.py` drives each fallback exit against a stub `agy`, including one that prints nothing and exits 0, one that writes agy's real timeout line, and the 216,549 bytes of the agentm review. Each asserts that stdout is the marker alone. Eleven of the fourteen new tests fail against the 0.3.3 script. The other three check that a finished answer, material at the ceiling and a turned-off ceiling still reach agy, and pass on both.

### Patch: the wiki, design and research plugins read the memory-root trims' new homes

agentm-vault plan 05 moved three stores. The always-load pen became `<vault>/standards/`, the cross-project voice rules moved from `Projects/_global/wiki-style/` to `<vault>/standards/voice/`, and the watchlist moved into `Projects/agentm/_watchlist`. These readers had to land before the data moved on 2026-09-12. Each takes the new home first and the retired one as the fallback, so a vault on either side of the move resolves.

### Changed

- `wiki` 0.11.4 — `vault_layout.py` resolves each new home first, so `style_resolver`, `author`, `relocate`, `agentmemory_conventions` and `rule_pack` read the voice library wherever the vault holds it. `always_load_dir` is `standards/` when it exists and the pen otherwise, so a captured convention lands in `standards/` on a migrated vault. `watchlist_dir` is `Projects/agentm/_watchlist` when it exists. A `standards/` directory beside the memory root marks the vault root, the way `.obsidian/` does.
- `design` 0.10.6 — `prose_pass.py` reads the voice kernel from `standards/user-preferences.md` first, where plan 05 folded the pen's kernel, then from the pen, then by filename. The overlay store is `standards/voice/` first.
- `research` 0.2.2 — `codebase_improvement.py` writes the watchlist at `Projects/agentm/_watchlist` when the vault has it, and falls back to the memory-space spelling.

### Internal

- `test_vault_layout.py`, `test_prose_pass.py` and `test_research_codebase_improvement.py` pin each reader on both layouts.

## [v3.38.0] — 2026-09-11 — Minor: the shepherd proves what landed, and every reader takes MEMORY_ROOT first

**MINOR.** Two new capabilities in `development-lifecycle`, both from arming the worktree shepherd against the real repos: it can now prove a squash-merged branch landed by the content `main` holds, and it sees a worktree stranded on `main` and frees it. The rest are fixes across five plugins. Every reader takes agentm's renamed `MEMORY_ROOT` first, so agentm can drop the old name on schedule. A plugin finds its siblings in Claude Code's versioned cache, which had degraded every installed prose pass to Claude-only without saying so. The prose pass catches a fact-guard copied in pieces, a timeout typo no longer reads as agy being down, and a handoff pack carries agentm's marker so its prompts are never mined as the operator's own words.

### Patch: every reader takes `MEMORY_ROOT` first

agentm renamed `MEMORY_VAULT_PATH` to `MEMORY_ROOT` on 2026-09-11, in its PR "MEMORY_VAULT_PATH has one meaning, and a name that says it: MEMORY_ROOT". The value is the memory root: the directory holding `memory/`, `personal/`, `projects/` and `desk/`, never the vault root. agentm's four memory hooks and `agentm-runner.sh` export both names with the same value for one release, then drop the old one. Every crickets reader read only the old name, so on the day the alias export goes, the conflict-merger hook, `doctor_vault.py`, `prose_pass.py`, `resolve_plan.py`'s vault probe, `diagnose.py`, `wiki_watch_config.py`, `recent-wiki-changes.{sh,ps1}` and the diataxis-author scripts would all stop seeing the vault the hooks had just handed them.

### Changed

- `obsidian-vault` 0.3.3, `design` 0.10.5, `development-lifecycle` 0.47.2, `diagnostics` 0.1.6, `wiki` 0.11.3 — every reader takes `$MEMORY_ROOT` first and falls back to `$MEMORY_VAULT_PATH` only when the new name is unset or empty. Python reads `(os.environ.get("MEMORY_ROOT") or os.environ.get("MEMORY_VAULT_PATH", "")).strip()`, bash `"${MEMORY_ROOT:-${MEMORY_VAULT_PATH:-}}"`, PowerShell `if ($env:MEMORY_ROOT) { $env:MEMORY_ROOT } else { $env:MEMORY_VAULT_PATH }`. The two writers, `wiki_watch_config.py`'s registry subprocess and the embedded Python in `recent-wiki-changes.{sh,ps1}`, export both names with the same value, so a kernel on either side of the rename reads them. Help text, the skill docs, the hook doc and the documenter contract name `MEMORY_ROOT` and mention the alias once.
- `github-projects` 0.5.2 — `project_schema.json`'s `env` example names `MEMORY_ROOT`.

### Internal

- The unit-test isolation in `check-all.sh` and the three CI workflows clears `MEMORY_ROOT` alongside `MEMORY_VAULT_PATH`. A reader that prefers the new name would otherwise see straight through the old isolation on a machine that exports it.
- The tests for the conflict-merger hook, `doctor_vault.py`, `prose_pass.py`, `resolve_plan.py`, `recent-wiki-changes.sh` and `vault_layout.py` pin all three cases: `MEMORY_ROOT` alone resolves, the alias alone still resolves, and `MEMORY_ROOT` decides when both are set. An empty `MEMORY_ROOT`, the value CI's isolation sets, falls through to the alias rather than reading as a configured empty path.

### Patch: the prose pass catches a fact-guard cut into pieces

A documenter dry-run on 2026-09-11 showed Gemini writing the fact-guard list into the page. `prose_pass.py` passed it on a clean exit 0. Gemini cut each guard into short sentences, such as "Exit 1 is never the usage-error code." and "The flat rung always runs." The leakage check compared each new sentence with a whole guard line. No piece scored close enough. The documenter's own verify step caught it that time.

Testing the fix surfaced the opposite error in the same check. A guard often quotes the draft, and when Gemini changed one word of that sentence ("The captured pass" became "That captured pass"), the check read the edit as new content and degraded a clean pass.

### Fixed

- `design` 0.10.4 — `guard_leakage()` adds a second pass. It takes the content words a revision uses that the document never did, and flags a guard that supplied three of them. The captured pass trips 7 of its 8 guards. Six clean real passes took at most one word from any guard. Three of them were run to test for this. The violation names the words, so the retry tells Gemini what it copied. The prose-pass skill's warning now names the remaining risk. A short guard fact reworded in the document's own words can still slip through.
- `design` 0.10.4 — the whole-line pass flags a sentence only when it sits closer to the guard than to anything the document already said, so a light edit of a sentence a guard quotes passes.

### Patch: a timeout typo no longer reads as agy being down

`prose_pass.py --timeout 300` printed `PROSE-PASS-DEGRADED: agy call failed` and exited 1, while the default `480s` worked. The value went straight to agy's `--print-timeout`, which only takes a Go duration. agy refused the bare integer, and the script reported that as a failed call, so a usage typo sent the caller down the Claude-only fallback.

### Fixed

- `design` 0.10.3 — `--timeout` takes bare seconds (`300` becomes `300s`) or a Go duration (`90s`, `5m`, `1h30m`). Anything else, or a duration that isn't positive, stops at argument parsing with exit 2 and no degrade marker, before agy is called. The wall-clock backstop around the agy call now reads the unit too. It used to read only the leading digits, so `--timeout 5m` got a 125-second backstop that killed agy before its own 300-second timeout. `test_prose_pass.py` pins the normalization, the pass-through, the rejection without a marker, and the backstop.

### Patch: a plugin finds its siblings in Claude Code's versioned cache

The documenter's cross-model prose pass never ran on an installed machine. It reached the design plugin's `prose_pass.py` as `${CLAUDE_PLUGIN_ROOT}/../design/scripts/prose_pass.py`, which works in the flat `dist/` tree. Claude Code installs each plugin at `cache/<marketplace>/<plugin>/<version>/`, where that path names nothing. Every dispatch printed `PROSE-PASS-DEGRADED` and fell back to a Claude-only pass. The same pattern stopped `/design translate` at import time. It broke `/design`'s plan staging, board sync, diagnosis seeding and the evidence-tracker reset on every Claude Code install. Thirteen paths in markdown and one in Python used it, and `check-dist-references` passed all of them.

### Fixed

- `wiki` 0.11.2, `design` 0.10.2, `development-lifecycle` 0.47.1, `maintenance` 0.2.7 — each ships `scripts/sibling_plugin.py`, and every sibling lookup goes through it: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sibling_plugin.py" <plugin> <relative-path>` prints the installed path, or exits 1 with the paths it tried. It takes the flat sibling first, then the install path `installed_plugins.json` records, then the highest cached version. `design_doc.py` loads `resolve_plan.py` the same way.

### Internal

- `check-dist-references` now holds a `${CLAUDE_PLUGIN_ROOT}` path to its own plugin tree and names the resolver when one steps out. The `work.md` → evidence-tracker grandfather entry is gone, since that path no longer ships.
- `test_sibling_plugin.py` rebuilds Claude Code's cache from `dist/claude-code/` and resolves every call site in it, and it pins the four resolver copies byte-identical. Put the old documenter path back and the gate goes red.

### Patch: a handoff pack carries agentm's marker on every prompt

agentm's reflect miner mines nothing from a pasted message that carries `<!-- agentm:handoff — agent-authored; not the operator's own words -->`. A handoff pack is exactly that kind of text, written by the agent for the operator to paste into the next session, and a labeled sample found five "User stated" preferences mined from one paste.

### Fixed

- `tokens` 0.6.2 — the handoff-pack renderer puts the marker at the top of `PROMPTS.md` and inside every prompt's own section and quoted paste block, so a section copied on its own still carries it. The marker stays byte-identical to agentm's `reflect.HANDOFF_MARKER`; `test_handoff_pack_marker.py` pins it.

### Minor: the shepherd learns what "landed" means in a squash-merge repo

Arming the shepherd on 2026-09-04 showed it would leave 17 orphaned branches across agentm and crickets forever. Its safety test was commit identity — every commit on the remote copy, or never diverged — and a branch that lands the normal way can never pass it: the PR squash-merges, GitHub deletes the remote branch, and the branch's own commits are never ancestors of `main`, because the squashed commit carries no ancestry link to them. The operator's own rule for this repo family says it plainly: in a squash-merge repo, only file-level presence on `main` is a reliable test of having landed.

### Added

- `development-lifecycle` 0.47.0 — `doctor_worktrees.py` gains `content_landed()`: for every path a branch changed since it forked, the blob the branch holds is the blob the integration branch holds now, or was the blob at that path in some commit on it — how a landed branch looks once `main` has edited the file further — or, for a deletion, the path is absent now or was deleted there at some point. `worktree_shepherd.py`'s `is_safe_to_reclaim()` tries it as a third rung once the two commit-identity rungs cannot prove safety, and the doctor's own merged-but-unpruned classification consults it too, so an on-disk worktree whose branch squash-landed no longer reads as active. What stays unsafe is content that never existed on `main` at that path — work `main` does not have; a branch `main` has since edited past is still provably landed, its content being in `main`'s history. That distinction came from running the first version against the real repos: it proved 1 orphan of 17, and 15 of the other 16 failed only because `main` had moved past them. Tests build real squash merges against a bare origin, delete the remote branch, prune, and pin that such an orphan is now reclaimable; that an unmerged branch whose remote was deleted is not; that a later edit on `main` still counts as landed; that a trivial blob `main` holds at another path does not land a new file; that a landed deletion counts; and that the existing rungs keep every verdict they had.

### Minor: the shepherd sees a worktree stranded on `main`, and frees it

`gh pr merge --delete-branch`, run from inside a worktree, has to leave the PR branch before it can delete it — so it checks the base branch out *in that worktree*, and the worktree walks off holding `refs/heads/main` with its own branch gone. Nothing in the designed flow runs that command (`/work` arms `gh pr merge --auto` at open and lets GitHub merge), but an agent merging by hand reaches for `-d` by habit, and it happened twice on 2026-09-04 in two sessions. The primary clones are kept detached at `origin/main`, so `main` is never held anywhere and the theft never fails loudly; and neither existing pass of the worktree doctor could see it — the PR branch is gone, so `diagnose()` has nothing to anchor on, and `scan_slots()` correctly calls the slot real. The stranded worktree lingered, unreported and unreclaimed.

### Added

- `development-lifecycle` 0.46.0 — `doctor_worktrees.py` gains a third, convention-agnostic pass, `stranded_worktrees()`: every linked worktree whose checked-out branch is the integration branch (`origin/HEAD`'s target, else `main`; the main worktree is exempt, and a detached worktree holds no ref so it is never stranded). It reports the cause and the remedy — `git -C <worktree> checkout --detach`, which releases the ref and loses nothing. `worktree_shepherd.py` gains a matching third duty, `detach_stranded()`: a clean stranded worktree is detached in place; a dirty one is reported and left alone, dirtiness being the best available sign that a session is still working there. Dry-run reports without mutating, same as the other two duties. Tests reproduce the stranding exactly as `gh -d` performs it — including its precondition, a main worktree that is not holding `main` — and pin that the other two passes cannot see it, that the remedy clears it, that the ref survives a detach, and that `origin/HEAD` decides which branch counts.


## [v3.37.1] — 2026-09-03 — Patch: the root-space probe needs the vault's witness

**PATCH — filing-v2 2b, the crickets half of a paired review fix.** agentm's pre-tag review of its 2b release found that the `..` rung of the project-space probe had no vault anchor: the sibling `<memory-root>/../Projects` was probed bare, so a *flat* vault — the memory root at the top of its own vault, whose parent is the operator's home — would adopt the operator's own `~/Projects` as the vault's project space and list, resolve, and read plans from it. All three probe tables (`development-lifecycle`'s `resolve_project`, `wiki`'s `vault_layout`, `design`'s `prose_pass`) now gate the `..` rung on the witness agentm uses: the memory root is nested inside an Obsidian vault — `.obsidian/` at the parent, none at the memory root itself. Each table also learns the flat generation `<memory-root>/Projects`, and the create-when-absent default is pinned to `desk/projects` explicitly (the root generation is discovered, never conjured). Paired with agentm [v9.11.0](https://github.com/alexherrero/agentm/releases/tag/v9.11.0), whose fix PR is [agentm#530](https://github.com/alexherrero/agentm/pull/530).

### Changed

- `development-lifecycle` 0.45.1, `wiki` 0.11.1, `design` 0.10.1 — `root_sibling_witnessed()` gates the `..` rung, the flat `Projects` rung joins each table, and `CURRENT_SPACE_SEGMENT` is explicit. Tests pin that an unwitnessed parent `Projects/` is never probed, that a flat vault's own `Projects/` resolves, and that a nested root without the witness is not a sibling.

## [v3.37.0] — 2026-09-02 — Minor: the project space learns its root generation, and a resumed /work finds its worktree

**MINOR — filing-v2 2b, crickets half (ships first).** The vault's project space is moving from `<memory-root>/desk/projects/` to the vault-root `Projects/` — a sibling of the memory root, the merge target agentm's filing-v2 design names. Three plugins carried their own newest-first probe of the project space, and none knew the new generation; a moved vault would have silently stopped resolving projects, wiki-style stores, and prose overlays. This release teaches all three the root generation ahead of the move, tolerant across the window: `development-lifecycle`'s `resolve_project` gains `vault_projects_dirs()` and **unions** the spaces when listing (root wins a slug collision — first-space-only would have hidden every project behind the near-empty root shell that already exists), and learns root-relative `Projects/<slug>/…` paths; `wiki`'s `vault_layout` and `design`'s `prose_pass` probe the root sibling first. The root generation is discovered, never conjured: create-when-absent defaults stay inside the memory root, so a scratch vault never writes to `<tmp>/../Projects`. Plan/state resolution (`resolve_plan`, queue-status) delegates to agentm's own resolver and picks the new location up from agentm's paired release. Paired with agentm's filing-v2 part 2b (`projects-merge`); this side ships first, per the locked order.

### Changed

- `development-lifecycle` 0.45.0 — `resolve_project.PROJECT_SPACE_SEGMENTS` gains `("..", "Projects")` newest-first; new `vault_projects_dirs()`; `scan_vault_projects()` unions spaces with newest-wins slug dedupe; `_project_slug_from_vault_relpath` parses root-relative `Projects/<slug>` paths.
- `wiki` 0.11.0 — `vault_layout.PROJECT_SPACE_SEGMENTS` gains the root sibling; `CURRENT_SPACE_SEGMENT` is now the newest generation that stays inside the memory root; documenter / style-scope-evaluator / diataxis-author prose names the new chain.
- `design` 0.10.0 — `prose_pass.PROJECT_SPACE_SEGMENTS` gains `../Projects`; the nothing-exists fallback stays inside the memory root; the prose-pass skill names the new store location.

**MINOR.** `/work` could spawn a worktree for a plan's first task, and nothing brought a later session back to it. Both halves of the bind wrote inside the new worktree, so the main clone kept no record of where a plan lived — and step 1.5 skipped itself outright on resume, leaving a resumed session running wherever it happened to open. On Claude Code Desktop that meant hand-writing "enter the existing worktree at `<path>` first" into the opening prompt of every multi-session plan.

### Added

- **A root-side worktree pointer, and a `/work` resume path that follows it** (`development-lifecycle 0.43.2 → 0.44.0`). `worktree_marker.py write` now also records `<main-root>/.harness/worktree-for-<slug>` — one line, the resolved worktree path — alongside the two worktree-local writes it already made, and gains `read` / `clear` verbs over it. Step 1.5 splits into an auto-spawn branch (first run, unchanged) and a re-enter branch (resume) that reads the pointer and calls the host's own primitive against the existing path: `EnterWorktree` with `path`, never `name`.

  The pointer is per-slug because agentm routinely carries more than one active plan, and a shared file would have two in-flight plans overwrite each other's binding. It lives in `.harness/`, which is gitignored, so it stays local state rather than becoming a committed artifact.

  **This is a re-entry, not a spawn.** The pointer is only ever followed to a directory `git worktree list` already claims, and the authority that permitted the original spawn is what put it there — so the durable `isolation.mode: worktree-per-plan` requirement is unchanged and agentm's `check-no-auto-worktree` gate stays clean against this tree (verified by running it here). Staleness is judged by the bind's own `_is_registered_worktree()` rather than a second check, so the fake-slot hazard keeps exactly one definition.

  Every state-of-the-world failure collapses to one non-blocking exit code: absent, stale, unverifiable, repurposed, and already-inside all return exit 1 with a note naming which, so a pointer left behind by a hand-deleted worktree degrades to "carry on in the current directory" and can never stop a plan. Only a malformed slug is loud — and that check is new, because a slug now becomes part of a filename.

### Changed

- **A per-task worktree bind no longer claims to be the plan's worktree.** Step 2.5's bind passes `--no-root-pointer`: that worktree is merged back and pruned inside one session, so recording it would aim the resume path at something already gone. Step 12 clears the pointer at close-out, so a finished plan leaves nothing pointing into a worktree its PR is about to retire.

### Internal

- **`resolve_plan.py` was evaluated and left alone.** It resolves plan *state paths*, delegating to agentm's process seam, which has no concept of a host worktree; the pair it returns in step 1 is absolute and stays authoritative across a re-entry exactly as it already did across a first-run spawn. Teaching it about worktrees would put an isolation-layer concern behind the DC-2 seam boundary for no gain.

## [v3.36.0] — 2026-08-02 — Minor: the board can say "parked", and something finally checks it

**MINOR.** Two GitHub Project boards showed roughly 35 open issues while the roadmap declared every arc complete — under fully green checks. The drift gate diffs rendered issue *bodies*, and status appears in no body template, so a row left Todo whose issue closed months ago was zero drift by construction. Nothing was checking that axis at all.

### Added

- **A `Parked` status, and a `post --park` transition that reaches it** (`github-projects 0.4.0 → 0.5.0`). The board had three options — Todo, In Progress, Done — and no way to say "deliberately deferred". Work adjudicated out of an arc therefore stayed Todo forever, which is most of why the boards read as busy. Parking sets Status to `Parked` and closes the issue as **not planned**, so the open-issue count stays honest while the item stays queryable and visibly distinct from work that actually shipped. It applies to any item type: a Version or Backlog-item set down for the arc parks exactly like a task.

  Parking rides its own flag rather than a `--type <itype>-park` update, because it records a *decision about* the work rather than progress *on* it — it folds no template content and posts no comment, so `apply_update`'s seam was the wrong one. The option itself was added to both live boards by the additive procedure the design already specified (every existing option resubmitted with its id, the new one without): zero item churn across all 371 items, every pre-existing option id unchanged.

- **`check_status_invariant.py` — a gate on the axis the body gate cannot see.** A non-Done row whose issue is closed means the vault lags reality; a Done or Parked row whose issue is still open means the close never landed. Both directions fail the gate. Built as a separate reader over the same primitives rather than as an extension of `compute_drift`, because the drift oracle is never modified from below and three other modules route through its behavior.

  Verified against the pre-sweep vault — the exact state where the existing gate reported PASS — where it flags precisely the 19 known-stale rows and nothing else. It cannot run in CI and does not pretend to: `.harness/` is gitignored, so its config is absent there and it skips at exit 0. Exit 2 is reserved for a failed read, so a rate-limited run is never mistaken for a clean one.

- **A release must close every `GH #N` it names** (`conventions 0.10.0 → 0.11.0`). Coalescence item 3 ("boards reconciled") was prose a human was trusted to honor, and the one mechanical check nearby covers only the single shipping row and silently skips when none is passed. Fed the real v9.0.2 and v9.0.3 release bodies with the issue states as they actually were, this check fails both — those releases each named their roadmap id verbatim while the issue stayed open for weeks. Matching is deliberately narrow: a bare `#123` is almost always a PR link, and a merged PR closes by a different mechanism than the issue it ships.

### Changed

- **The release close-out now reaches work a release *fulfilled*, not only work it created** (`development-lifecycle 0.42.0 → 0.43.0`). The step existed and ran correctly; its scope was the gap. It covered the shipping Plan and its parent Feature, so a release that satisfied a pre-existing backlog row — by opening a fresh Plan, shipping it, and flipping that Plan Done — left the older row at Todo indefinitely. Fulfilled rows now record a `promotion` to whatever actually shipped them, so the linkage survives instead of the row quietly vanishing, and era containers close once their scope has landed. Both need an explicit close: a status-flipped non-task post writes the Status field and never closes the issue. A container with live child scope names where that scope moved before closing, or the close orphans it.

### Internal

- **A parent-closes-when-all-children-close rule was evaluated and rejected.** "All children closed" is vacuously true of a childless container, so the rule reduces to *close every container with no children* — which would have closed a genuinely open row while still leaving V6 open, since V6 has a live child. It would have fixed none of the four containers it was proposed for. The real defect was never missing roll-up; it was that nothing checked status against reality.
- **Two live behaviors documented because they surprised this work.** The boards run a built-in auto-close workflow, so setting Status to Done closes the linked issue — which is also why board status and issue state agreed perfectly beforehand. And `gh issue close` discards `--comment` when the issue is already closed, so no close-with-comment path may assume the comment landed.
- Both governing designs amended in the same landing, with the rejected alternatives and re-audit triggers recorded. 34 new tests across the three additions.

## [v3.35.0] — 2026-08-01 — Minor: an issue can be tracked without being rewritten

**MINOR.** Board sync assumed the vault owns every issue body it tracks — the assumption that makes `update` drift safe to auto-correct. Five real, open issues on agentm's board broke it: a human had written each one in full, while every board template renders a single-line digest. Reconciling them the obvious way turned out to arm their destruction.

### Added

- **`body_owner: "github"` — an item can be tracked without being rewritten** (`github-projects 0.3.6 → 0.4.0`). Board sync assumes the vault owns every body it tracks, which is what makes `update` drift safe to correct. Some issues break that assumption: a human writes a full issue — scope, out-of-scope, rationale, cross-impacts — and every template here renders a **one-line digest**, so re-rendering it is a deletion. An item carrying the flag declares the live body authoritative: `plan_item_action` resolves it to `noop` once materialized, before the body comparison, so no `gh issue edit` is ever emitted against it. `CREATE` is unaffected — an item with no issue has no human body to protect yet.

  Found reconciling agentm board #2, where five real, open, hand-written issues sat on the board but not in the vault source and were reported as orphans on every run. Adding them is the obvious fix and is a trap: `orphan` is inert and never auto-corrected, but a vault-backed item reclassifies to `update`, which `drift_correct.py` **does** execute. Quieting the drift report is what arms the destruction. The edit was made, caught in a dry-run, and reverted before anything was overwritten.

- **`compute_body_owned()`, reported separately from drift** — the guard means these items produce no drift line at all, and an item absent from every report is indistinguishable from one nobody tracks. They get their own labelled section, printed on every path including the clean "in sync" one. Deliberately not folded into `compute_drift()`: a body-owned item is correctly configured rather than drifting, so it would fail the board-sync gate forever. Body-owned lines stay out of the drift-report marker digest, since a steady state should not re-post an otherwise identical report.

### Internal

- `body_owner` had to be added in four places at once — `_STRUCTURAL`, the `Item` dataclass, `parse_items`, and `to_dict`. `load_items()` folds any *unrecognized* top-level key into `.fields` as a superset read, so a flag missing from `_STRUCTURAL` sinks into `fields`, reads back as `None`, and silently re-arms the exact overwrite it exists to prevent. An unrecognized value raises rather than defaulting to vault-owned, for the same reason: a typo must not resolve to the dangerous side.
- 19 new tests, mutation-checked rather than trusted — dropping the key from `to_dict`, dropping it from `_STRUCTURAL`, disabling the value validation, and removing the guard itself each turn the new tests red. The `drift_correct` test ships with a control proving the same fixture *without* the flag does produce an `update` finding; without it the test would pass against a fixture that simply never drifted.

## [v3.34.1] — 2026-08-01 — Patch: record the second listener on the phase-close events

**PATCH.** Documentation only — no shipped plugin content changed, so no plugin version moves.

[v3.34.0](https://github.com/alexherrero/crickets/releases/tag/v3.34.0) gave agentm's orphaned `phase_dispatch` bridge a caller, and the design entry describing it said those events did one thing: reflect the session and refresh skills. agentm has since hung a second consumer on the same two events — crystallization's phase-close trigger, [agentm PR #384](https://github.com/alexherrero/agentm/pull/384) — so `post-work` and `post-release` now also stage a bare candidate for later distillation. A reader of this design should not have to cross into agentm's own to learn that.

### Changed

- **[`crickets-development-lifecycle.md`](wiki/designs/crickets-development-lifecycle.md) gains a 2026-07-26 amendment-log entry** — recorded as an amendment rather than a rewrite of the original entry, because the original's reasoning still holds exactly as written: a second consumer joining the same events changes neither the events nor their contract, only what agentm does once they land. `work.md` and `release.md` are untouched — their text already just says "fires the bridge", which stays true regardless. Re-audit trigger noted in place: a third agentm-side consumer, or a narrower investigative-session event superseding crystallization's own trigger design.

## [v3.34.0] — 2026-07-25 — Minor: wire a caller for agentm's orphaned phase_dispatch bridge

**MINOR.** Loose Ends follow-on, cross-repo with agentm. agentm's V5-5 orchestration bridge (`harness_memory.phase_dispatch`) was built, tested, and documented — and called by nothing, since the plugin that used to call it (`developer-workflows`) was retired and `development-lifecycle` never grew the wiring. On Claude Code the Stop hook reflects every session regardless, so the gap went unnoticed there; on Antigravity, which has no Stop hook, this was a real behavior gap, not redundancy-with-a-fallback.

### Added

- **`agentm_bridge.py`'s sixth verb, `phase-dispatch`** ([#214](https://github.com/alexherrero/crickets/pull/214); `development-lifecycle 0.41.0 → 0.42.0`) — proxies `harness_memory.py`'s `phase-dispatch` CLI verb, honoring the design's own re-audit trigger (extend the merged dispatcher, don't start a new bridge file) for the second time. `work.md` fires `phase-dispatch post-work` after each task's commit (step 9.6); `release.md` fires `phase-dispatch post-release` after the release lands (step 8.5). Both always exit 0, matching `phase_dispatch()`'s own non-blocking contract — dedup and cooldown stay entirely agentm-side.

## [v3.33.0] — 2026-07-24 — Minor: release and generator polish

**MINOR.** Crickets errand lane of the agentm-vault "Loose Ends" cleanup arc (Bucket 3) — a small, self-contained batch. `/release` and `ship-release` gain a close-out check that prompts confirming whether a release's governing living design needs updating, keyed off the plan's own `touches_architecture:` flag rather than a new heuristic — distinct from the existing `parent_design_doc` drift check, which only catches a design that was cited and then drifted, not one that was never cited at all. The generator gains a Claude Code marketplace rename tombstone: a `renamed_from:` `group.yaml` field feeds a top-level `renames` map in the built `marketplace.json` (Claude Code v2.1.193+), so an install on a plugin's old name resolves natively instead of a bare `plugin-not-found`. Proven with two real cases, not synthetic fixtures — `wiki` (single-hop) and `tokens` (two-hop chain) — closing crickets #41's long-standing v3.x residual. Bundled in the same tag: a prior, separately-merged fix (#210) hardening worktree-slot integrity against a silent fake-slot bug, whose own version bump had been deferred to this release.

### Added

- **`/release` constraint 10 + Process step 4c, "Hook 7"** (`b62e171`, #213; `development-lifecycle 0.40.0 → 0.41.0`) — when the resolved plan's `touches_architecture: true`, close-out prompts naming the governing design and asking whether its body + amendment log need reconciling in this same landing. A session-discipline prompt, not a mechanical gate; degrades silently (no prompt) when the flag is absent (a bare `/bugfix` or hand-written plan).
- **`ship-release` checklist item 9** (`b62e171`, #213; `conventions 0.9.0 → 0.10.0`) — mirrors the same `touches_architecture:`-keyed prompt for sessions cutting a release through the standalone skill rather than the full `/release` phase.
- **Generator `renamed_from:` field + Claude Code `renames` map** (`b62e171`, #213; `conventions 0.9.0 → 0.10.0`, `wiki 0.8.0 → 0.9.0`, `tokens 0.5.2 → 0.6.0`) — `scripts/src_model.py`'s new `build_renames_map()` walks each group's declared rename chain and assembles consecutive-pair entries into `dist/claude-code/.claude-plugin/marketplace.json`'s `renames` object, so a multi-hop rename resolves through every hop rather than collapsing to a single jump. Antigravity gets an explicit named skip (no marketplace-schema field exists there yet) — the existing `reconcile_plugins.py` fallback still covers it. `claude plugin validate` (already wired into CI, non-strict by design) confirmed clean against the new output.

### Changed

- **`crickets-conventions.md`'s `governs:` frontmatter corrected** (`b62e171`, #213) — was still naming the pre-merge `src/releasing-conventions/`/`src/testing-conventions/` directories from before the AG Wave A merge into `src/conventions/`, silently falling through to the parent HLD's broad fallback for anything under `src/conventions/`.
- **Worktree-slot integrity hardened against a silent fake-slot bug** (`33ed170`, #210; `development-lifecycle 0.39.0 → 0.40.0`) — `worktree_marker.py` now refuses to bind a plan marker into a slot not confirmed present in `git worktree list --porcelain`; a `SessionStart` check warns loudly when a slot's git toplevel resolves to the parent repo instead of itself; `doctor_worktrees.py` gains a convention-agnostic scan of every `.claude/worktrees/*` directory on disk. Closes a gap found live: two agentm sessions had been operating on a shared main checkout for up to 12 days because their assigned worktree slot was a bare directory that never went through `git worktree add`.

### Internal

- **Living designs amended, same landing** (`b62e171`, #213) — `crickets-conventions.md` and `crickets-build-system.md` both gain amendment-log entries (why-not reasoning + re-audit triggers) for the two features above; the latter records ADR 0013's own re-audit trigger firing ("a host plugin-manifest/marketplace schema change" — exactly what Claude Code shipping the `renames` field is).
- **Adversarial review filed two non-blocking follow-ups** — a `build_renames_map` docstring overclaims that `lint_src.py` catches a cross-group `renamed_from` collision or cycle (it currently doesn't validate the field at all), and the generator's per-host rename scoping is untested and currently vacuous on real data (both groups that declare `renamed_from` happen to support both hosts). Neither affects today's shipped output; both are filed as a consolidated follow-up.

## [v3.32.0] — 2026-07-17 — Minor: open a project by name

**MINOR.** `/open` (alias `/orient`): tell it a project's name and it locates the right one, confirms the match with you, and gives you a short summary of where things stand — what it is, which plan tasks are done, what happened recently, what's queued, and its board status. Read-only, the same posture as `/queue-status-lite` — it never resumes work or touches a plan on its own. It resolves the project across three sources (your registered repos, the vault's project tree, and agentm's recall search), each failing gracefully on its own if it isn't available, so you always get whatever it can find rather than nothing at all. An optional `--note` flag saves that same summary into the project's own state folder, so a phone-based capture surface can read it later away from your machine. Ships as the crickets half of the FRIDAY arc's "Open a project by name" feature (agentm pairs it with the memory-engine side).

### Added

- **`/open` and `/orient`** (`01a8d2a`, #209; `development-lifecycle 0.38.0 → 0.39.0`) — one implementation, two names, both read-only. LOCATE resolves a project by name across registered repos, the vault's project tree, and agentm recall; CONFIRM shows one match, a short list to pick from, or says it found nothing; ORIENT renders the summary by reusing the existing plan-status reader rather than re-deriving it. The optional `--note` flag writes that same summary into the project's own state folder, overwriting cleanly each time rather than piling up.

### Internal

- **A fifth lookup joins the existing bridge to agentm** (`01a8d2a`, #209) — rather than write a new helper script, `/open`'s registered-repos lookup extends the same bridge the other four agentm lookups already share, per that bridge's own standing rule for exactly this situation.
- **Living design updated** (`01a8d2a`, #209) — `/open` is recorded as the eventual replacement for a previously-planned "notify me when something changes" feature: asking for an update now gets you the same answer a notification would have, without needing to build the separate machinery first.

## [v3.31.0] — 2026-07-17 — Minor: prose-pass hardens against guard-leakage and stream truncation

**MINOR.** Two failure modes from a real run (F1 session, 2026-07-17, agentm's capture design again) get hardened against: Gemini stapling FACT-GUARD lines into the document as new content (~10 redundant insertions in one pass, including the same guard verbatim in three places), and `agy`'s print-mode misreading a literal `<thought>`/`<thinking>`/`<answer>` token in the document body as its own reasoning-tag opener — truncating the output stream at that exact byte, reproducibly, across retries. `prose_pass.py`'s task prompt now tells the model the FACT-GUARD list is verification-only context, never content to insert; a new mechanical check joins the existing structural-contract retry-then-degrade flow. A new escape/restore pair keeps the literal tokens out of the outbound prompt (restored losslessly on the way back); a truncation heuristic catches whatever slips through anyway and redirects to a new section-by-section fallback instead of blindly retrying the same failing full-document call — since a call that truncates fails at the same byte every time. The `prose-pass` skill's Step 2 checklist and exit-code table document both behaviors.

### Added

- **FACT-GUARD leakage detection** (`4a87a60`, #205; `design 0.8.0 → 0.9.0`) — `guard_leakage()` flags any sentence in the revised document that has no counterpart in the original and closely paraphrases a FACT-GUARD line, joining the existing one-retry-then-degrade flow. The prompt template also states outright that the FACT-GUARD list is verification-only.
- **Risky-tag escaping and a section-by-section truncation fallback** (`4a87a60`, #205) — `escape_risky_tags()`/`restore_risky_tags()` keep `<thought>`/`<thinking>`/`<answer>` tokens out of what's sent to `agy`; `looks_truncated()` distinguishes a real stream cutoff (short AND ending dirty) from a short-but-complete off-contract reply (already caught by the structural-contract check) and redirects to `split_sections()` + `_run_sectioned_pass()` rather than repeating a call that fails at the same byte every time.

### Internal

- **`wiki/how-to/Run-A-Prose-Pass.md` notes the automatic path** (`66ce54f`, #204) — PR #203 wired the prose pass into `/design author` and the wiki `documenter` agent as the default, but the how-to page still framed it as something invoked by hand; adds a pointer to `Author-A-Design` and reframes the manual steps as for prose outside those two flows.

## [v3.30.0] — 2026-07-16 — Minor: the prose pass — Gemini simplifies, Claude verifies, now on by default

**MINOR.** Design docs and wiki pages get a cross-model readability pass the same way code already does: a different model reads the prose an author can no longer see clearly, and the author verifies before it ships. `scripts/prose_pass.py` sends a document to Gemini (via `agy`) with a mandatory fact-guard list (the truths a simplifier could plausibly invert) and the operator's voice pack inlined verbatim, then mechanically checks that the frontmatter, headings, table structure, and Document History came back byte-identical — retrying once, and degrading loudly (never silently) if `agy` is unavailable or the structural contract breaks twice. The `prose-pass` skill covers the human half: verify every fact-guard held, spot-check claims against the code, restore hand-written lines verbatim, then deploy. That pattern is now the **default**, not a tool you remember to reach for: `/design author` runs it automatically at Step 5 and on review-pass entry, and the wiki `documenter` agent runs it on every drafted page before its preview.

### Added

- **The cross-model prose pass, `prose-pass`** (`abf6871`, #202; `design 0.6.0 → 0.7.0`) — `scripts/prose_pass.py` (the prose sibling of `code-review`'s `cross-review.sh`: prompt-first `agy` invocation, stdin closed, exit 0/1/2 contract, `PROSE-PASS-DEGRADED` markers) + `skills/prose-pass/SKILL.md` (the verification checklist). Proven by hand against agentm's capture design, where an un-guarded first pass inverted document truths — hence the mandatory fact-guard list.

### Changed

- **The prose pass becomes the default for authoring, not a standalone tool** (`bf522bd` + `aeed89c`, #203; `design 0.7.0 → 0.8.0`, `wiki 0.7.2 → 0.8.0`) — `/design author` now runs it automatically before the operator reads a doc end to end (Step 5 and review-pass entry), folding the run into that day's consolidated Document History row. The wiki `documenter` agent runs the same pass on every drafted page before preview-before-write, resolving the `docs-prose-style` genre overlay explicitly since the script defaults to `design-doc-prose`. Both callers relay the `PROSE-PASS-DEGRADED` marker verbatim and fall back to a Claude-only conformance pass rather than blocking authoring when `agy` is unavailable.

### Internal

- **Reconciled two independent builds of the same primitive.** A sibling task built its own copy of the prose-pass contract in parallel with #202 landing; once #202 merged, the duplicate was dropped and every caller rewired against the real, tested `prose_pass.py` + `prose-pass` skill — confirmed with a live end-to-end probe against the actual `agy` call, not just mocks.

## [v3.29.0] — 2026-07-16 — Minor: cross-review keeps working after Google retired the Gemini CLI

**MINOR.** Google discontinued the standalone Gemini CLI for individuals mid-window ("migrate to the Antigravity suite of products"); `cross-review.sh`'s transport retargets to `agy` (the Antigravity CLI, still serving Gemini models) with the same output contract, retry, and degradation-marker behavior carried over verbatim. Alongside it: every `wiki/reference/` page not already rewritten this arc got a cross-model plain-English pass (pairs with [agentm v8.1.0](https://github.com/alexherrero/agentm/releases/tag/v8.1.0)), the remaining reference-page truth-audit gaps got closed, and a real publish-time bug — a bare wiki-page link getting rewritten into a broken asset URL — got caught and fixed twice (once for a genuinely different failure shape than the one #191 already handled).

### Added

- **`testing-strategy`'s Prove-It Pattern gains an explicit bug-fix regression-test sub-rule** (`afcb569`, #200; `code-review 0.3.1 → 0.3.2`) — prompted directly by a real case in the sibling repo (agentm PR #316, corrected in #317): a regression test that only ever passes was never proven to test anything. Revert the fix and confirm the test actually fails, using the real failure's own reproduction shape, not a simplified stand-in.

### Changed

- **`cross-review.sh` retargets from `gemini` to `agy`** (`be1696b`, #197; `code-review 0.3.0 → 0.3.1`) — architecture unchanged (output contract, single retry, exit-code semantics, the `CROSS-REVIEW-DEGRADED` marker now keyed on `command -v agy`), all carried over verbatim. One real adaptation, confirmed via live probes: `agy -p` doesn't append piped stdin to the prompt the way `gemini -p` did, so review material is now concatenated directly into the `-p` argument instead.
- **Every `wiki/reference/` page not already rewritten this arc gets a cross-model plain-English pass** (`402f665`, #199; pairs with agentm #315) — scale-up of an operator-approved pilot: each page ran through a real cross-model call (`agy`, Gemini 3.1 Pro) for a style-only rewrite, mechanically truth-guarded against the pre-rewrite text. A handful of pages the rewrite couldn't cleanly reproduce without drift were left on their original text rather than shipped wrong.

### Fixed

- **Publish-time transform stops mis-rewriting bare wiki-page links as broken asset URLs** (`88286a7`, #201; `wiki 0.7.1 → 0.7.2`) — the asset-link rewriter only exempted `.md`-suffixed links from its "relative non-.md href = asset" rule, but GitHub Wiki's other page-link convention — a bare, extension-less link like `[Capability resolver](Capability-Resolver)` — is pervasive throughout this wiki too and was getting rewritten into a fabricated `raw.githubusercontent.com` URL. Same bug shape caught independently in agentm's sibling copy of this script while cutting its own v8.1.0. Replaces the `.md`-suffix exemption with an explicit real-asset-extension allowlist; new `test_wiki_publish_transform.py` (7 tests — no coverage existed before this fix).
- **`wiki_publish_transform.py` strips frontmatter and fixes asset links at publish time** (`2deb87c` + `1bca836`, #191 + #192; `wiki 0.6.2 → 0.6.3`) — GitHub Wiki doesn't render YAML frontmatter and doesn't resolve tree-relative asset links against its flat page URLs; both were broken on the published wiki even though they render fine in a git checkout. Wired into `wiki-sync.yml` between rsync and commit, plus a post-publish smoke check.
- **The remaining reference-page truth-audit gaps closed** (`28fce0d`, #198; `76ba304` + `990bab5`, #193 + #195) — every `wiki/reference/` page's checkable claims verified mechanically against live source; real drift found and fixed (a quoted example that didn't exist in the source file, an undercounted hooks table, a reversed rename direction) plus the `developer-workflows` → `development-lifecycle` naming reconciliation.
- **`check-wiki.py` gains agentm's top-note-length rule (rule q)** (`ab32927`, #196; `wiki 0.7.0 → 0.7.1`) — `check-cross-repo-script-parity.py` flagged the port as missing; crickets' own `designs/` carried the same live violation once checked (`crickets-composition.md`'s top-note ran 64 words).
- **`AGENTS.md`'s plugin-group roster reconciled with the current `src/` names** (`bc048ee`, #194).

### Internal

- Plugin-group version bumps landed inline with their PRs this range: `code-review` 0.3.0 → 0.3.2 · `wiki` 0.6.2 → 0.7.2.

Pairs with [agentm v8.1.0](https://github.com/alexherrero/agentm/releases/tag/v8.1.0).

## [v3.28.0] — 2026-07-12 — Minor: the Consolidation arc's follow-ups batch lands on crickets

**MINOR.** This is the crickets half of the follow-up work that ran after the Consolidation arc's exit gate — five PRs (#186–#190) spanning a real bug fix, a cost-gate wiring, a visitor-facing wording pass, mechanized close-out checks with cross-review's silent-fallback risk closed, and a docs-drift correction. Pairs with [agentm v8.0.0](https://github.com/alexherrero/agentm/releases/tag/v8.0.0), which declares the V8/Autonomy era complete ahead of its deeper proving report by explicit operator decision, and carries the agentm-side half of this same window.

### Added

- **Coalescence close-out checks mechanized** (`78b7ee8`, #189; `conventions 0.8.2 → 0.9.0`) — `src/conventions/scripts/coalescence_checks.py` turns three of the seven-item coalescence-gate checklist into cheap, deterministic assertions wired into `ship-release`'s preconditions: the release's tag has a matching narrative row (falling back to agentm's Completed-Features.md when this repo has no local copy of its own), no `PLAN.archive.*` file sits flat in `.harness/`, and a named board item is actually closed. A FAIL aborts the cut with a specific message; a SKIP (the convention not wired up) never blocks.
- **Cross-review degradation is now visible, not silent** (`78b7ee8`, #189; `code-review 0.2.7 → 0.3.0`) — confirmed the Gemini CLI is genuinely absent on the reference machine and that `cross-review.sh`'s fallback path was real but silent. Both fallback paths (missing binary, twice-malformed reply) now print a `CROSS-REVIEW-DEGRADED: ...` marker on stdout, and `adversarial-reviewer-cross.md` relays it verbatim instead of paraphrasing it away.
- **Fan-out cost gate wired into the dispatch-announcement path** (`4f3e3ff`, #187; `development-lifecycle`) — the CONS-9 proving window's own scenario, wiring `fanout_cost_gate.py`'s existing budget check into a real dispatch flow rather than leaving it callable-but-unconsumed.

### Changed

- **Visitor-facing "what is crickets" wording** (`3c6a16b`, #188) — README/wiki Home lead and the explanation landing page now open with the "AgentM is the brain, crickets is the toolbox of hands" framing in place of more abstract prior copy; the GitHub About line updated to match.
- **`wiki/architecture/plugins/Plugins.md` roster reconciled against the real `src/*/group.yaml` manifests** (`e3cade9`, #190) — the page had drifted (missing `diagnostics` and `research`, still listing two now-merged conventions plugins as separate), caught while writing the wording pass above and fixed as its own follow-up.

### Fixed

- **`session-cost-capture.sh`'s transcript-slug no longer double-dashes** (`095f8e8`, #186; `tokens`) — the canonical hook script's slug formula produced a leading double-dash (`tr` alone already emits the leading dash from an absolute path's `/`), silently no-op'ing every firing of an installed hook; caught while dogfooding the hook in agentm during the same window, fixed here at its canonical source.

Pairs with [agentm v8.0.0](https://github.com/alexherrero/agentm/releases/tag/v8.0.0).

## [v3.27.0] — 2026-07-10 — Minor: Consolidation arc closes on crickets — slimming, gate hardening, and prose restoration

**MINOR.** This release closes out the crickets side of the Consolidation arc. CONS-2 slims the repo: seven dead one-off/superseded scripts are retired, four duplicate `find_*.py` discovery bridges (capability / governing-design / process-seam / workflow-persona) merge into one `agentm_bridge.py` behind a four-verb dispatcher, a new `check-cross-repo-script-parity.py` gate compares crickets' and agentm's independently-maintained PII/wiki rule sets for drift, and `recoverability_classifier.py` — shipped fully implemented but callable only from its own unit test — finally gets a real `push` CLI wired behind the recoverability skill's push guidance. CONS-3 restores prose discipline: `check-slop.py` flips from report-only to blocking (`--strict`) at warning-tier across crickets' two call sites, ten genuine slop findings get hand-fixed across seven pages (not blanket-stripped), and eleven reference pages that were actually prose-shaped explanation get re-homed to `wiki/explanation/`. Also ships a small KeyError fix in the github-projects aggregate render and a docs sweep repointing the last stale `src/pii/` references to `src/privacy/`. This is the crickets half of a coordinated pair with agentm's own Consolidation-arc release, cutting around the same time — the cross-link lands here once both sides are confirmed live.

### Added

- **Cross-repo script parity gate** (`6c71854`, #182) — `check-cross-repo-script-parity.py` compares the PII-kind and check-wiki rule-letter sets between crickets' canonical copies (`check-no-pii.sh`, `check-wiki.py`) and agentm's independently-maintained scripts, flagging real drift while tolerating the one documented divergence (crickets' 3 component-overview rules, agentm's `--jsonl-out` flag). Wired report-only into `check-all.sh` and the `obsidian-vault-conformance` CI job.
- **`recoverability_classifier.py` wired behind the push classification** (`6c71854`, #182; `developer-safety 0.4.0 → 0.4.1`) — a new `push` CLI resolves local/remote SHAs and exits on the Verdict; the recoverability skill now invokes it for the mechanically-checkable half of a push's recoverability (fast-forward vs. history-rewrite) instead of judging by prose alone.
- **`check-slop.py` flips from report-only to blocking** (`6f0c7a9`, #183) — crickets' two call sites (`check-all.sh`, `tests-linux.yml`) move from `--report` to `--strict`; error/warning-tier findings now block, suggestion-tier never does, per the gate's existing exit-code design. Documented in `CI-Gates.md` and locked against silent regression by `test_ci_consistency.py`.

### Changed

- **Four `find_*.py` bridges merge into `agentm_bridge.py`** (`6c71854`, #182; `development-lifecycle 0.36.0 → 0.36.1`) — `find_capability.py`, `find_governing_design.py`, `find_process_seam.py`, and `resolve_workflow_persona.py` each re-implemented the same discovery cascade under their own filename; merged into one module behind a four-verb dispatcher, preserving every discovery order, exit code, and graceful-skip behavior verbatim. Every caller (six phase commands, the dependabot-fixer skill, the session-start hook, `check-no-dangling-name.py`) repointed.
- **11 misfiled reference pages re-homed to `wiki/explanation/`** (`6f0c7a9`, #183) — Design-Docs, Developer-Safety, GitHub-CI, Obsidian-Vault-Backend, PII, Releasing-Conventions, Repo-Layout, Status-Line-Meter, Testing-Conventions, Token-Audit, Wiki-Maintenance were prose-shaped, not lookup-shaped; sidebars and the two how-to pages that only linked one of them for their reference-mode outbound link are updated.
- **Load-bearing hint gains an explicit term-of-art carve-out** (`6f0c7a9`, #183; `wiki 0.6.1 → 0.6.2`) — documents the already-suggestion-tier exemption explicitly, matching the first-class/robust carve-outs.
- **Stale `src/pii/` references repointed to `src/privacy/`** (`d284112`, #181) — the last docs left over from the `pii` → `privacy` plugin rename.

### Fixed

- **`github-projects`: `plan_goal` missing on a progress entry no longer KeyErrors the aggregate render** (`69fefa1`, #180; `github-projects 0.3.4 → 0.3.5`) — `_progress_values()` now reads `p.get("plan_goal")` instead of direct dict indexing, letting `fill()`'s documented None-drops-the-clause optionality handle the gap.
- **Wiki stale-xref false positives on SVG/asset links and Home/structural links** (`6c71854`, #182) — `diataxis-author`'s stale-xref heuristic now skips non-`.md` link targets and accepts Home/`_Sidebar`/README as valid link targets again.

### Internal

- **Seven dead one-off/superseded scripts retired** (`6c71854`, #182) — `manifest-info.py`, `merge-settings-fragment.py`, the `correction_*` dogfood trio, `migrate-adr.py`, and `add_select_options.py`, plus every companion test, with no live caller remaining for any of them.
- **Ten genuine check-slop findings hand-fixed across seven pages** (`6f0c7a9`, #183) — reviewed individually rather than blanket-stripped; findings inside historical amendment-log quotes or literal architectural usage (folded-ADR titles) were deliberately left untouched. `check-slop --strict`: 331 → 321 findings, still 0 errors / 0 warnings.
- **Plugin-group version bumps landed inline with their PRs this range:** `developer-safety` 0.4.0→0.4.1 · `development-lifecycle` 0.36.0→0.36.1 · `github-projects` 0.3.4→0.3.6 · `maintenance` 0.2.4→0.2.5 · `privacy` 0.6.0→0.6.1 · `wiki` 0.6.0→0.6.2.

## [v3.26.0] — 2026-07-09 — Minor: AG Waves C+D close out; the crickets half of the Autonomy arc lands

**MINOR.** Architecture-Governance Waves C and D close out across eight plugin groups — diagnostics (`/diagnose`), research (idea-search over the recall engine, forward-learning), design + conventions + developer-safety (the Wave C design cluster), maintenance (four new primitives), tokens/privacy/diagnostics (session-cost capture, privacy-review + Semgrep pack, scrub-text surface), development-lifecycle (workflow-step persona adoption, dependabot-fixer/`/bugfix` cross-wired onto `diagnose()`), and github-projects (doc reconciliation, the Planner (TPM) depth-maintainer/drift-corrector). Alongside Wave D, this release ships the crickets half of the Autonomy arc's observability ledger and the board tracking-model decision — pairs with [agentm v5.14.0](https://github.com/alexherrero/agentm/releases/tag/v5.14.0), which ships the agentm half (runner aggregator, dashboard, control plane).

### Added

- **Observability ledger — crickets half** (`ebf1b92`, #174) — the event log, attribution fields, and the reader repoint agentm's runner aggregator folds into its SQLite rollup.
- **Task attribution wired through the ledger** (`9a45a5b`, #176; `tokens 0.5.0 → 0.5.1`) — `event_log.resolve_attribution_tags()` reads a second worktree-local marker, `.harness/active-task` (mirroring `active-plan`'s own `_read_marker` helper), written by agentm's control-plane dispatch alongside the plan marker before a dispatched session spawns. `task`/`arc` had shipped hardcoded `None` in the ledger's first cut; `arc` stays `None` since the dispatch substrate has no arc concept to read one from. Additive and backward-compatible.
- **Board tracking model decided** (`ee63488`, #175) — repurposes the board's `Track` field for dispatch tier rather than adding a by-agent axis; pairs with agentm #254's `board_sync.py` wiring.
- **AG Wave C — diagnostics: the `/diagnose` engine** (`fa866bf`, #153).
- **AG Wave C — research: forward-learning** (`0b08ca1`, #173) — learn-forward + codebase-improvement.
- **AG Wave C — research: idea-search over the recall engine** (`20d949a`, #156, reduced scope).
- **AG Wave C — design-and-conventions cluster** (`8e31550`, #160) — design, conventions, developer-safety.
- **AG Wave C — maintenance: four new primitives** (`f9e4252`, #157) + a cross-plugin bridge collision fix.
- **ci(nightly): main-HEAD full-matrix backstop, crickets half** (`d6f2f6c`, #155) — pairs with agentm's own nightly backstop.
- **AG Wave D — session-cost capture, privacy-review + Semgrep pack, scrub-text surface** (`2fb8ad6`, #166) — tokens/privacy/diagnostics.
- **AG Wave D — dependabot-fixer + `/bugfix` Analyze cross-wired onto `diagnose()`** (`38c6feb`, #168) — diagnostics/maintenance/development-lifecycle.
- **AG Wave D — github-projects doc reconciliation + Planner (TPM) depth-maintainer/drift-corrector** (`f3d6992`, #164).
- **AG Wave D — workflow-step persona adoption** (`a1f1f5e`, #163).
- **AG Wave D — opinion request-by-name wiring, narrowed to 2 real bindings** (`e8a8178`, #162).
- **`opinion-consumer-grammar` proven on `design→good` and `code-review→good`** (`eabf8cc`, #167).

### Changed

- **AG Wave D personas: opinion-consumer conformance sweep, crickets side complete** (`44e1e1f`, #170).
- **docs(privacy,tokens,diagnostics): Wave D design docs reconciled to shipped state** (`c1f7500`, #169).
- **docs(designs): shipped components flipped to as-built + version-matching policy settled** (`4241db2`, G12 AG close-out sweep).
- **docs(designs): session-cost capture flagged superseded by `agentm-autonomy`** (`ead099d`, AA2).
- **docs(diagnostics): `[PENDING-IMPL]` markers flipped now the engine shipped** (`4708ddb`).
- **docs(troubleshooting): plugin-agent tool-scoping host gap documented** (`457665b`, #158).

### Internal

- **fix(github-projects): `materialize()` no longer drops already-issued plans/tasks** (`299cde8`); **link new issues to the project board on create** (`ce8c2ff`, #159).
- **fix(worktree_marker): carry the full `project.json` into spawned worktrees** (`2669e80`); **carry the isolation block into every worktree** (`272a8e2`).
- **fix(diagnostics): stop the real-bridge tests' cleanup from stripping other test files' state** (`b2577b4`, part of #154).
- **fix(finalize_unit): PII guard scopes to the diff, not the whole tree** (`a8bc5a7`).
- **fix(pr_helpers): "nothing to commit" is not a finalize failure** (`0b78cda`).
- **Plugin-group version bumps landed inline with their PRs this range:** `code-review` 0.2.6→0.2.7 · `conventions` 0.1.0→0.4.0 · `design` 0.2.1→0.6.0 · `developer-safety` 0.3.6→0.4.0 · `development-lifecycle` 0.34.1→0.36.0 · `diagnostics` 0.0.1→0.1.4 · `github-projects` 0.2.4→0.3.4 · `maintenance` 0.2.0→0.2.4 · `privacy` 0.4.0→0.6.0 · `research` 0.1.4→0.2.0 · `tokens` 0.3.0→0.5.1.

## [v3.25.0] — 2026-07-06 — Minor: worktree-native flow — host worktrees + PR-per-plan

**MINOR.** `/work` and `/bugfix` no longer spawn worktrees through the bespoke `spawn_worker.py` — they call the installed host's own worktree primitive directly (Claude Code `EnterWorktree`; Antigravity New-Worktree-Mode/`invoke_subagent`), then bind it to the named plan with a new, much smaller `worktree_marker.py`. `/spawn-worker` and `/integrate-worker`, the two full standalone commands that wrapped `spawn_worker.py`/`integrate_worker.py`, retire entirely — the auto-spawn-and-PR flow now covers both jobs end-to-end. A plan's final task pushes its branch, opens a PR carrying the close-out summary, and arms `gh pr merge --auto --squash` immediately; "Allow auto-merge" is enabled on this repo (and [agentm](https://github.com/alexherrero/agentm)). A new `worktree_shepherd.py` runs on the `agentm-runner` scheduler to reclaim provably-safe orphaned worktrees and rebase any PR GitHub reports behind its base. This is the load-bearing sequencing note: branch protection (`required_linear_history`, the `aggregate` required check) was already live before this release, landed in the prior wave specifically so a PR gated by it structurally cannot merge red — the old local merge-then-gate-then-hard-reset model this release retires had become redundant machinery duplicating a guarantee GitHub's own protection already provides more strongly, not a safety net worth keeping alongside it.

### Added

- **Host-native worktree auto-spawn** — `/work` / `/bugfix`'s isolation-check step calls `EnterWorktree` / New-Worktree-Mode instead of `spawn_worker.py`; new `worktree_marker.py` carries the LC-6 preflight-reconcile guard and the LC-2 `vault_project` divergent-override copy that script used to do, with none of its git-worktree-creation/rollback/locking machinery (the host owns that now).
- **PR-per-plan close-out with armed auto-merge** — `finalize_unit.py` takes an explicit `--branch` (the real branch the host primitive returned, not a `worker/<slug>` guess) and `pr_helpers.finalize_pr` arms `gh pr merge --auto --squash` right after `gh pr create` (non-fatal if the arm itself fails).
- **`worktree_shepherd.py`** — reclaims worktrees/branches that are orphaned, old enough, and provably safe (every commit already on the remote copy, or the branch never diverged — anything not provably safe is left alone), and rebases any open PR GitHub reports `BEHIND` its base via `gh pr update-branch`, recording rather than swallowing a resulting conflict. Runs on `agentm-runner`, not a bespoke cron.
- **`/setup`'s scaffold output** gains a standing, non-blocking reminder to close out worktrees rather than leave them dangling — the human-facing complement to the shepherd.

### Changed

- **`doctor_worktrees.py`** (the read-only worktree diagnostic) recognizes `worktree-<slug>` branches instead of the retired `worker/<slug>` convention. The rewrite caught a live bug: `git for-each-ref`'s pattern match is by path component, not string prefix, so the naive port silently matched zero branches until the pattern gained a trailing `*`.

### Removed

- **`spawn_worker.py`, `integrate_worker.py`, `/spawn-worker`, `/integrate-worker`** — deleted outright, not migrated, along with `integrate_prepare.py`/`integrate-prepare.sh` (that script's own deferred-version-bump helper, moot now that version bumps happen inline per-task) and every dedicated test file for all of the above. Two wiki how-to pages entirely about the retired commands are deleted too, with every inbound link repointed to the new automatic flow.

## [v3.24.0] — 2026-07-06 — Minor: AG Wave A — the v6.0 rename wave

**MINOR.** The headline is **AG Wave A**: seven plugins rename or merge to their settled capability nouns — `developer-workflows` → `development-lifecycle`, `github-ci` → `maintenance`, `pii` → `privacy`, `wiki-maintenance` → `wiki`, `design-docs` → `design` (re-homing `/design`'s full implementation + `spec`/`interview-me`/`document-decision` out of `development-lifecycle`, de-duping the two `/design` copies with no content loss), `testing-conventions` + `releasing-conventions` merge into `conventions`, and `status-line-meter` folds into `token-audit` before that renames to `tokens`. Every rename **declares both the old and new capability name** in `capabilities:` (crickets-composition.md's declare-both-names mechanism) — no separate alias map, nothing breaks for an install still using an old name. A new permanent `check-no-dangling-name.py` gate closes the wave: it never flags an old name still in use, only a reference that resolves to nothing. The rest of this release is unreleased work from several already-completed plans that hadn't shipped yet: a versioned anti-slop voice gate, CI wall-time trimming, per-dispatch model/effort routing, and a run of `github-projects` board-sync depth + drift fixes.

### Added

- **AG Wave A rename mechanism** — `check-no-dangling-name.py`, wired into `check-all.sh`: walks every `group.yaml` `requires:`/`enhances:` edge and every `find_capability.py <name>` invocation across `src/` and `wiki/`, flagging only a reference that resolves to neither an existing directory nor a declared capability. Permissive of dual-declared old names by design — a different, later gate polices actual removal.
- **Anti-slop voice gate** (`wiki-maintenance` → `wiki`, PLAN-r3-voice-mechanism) — a versioned banned-vocabulary/stock-phrase rule pack (`voice-rules.json`) plus `check-slop.py` (report-only) and `check-voice-floor-parity.py` (floor-vs-rule-pack drift), promoting several Tonal lessons (load-bearing/powerful/cutting-edge, positive framing, warm complete sentences) into the committed `base-style-guide.md` floor.
- **CI path-filtered matrices** (PLAN-ci-walltime-diet) — docs/wiki-only diffs skip the full OS test matrix; a pipelined one-task-lag wake-on-CI cadence replaces synchronous per-task blocking.
- **Per-dispatch model/effort routing** (PLAN-efficiency-automation + PLAN-efficiency-dispatch, `token-audit` → `tokens`) — a versioned work-type routing table + `classify_work_type` resolver, a mandatory fan-out announcement with a loud pause on frontier-tier silent inheritance, staged per-task tier hints, a routing-conformance report, `/handoff-pack`, a pre-flight fan-out cost gate, and a session-start advisor-tier nudge.
- **`github-projects` depth + lifecycle sync** — native sub-issue nesting for depth materialization, DC-2 field writes including Status-lifecycle transitions, per-commit + task-close issue comments (SHA-keyed dedupe), and a scheduled report-only drift cycle.

### Changed

- **`/design`'s full implementation moves to the `design` plugin** — it was living in `development-lifecycle` only because `/design` predated the plugin split; `design-docs`' thin delegate stub is replaced by the real copy, reconciled with no content loss.
- **`status_line_meter.py`'s pricing discovery** simplifies to a same-directory import now that the fold makes `pricing.py` a sibling, not a cross-plugin lookup.
- **`developer-safety`'s `steer` hook** migrated `PreToolUse` → `UserPromptSubmit` after a live-verify falsified the documented `PreToolUse`-stdout-injection premise; the isolation-authority default flips to `direct` (an explicit `/spawn-worker` or a durable config opt-in is required before any worktree is spawned).

### Internal

- Two production cross-plugin imports broken by the `design` re-home (`design_doc.py`'s `resolve_plan` lookup, `preflight_reconcile.py`'s `design_doc` lookup) were caught live when staging the wave's closing plan and fixed with a file-path bridge and a duplicated stdlib regex, respectively — not test-fixture drift, real runtime breakage.
- The rename-day path sweep reconciled roughly 80 test files against the renamed tree — mechanical path fixes where a hardcoded `src/<old-slug>/` constant moved, contract updates (not weakenings) where an assertion's premise had genuinely changed (`test_reconcile_plugins.py`'s marketplace-offering check inverted correctly for the direction this wave's rename actually runs).
- R0.5–R0.7 repairs: `find_capability.py` gains the conventional-clone fallback tier, the PII pre-push guard is fail-open (not fail-closed) again, and `pricing.py` re-pins against current model rates.

## [v3.23.0] — 2026-07-01 — Minor: governance arc closes, release tooling consolidates

**MINOR.** The bulk of this release is the Architecture-Governance track reaching its finish line: all 17 crickets ADRs fold into the amendment logs of the living designs that own them, `wiki/decisions/` retires, six superseded standalone designs subsume into their capability owners, and every one of the 13 shipped plugins gains a combined Architecture+Reference wiki page with house-style SVGs replacing mermaid throughout. The most immediately useful change is the newest: **`releasing-conventions:ship-release`** now owns both release discipline and release mechanics in one place, absorbing what used to be a second, drifting copy of the same skill maintained separately in agentm ([agentm v5.11.0](https://github.com/alexherrero/agentm/releases/tag/v5.11.0) pairs with this release). Also ships: relicensing from MIT to Apache-2.0 (code) + CC-BY-4.0 (docs/prompts) + a trademark policy, the autonomous `/work` executor moving to Sonnet 4.6 for cheaper long build stretches, and a couple of real bug fixes.

### Changed

- **`LICENSE`** is now Apache-2.0 (was MIT) — the explicit patent grant + `NOTICE` attribution file strengthen credit at zero cost to openness.
- **`developer-workflows` worker agent** now runs **Sonnet 4.6** (was Opus 4.8) — realigning the executor to the **T1** tier ([model+effort routing](https://github.com/alexherrero/agentm/wiki/agentm-model-effort-routing)): cheaper long build stretches, matching the `opusplan` plan→execute split (agentm critique ruling 8). `worker.md` `0.1.0` → `0.1.1`.
- **`releasing-conventions:ship-release`** (`0.1.1` → `0.2.0`) now owns both the discipline (pre-release checklist, changelog shape, paired-release order) and the mechanics (conventional-commit semver auto-sizing, CHANGELOG prepend, tag, push, `gh release create`) that used to live split across two same-named skills in agentm and crickets, each pointing at the other for the half it didn't have. agentm's local copy is retired in favor of pointing here (paired agentm commit: "retire agentm's ship-release copy, reclassify as crickets-provided").
- **`developer-workflows` `/document-decision`** (`0.27.0` → `0.28.0`) no longer hardcodes "open the ADR file now." It first resolves whether the target repo uses the ADR model or the living-design amendment-log model (per the target's `CLAUDE.md` / Design-Governance carve-out) and routes accordingly.
- **`wiki-maintenance` `base-style-guide.md`** (`0.2.5` → `0.2.6`) — the canonical voice opinion flowing to every authored wiki/design page gains a quantified prose discipline: a 15–25 word / one-idea sentence budget, 3–5 sentence thesis-first paragraphs, active voice, and/or-chains decomposed into bullets, colon-introduced lists — plus carve-outs (a term-of-art exception for words like "first-class" / "robust"; "harness" is never banned as the product's core noun).

### Added

- **`vault-git` design (proposed).** A new vault-domain capability design ([`wiki/designs/crickets-vault-git.md`](wiki/designs/crickets-vault-git.md)): a git-transport plugin that backs the AgentMemory vault with a private GitHub repo — deterministic `init`/`sync`/`status`/`doctor` scripts + an on-by-default autosync hook, per-root so one machine can back a personal vault and a shared team repo. Pairs with `obsidian-vault`; realizes the git transport in the agentm [Vault Storage & Presentation design](https://github.com/alexherrero/agentm/wiki/agentm-vault-storage-presentation). Governs no code yet (`status: proposed`).
- **`reporting` design (proposed) — the 14th capability.** ([`wiki/designs/crickets-reporting.md`](wiki/designs/crickets-reporting.md)) specifies an operator-facing digest (what ran, what changed with revert pointers, health, alerts) delivered by email, with a pull-mode dashboard named as a future direction. Portfolio counts reconciled across `crickets-hld`, the Designs catalog, and the sidebar. Governs no code yet — no `src/reporting/` exists.
- **`LICENSE-CONTENT`** — CC-BY-4.0 for documentation, prompts, agent instructions, and skill / command / workflow definitions (the prose where the contribution lives). Boundary rule: a prompt embedded as a string literal inside a code file is content (CC-BY-4.0).
- **`NOTICE`** — Apache attribution notice + the code/content license map.
- **`TRADEMARK.md`** — brand policy for the "crickets" name and logos.

### Fixed

- **`github-projects` `check_project_sync.py`** (`0.1.3` → `0.1.4`) no longer flags closed-issue vault items as "missing" drift. `fetch_board_bodies` only returns open issues, so a Done-feature entry whose GitHub issue was closed was incorrectly reported as drift; a new `fetch_closed_issue_numbers()` skips the "missing" check for any vault item whose issue is already closed.
- **`obsidian-vault`'s conformance/discovery/doctor test suites** reconciled to the V5-3 single-backend reality — a dead `import storage_vault` kernel-built-in comparison path (deleted by agentm's V5-3) was silently making the suites either import-error or no-op, verifying nothing. The dead path is dropped, the plugin backend now loads only through the engine resolver, and a dedicated `obsidian-vault-conformance` CI job (Linux + Windows) checks out the sibling agentm kernel so these suites actually exercise the plugin↔kernel contract.

### Internal

- **The ADR model is fully retired.** All 17 crickets ADRs fold into the amendment logs of the living designs that absorbed them (`crickets-developer-safety`, `crickets-development-lifecycle`, `crickets-github-projects`, `crickets-hld`, `crickets-build-system`, `crickets-code-review`); `wiki/decisions/` is deleted and `Decisions.md` now redirects to Design-Governance. Each fold preserves the decision, the why-not-the-alternative, and the re-audit trigger. The executor behind every fold is `migrate-adr.py` (vendored byte-identical from agentm) — dry-run by default, rewrites inbound links, prunes index/sidebar entries, and reports ungated prose mentions for manual reconcile rather than blind-rewriting semantics. Governance enforcement is wired into `check-capability-naming.py`, a new `find_governing_design.py` bridge, and grounding hooks across `/plan`, `/review`, `/work`, and `/release` — a plan that touches architecture now requires a linked governing design or an explicit `## Locked design calls` block.
- **15 crickets child designs** (2 cross-cutting — build-system, composition — plus 13 per-capability) lifted from the vault into tracked `wiki/designs/`, each stamped `status: launched` with `governs:` pointing at current `src/` paths. Six superseded standalone designs subsumed into their living-design owners with a cold no-loss review verifying nothing was dropped: `wiki-maintenance-design`, `continuous-integration`, `wiki-design`, `wiki-composer`, `wiki-maintenance-provisioning`, `wiki-section-taxonomy` (into `crickets-wiki` / `crickets-conventions` / `crickets-privacy`); `crickets-v3-native-plugins` (into `crickets-build-system`); `developer-plugin-suite` (into `crickets-composition`); `diataxis-author` archived to the vault as a historical landmark. Several settle-sweep correction passes followed, fixing mid-arc governance-record drift found by adversarial review — a mis-homed ADR fold, stale capability counts, broken cross-repo links, and bare `ADR NNNN` citations that had recreated the chain-read the fold was meant to eliminate.
- **A combined plugin-reference page standard** — every plugin's wiki page now carries `## Architecture` (overview, diagram, how-it-works, composition table, why-not) followed by `## Reference` (commands & skills linked to `src/`, configuration) — applied to all 13 shipped plugins. Every mermaid diagram across `wiki/designs/` is replaced with hand-authored, consistent house-style SVGs. The top-level landing pages (Home, How-To, Reference, Explanation, Architecture, Designs) were rewritten for plainer, warmer, why-first prose, and the wiki's own folder taxonomy migrated from four-mode to six sections (`how-to · reference · architecture · designs · explanation · operational`), retiring the `Decisions` folder entirely now that decisions live in amendment logs. The `explanation.md` authoring template was rewritten to a four-beat skeleton (question → why, stated up front → trade-off → what it is not) after an audit found several Explanation pages burying their stated why under a definition or fact-table. README now mirrors the wiki Home page's shape; CONTRIBUTING.md became the real contributor guide. A repo-wide brand-name sweep standardized "Agent M" → "AgentM" across prose (preserving the distinct names `AgentMemory` / `Agent Memory`).
- **`maintenance`'s `model-drift-detector` primitive** — a weekly CI cron spec comparing live Claude/Gemini model lists against the harness's pinned set, opening a deduped issue on drift — is design-doc only for now; no script has landed under `src/github-ci/` yet.
- A repo-wide voice/prose conformance sweep applied the operator's Plain English Directness style across the design corpus: run-ons split, and/or-chains decomposed into bullets, "this, not that" flourishes rephrased where they weren't load-bearing.

## [v3.22.0] — 2026-06-18 — Minor: V5-4 process-seam adoption (`developer-workflows 0.25.0`)

**MINOR — `developer-workflows 0.24.0 → 0.25.0`: V5-4 process-seam adoption.** `resolve_plan.py` previously bridged directly to `agentm/scripts/harness_memory.py resolve-active-plan` — an informal reach-in predating the V5-4 process seam. Now that the seam has shipped in agentm (`process_seam.py`, agentm v5.2.0), the informal bridge is retired in favour of the designed interface. A new `find_process_seam.py` script (DC-2 compliant — best-effort discovery, graceful-skip to exit 1 when agentm absent) discovers `process_seam.py` via path-fallback, and `resolve_plan.py` now makes two seam calls (`state-path plan` + `state-path progress`) and reassembles the tab-separated pair. The output contract and exit codes are unchanged (callers see `<plan_path>\t<progress_path>` on stdout; exit 0/1/2); the seam-vs-fallback switch is fully internal.

### Added

- **`developer-workflows` 0.25.0** — `find_process_seam.py`: V5-4 seam discovery bridge. Discovers agentm's `process_seam.py` via `$AGENTM_SCRIPTS_DIR` → co-located sibling → `~/Antigravity/agentm/scripts/` path-fallback (mirrors `find_capability.py`'s DC-2 pattern). CLI: `find_process_seam.py state-path {plan|progress} [--plan SLUG] [--cwd ROOT]`. Exit 1 when seam absent; graceful-skip, never hangs. Injectable `seam=` path for tests.

### Changed

- **`developer-workflows` 0.25.0** — `resolve_plan.py` migrated from `harness_memory.py resolve-active-plan` to two `find_process_seam.py state-path` calls. `locate_resolver()` retained for `queue_status.py`'s agentm-scripts-dir lookup. Backward-compat `resolver=` alias in `resolve()` so downstream callers (design_doc, stage_plan, spawn_worker, integrate_worker) need no source changes.

### Internal

- `test_find_process_seam.py` (16 tests): discovery via `$AGENTM_SCRIPTS_DIR` / co-located / conventional / absent; `run_state_path` plan+progress propagation; main() CLI usage; seam-absent graceful exits.
- `test_resolve_plan.py` updated: `harness_memory.py` stubs replaced with `find_process_seam.py` seam stubs; four delegate tests confirm tab-separated pair output and Risk #7 invariant.
- `test_design_doc.py`, `test_spawn_worker.py`, `test_integrate_worker.py`: stub-stderr assertions updated to `assertNotEqual(err, "")` (bridge generates its own error message rather than propagating seam stderr verbatim).
- `test_obsidian_vault_discovery.py` + `test_obsidian_vault_doctor.py`: fixture configs updated to the post-V5-7 plugin-namespaced key (`plugins.obsidian-vault.vault_path`) so agentm V5-7's first-read migration does not fire during the test run.

## [v3.21.0] — 2026-06-18 — Minor: `pii-patterns` proactive rule for `pii` (`pii 0.2.0`)

**MINOR — `pii 0.1.0 → 0.2.0`: new `pii-patterns` rule.** The PII guardrail gains a proactive complement to its reactive scrubber skill. Where `pii-scrubber` catches real values that slipped into a diff, `pii-patterns` teaches the agent never to write them in the first place: use RFC 2606 domains for emails, `$HOME`/`~` for personal paths, env-var references for API keys, and the 555-01xx range for phone numbers. Fires while writing committed content, not in `.harness/` or runtime config. When a real value is found, it surfaces it to the operator and proposes a stand-in before invoking `pii-scrubber`.

### Added

- **`pii` 0.2.0** — `pii-patterns` rule: proactive stand-in conventions so the `pii-scrubber` skill and pre-push hook never have to catch real emails, personal paths, API keys, or phone numbers. Covers: emails → RFC 2606 (`example.com`/`example.org`/`example.net`); paths → `$HOME` / `~` / `<placeholder>`; API keys → env-var references or `<API_KEY>`; phone → 555-01xx reserved range. Applies to committed content only (not `.harness/` or runtime values).

### Internal

- `test_emit_claude.py` version anchor updated: `pii` → `0.2.0`.
- `test_src_model.py` primitive-count anchor updated: `pii` → 2 (skill + rule).

## [v3.20.0] — 2026-06-18 — Minor: `recoverability` skill for `developer-safety` (`developer-safety 0.3.0`)

**MINOR — `developer-safety 0.2.0 → 0.3.0`: new `recoverability` skill.** The autonomy doctrine that governs every phase command (`/work`, `/bugfix`, `/release`) now ships as a standing skill that is active in every session, not only inside a named phase.

The `recoverability` skill encodes the core principle — the stop-gate is **reversibility, not destructiveness or blast-radius** — plus the three-class action table (recoverable → announce + proceed; unrecoverable → stop + confirm; unresolved decision → stop + ask), the close-out-autonomy rule (archiving, progress appends, and ROADMAP moves are always autonomous), and the carve-outs that the doctrine does not relax (worker-tree authority, PII hook, commit authorship). It also names the phase hooks as the in-flight enforcement layer so the skill and hooks are legible as a complementary pair.

### Added

- **`developer-safety 0.3.0`** — `recoverability` skill: the reversibility-first autonomy doctrine as a standing per-session instruction. Classifies actions as recoverable (announce + proceed), unrecoverable (stop + confirm), or unresolved-decision (stop + ask + log gap); covers close-out-autonomy; lists carve-outs; cross-references the `kill-switch` / `steer` / `commit-on-stop` hooks as the runtime enforcement layer.

### Internal

- `Developer-Safety.md` architecture page updated: `recoverability` added to the primitives table; new **Recoverability skill** section summarising the doctrine and its relationship to the hooks.

## [v3.19.0] — 2026-06-18 — Minor: three catalog plugins + capability-probe retirement (`developer-workflows 0.24.0`, `testing-conventions 0.1.0`, `releasing-conventions 0.1.1`, `design-docs 0.1.0`)

**MINOR — three new catalog plugins + `developer-workflows 0.23.0 → 0.24.0`:** the slug-keyed `capability_probe.py` is retired in favour of the agentm V5-8 capability resolver (LC-5 downstream), and three new convention/workflow plugins ship their first release.

**`developer-workflows 0.24.0` — capability-probe retirement (LC-5):** `capability_probe.py` deleted from `src/` and both `dist/` copies; replaced by `find_capability.py` — a thin bridge that discovers agentm's `capability_resolver.py` via best-effort path-fallback (DC-2: siblings not layers; graceful-skip to exit 1 when agentm absent). All 9 phase-command call-sites (`/review`, `/work`, `/plan`, `/release`, `/setup`, `/bugfix`) migrated from slug-keyed queries (`code-review`, `wiki-maintenance`, `github-projects`) to capability-keyed queries (`adversarial-review`, `wiki-maintenance`, `board-sync`). The `capabilities:` field is now declared on `code-review` (v0.2.1, `adversarial-review`) and `wiki-maintenance` (v0.2.3, `wiki-maintenance`). ADR 0017 §3 amended: `find_capability.py` is now the live path; the probe-retirement re-audit trigger is resolved.

### Added

- **`testing-conventions` 0.1.0** — `no-skip-tests` rule (any skip/xfail marker requires an exact-technical-blocker comment + issue link; "flaky" and "TODO" are explicitly rejected) and `testing-conventions` skill (three day-to-day principles: tests-are-sacred, verification-first, 3-layer pyramid — each with concrete worked examples). Requires `developer-workflows`. [Reference](https://github.com/alexherrero/crickets/wiki/Testing-Conventions).
- **`releasing-conventions` 0.1.1** — `version-bump-required` rule (fires when a primitive-touching diff lacks a `group.yaml` version bump; acknowledges the ADR 0030 concurrent-worker exception) and `ship-release` skill (pre-release checklist, changelog shape, paired-release discipline, version-bump policy). Requires `developer-workflows`. [Reference](https://github.com/alexherrero/crickets/wiki/Releasing-Conventions).
- **`design-docs` 0.1.0** — `adr` skill (the 5-section ADR shape with mandatory "why not the alternative" per call and explicit re-audit triggers; complements the `/document-decision` workflow trigger in `developer-workflows`) and `/design` command wrapper (surfaces the author → translate → sequence pipeline for design-docs marketplace users; implementation lives in `developer-workflows`). Requires `developer-workflows`. [Reference](https://github.com/alexherrero/crickets/wiki/Design-Docs).

### Changed

- **`developer-workflows` 0.24.0** — `capability_probe.py` retired; `find_capability.py` is the live capability-resolution path (see above). `test_capability_probe.py` deleted; `TestProbeCapability` class removed from `test_wiki_watch_dispatch.py`. `probe_capability()` in `wiki_watch_dispatch.py` deleted (vestigial tautological self-check).
- **`code-review` 0.2.1** — added `capabilities: [adversarial-review]` declaration so the agentm V5-8 capability resolver can answer "is `adversarial-review` available?" (LC-5 cutover).
- **`wiki-maintenance` 0.2.3** — added `capabilities: [wiki-maintenance]` declaration (LC-5 cutover).

### Internal

- Wiki: three new reference pages (`Testing-Conventions`, `Releasing-Conventions`, `Design-Docs`); `Home.md` updated with entries for all three new plugins; sidebar updated.
- ADR 0017 §3 rewritten to name `find_capability.py` as the live path; debt bullet struck through; re-audit trigger marked resolved.
- `wiki/reference/Customization-Types.md`, `GitHub-Projects.md`, `Sync-A-Project-Board.md` updated to reference `find_capability.py`.

## [v3.18.0] — 2026-06-16 — Minor: five Ship-phase commands (`developer-workflows 0.22.1`)

**MINOR — `developer-workflows 0.21.2 → 0.22.1`: five new commands covering the Ship phase** — what happens between `/release` (the merge gate) and production. No breaking changes; all existing commands are byte-identical. New commands are standalone; none requires changes to existing workflows.

Post-review patch (0.22.1): adversarial review found 5 behavioral defects across 4 files (zombie ordering inversion in `/deprecate`; wrong advisory recovery path; missing PII and alert-symptom verification in `/observe` step 6; missing feedback-loop closure step in `/ci-cd`; broken CLAUDE.md section reference in `/document-decision`). All fixed before release.

### Added

- **`/observe` command** (`developer-workflows`) — instrumentation discipline: structured logging (log events, not strings — every entry answers what event occurred, on what entity, with what outcome, in how long), RED metrics (Request rate, Error rate, Duration — required for every external-facing service), OpenTelemetry tracing (spans wrap significant operations; trace context propagated across async boundaries), and symptom-based alerting (alert on error rate, not CPU). Triggered when adding telemetry or shipping anything that runs in production. Ships with a 6-step Process, 3-row Common Rationalizations table, Red Flags, and Verification checklist.
- **`/deprecate` command** (`developer-workflows`) — deprecation lifecycle: code-as-liability mindset (every line is a liability; a deprecated interface with no removal date is a maintenance commitment), compulsory vs advisory classification (compulsory = you control all callers; advisory = external callers exist, migration path and published removal date required), and zombie code removal via the Beyonce Rule (dead code that passes all tests because no test covers it — grep + temporary removal verify). Triggered when removing old systems or migrating callers off an interface. Post-review fix: zombie check now runs before compulsory deletion (was ordering-inverted); advisory failure recovery now extends the deprecation window rather than routing into the compulsory removal path.
- **`/launch` command** (`developer-workflows`) — pre-launch readiness gate: four-item pre-launch checklist (observability wired, rollback tested, feature flag off-switch confirmed, staged rollout plan written), feature flag lifecycle table (created → dark launch → staged rollout → full rollout → flag removed — skipping stages is not a staged rollout), and monitoring-before-shipping discipline (monitoring added after the first incident is monitoring added too late). Triggered when shipping a feature to production users for the first time.
- **`/ci-cd` command** (`developer-workflows`) — CI/CD pipeline authoring discipline: Shift Left (cheap gates run first — lint before typecheck before tests; every gate moved earlier reduces the cost of the failure it catches), Faster is Safer (a faster pipeline ships smaller diffs; smaller diffs are less risky), quality gate pipeline (lint → typecheck → test → build → deploy, each blocks the next — a gate with `continue-on-error: true` is a reporting step, not a gate), and failure feedback loops (CI failure → notification → fix → re-run → green → merge unblocked; no "ship anyway" bypass). Triggered when authoring or modifying a CI/CD pipeline. Post-review fix: step 7 now closes the feedback loop end-to-end (commit a fix, re-run, confirm merge unblocks).
- **`/document-decision` command** (`developer-workflows`) — ADR trigger workflow: WHEN to write (any architectural decision, any public API change, any behavior change not obvious from code — "small" is not an exception condition), and HOW to execute (draft ADR before implementing, not after; fill "why not the alternative" for every load-bearing call; name at least one re-audit trigger in Consequences; link from CHANGELOG). References the `### CHANGELOG + ADR shapes` section of CLAUDE.md for the exact format — does not redefine it. Post-review fix: two broken CLAUDE.md section name references ("adr-shape", "changelog-shape") replaced with the actual heading "### CHANGELOG + ADR shapes".

### Internal

- **`developer-workflows` `0.21.2 → 0.22.0 → 0.22.1`** — 0.22.0 adds the five Ship-phase commands; 0.22.1 is the post-review behavioral fix patch. `dist/` and marketplace pointers regenerated for both hosts across both bumps.
- **5 new wiki how-to pages**: [Add observability with /observe](https://github.com/alexherrero/crickets/wiki/Add-Observability-With-Observe), [Deprecate a surface with /deprecate](https://github.com/alexherrero/crickets/wiki/Deprecate-A-Surface-With-Deprecate), [Launch readiness gate with /launch](https://github.com/alexherrero/crickets/wiki/Add-Launch-Readiness-Gate), [Author a CI/CD pipeline with /ci-cd](https://github.com/alexherrero/crickets/wiki/Author-A-CICD-Pipeline), [Record an architectural decision with /document-decision](https://github.com/alexherrero/crickets/wiki/Record-An-Architectural-Decision). `_Sidebar.md` and `Home.md` updated with all 5 entries.
- **4 commits** (pairs: observe+deprecate, launch+ci-cd; solo: document-decision + version bump; post-review fixes).

## [v3.17.0] — 2026-06-16 — Minor: code-review skill enrichment batch + /doubt (`code-review 0.2.0`)

**MINOR — `code-review 0.1.0 → 0.2.0`: six new primitives in the code-review plugin.** No breaking changes; all existing workflows (`/code-review`, `adversarial-reviewer`, `adversarial-reviewer-cross`, `evidence-tracker`) are byte-identical. New primitives are opt-in: invoke them explicitly or dispatch them from your own review workflow.

### Added

- **`/simplify` command** (`code-review`) — targeted code simplification with two named load-bearing principles: Chesterton's Fence ("before removing any code, be able to state in one sentence why it is there") and the Rule of 500 ("a function or file over 500 lines is a signal to investigate, not a mandate to split"). Ships with a 3-row Common Rationalizations table and a Verification checklist.
- **`security-review` skill** (`code-review`) — structured threat modeling via the three-tier boundary model: Tier 1 LLM API boundary (prompt injection / untrusted model output), Tier 2 Persistence boundary (durable writes, hard to roll back), Tier 3 System execution boundary (shell commands, lateral movement). Required output: `VULNERABILITY file:line [Tier N — <tier name>]` with exploit path, or `NO ISSUES FOUND` with per-tier confirmation. Ships with a 3-row Common Rationalizations table.
- **`testing-strategy` skill** (`code-review`) — test coverage audit via three named principles: Beyonce Rule ("if you liked it, then you should have put a test on it — uncovered behavior is behavior you've agreed to change silently"), DAMP over DRY ("tests read like specs, not production code; duplication intentional"), and Prove-It Pattern ("every behavioral claim backed by a falsifying test"). Required output: `MISSING-TEST description:behavior`, or `COVERAGE ADEQUATE` with explicit Beyonce Rule audit list. Ships with a 4-row Common Rationalizations table.
- **`security-auditor` agent** (`code-review`) — Security Engineer sub-agent modeled on `adversarial-reviewer`. Framing: "assume the code is vulnerable; find the boundary crossing that isn't validated." Works the three-tier boundary model in order. Required output: `VULNERABILITY file:line [Tier N — <tier name>]` with one-sentence exploit path, or `NO ISSUES FOUND` with one sentence per tier. Prose-only critiques rejected.
- **`test-engineer` agent** (`code-review`) — QA Specialist sub-agent modeled on `adversarial-reviewer`. Framing: "assume the test suite has gaps; find the behavior with no test." Applies Beyonce Rule, Prove-It Pattern, and DAMP assessment. Required output: `MISSING-TEST <description>:<behavior>` with one sentence, or `COVERAGE ADEQUATE` with (a) claims audited and (b) one sentence per claim confirming the falsifying test. Prose-only observations rejected.
- **`/doubt` command** (`code-review`) — in-flight adversarial decision review before a decision stands. Five-step CLAIM→EXTRACT→DOUBT→RECONCILE→STOP loop. CLAIM (why the decision matters) is private and never reaches the reviewer — only ARTIFACT + CONTRACT are dispatched. Findings classified into: `contract-misread` / `valid+actionable` / `valid-tradeoff` / `noise`. Hard 3-cycle cap; doubt theater (≥2 cycles, zero `valid+actionable` findings) escalates immediately. Interactive sessions offer cross-model escalation; non-interactive contexts announce skip. Ships with a 5-row Common Rationalizations table and a Red Flags list.

### Internal

- **`code-review` `0.1.0 → 0.2.0`** — first minor version bump for the plugin; `skills/` subdir introduced under `src/code-review/` (generator already handled the pattern via `src/<plugin>/skills/<name>/SKILL.md`). Marketplace + capabilities.json regenerated for both hosts.
- **Output token alignment fix** (`security-review` SKILL.md) — Step 3 and Verification checklist used `[Tier N]`; corrected to `[Tier N — <tier name>]` to match the `security-auditor` agent's output contract. Found and fixed by adversarial `/review` (commit `1dbb842`).
- **`/doubt` how-to page** added to wiki (`wiki/how-to/Use-Doubt-Review.md`); **`/simplify` how-to page** added (`wiki/how-to/Simplify-A-Diff.md`). `_Sidebar.md` and `wiki/Home.md` updated. Code-Review plugin architecture page updated with all 6 new primitives.
- **9 commits** across two integrated worker plans (`rationalization-tables` context carry-over + `code-review-doubt`) and the singleton plan (skill enrichment batch).

## [v3.16.1] — 2026-06-15 — Patch: duplicate guard refinement + /work and /spec wording fixes (`developer-workflows 0.21.2`)

**PATCH — two commits, three fixes found by post-release adversarial review.** No behavior change on the happy path; the duplicate guard is strictly more permissive (allows interrupted close-out recovery instead of always hard-stopping).

### Fixed

- **Duplicate guard progress.md check** (`work.md`, `0.21.2`) — `Status: done` check now inspects `progress.md` for a final task-completion line before hard-stopping. If none is found, the plan's close-out was interrupted: resume close-out steps (steps 7–12) rather than refusing. Avoids a dead-end when a session crashes between the last `[x]` flip and the progress append.
- **`## Common Rationalizations` heading level** (`work.md`) — demoted from H2 to H3 (`###`) so it stays correctly inside `## Process` as a sub-step of the safety pre-check, not a spurious top-level sibling of `## Recoverability gate`.
- **`/spec` → `/plan` handoff wording** (`spec.md`) — removed false claim that `/plan` auto-reads `SPEC.md`; replaced with accurate language: pass the spec's content (or its resolved questions) as the brief when invoking `/plan`; the interview step is shorter because scope is already resolved.

### Internal

- `developer-workflows` `0.21.1 → 0.21.2`. Dist/ regenerated for both hosts (spec.md missed in the v3.16.0 build, now updated). 2 commits (`614e23d`, `3c90bc1`).

## [v3.16.0] — 2026-06-15 — Minor: self-amending loop, /interview-me + /spec, anti-rationalization tables, duplicate guard

**MINOR — `developer-workflows 0.19.0 → 0.21.1`: three feature clusters shipped across the autonomy-self-amending-loop and rationalization-tables plans, plus one direct fix.** No breaking changes; every existing workflow is byte-identical unless the new commands are explicitly invoked. Paired with `emit-antigravity` gaining `capabilities.json` sidecars.

### Added

- **`/interview-me` command** (`developer-workflows`) — hypothesis-driven one-question-at-a-time brief extraction; builds confidence incrementally; stops when ≥ 95% certain of scope; excludes non-interactive contexts automatically. Feeds directly into `/spec` or `/plan`.
- **`/spec` command** (`developer-workflows`) — writes a 6-section PRD (Objectives, Commands/UX, Structure, Code Style, Testing Plan, Out-of-Scope Boundaries) to `.harness/SPEC.md` before any planning; `/plan` reads it as structured input when present.
- **Self-amending loop** (`developer-workflows 0.20.x`) — autonomous correction cycle: disposition classifier (kernel-defect vs operator-tuning), amend-and-ship orchestration with CI-before-tag wiring, correction quality gate (MASTER #20 composition seam), and end-to-end dogfood seed validation. Closes the loop between a failing task and a re-shipped artifact without operator intervention. See [ADR 0030](https://github.com/alexherrero/crickets/wiki/0030-generated-artifact-single-writer).
- **Single-writer artifact integration** (`developer-workflows`, ADR 0030) — `integrate_worker.py` serializes worker merges onto `main`; concurrent-release coordination (tags-from-main, branch protection, single-writer contract for generated artifacts); pre-flight reconcile against already-shipped lanes; no-bypass conformance guard. Extends part 2 (PR #28) into a full single-writer architecture.
- **`capabilities.json` sidecar** (`emit-antigravity`) — each plugin now emits a `capabilities.json` beside `plugin.json`, surfacing declared capabilities for host-side discovery without parsing the full manifest.
- **Anti-rationalization tables** (`developer-workflows 0.21.0`) — `## Common Rationalizations` two-column tables added to `/work` (3 rows), `/bugfix` (3 rows), and `/review` (2 rows). Excuses fire at invocation time, in-context, making step-skipping rationalizations visible and immediately refuted.
- **Anatomy Patterns section** (`wiki/reference/Add-A-Skill.md`) — documents the Rationalizations table format and Red Flags list format with concrete examples from `/work`, so future skill authors can add both patterns.

### Fixed

- **Duplicate guard in `/work` step 1** (`developer-workflows 0.21.1`) — if a second session starts on a plan already `Status: done`, or finds `worker/<slug>` already on the remote (another session live), it now stops with a `DUPLICATE GUARD` message rather than silently re-doing the work.
- **`_posix_bash` resolver — WSL bash stub** (`developer-workflows 0.20.1`) — Windows Subsystem for Linux ships a `/usr/bin/bash` stub that returns exit 0 but is not a real bash; the resolver now detects and skips it.
- **`capabilities.json` sidecars left untracked** (`emit-antigravity`) — generator now stages the sidecar in the same pass as `plugin.json`.

### Internal

- **`developer-workflows` `0.19.0 → 0.21.1`** — autonomy self-amending loop + /interview-me + /spec + anti-rationalization tables + duplicate guard. Regenerated into both host dist/ trees.
- **ADR 0030 authored and finalized** — generated-artifact single-writer contract; `integrate-worker` single-writer binding.
- **19 commits** across two integrated worker plans (`developer-workflows-autonomy-self-amending-loop`, `rationalization-tables`) + one direct fix.

## [v3.15.1] — 2026-06-15 — Patch: `finalize_unit.py` exit-code contract + `pr_helpers.py` pii-guard step rc

**PATCH — two post-release bugfixes in `developer-workflows 0.18.1`, found by adversarial `/review` on v3.15.0.** No behavior change on the happy path (exit 0). Callers that relied on exit 1/2 as a retry signal get correct semantics: exit 1 = push landed (branch on remote); exit 2 = nothing pushed (safe to retry).

### Fixed

- **`finalize_unit.py` exit-code contract** (`developer-workflows 0.18.1`, issue #27): `main()` used `result.action` as a proxy for failure severity — two defects resulted. **DEFECT 1** (`scripts/finalize_unit.py:121-125`): when the PR path ran `git push` (rc=0) then a failing `gh pr create`, `action == "pr"` fell through to `return 2` ("nothing pushed"); the branch was already on the remote — callers retrying on exit 2 would push twice. **DEFECT 2**: when `finalize_direct` failed on a rejected push, `action == "direct"` → `return 1` ("graceful-skip"); nothing landed, callers silently missed the failure. Fix: `push_landed = any(name == "push" and rc == 0 for name, rc in result.steps); return 1 if push_landed else 2`. Five regression tests in `TestFinalizeUnitMainExitCodes` (two were RED before the fix).
- **`pr_helpers.py` pii-guard step always recorded `rc=0`** (review finding on `339fb77`): `finalize_pr()` and `finalize_direct()` appended `("pii-guard", 0)` unconditionally before calling `pii_guard()`, so a blocked guard incorrectly recorded a passing rc in `result.steps`. Fix: `pii_ok = pii_guard(repo_root); steps.append(("pii-guard", 0 if pii_ok else 1))`. The exit-code fix in `main()` is unaffected (it checks for `("push", rc=0)`, not the pii-guard step), but the regression test for the PII-blocked path now reflects what `pr_helpers` actually produces.

### Internal

- **7 files changed** (finalize_unit.py ×2 hosts + src, pr_helpers.py ×2 hosts + src, test_finalize_unit.py, group.yaml + marketplace manifests). Commits `339fb77` + `488d6a7`. check-all 9/9 PASS; CI green Mac/Linux/Windows.
- **Adversarial `/review` confirmed clean** — zero additional findings on the fix commits.
- **11 tests green** (6 pre-existing `TestFinalizeUnit*` + 5 new `TestFinalizeUnitMainExitCodes`).

## [v3.15.0] — 2026-06-14 — Worktree-per-plan isolation: the dev loop auto-spawns a `worker/<slug>` worktree per plan unit

**MINOR — a net-new isolation layer in `developer-workflows` + an `isolation` schema field in `github-projects` (additive; default-ON but config-gated; every existing workflow is byte-identical until an operator opts in via `project.json`).** The `/work` and `/bugfix` phase commands now auto-spawn a `worker/<slug>` git worktree per plan unit when `isolation.mode: worktree-per-plan` (the code default), and close it out via the new `finalize_unit.py` (PII guard → push → `gh pr create`, with a graceful direct-push fallback when `gh` is unavailable). The **precedence cascade** is `--no-isolate` > `project.json` > code-default-ON. Config opt-in in `project.json` counts as **operator authority** ([ADR 0028](https://github.com/alexherrero/crickets/wiki/0028-worktree-authority-config-opt-in)), partially superseding ADR 0022's "explicit command only" framing; the recoverability-gate carve-out is updated byte-identically across all three execution commands and protected by the existing drift + conformance guard tests. `spawn_worker.py` gains eight concurrency mitigations (lock file, cap at 10 worker trees, GC-disabled window, submodule guard, clean-tree check) plus a **root-anchor fix** (`git rev-parse --git-common-dir`) that prevents nested-worktree mis-routing. PR helpers are duplicated from `wiki_watch_dispatch.py` via the **duplicate-with-drift-test** pattern (a cross-plugin import is structurally unavailable when plugin version dirs diverge). The global `~/.claude/CLAUDE.md` § Worktrees rule is updated under explicit operator authorization. **No paired agentm release** — this is a pure `developer-workflows` / `github-projects` surface change.

### Added

- **`isolation_config.py`** (`src/developer-workflows/scripts/`) — graceful reader for the two-field `isolation` block in `project.json`; exports `read_isolation()`, `resolve_main_worktree()`, `is_inside_worktree()`, `should_auto_isolate()`; CLI: `check` (exit 0/1) + `read` (print JSON). Any IO/parse error → safe defaults, never raises.
- **`pr_helpers.py`** (`src/developer-workflows/scripts/`) — `DispatchResult`, `finalize_pr`, `finalize_direct`, `prepare_branch`, `check_gh_available`, duplicated from `wiki_watch_dispatch.py` via the duplicate-with-drift-test pattern. PII guard runs **before** any push (the ordering is the contract enforced by `test_pr_helpers_drift.py`).
- **`finalize_unit.py`** (`src/developer-workflows/scripts/`) — closes a completed plan unit: PII guard → push `worker/<slug>` → `gh pr create` (recoverable); falls back to direct push + announce when `gh` is unavailable; `--no-pr` forces direct path. CLI: `python3 finalize_unit.py <slug> [--project-root <path>] [--title <text>] [--body <text>] [--no-pr]`.
- **Step 1.5 in `/work` and `/bugfix`** — isolation check (`should_auto_isolate()`) + auto-spawn (`/spawn-worker worker/<slug>`), operator-authority-gated (explicit command OR durable `isolation.mode: worktree-per-plan` config opt-in). Single-owner guard: skips auto-spawn when already inside a worktree the loop did not create.
- **Step 12 in `/work` and `/bugfix`** — when a plan is `done` and isolation was active, finalize the unit via `finalize_unit.py` (PII guard → push → PR or direct).
- **`gh pr create` added to the Recoverable row** of the recoverability-gate block in all three execution commands (closeable → announce + proceed).
- **[ADR 0028 — worktree authority: config opt-in](https://github.com/alexherrero/crickets/wiki/0028-worktree-authority-config-opt-in)** — accepted 2026-06-14; partially supersedes ADR 0022. Config opt-in IS operator authority; the prohibition is updated to "without operator authority" (not "without explicit command"). ADR 0022 updated to `Status: partially superseded by ADR 0028 (2026-06-14)`.

### Changed

- **`developer-workflows` `0.17.0 → 0.18.0`** — `isolation_config.py`, `pr_helpers.py`, `finalize_unit.py`, updated `spawn_worker.py`, updated `work.md` / `bugfix.md` / `release.md` / `spawn-worker.md`. Regenerated into both host `plugin.json` manifests + both marketplace surfaces.
- **`github-projects` `0.1.1 → 0.1.2`** — `project_schema.json` gains a two-field `isolation` object (`mode` ∈ {`worktree-per-plan`, `direct`, `worktree-per-task`}; `integration` ∈ {`pull-request`, `direct-push`}; `additionalProperties: false`) consumed by `isolation_config.py`.
- **`spawn_worker.py`** — root-anchor fix (`git rev-parse --git-common-dir` instead of `Path(root).resolve()` — the common-dir path is absolute in a worktree, relative `.git` in the main tree); eight concurrency mitigations added: `_worktree_lock()` (per-root lockfile), `_MAX_WORKTREES = 10` cap, `_gc_disabled()` context manager, `_has_submodules()` guard, `_worktree_is_clean()` check, explicit main-worktree root resolution before downstream calls.
- **Recoverability-gate carve-out** (`work.md` / `bugfix.md` / `release.md` / `spawn-worker.md`) — updated byte-identically: "Worker-tree initiation stays operator-initiated (`/spawn-worker` + `/integrate-worker`)" → "Worker-tree initiation requires operator authority — either an explicit `/spawn-worker` command or a durable `isolation.mode: worktree-per-plan` config opt-in; silent authority-free auto-spawn stays forbidden." The conformance + drift guard tests updated to pin the new text.
- **`~/.claude/CLAUDE.md` § Worktrees** (real target: `dev-setup` `d98261d`) — updated to reflect the new authority model under **explicit operator authorization** (self-modification gate required and satisfied).

### Internal

- **65 tests (35 pre-existing + 30 new):** `test_isolation_schema.py` (12), `test_isolation_config.py` (23), `test_pr_helpers_drift.py` (14 — pins PII-before-push ordering + call-signature drift), `test_spawn_worker_concurrency.py` (10), `test_finalize_unit.py` (6). All green before every task `[x]`; `check-all` 9/9 on each gated task and on the release commit.
- **CI green across the Mac/Linux/Windows matrix** on the release commit.
- **`features.json` — `Worktree-per-plan isolation + PR layer` `passes: false`** — set conservatively (gates + CI verified; no adversarial `/review` run before this release). Pending a follow-on `/review` pass.
- **Duplicate-with-drift-test pattern:** `pr_helpers.py` duplicates PII-guard-ordered push logic from `wiki_watch_dispatch.py` because cross-plugin imports are structurally unavailable when plugin version dirs diverge (developer-workflows 0.17.0 vs wiki-maintenance 0.2.1). `test_pr_helpers_drift.py` pins the ordering invariant as the shared contract so a divergence in the source is caught at the next test run.

## [v3.14.0] — 2026-06-14 — Developer-workflows token-efficiency levers + `token-audit` new plugin (agentm #46 Part C + Part D)

**MINOR — one net-new `token-audit` plugin + four token-efficiency primitives added to `developer-workflows` + a `status-line-meter` Windows fix.** This is the crickets half of **agentm #46** (the token-discipline initiative): Parts C and D ship structural token-frugality so operators who install `developer-workflows` get phase-appropriate model routing, silence between tool calls, an Edit-over-Write nudge, and a compact-nudge hook — without having to carry a personal `~/.claude/CLAUDE.md` token-discipline block. The four Part D levers are codified as durable plugin primitives and verified against the operator's global directive (2026-06-13) as the authoritative spec. `token-audit` (`/token-audit` command + `pricing.py`) ships standalone as Part C; `status-line-meter` picks it up via its existing `enhances: token-audit` capability reference. Release also closes the `status-line-meter` Windows CI failure introduced in `v0.1.1` — `/tmp/` doesn't exist on Windows; replaced with `tempfile.gettempdir()`.

### Added

- **The `token-audit` plugin** (`src/token-audit/`, `version: 0.1.0`) — a deterministic JSONL cost analyzer exposing a `/token-audit` command (interactive session-cost report from `~/.claude/projects/<slug>/<session>.jsonl`) and a `pricing.py` module that `status-line-meter` discovers at runtime for per-token cost rates. Standalone (`requires: []`); `status-line-meter` composes it via `enhances: [token-audit]` to display live cost estimates in the status line.
- **`developer-workflows/output-styles/terse.md`** (`kind: output-style`, `version: 0.13.0`) — suppresses inter-tool chatter while preserving the end-of-task status report. The first concrete `output-style` primitive in any plugin group; discovery-path convention established in [ADR 0027](https://github.com/alexherrero/crickets/wiki/0027-output-style-rule-discovery-paths).
- **`developer-workflows/rules/edit-over-write.md`** (`kind: rule`, `version: 0.14.0`) — enforce `Edit` over `Write` for existing files; adds `/clear`-not-`/compact` reminders to `plan.md` and `release.md` close-out sections. First concrete `rule` primitive.
- **`developer-workflows/hooks/compact-nudge-resume/`** (`kind: hook`, trigger: `UserPromptSubmit`, `version: 0.16.0`) — on resumed sessions where context usage ≥ 60%, emits an `additionalContext` nudge explaining the `/compact`-vs-`/clear` trade-off and (when `token-audit`'s `pricing.py` is present) a rough numeric cost estimate. Nudge-only — hooks cannot actuate `/compact`. Threshold: `CLAUDE_CONTEXT_USAGE_PERCENTAGE` if set; JSONL assistant-line count > 400 as the fallback proxy.
- **[ADR 0026 — phase-aware model routing](https://github.com/alexherrero/crickets/wiki/0026-phase-aware-model-routing)** — the routing-defaults design decision (accepted 2026-06-14).
- **[ADR 0027 — output-style/rule discovery paths](https://github.com/alexherrero/crickets/wiki/0027-output-style-rule-discovery-paths)** — the new subdir convention and single-file primitive contract (accepted 2026-06-14).

### Changed

- **`developer-workflows` `0.12.1 → 0.13.0`** — Terse output-style primitive. `generate.py` traversal confirmed to already walk `output-styles/` and `rules/` subdirs; no patch needed.
- **`developer-workflows` `0.13.0 → 0.14.0`** — Edit-over-Write rule primitive.
- **`developer-workflows` `0.14.0 → 0.15.0`** — Phase-aware model routing: `worker.md` gets `model: claude-opus-4-8` frontmatter; `researcher.md` + `tech-lead.md` get `model: claude-sonnet-4-6`; phase commands (`/plan`, `/work`, `/review`, `/design`, `/bugfix`) carry a one-line "Recommended model for this phase" nudge. Per [ADR 0026](https://github.com/alexherrero/crickets/wiki/0026-phase-aware-model-routing).
- **`developer-workflows` `0.15.0 → 0.16.0`** — compact-nudge-resume hook (above).
- **`developer-workflows` `0.16.0 → 0.17.0`** — two logic defects fixed by `/review` adversarial pass (2026-06-14): **DEFECT 1** (`compact-nudge-resume.py:83`) — `if not appears_resumed and context_pct is None` let PCT≥60 on a fresh session (no JSONL) bypass the appears-resumed gate and incorrectly fire the nudge; fixed by removing the conjunction (`if not appears_resumed`). **DEFECT 2** (`compact-nudge-resume.py:75`) — `.lstrip("-")` stripped Claude Code's load-bearing leading dash from the `~/.claude/projects/` slug (e.g. `-Users-alex-...`), silently resolving to the wrong path and never finding the JSONL transcript; fixed by removing `.lstrip("-")`.
- **`status-line-meter` `0.1.1 → 0.1.2`** — `_cache_path()` replaced `Path(f"/tmp/crickets_slm_{session_id}.json")` with `Path(tempfile.gettempdir()) / f"crickets_slm_{session_id}.json"`. `/tmp/` doesn't exist on Windows → every cache write failed → `_get_session_stats` returned `None` → 10 test failures + 1 `UnboundLocalError` in the Windows CI matrix. Added `tmp = None` guard in `test_cache_invalidated_on_path_change` to prevent the `UnboundLocalError` on Windows.
- **`features.json`** — Part D features (indices 3–6) set `passes: true`.

### Internal

- **`check-all` 9/9** on every gated task + on the release commit. CI green across the Mac/Linux/Windows matrix — the status-line-meter Windows fix was the last hold on Windows green.
- **`/review` adversarial pass (in-process)** on the compact-nudge-resume implementation found 2 real defects (above), both fixed and regression-tested before release. 3 new tests lock the fixes: `test_context_pct_high_but_no_history_is_silent` (DEFECT 1), `test_slug_retains_leading_dash` + `test_lstrip_would_break_slug` (DEFECT 2).
- **`generate.py` traversal** confirmed no patch needed for `output-styles/` and `rules/` subdirs — the generator already walks all subdirs dynamically. Recorded in the task 2 commit per ADR 0027 § 3.

## [v3.13.0] — 2026-06-14 — `github-projects` — the vault is the source, the board is the generated human view (the last Wave-1 plugin; bucket ④ closes)

**MINOR — a net-new `github-projects` plugin (additive; `requires: developer-workflows`; every existing plugin is byte-identical, no breaking change).** This is **crickets catalog bundle #8 / ROADMAP #41** — the **last unbuilt Wave-1 plugin**, so shipping it **closes bucket ④** (the critical-3: Developer ✅ → Wiki/docs ✅ → github-projects ✅). It is the **meta-loop made real**: the plugin that maintains the project boards is itself one of the projects — so it was built by driving its own 10-task plan through the `developer-workflows` `/work` loop and its inaugural job backfilled the two boards that track the roadmap it ships under. The contract is deliberately one-directional: **the vault stays the agent's source of truth; the GitHub Project board becomes the *generated* human-readable view**, synthesized deterministically from vault project state and never read back. **Release boundary:** bundled under the single tag `v3.13.0` with the `v3.12.0` recoverability-gate entry below — two linearly-interleaved, untagged plans since `v3.11.0` that cannot be tagged per-plan without a destructive force-push on already-pushed shared history (same constraint the `v3.11.0` three-entry bundle documented). **No paired agentm release** — `github-projects` is a pure crickets plugin composing `developer-workflows`; the backfill mutated agentm's *board*, not agentm's code.

### Added

- **The `github-projects` plugin** (`src/github-projects/`, `group.yaml`: `requires: [developer-workflows]`, `standalone: false`, `capabilities: [board-sync]`, `version: 0.1.1`) — one-way, deterministic synthesis of a project's vault roadmap/plan/progress state onto a GitHub Project board.
- **Six locked per-type templates × lifecycle stages** (`src/github-projects/templates/` — 16 single-line markdown bodies): **Version · Feature · Sub-feature · Plan · Task** (each Task/Plan/Feature with ①Kickoff → ②Progress → ③Closeout stages) **· Backlog-item · Idea**, plus a backlog-item-promotion form. The `Type` taxonomy is the **flat v4-41 design** (LOCKED 2026-06-06); `bug` has no template by design (a `RenderError`, not a silent skip).
- **`project_model.py` — the vault→item graph (DC-1 materialization boundary):** feature-and-up items always materialize (`ALWAYS_MATERIALIZE`); Plan + Task materialize **only for the active plan** (a Task iff its parent Plan is in the active set), so task-level issues are never pre-persisted. Parent-chain validation + an acyclic guard reject a malformed graph loudly.
- **`project_sync.py` — the single deterministic render + idempotent write path (rule 6):** one render path fills the templates (the `fill()` optionality engine splits on the `  ·  ` clause divider and drops a whole clause when any placeholder resolves to `None`, preserving single-space `·` inside a clause); links are constructed from the repo URL (`rstrip('/')`-normalized); dates render `YYYY-MM-DD`. The `post --type … --issue N` write path is idempotent-by-stable-id: **create** (no issue) / **no-op** (`.strip()`-equal bodies) / **update** (bodies differ). The **silent-source split** is enforced here — silent-source attributions are appended only on the private surface and stripped from the public board mirror (the locked `silent-source-attribution` opinion).
- **A `vault==board` drift gate** wired into `check-all.sh` (the D-④ correctness check) — a deterministic diff that fails the build when the rendered board would diverge from vault state.
- **Graceful-skip phase-hook emission** from `/plan · /work · /release · /bugfix` (`developer-workflows` task 7) — each phase boundary can offer/refresh board items, silent-skipping when no `project.json` is present or `gh` is unavailable.
- **A PII-safe `project.json` schema + `items_source` field** (tasks 1 + 8) with a contract test — the schema carries placeholder paths only (e.g. `<vault>/_harness/project.json`), never a real vault path.
- **Wiki pages + ADR** — `wiki/reference/GitHub-Projects.md`, `wiki/how-to/Sync-A-Project-Board.md`, `wiki/explanation/One-Way-Vault-To-Board-Synthesis.md` (all `Implemented`), and [ADR 0025 — board-sync, vault→Project](https://github.com/alexherrero/crickets/wiki/0025-board-sync-vault-to-project) (`accepted`).

### Changed

- **`github-projects` first marketplace release at `0.1.1`** — scaffolded at `0.1.0` across tasks 1–8 (committed-but-never-released dev state), then bumped to `0.1.1` for the end-of-plan `/review` fix (below). Regenerated into both host `plugin.json` manifests + both marketplace surfaces, byte-identical across hosts; pullable via `claude plugin install github-projects@crickets`. Per-plugin versioning ([ADR 0021](https://github.com/alexherrero/crickets/wiki/0021-per-plugin-versioning)).
- **`developer-workflows` `0.11.0 → 0.12.0`** — the board-sync phase-hook emission wiring (task 7). The four phase commands gain graceful-skip board-offer points; every other surface byte-identical.
- **`features.json` — `github-projects board-sync` `passes: true`** (verified: the full unit exercise across `test_project_{model,sync,templates}.py` + an end-of-plan `/review` whose one real correctness finding was fixed before release).

### Internal

- **Inaugural backfill of both live boards** (task 9, operator-gated) — [agentm Project #2](https://github.com/users/alexherrero/projects/2) (16 items) and [crickets Project #5](https://github.com/users/alexherrero/projects/5) (18 open issues) synthesized across the full Version → Feature → Sub-feature hierarchy + Backlog + Ideas, then **verified idempotent** (a second run is a NOOP — the create/no-op/update classifier holds).
- **End-of-plan `/review` (adversarial, in-process + cross-model) found one real correctness defect, fixed before release** — **DEFECT 1**: `_closeout_values` built the deferral link via the only `_entity_link` call without a `default=`, and `feature-/sub-feature-closeout.md` coupled `{{deferred}}` + `{{deferred_link}}` in one `  ·  ` clause, so `fill()` silently dropped the operator's deferred prose when the deferral target wasn't materialized. Fixed by folding the resolved `→ <link>` into the `deferred` value and removing the `{{deferred_link}}` template placeholder (the with-target golden renders byte-identically). Folded in **DEFECT 3** (minor): `fmt_date` matched `YYYY-MM-DD` by regex but accepted impossible calendar dates — it now round-trips through `datetime.date.fromisoformat`. `eb0f700`, +3 regression tests (no-target / unmaterialized-target / impossible-calendar-date — red before the fix, green after), schema/vocab tests updated, doc-drift fixed. DEFECT 2 was dismissed (a false positive against the locked datetime contract).
- **`check-all` 9/9** on every gated `[x]`; CI green across the Mac/Linux/Windows matrix on the release commit. Built single-threaded through the `/work` loop, gates green before each task flip, dist regenerated after every `src/` edit.

## [v3.12.0] — 2026-06-14 — Recoverability-gate autonomy: `/work`, `/bugfix`, `/release` run through recoverable actions, stop only on the unrecoverable

**MINOR — a behavior change inlined into three `developer-workflows` execution commands (additive; the canonical block is inlined byte-identical, every other command surface unchanged; no breaking change).** The execution commands previously stopped for confirmation on a *destructiveness / blast-radius* trigger; this release retunes them to the operator's actual doctrine — **recoverability, not destructiveness**. The single source-of-truth "recoverability gate" block is authored once and **inlined byte-identical** into `/work`, `/bugfix`, and `/release` (it cannot be a shared snippet — Claude Code drops instruction-file snippets at emit time, the live regen log line is the standing proof of why). The gate: **recoverable action → announce + proceed** (standard push, `-u`, tag create, `gh release`, `gh pr merge`, `gh issue`, force-push to your *own un-shared* branch, delete of a reachable-tip branch); **unrecoverable action → stop + pre-announce + confirm** (force-push rewriting *published shared* history, sole-ref delete of unmerged work, published-tag overwrite, immutable publish/deploy/migration); **genuine unresolved decision → stop, ask, log it as an upstream design/plan gap**; **when uncertain → treat as unrecoverable.** This is the first part of the Developer-Workflows Autonomy design. **Bundled under the `v3.13.0` tag** (see that entry's release-boundary note).

### Changed

- **The canonical recoverability-gate block inlined into `/work`, `/bugfix`, `/release`** (`src/developer-workflows/commands/{work,bugfix,release}.md`) — sentinel-anchored (`<!-- BEGIN/END recoverability-gate -->`), byte-identical across all three. Per-command relaxations folded in atomically: `release.md` Constraint 5 + Process 6/7 (the closing summary is now a *record*, not a stop-and-wait); `work.md` Constraint 1 + the safety-pre-check trigger list narrowed to the unrecoverable set; `bugfix.md` `gh issue *` preview-and-ask → announce + proceed.
- **Carve-outs explicitly preserved** — `/spawn-worker` + `/integrate-worker` stay operator-initiated (worktrees never spawned autonomously); the PII pre-push hook + `pii-scrubber` stay mandatory; `no-Co-Authored-By` intact.
- **`developer-workflows` `0.10.0 → 0.11.0`** — regenerated into both host manifests + both marketplace surfaces (6 files = 3 commands × 2 hosts), byte-identical across hosts.
- **The global push-policy doctrine** (`~/.claude/CLAUDE.md`, real target in the operator's `dev-setup` repo) retuned from the destructiveness trigger to the recoverability gate — committed separately (`dev-setup` `3561eea`) under explicit operator authorization after the self-modification gate (correctly) refused to let a plan file loosen a behavior guardrail without the operator's own word.
- **`features.json` — `Recoverability-gate autonomy …` `passes: true`** (verified: the guard-test exercise + a `/review` whose finding was hardened before release).

### Internal

- **Two guard tests, auto-discovered by `check-all`'s unit-tests gate** — a **byte-identity drift test** (any one copy diverging by a single byte fails) and a **carve-out conformance test**. The end-of-plan `/review` (in-process + cross-model, both converged) surfaced that the two guards pinned byte-identity + carve-out *presence* but not the doctrine *body* — a uniform relaxation applied to all three copies would pass every gate. Closed in `9c41a5a` by a **body-conformance** assertion pinning the load-bearing classification text (the `treat as unrecoverable` default + the unrecoverable-row examples) as required substrings of the extracted block, tightening the carve-out assertions to match the *extracted block* (not the whole file), and asserting the worktree commands' negative polarity. All three teeth proven (uniform flip → body test fails; polarity inversion → worktree test fails; in-block gutting + decoy → carve-out test fails; clean revert → 5/5 green). `check-all` 9/9.

## [v3.11.0] — 2026-06-14 — The Obsidian/Google-Drive vault becomes a *backing plugin*: re-home the V5-1 storage backend + its machinery out of the agentm kernel

**MINOR — a net-new `obsidian-vault` plugin (additive; every existing plugin is byte-identical, no breaking change).** This is the **middle** step of agentm's V5 storage track — V5-1 *expanded* the kernel behind a storage seam, **this V5-2 build runs the parallel** before V5-3 *contracts*. It re-homes the V5-1 `vault` built-in backend **and** its vault-specific machinery (the GDrive conflict-merger) **out** of the agentm kernel and into a new crickets `src/obsidian-vault/` plugin, so a fresh-install kernel ships no Obsidian/Drive/conflict-merger code at all — the vault-shaped logic now lives beside the backend, in the backing plugin, where it belongs. The lift is proven faithful the only way that licenses V5-3 to *delete* the built-in: **green on the V5-1-authored conformance suite + byte-identical parallel-run** against the live built-in on a real vault (LC-5), now strengthened to byte-**and**-behavior faithfulness after a `/review` surfaced that the conformance suite alone proves only quiescent-single-writer byte-fidelity (the CAS/`ConcurrentModificationError` contract is pinned separately and is a V5-3 cutover-gate precondition). The plugin currently **shadows** the kernel built-in — both serve the operator's vault during the parallel-run — so the obsidian-vault wiki pages deliberately stay `Status: pending` until the V5-3 cutover makes the plugin the live/sole backend. **Release boundary:** `main` carried three linearly-interleaved, untagged plans since v3.8.0 (sibling #4 role-defs, sibling #5 `/design`, and this V5-2 build); they ship as three CHANGELOG entries under a **single tag `v3.11.0`** at HEAD, because the interleaved history cannot be tagged per-plan without a destructive force-push on an already-pushed shared branch (superseding the earlier-staged combined-`v3.9.0` lean). **Paired agentm release: deferred** — the kernel-thinning is committed to agentm `main` (CI green, an `[Unreleased]` engine-version note staged) but its engine release waits for the V5-3 cutover, not this parallel-run step.

### Added

- **The `obsidian-vault` plugin — the `vault` named storage backend, re-homed** (`src/obsidian-vault/`, `group.yaml`: `standalone: true`, `requires: []`, `enhances: []`, `capabilities: [storage-backend]`). Its agentm-facing `scripts/storage_vault.py` is a **byte-faithful move** (LC-1 — proven code travels, not a rewrite) of the V5-1 built-in: all seven seam verbs (`resolve`/`read`/`write`/`list`/`exists`/`info`/`mkdir`) returning the seam's locator type (never `pathlib.Path`), the synced/multi-writer capability descriptor, and the `whole-file` conflict strategy. It is an engine-consumed `scripts/` payload (LC-2 — no new manifest `kind:`), self-registers under protocol `vault`, and composes the kernel `vault_lock.py` by **import**, never a vendored copy (LC-3).
- **The GDrive conflict-merger, re-homed beside the backend** — `scripts/vault_conflicts.py` (the three sweep fns `detect_conflict_files` / `_infer_conflict_base_path` / `default_lost_and_found_root`, importing `_conflict_family` from the present engine per LC-3) + the `conflict-merger-session-start` `hook` (`supported_hosts: [claude-code]` — it emits into the Claude Code dist only; on Antigravity the detector stays reachable via the skill + doctor, the documented `SessionStart` gap).
- **The operator-facing `vault-doctor` skill + read-only `doctor_vault.py` health check** (`skills/vault-doctor/SKILL.md`, `supported_hosts: [claude-code, antigravity]`). Three read-only checks — `vault-path` (the configured `vault_path` resolves to a real MemoryVault via the kernel `vault_probe` shape), `backend` (selection resolves `vault` to **this plugin**, routed through the engine's own read-only `storage_preview` so the row can't drift from the runtime refusal), `conflicts` (the conflict-merger detector finds no unresolved GDrive conflict files — a WARN to triage, never a hard FAIL). It constructs no backend, writes neither the vault nor `~/.claude/.agentm-config.json` (LC-4 read-in-place), exits 1 only on a FAIL row, and never crashes on malformed environmental input (the present-engine pattern — no engine reachable → WARN, not a crash).
- **Vault-backend wiki pages** — `wiki/reference/Obsidian-Vault-Backend.md` + `wiki/how-to/Install-The-Vault-Backend.md` (both `Status: pending` through the parallel-run, sidebar-linked _(pending)_), plus the conflict-merger `SessionStart`-gap instance folded into `wiki/reference/Antigravity-Limitations.md` and the forward-declared conformance/parallel-run rows in `wiki/reference/CI-Gates.md` (correctly still "Not yet active" — the cross-repo proof graceful-skips until V5-3).

### Changed

- **`obsidian-vault` `0.1.0 → 0.2.0`** (a brand-new group at 0.1.0 for tasks 1–2's backend + machinery; bumped to 0.2.0 for task 6's `vault-doctor` skill + `doctor_vault.py` packaging) — regenerated into both host `plugin.json` manifests + both marketplace surfaces, byte-identical across hosts; pullable via `claude plugin install obsidian-vault@crickets`. Per-plugin versioning ([ADR 0021](https://github.com/alexherrero/crickets/wiki/0021-per-plugin-versioning)); the other plugins are untouched.
- **The agentm kernel is correspondingly thinner (cross-repo)** — the three conflict-sweep symbols + the `conflict-merger-session-start` dir were removed from the kernel and guard-pinned so a stale re-introduction fails loud; the engine's `select_backend` / `storage_preview` gained the convention-path resolver that loads the plugin backend and **fails loud when `storage.backend=vault` but the plugin is absent** (a `StorageSelectionError`, never a silent demotion to device-local). `_conflict_family` stays kernel-side by design (a live named-plan-dashboard consumer). Committed to agentm `main` (`dffb5f4`, `dbcf739`, `a20eeb6`; CI green Mac/Linux/Windows), released separately at V5-3.

### Internal

- **Six tasks, all `[x]`, gated on byte-faithfulness then byte-and-behavior faithfulness.** task 1 backend re-home (`6be0853`) · task 2 conflict-merger + kernel-thinning (`05a7dd2` + agentm `dffb5f4`) · task 3 discovery + lock-import edges, fail-loud never-demote, `assertIs` lock identity (agentm `dbcf739` + crickets `ae564f1`) · task 4 invisible first-run adoption proof (`b0f4816`) · task 5 the load-bearing conformance + byte-identical parallel-run proof drives the **V5-1 kernel suite unchanged** against the re-homed plugin backend on a shared + on independent vaults (`21c74e9`), with the CAS/behavioral-contract gap closed after the task-5 `/review` (`98fdd0b`) · task 6 packaging + PII pass (`00cbd00`).
- **`/review` discipline across the high-risk surfaces.** The mandated adversarial `/review` of the cross-repo tasks 1–3 found **0 blocking defects** (one latent LOW `has_group_assets()` guard/copy mismatch flagged as a follow-up, not blocking). The task-6 `/review` found **2 crash defects** in `doctor_vault.py::_resolve_vault_path` (a malformed-config `AttributeError`/`TypeError` that violated the never-crash contract), fixed minimal-scope with the engine's two `isinstance` guards + 3 genuine-pinned regression tests (`cdb7a5b`), plus an expanduser/strip engine-parity follow-up (`a0e3b97`); both `/bugfix` re-reviews converged **NO ISSUES FOUND**.
- **Hermetic cross-repo tests that never touch the operator's real vault** — `test_obsidian_vault_{backend,conflicts,discovery,conformance,doctor}.py` + `test_conflict_merger_hook.py` drive the **real** agentm resolver / kernel suite / `vault_probe` against synthetic scratch vaults, and **graceful-skip when no sibling agentm clone is reachable** so crickets CI stays deterministic while the suites run live wherever `../agentm` is checked out. The one manual non-hermetic check — a read-only doctor smoke against the operator's live vault → three `[OK]` rows, exit 0 — confirmed selection resolves to the plugin on the real setup. `check-all` **8/8** (crickets) · **18/18** (agentm, DC-7 frozen-API round-trip + both seam gates green); CI green across all matrices.

## [v3.10.0] — 2026-06-14 — `/design` — the authoring step at the front of the phase loop: a brief becomes a settled design, then topo-ordered named plans

**MINOR — a net-new `developer-workflows` capability (additive; every existing command is byte-identical, no breaking change).** The phase loop was an all-commands surface (`/plan`, `/work`, `/review`, `/release`, `/bugfix`, `/spawn-worker`, `/integrate-worker`) missing only its **front door**: the upstream authoring step that takes an ambiguous, multi-stakeholder, or cross-cutting problem from a brief to a *settled* design before `/plan` ever runs. **This release is that door.** `/design` ports agentm's canonical design SKILL into crickets — but packaged as a **command** with a tested stdlib-only helper (not a prose-only skill), because the rest of the loop is commands and the named-plan staging machinery it wires onto (`stage_plan.py`) is itself a tested helper ([ADR 0024](https://github.com/alexherrero/crickets/wiki/0024-design-as-command)). Three verbs, one pipeline: **author** walks the 10-section design-doc template to `Status: final`; **translate** splits the final doc into structural `parts/`; **sequence** topo-sorts the parts (Kahn) into one named PLAN per part — the first activated, the rest queued via `stage_plan.py` (the singleton `PLAN.md` is never touched). This is V5-10 sibling **#5**, and the highest-leverage front-of-loop piece for a coordinator pre-authoring a batch of worker plans. **Shipped under the single `v3.11.0` tag** (linearly interleaved with siblings #4 and V5-2 since v3.8.0 — see the v3.11.0 release-boundary note). **No paired agentm release** — crickets composes the V5-10 substrate already on agentm `main`.

### Added

- **`/design` command — author · translate · sequence** (`src/developer-workflows/commands/design.md`) + the **10-section design-doc template** (`design-doc.md`). Backed by two tested stdlib-only helpers: **`design_doc.py`** (the `Status:`/frontmatter + detailed-design non-empty gates) and **`design_sequence.py`** (the Kahn topological sort over inter-part dependencies). The `sequence` step composes onto `stage_plan.py` rather than re-deriving harness paths.
- **[ADR 0024 — package `/design` as a command, not a skill](https://github.com/alexherrero/crickets/wiki/0024-design-as-command)** (`wiki/decisions/0024-design-as-command.md`), house shape, **flipped `proposed → accepted`** at this release with final `file:line` references filled. Records why-not-a-skill (the loop is commands; the staging wire wants a tested helper, not prompt prose) against the agentm precedent ([ADR 0004](https://github.com/alexherrero/crickets/blob/main/wiki/decisions/0004-design-skill.md)).
- **[Author a design](https://github.com/alexherrero/crickets/wiki/Author-A-Design)** how-to — the brief → `Status: final` → `parts/` → named-plan-queue walkthrough.

### Changed

- **`developer-workflows` `0.8.0 → 0.10.0`** (the command + two helpers; 0.9.0 was a mid-plan intermediate consumed when `origin/main` advanced under the shared branch) — regenerated into both host `plugin.json` manifests + both marketplace surfaces; pullable via `claude plugin update developer-workflows@crickets`.
- **`features.json` — `/design` `passes: true`** (verified: a 64-test exercise + a `/review` that converged NO ISSUES FOUND).

### Internal

- **64 tests** across `scripts/test_design_doc.py` + `scripts/test_design_sequence.py` (the gate matrix + the topo-sort). The mandatory end-of-plan adversarial `/review` found **3 HIGH defects, all reproduced** — (1) `design_sequence.py` silently dropped every later edge when a blank line appeared inside a YAML block dependencies list → wrong topo order, no error; (2)+(3) `design_doc.py`'s detailed-design non-empty gate false-passed on a `### Detailed Design` buried in a fenced code block or an HTML comment. Closed by a follow-on `/bugfix` (`3689722` → `1c29f1b` → `653565d`) hardening the non-content-region handling against `~~~` fences, unclosed `<!-- comments`, and CommonMark fence-length, with genuine-pinned regression tests; the re-review converged **NO ISSUES FOUND**. `check-all` **8/8**.

## [v3.9.0] — 2026-06-14 — Coordinator role-defs: four thin agent skins for a coordinator-directed worker team

**MINOR — four net-new `developer-workflows` agents (additive; every existing command is byte-identical, no breaking change).** The named-plan + worktree machinery (v3.6.0 staging → v3.7.0 worker worktrees → v3.8.0 integration) gave a coordinator the *mechanics* of a multi-worker team but no **roles** to direct it. **This release names them.** Four loose `agents/` role-defs ride onto `developer-workflows` as **thin skins** (LC-6 — no new engine, each composing the existing commands/agents): **`researcher`** (read-only — `explorer` + its own `WebFetch`, a forward-reference to the operator's global research agent, compose-when-present and never vendored), **`tech-lead`** (active — the `/plan` floor + a forward-ref to `/design`), **`worker`** (active — one `/work` per worktree, marker-bound, closed by `/integrate-worker`), and **`project-manager`** (read-only — the `/queue-status-lite` glance-not-a-gate, forward-refs to the github-projects board-sync + V5-11). This is V5-10 sibling **#4**, the **last** in the locked build order (#1 v3.6.0 → #2 v3.7.0 → #3 v3.8.0 → **#4**). **Shipped under the single `v3.11.0` tag** (see the v3.11.0 release-boundary note). **No paired agentm release** — the role-defs are thin skins over substrate already on agentm `main`.

### Added

- **Four coordinator role-defs** (`src/developer-workflows/agents/{researcher,tech-lead,worker,project-manager}.md`) — read-only (`researcher`, `project-manager`) and active (`tech-lead`, `worker`) skins, each with an explicit tool allowlist matching its read-only/active contract.
- **[Coordinator roles](https://github.com/alexherrero/crickets/wiki/Coordinator-Roles)** reference + **[Run a coordinator-directed worker team](https://github.com/alexherrero/crickets/wiki/Run-A-Coordinator-Directed-Worker-Team)** how-to (the capstone — both flipped `pending → implemented`).

### Changed

- **`developer-workflows` `0.7.0 → 0.8.0`** (four new agents) — regenerated into both host `plugin.json` manifests + both marketplace surfaces; pullable via `claude plugin update developer-workflows@crickets`.

### Internal

- **The originally-planned `deep-researcher` agent + the `memory-idea-researcher` PII-port were dropped entirely** once `memory-idea-researcher` proved non-portable (MemoryVault/Obsidian/idea-incubator-coupled, operator-personal, public-unsafe) — `researcher` collapsed to a pure thin pointer + forward-reference, reducing the new PII surface to **zero** (so the plan's adversarial `/review` was correctly optional and skipped). **41 structural assertions** in `scripts/test_role_agent_defs.py` pin the manifest shape + the read-only/active allowlist contracts. `check-all` **8/8** (commits `1672955`, `b19c1fb`, `f22fe04`).

## [v3.8.0] — 2026-06-13 — Integrate a finished worker: merge its branch onto main behind the full gate, then prune

**MINOR — a net-new `developer-workflows` capability (additive; every existing command is byte-identical, no breaking change).** [v3.7.0] gave a worker its own worktree on a `worker/<slug>` branch bound to a named plan — the *open* of the worker lifecycle. **This release is the close.** `/integrate-worker <name>` is the coordinator-invoked command that **lands** a finished worker's branch onto the integration branch (normally `main`): it merges `--no-ff`, runs the full `scripts/check-all.sh` battery **on the merged tree** (not the branch in isolation), and only on green promotes the worker's `progress-<slug>.md` (additive) and prunes the worktree + branch. The integration is made **atomic from `main`'s point of view** — a red gate or a merge conflict hard-resets back to the captured pre-merge HEAD (or `git merge --abort`), leaving the integration branch byte-identical to where it started and the worktree intact for a fix-and-retry, so a worker that was green in isolation but breaks against newer `main` fails *at integration* rather than silently after landing. The command **never pushes** — publishing the integrated branch stays the operator's explicit act. Riding with it: a read-only `doctor_worktrees.py` orphaned-worktree probe (V5-10 Risk #6) that reports stale `worker/*` worktrees + branches without touching them. This is V5-10 sibling **#3** in the locked build order (`multi-plan-behavioral` #1 → `worktree-spawn` #2 + **`integration-merge-command` #3** → `role-agent-defs` #4); it consumes the #2 substrate (`spawn_worker.py`, the `worker/<slug>` branch convention, the `resolve_plan.py` resolver) and reimplements none of it. How it's used: the [Integrate a worker](https://github.com/alexherrero/crickets/wiki/Integrate-A-Worker) how-to + the [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans) reference; the merge-then-gate-with-rollback decision is [ADR 0023](https://github.com/alexherrero/crickets/wiki/0023-gate-on-integrated-tree). **No paired agentm release** — crickets consumes the V5-10 substrate already committed to agentm `main`; this build adds no engine of its own.

### Added

- **`/integrate-worker <name>` — land a finished worker's branch onto the integration branch behind the full gate** (`src/developer-workflows/commands/integrate-worker.md`). A coordinator command wrapping `integrate_worker.py`; documents the merge-then-gate-with-rollback flow, the gate-on-merged-tree contract, the never-push guarantee, and the `0`/`1`/`2` exit codes (`0` landed + pruned; `1` gate red / conflict, rolled back, worktree intact; `2` precondition failure, nothing mutated).
- **`integrate_worker.py` — the integration helper** (`src/developer-workflows/scripts/integrate_worker.py`, with `scripts/test_integrate_worker.py`). Stdlib-only, mirroring the pure-core + injectable-backend shape of its siblings (`integrate(name, root, *, gate=_DEFAULT_GATE, resolver=_AUTO)`): all pre-mutation guards (clean working tree, branch exists, worktree resolved) run **before** any mutation; it captures the pre-merge HEAD as the rollback anchor, merges `--no-ff`, runs the injectable gate (production `_DEFAULT_GATE` = `bash scripts/check-all.sh` on the merged HEAD), and on green promotes progress (additive, resolver-honoring, best-effort so a promotion failure never undoes the verified merge) then prunes worktree-first + `git branch -d` (the safe delete `--no-ff` makes valid). A missing/broken gate script reads as **red** (refuse to land), never green.
- **`doctor_worktrees.py` — the read-only orphaned-worktree probe** (`src/developer-workflows/scripts/doctor_worktrees.py`, with `scripts/test_doctor_worktrees.py`). `diagnose(root, *, integration_ref="HEAD")` enumerates `worker/*` worktrees + branches and reports which are stale (already merged into the integration ref, or pointing at a pruned path) **without mutating anything** — the cleanup-visibility half of V5-10 Risk #6.
- **[ADR 0023 — gate the integrated tree, not the worker branch](https://github.com/alexherrero/crickets/wiki/0023-gate-on-integrated-tree)** (`wiki/decisions/0023-gate-on-integrated-tree.md`), house shape: Decision records merge-then-gate-with-hard-reset-rollback + never-push, with three *why not the alternative* calls (gate-the-branch-in-isolation / merge-and-leave-main-broken / fast-forward-instead-of-`--no-ff`) and re-audit triggers keyed to any future push step or a battery step unsafe on a transient merge HEAD.
- **[Integrate a worker](https://github.com/alexherrero/crickets/wiki/Integrate-A-Worker)** how-to (steps + Verify + Troubleshooting, incl. the red-gate / conflict rollback recovery and the `doctor_worktrees.py` orphan check) and the "Integrating a worker" section + Quick-Reference rows in [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans).

### Changed

- **`developer-workflows` `0.6.0 → 0.7.0`** (new command + two scripts = MINOR) — bumped in `src/developer-workflows/group.yaml` and regenerated into both host `plugin.json` manifests + both marketplace surfaces; pullable via `claude plugin update developer-workflows@crickets`. The other plugins are untouched and bump independently (per-plugin versioning, [ADR 0021](https://github.com/alexherrero/crickets/wiki/0021-per-plugin-versioning)). The whole `0.7.0` cycle — the integration command, the doctor probe, and the `_promote` newline-fusion bugfix below — ships under this single bump (`check-version-bump` compares vs `origin/main`'s `0.6.0`).

### Internal

- **The `_promote` progress-fusion defect is closed by construction** (folded into the unreleased 0.7.0; found by the mandatory end-of-plan `/review` adversarial pass + a follow-on `/bugfix`). The root cause: `_promote` normalized the trailing newline of the *appended* worker chunk but never checked whether the *existing* mainline `progress.md` ended in one before appending — so a mainline written without a trailing newline (common from `printf`, heredocs, many editors) had the first promoted bytes fuse onto its last line, silently corrupting two append-only records into one malformed line while the merge stayed green (rc 0). The asymmetry hid because every prior test fixture seeded a newline-terminated mainline. The fix adds a symmetric leading-newline guard — a seek-based last-byte check (not a full read, so a large `progress.md` is never pulled into memory) that emits a separating `\n` iff the existing file is non-empty and doesn't already end in one; a missing or empty file gets no stray leading newline. Two genuine-pinned regression tests (`TestIntegratePromotionNewline`, both the worker-chunk-present and worker-chunk-absent cases) reproduce the fusion against the pre-fix code and pass against the fix; both adversarial reviewers independently reverted the fix to confirm the tests fail with the fusion symptom, proving they exercise the root cause rather than acting as change-detectors.
- **27 hermetic tests** over throwaway temp git repos driving **real** git (no mocked git, never the vault): **20** in `scripts/test_integrate_worker.py` (merge + gate-on-merged-tree, conflict-abort, red-gate hard-reset rollback, the additive resolver-honoring `_promote` incl. the two newline regressions, safe `git branch -d` prune, worktree-first ordering) + **7** in `scripts/test_doctor_worktrees.py` (the read-only orphan/merged-branch diagnosis matrix). Helper scripts + command spec regenerate byte-identically into both host plugins (`generate.py` drift-gate green); the full local battery is green (`scripts/check-all.sh` — 8/8), with CI to be verified green across Linux/Mac/Windows on the release push before the tag (wake-on-CI).

## [v3.7.0] — 2026-06-13 — Operator-initiated worker worktrees: hand a worker its own working directory, bound to a named plan

**MINOR — a net-new `developer-workflows` capability + a `developer-safety` convention change (additive; every existing command is byte-identical, no breaking change).** [v3.6.0] taught the coordinator to *stage* and *activate* a batch of named plans, but a worker still had nowhere isolated to run them — every `/work --name` shared the one working tree. **This release gives a worker its own.** `/spawn-worker <name>` creates a `git worktree` on a `worker/<slug>` branch and writes the worktree-local `.harness/active-plan` marker — the exact marker the v3.6.0 resolver (`resolve_plan.py` → agentm's shipped `resolve_active_plan`) already reads — so a `/work` session launched *inside* that worktree binds to *its* plan with **no `--name` argument and no singleton ambiguity**, closing the Risk #7 silent-singleton-fallback foot-gun by construction. In the same build the blanket **`worktrees-never-auto`** prohibition is **retired**: worktrees become first-class for the worker workflow but stay **operator-initiated** — a solo/normal session still never auto-spawns one (the load-bearing guarantee is preserved verbatim; only the framing moves from "worktrees are suspect" to "the line is *initiation*, not the worktree"). [ADR 0022](https://github.com/alexherrero/crickets/wiki/0022-retire-worktrees-never-auto) records the supersession and its re-audit trigger. This is V5-10 sibling **#2** in the locked build order (`multi-plan-behavioral` #1 → **`worktree-spawn` #2** + `integration-merge-command` #3 → `role-agent-defs` #4); worktree *cleanup/pruning* is sibling #3's job — #2 only *creates*. How it's used: the [Spawn a worker in a worktree](https://github.com/alexherrero/crickets/wiki/Spawn-A-Worker-In-A-Worktree) how-to + the [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans) reference. **No paired agentm release** — crickets consumes the V5-10 substrate already committed to agentm `main` (the `.harness/active-plan` reader + the shipped `worktree-slug-probe`); this build adds no slug probe of its own.

### Added

- **`/spawn-worker <name>` — hand one named plan to an isolated worker worktree** (`src/developer-workflows/commands/spawn-worker.md`). A thin coordinator command wrapping `spawn_worker.py`; documents the operator-initiated flow (`/plan --stage` → `--activate` → **`/spawn-worker`** → `cd` in and run bare `/work`), surfaces the helper's `0`/`1`/`2` exit contract verbatim, and is explicit that spawning is operator-initiated, never autonomous (forward-references ADR 0022).
- **`spawn_worker.py` — the worktree-spawn helper** (`src/developer-workflows/scripts/spawn_worker.py`, with `scripts/test_spawn_worker.py`). Stdlib-only, mirroring `resolve_plan.py` / `stage_plan.py`'s pure-core + injectable-backend shape (`spawn(name, root, *, worktree=None, resolver=_AUTO)`). It resolves the named plan via `resolve_plan.resolve` (the singleton can't be spawned — a named plan is required), runs every no-clobber guard **before** any mutation (pre-existing worktree path via `os.path.lexists` so a dangling symlink still counts, or a pre-existing `worker/<slug>` branch ⇒ exit 2, nothing created), then `git worktree add -b worker/<slug> <wt>`, writes `<wt>/.harness/active-plan` as the **bare slug + newline** (the case-preserving form agentm reads back through `_normalize_plan_name`), and reproduces a `vault_project` override into the worktree **only when it diverges** from the `git remote get-url origin` basename (LC-2 fallback; dormant for crickets). Default worktree path `<repo>.worktrees/<slug>` beside the repo; `--worktree-path` / `--project-root` override.
- **`worktrees-operator-initiated` convention snippet** (`src/developer-safety/snippets/worktrees-operator-initiated.md`) — replaces the retired `worktrees-never-auto.md`. Worktrees are first-class (the coordinator hands a worker a named plan via `/spawn-worker`; concurrent workers don't collide) but always operator-initiated — the no-*autonomous*-spawn guarantee is kept verbatim, an operator-initiated worktree is affirmed as expected rather than an exception.
- **[ADR 0022 — retire worktrees-never-auto](https://github.com/alexherrero/crickets/wiki/0022-retire-worktrees-never-auto)** (`wiki/decisions/0022-retire-worktrees-never-auto.md`), house shape: Decision reframes on the *initiation* axis with *why not fully-unguarded* (licenses autonomous spawn — more dangerous now worktrees are a real primitive) and *why not keep-the-rule-with-an-exception* (brittle; keeps "worktrees are suspect" as the default); re-audit trigger = any drift toward autonomous worktree creation.
- **[Spawn a worker in a worktree](https://github.com/alexherrero/crickets/wiki/Spawn-A-Worker-In-A-Worktree)** how-to (steps + Verify + Troubleshooting, incl. the manual-cleanup recipe for the rare interrupted-rollback case) and the "Spawning a worker worktree" section + Quick-Reference rows in [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans).

### Changed

- **`developer-workflows` `0.5.1 → 0.6.0`** (new command + script = MINOR) and **`developer-safety` `0.1.2 → 0.2.0`** (a convention retired + a new norm) — bumped in each `group.yaml` and regenerated into both host `plugin.json` manifests + both marketplace surfaces; pullable via `claude plugin update <name>@crickets`. Each plugin bumps independently (per-plugin versioning, ADR 0021).
- **Retired the blanket `worktrees-never-auto` prohibition** across both surfaces — the `developer-safety` snippet (above) and, as the separate cross-repo close-out, the device-global `dev-setup` Claude config. Five stale wiki references to the renamed convention were corrected in the same build (`Developer-Safety.md`, `Install-Into-Project.md`, `Compatibility.md`, and two design-doc current-state lists), so no committed page names a snippet that no longer exists.

### Internal

- **The post-mutation partial-spawn defect class in `spawn_worker.py` is closed by construction** (folded into the unreleased 0.6.0; found by the `/review` adversarial pass + a follow-on `/bugfix`). The root cause was a narrow `except OSError` on the post-`worktree add` block, which calls helpers that raise *beyond* OSError (an `AttributeError` on a malformed `project.json`, a `subprocess.TimeoutExpired` on a git hang) — so a post-mutation failure escaped and crashed `spawn()` with the worktree + branch already built (a partial spawn the no-clobber guards then blocked from re-spawning). The fix: broaden that block to `except Exception` (BaseException still propagates), guard the `git worktree add` call itself (it registers the branch ref *before* building the dir, so a mid-operation raise strands an orphan branch) and route the non-zero-rc add path through the same handler, add an `isinstance(dict)` guard in `_read_vault_project` (a valid-JSON-but-not-an-object document now skips the copy gracefully), and extract a shared `_rollback_worktree_and_branch` reporter (worktree-first, truth via `os.path.lexists`, names only what actually survived — never a false clean-rollback). All three post-mutation failure paths now route through the one helper; a final mutation-tested adversarial review confirmed no remaining post-mutation leak path. The `spawn()` docstring's "Never a partial spawn" is now true at runtime.
- **36 `spawn_worker.py` tests** (`scripts/test_spawn_worker.py`) over throwaway temp git repos driving a **real** `git worktree add` (no mocked git, never the vault): bare-slug round-trip, both backends (fallback + delegate stub), no-clobber (path + branch), named-only refusal, the `vault_project` divergence matrix, plus the new rollback suites — `TestFailedAddRollback` (incl. a real-git failing-`post-checkout`-hook case, no mocks), `TestVaultProjectFallback`, and `TestPartialSpawnRollback`; each regression test genuine-pinned (fails on pre-fix code, passes on fixed). Script + command spec regenerate byte-identically into both host plugins (`generate.py` drift-gate green); full local battery green (`scripts/check-all.sh` — 8/8), with CI to be verified green across Linux/Mac/Windows on the release push before the tag (wake-on-CI).

## [v3.6.0] — 2026-06-13 — Two-tier named-plan staging: stage a batch inert, activate one at a time

**MINOR — a net-new `developer-workflows` capability (additive; bare `/plan` and the one-tier `--name` write stay byte-identical).** [v3.4.0] taught `/plan` to *write* a named plan and [v3.5.0] taught the loop to *read* the queue — but both knew only **one tier**: `/plan --name <slug>` wrote a plan **directly to the active path** `PLAN-<slug>.md`, live the instant it landed. That's the right shape for a single worker, but a *coordinator* staging a batch of worker plans needs them authored **inert** — written, reviewable, but invisible to `/work` and `/queue-status-lite` until deliberately turned on. **This release is that second tier.** `/plan --stage <slug>` authors the plan into an inactive `<_harness>/queued-plans/` staging dir instead of the active path; `/plan --activate <slug>` later promotes it — copying `queued-plans/PLAN-<slug>.md` onto the active `PLAN-<slug>.md` (the marker `/work --name` and agentm's `resolve_active_plan` read) behind a no-clobber guard. A coordinator pre-authors a whole batch (one file each, all inert), then activates them one at a time as workers pick them up. This is the highest-leverage piece of V5-10 sibling #1 — the named-plan **writer** that unblocks agentm V5-11's queued-plan model. The staging path is **composed onto `resolve_plan.py`**, never re-derived: it's the resolver's active `_harness/` parent with `queued-plans/` joined on, so if a future resolver moves the active plan, staging tracks it automatically. How it's used: the [Run a named plan](https://github.com/alexherrero/crickets/wiki/Run-A-Named-Plan) how-to + the [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans) reference. **No paired agentm release** — the V5-10 substrate is committed to agentm `main` but unreleased; agentm shipped its part-1 readers + the resolve-active-plan CLI bridge this writer composes onto, and is already at work on V5-1.

### Added

- **`/plan --stage <slug>` — author a plan into the inactive staging tier** (`src/developer-workflows/commands/plan.md`). Writes `PLAN-<slug>.md` to the path `stage_plan.py path <slug>` prints (`<_harness>/queued-plans/PLAN-<slug>.md`) *instead of* the active path. The plan is **inert** — invisible to `/work` and `/queue-status-lite` — so a coordinator pre-authors a batch, one file each. Progress logs to the singleton `progress.md` (no run-scoped `progress-<slug>.md` exists until activation + first work), led with `staged` so the coordinator's log distinguishes inert plans from active ones.
- **`/plan --activate <slug>` — promote staged → active** (a **promote-only** verb, *not* an authoring run: it bypasses interview/decompose/plan-write entirely). Copies `queued-plans/PLAN-<slug>.md` onto the active `PLAN-<slug>.md` via `stage_plan.py activate <slug>`, reports the activated path, and appends an `activated plan "<slug>"` line to the singleton `progress.md`. The operator runs `/work --name <slug>` next.
- **`stage_plan.py` — the staging helper** (`src/developer-workflows/scripts/stage_plan.py`, with `scripts/test_stage_plan.py`). Two verbs, one staging dir: `path <name>` prints where to stage; `activate <name>` promotes staged → active. Stdlib-only, mirroring `resolve_plan.py`'s shape (pure core + injectable resolver). Staging is **named-only** — the singleton *is* the active default, so an empty/singleton name is a loud refusal (exit 2) before the resolver is even consulted.
- **Staging docs** — the staging tier + the activate verb added to the [Run a named plan](https://github.com/alexherrero/crickets/wiki/Run-A-Named-Plan) how-to and the [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans) reference.

### Changed

- **`developer-workflows` marketplace version `0.4.0` → `0.5.1`** — `version:` bumped in `src/developer-workflows/group.yaml` and regenerated into both host `plugin.json` manifests + both marketplace surfaces; pullable via `claude plugin update developer-workflows@crickets`. (`0.5.0` was never tagged — the Windows binary-mode verbatim fix below superseded it before release; `0.5.1` is what ships.) The other plugins are untouched and bump independently.

### Internal

- **`activate()` hardened against a symlink-escape + a TOCTOU clobber** (folded into the same unreleased release, found by the `/review` adversarial pass on the staging mechanics). **(1)** The no-clobber guard was `Path.exists()`, which *follows* symlinks — so a *dangling* symlink at the active path returned `False`, the guard didn't fire, and the copy wrote the staged bytes **through the link to a path outside the harness**. The guard is now `os.path.lexists()` (path-occupancy, not target-existence): a dangling *or* live symlink counts as a collision and is refused, never followed. **(2)** The check-then-write was non-atomic — a concurrent worker landing the active plan in the window between the check and the write could be silently clobbered, exactly the race staging exists to enable (the V5-10 concurrent batch). The write is now an atomic non-following create (`os.open(O_CREAT|O_EXCL|O_WRONLY)`) that fails `EEXIST` if anything — including a symlink — already occupies the path, with a write-all loop + `O_BINARY` (Windows-only, no-op on POSIX) preserving byte-verbatim copy on every OS — the OS matrix caught that an `os.open` fd defaults to *text* mode on Windows, so `os.write` was translating `\n`→`\r\n` and the copy wasn't actually verbatim there. Both symlink/TOCTOU defects close with two regression tests (`scripts/test_stage_plan.py` `TestActivate`) that reproduce against the old code and pass against the new; the byte-verbatim tests are what surfaced the Windows text-mode bug.
- **Composed onto the resolver, never re-derived** — `stage_plan.py` reuses `resolve_plan.py`'s `_AUTO` sentinel + active-pair resolution and joins `queued-plans/` onto the resolved parent. `resolve_plan` stays a pure resolver; the side-effecting guarded copy lives only in `stage_plan.py`. The one-tier `--name` write is unchanged; the staging tier is purely additive.
- **18 staging tests** (`scripts/test_stage_plan.py`) — happy-path stage/activate, named-only refusal, missing-staged + active-collision exit-2 guards, the two security regressions above, the delegate-stub backend (not just `resolver=None`), and a drift guard asserting `staging_path()` and `activate()` agree on the staged location. Script + command spec regenerate byte-identically into both host plugins (`generate.py check` drift-gate green); the full local battery is green (`scripts/check-all.sh` — 8/8), with CI verified green across Linux/Mac/Windows on the release push before the tag (wake-on-CI).

## [v3.5.1] — 2026-06-13 — The Windows/Antigravity operator-control hooks actually fire

**PATCH — a `developer-safety` fix-forward (`0.1.1 → 0.1.2`); no new capability, no breaking change.** The three operator-control hooks (`kill-switch`, `steer`, `commit-on-stop`) shipped a working `.sh` half but a `.ps1` half that was effectively inert on Windows and Antigravity: the PowerShell twins read a bare cwd-relative `.harness/…` instead of resolving the workspace the host passes on stdin, so on a plugin-dir-rooted host (Antigravity runs plugin hooks from the *plugin* dir, passing the workspace as `{"workspacePaths":["<root>"]}`) they watched the wrong directory — or none. This release brings the `.ps1` twins up to the `.sh` model — they resolve `workspacePaths[0]` / `cwd` (then `$CLAUDE_PROJECT_DIR`, then cwd) and `Set-Location` in before any relative logic — and additionally hardens `commit-on-stop.ps1` against a pwsh-7.4 footgun where a native git non-zero exit throws a terminating `NativeCommandExitException`, crashing the Stop event on a non-git dir / detached HEAD / unborn branch instead of skipping or snapshotting. To stop this whole `.sh`/`.ps1` divergence class from silently re-landing, a new CI gate — `check-hook-parity` — asserts the twins stay behaviorally paired, with a comment-stripper hardened across two `/review` passes so a marker hidden in a comment can't fake "resolves workspace." The portable stdin-resolution pattern is documented in the [Hooks](https://github.com/alexherrero/crickets/wiki/Hooks) reference; the gate in [CI Gates](https://github.com/alexherrero/crickets/wiki/CI-Gates). **No paired agentm release** — developer-safety `0.1.1` was never formally released; `0.1.2` supersedes it.

### Changed

- **`developer-safety` `.ps1` operator-control hooks now resolve the workspace like their `.sh` twins** (`src/developer-safety/hooks/{kill-switch,steer,commit-on-stop}/*.ps1`). On Windows / Antigravity the PowerShell hooks previously read a bare cwd-relative `.harness/…`; they now read the host's stdin hook-input contract (`workspacePaths[0]` / `cwd`, falling back to `$CLAUDE_PROJECT_DIR` then cwd) and `Set-Location` into the resolved root before any relative logic — so `kill-switch`'s STOP gate, `steer`'s nudge, and `commit-on-stop`'s snapshot fire against the right project on a plugin-dir-rooted host.
- **`commit-on-stop.ps1` no longer crashes the Stop event under pwsh ≥ 7.4.** Its three non-fatal control-flow git probes (`rev-parse --is-inside-work-tree`, `symbolic-ref --short HEAD`, `rev-parse --verify --quiet HEAD`) are wrapped so they opt out of pwsh-7.4's `NativeCommandExitException` (`$PSNativeCommandUseErrorActionPreference` defaults `$true` there) and let the existing `$LASTEXITCODE` / fallback guards run — cleanly skipping on a non-git dir, snapshotting on detached HEAD, and snapshotting the empty tree on an unborn branch, exactly as the `.sh` twin does. The snapshot-CREATING git calls (`read-tree` / `write-tree` / `commit-tree` / `update-ref`) were deliberately left throwing, preserving the `.sh` `set -e` abort-on-real-write-failure contract (no new happy-path divergence).
- **`developer-safety` marketplace version `0.1.1 → 0.1.2`** — bumped in `src/developer-safety/group.yaml` and regenerated into both host `plugin.json` manifests + both marketplace surfaces; pullable via `claude plugin update developer-safety@crickets`. The other plugins are untouched and bump independently.

### Internal

- **New CI gate `check-hook-parity`** (`scripts/check-hook-parity.py`, `scripts/test_check_hook_parity.py`) — for every developer-safety hook dir, asserts both `.sh` / `.ps1` twins exist and that a twin whose *code* references a workspace-relative `.harness/…` path also carries the two resolution markers (`workspacePaths` + `cd` / `Set-Location`). Wired into the `check-all.sh` battery (now 8 gates) and CI. Naming-agnostic — it keys off the `workspacePaths` protocol key, so it survives a resolver-function rename; documented known limitation if a future hook factors resolution into a sourced helper.
- **Per-twin behavioral mirrors** — `scripts/test_developer_hooks_workspace.py` (`.sh`) and `scripts/test_developer_hooks_workspace_ps1.py` (`.ps1`) execute the hooks on every CI OS and assert they resolve + `cd`; the pwsh-7.4 throwing-path cases (non-git / detached-HEAD / unborn-branch) are `@skipUnless(pwsh)` and proved green on the `[T] Windows Tests` runner. Static parity gate + behavioral mirror are the two layers of the defense.
- **`check-hook-parity` comment-stripper hardened across two `/review` passes** — first to strip inline *trailing* comments (not just full-line), then to be `kind`-aware about escapes (sh `\`, pwsh `` ` `` plus pwsh `""` / `''` doubling), so a `workspacePaths` / `Set-Location` marker hidden in a comment can't fool the gate. A residual `;#`-style bash metacharacter-leader gap is a known, tracked follow-up — repo CI tooling, not shipped-plugin behavior.
- CI green across Linux / Mac / Windows on the release payload's tip (`edb8d45`); full local battery green (`scripts/check-all.sh` — 8/8).

## [v3.5.0] — 2026-06-12 — Multi-plan read side: the coordinator's glance at the queue

**MINOR — a net-new `developer-workflows` capability (additive; read-only by contract).** [v3.4.0] taught the phase loop to *write* named plans; this release is the **read** complement. The agentm V5-10 substrate shipped a `queue_status_lite` reader — the durable side that can enumerate every active `PLAN-<slug>.md` in the shared vault `_harness/` into a dashboard — but the crickets phase loop had no surface that *showed* it. **`/queue-status-lite` is that surface:** a coordinator's read-only glance that lists every active plan with its `Status:` and the most-recent line of the matching `progress*.md`, so a human can *see* the queue before deciding who works what. It is a **glance, not a gate** — no claim, no lease, no arbitration; it mutates no state and never assigns a plan. It rides the same two-backends-one-contract bridge as the writers' `resolve_plan.py`: when an agentm source clone is installed the bridge delegates to agentm's shipped `queue_status_lite.py` reader and surfaces its render verbatim; with no clone it renders a minimal local `.harness/` dashboard mirroring that format — a clean graceful-skip, never an error. The behavioral remainder of V5-10 (the active-plan-marker writer, role agent-defs, the human-triggered integration/merge command) stays separate, deferred work — flagged, not folded in. How it's used: the [See every active plan](https://github.com/alexherrero/crickets/wiki/See-Every-Active-Plan) how-to + the "Reading the queue" section of the [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans) reference. **No paired agentm release** — the V5 substrate is committed to agentm `main` but unreleased; [agentm's Named-Plans page](https://github.com/alexherrero/agentm/blob/main/wiki/explanation/Named-Plans.md) records the multi-plan model this glance reads.

### Added

- **`/queue-status-lite` — the coordinator's read-only glance** (`src/developer-workflows/commands/queue-status-lite.md`). Lists every active plan in the (vault-backed) `_harness/` — for each, its name, its `Status:` line, and the most-recent entry of the matching `progress*.md` — and surfaces that dashboard verbatim. Takes no `--name` (it reads the whole queue, selects nothing), resolves nothing inline, writes nothing — read-only by contract, so an edit can't quietly turn the glance into a gate.
- **`queue_status.py` — the read-side bridge** (`src/developer-workflows/scripts/queue_status.py`, with `scripts/test_queue_status.py`). Two backends, one contract: **delegates** to agentm's shipped `queue_status_lite.py` reader when a clone is installed (locating it beside `harness_memory.py` via the same config → conventional-fallback lookup `resolve_plan.py` uses — never a hardcoded path), else a standalone `.harness/` **fallback** that mirrors the reader's render (singleton-first ordering, archives + conflict-copies excluded, missing-progress / missing-status / empty-dir / missing-dir all handled gracefully). It surfaces the reader's stdout and exit code verbatim and re-emits nothing of its own when delegating.
- **Read-side docs** — the [See every active plan](https://github.com/alexherrero/crickets/wiki/See-Every-Active-Plan) how-to and the "Reading the queue" section added to the [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans) reference (the glance-not-gate contract, the two-backends behavior, the standalone fallback).

### Changed

- **`developer-workflows` marketplace version `0.3.0` → `0.4.0`** — `version:` bumped in `src/developer-workflows/group.yaml` and regenerated into both host `plugin.json` manifests + both marketplace surfaces; pullable via `claude plugin update developer-workflows@crickets`. The other plugins are untouched and bump independently.

### Internal

- **Consumes the agentm V5-10 part 1 `queue_status_lite` reader** — the same one-way seam the writers use: crickets calls the engine; the engine never imports the phase loop. The bridge re-uses `resolve_plan.py`'s `locate_resolver` so the reader and resolver share one clone-location contract.
- **18 bridge tests + 5 structural command specs** — `scripts/test_queue_status.py` (hermetic: the delegate branch runs against a planted stub reader, the locator against an injected `home`, so nothing depends on a real agentm clone — CI runs with none) covers the fallback render, verbatim passthrough, non-zero-exit propagation, and the reader lookup including the decisive clone-without-reader → `None` case; `TestQueueStatusLiteSpec` in `scripts/test_developer_workflows_specs.py` locks the read-only contract (invokes via `python3` not `bash`, surfaces verbatim, carries no writer-phase mutation tokens, lands in both host command surfaces).
- Bridge + command + specs regenerate byte-identically into both host plugins (`generate.py check` drift-gate green); the full local battery is green (`scripts/check-all.sh` — 7/7) and CI is green across Linux/Mac/Windows on the release commit's parent (`1ab10fa`).

## [v3.4.0] — 2026-06-12 — Multi-plan writers: the phase loop targets named plans

**MINOR — a net-new `developer-workflows` capability (additive; a bare `/work` is byte-identical).** The agentm V5-10 substrate shipped the *readers* of multi-plan state — `resolve_active_plan`, `queue_status_lite`, the `check-multi-plan-naming` gate, and named-plan-aware session-start hooks + `doctor` — the durable side that can *resolve* a scoped `PLAN-<slug>.md` / `progress-<slug>.md` pair from the shared vault. But nothing in the phase loop could *target* one: `/work`, `/plan`, and `/review` only ever bound the unnamed singleton pair. **This release is the behavioral writers half.** The three phases now accept an optional `--name <slug>`, resolve it through a thin bridge that *calls* the agentm engine (`resolve_plan.py` — it never reimplements path resolution), and read/write the scoped named pair instead of the singleton. A bare invocation keeps the exact prior behavior, so back-compat is load-bearing and the change is additive-only — the same contract the agentm readers held. How it's used: the [Run a named plan](https://github.com/alexherrero/crickets/wiki/Run-A-Named-Plan) how-to + the [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans) reference. **No paired agentm release** — the V5 substrate is committed to agentm `main` but unreleased; its formal V5 release is a separate-repo concern, and [agentm's Named-Plans page](https://github.com/alexherrero/agentm/blob/main/wiki/explanation/Named-Plans.md) records this behavioral half as shipped.

### Added

- **`resolve_plan.py` — the named-plan resolver bridge** (`src/developer-workflows/scripts/resolve_plan.py`, with `scripts/test_resolve_plan.py`). A read-only client that resolves the active `(PLAN, progress)` pair for a context by calling agentm's `resolve-active-plan` CLI verb — binding by an explicit `--name <slug>` or the `.harness/active-plan` marker, and **degrading gracefully to the repo-local singleton** when the agentm engine isn't installed. It deliberately *consumes* the substrate's resolution (including the loud-error guard on a dangling marker) rather than re-deriving paths — the engine owns that contract.
- **`/work --name <slug>`** — `/work` targets a named plan: resolves via the bridge, reads `PLAN-<slug>.md`, and appends progress to the scoped `progress-<slug>.md` (not the shared singleton).
- **`/plan --name` + `/review --name` parity** — `/plan` authors a `PLAN-<slug>.md`; `/review` reads the named pair. All three phases speak named plans now, not just `/work`.
- **Named-plan docs** — the [Run a named plan](https://github.com/alexherrero/crickets/wiki/Run-A-Named-Plan) how-to and the [Named Plans](https://github.com/alexherrero/crickets/wiki/Named-Plans) reference (the multi-plan model, the flat shared-vault layout, the singleton back-compat contract).

### Changed

- **`developer-workflows` marketplace version `0.2.0` → `0.3.0`** — `version:` bumped in `src/developer-workflows/group.yaml` and regenerated into both host `plugin.json` manifests + both marketplace surfaces; pullable via `claude plugin update developer-workflows@crickets`. The other plugins are untouched and bump independently.
- **Named-plan selection unified to a single `--name` flag** across `/work` · `/plan` · `/review` (T4 reconciled an interim per-phase spelling to one flag, so all three phases share one surface).

### Internal

- **Consumes the agentm V5-10 part 1 readers** — `resolve_active_plan` + `queue_status_lite` + the `resolve-active-plan` CLI bridge agentm shipped *for* these writers. The seam is one-way (crickets calls the engine; the engine never imports the phase loop).
- **Windows CI fix** — `json.dumps` the `resolve_plan` test config fixture so the path round-trips on Windows (`1ef34bc`).
- Specs + bridge regenerate byte-identically into both host plugins (`generate.py check` drift-gate green); the full local battery is green (`scripts/check-all.sh` — 7/7) and CI is green across Linux/Mac/Windows on the release commit's parent (`1ef34bc`).

## [v3.3.2] — 2026-06-12 — `developer-workflows` → 0.2.0: its shipped primitives become pullable

**PATCH — a distribution bump, no new code.** The first plugin to exercise the per-plugin versioning [v3.3.1] just shipped. `developer-workflows` had accumulated phase-spec refinements since its original `0.1.0` publish — the full-task-list `/work` autonomy + per-task safety pre-check, the deferred-items-to-GitHub-Project offers, and the `documenter` dispatch graceful-skip wiring — but, like every plugin under the old frozen-`0.1.0` pin, existing installs could never pull them. Bumping `developer-workflows` to `0.2.0` makes those already-shipped primitives reachable through a plain `claude plugin update developer-workflows@crickets`. No `src/` logic changed in this release beyond the `version:` field; the dist churn is the regenerated manifests + marketplace entries.

### Changed

- **`developer-workflows` marketplace version `0.1.0` → `0.2.0`** — `version:` added to `src/developer-workflows/group.yaml` and regenerated into both host `plugin.json` manifests + both marketplace surfaces (`generate.py build`). The anti-recurrence guard confirms the bump vs `origin/main`; the other four `0.1.0` plugins are untouched and bump independently when their own content next changes.

## [v3.3.1] — 2026-06-11 — Per-plugin versioning: `claude plugin update` delivers

**PATCH — a fix to the update mechanism, no new user-facing surface.** **`claude plugin update` now actually delivers a plugin's new primitives.** Plugin versions were a single hardcoded module constant (`PLUGIN_VERSION = "0.1.0"`) duplicated across both host emitters and written into every `plugin.json` + marketplace entry — and never bumped, framed in prior release notes as *"plugins stay `0.1.0` per the repo-level versioning model."* That pin silently broke updates: `claude plugin update <slug>@crickets` compares the marketplace `version:`, so a frozen `0.1.0` meant the comparison was always `0.1.0 == 0.1.0` → a permanent no-op. A machine that installed `wiki-maintenance` at `0.1.0` could never pull the primitives shipped since (wiki-init, `wiki-sync.yml`, the single-sourced `check-wiki.py`, the seven-section composer) without a manual uninstall + reinstall. **This reverses the repo-level pin for the marketplace version specifically:** each plugin now carries its own `version:` in `group.yaml`, bumped independently. Rationale + the load-bearing calls: [ADR 0021](https://github.com/alexherrero/crickets/wiki/0021-per-plugin-versioning).

### Fixed

- **Per-plugin marketplace version sourced from `group.yaml`** — `Group` carries a `version` field (default `"0.1.0"`); both emitters write `group.version` into `plugin.json` and the marketplace entry in place of the deleted `PLUGIN_VERSION` constant. **`wiki-maintenance` → `0.2.0`** (the first move past `0.1.0`, covering everything it shipped since the original publish); the other five plugins stay `0.1.0` until *their* content next changes. Acceptance: a machine on `wiki-maintenance@0.1.0` can now `claude plugin update wiki-maintenance@crickets` to `0.2.0` with no uninstall/reinstall.

### Changed

- **Versioning model (marketplace version only):** the repo-level "all plugins stay `0.1.0`" policy is superseded by per-plugin SemVer in `group.yaml`. Repo git tags (v3.x) + this CHANGELOG remain the human release record — orthogonal to the per-plugin marketplace version, which is the machine update trigger. (Historical entries below retain the old phrasing as an append-only record of what was true then.)

### Internal

- **Anti-recurrence guard (`scripts/check-version-bump.py`)** — fails when anything under `src/<slug>/**` changed versus a base ref (default `origin/main`; CI passes the PR base / push before-SHA) without that plugin's `group.yaml` `version:` moving. Graceful-skips when the base ref is unresolvable (fresh clone / shallow checkout). Wired into `scripts/check-all.sh` (now a 7-gate battery) and the CI `validate` job (checkout deepened to full history so the base resolves). New unit suite `scripts/test_check_version_bump.py` (11 tests); `scripts/test_emit_claude.py` updated to assert the per-plugin contract (plugin.json version == declared `group.yaml` version; `wiki-maintenance` == `0.2.0`).

## [v3.3.0] — 2026-06-11 — The wiki composer: manifests become pages

**MINOR — a net-new `wiki-maintenance` capability (additive; no migration).** The seven-section taxonomy (v3.2.1) split each wiki page-type into a *manifest* — an ordered list of reusable section files — but nothing turned that list into a page: the diataxis-author skill's `/diataxis author` read a manifest verbatim and emitted its scaffolding comment instead of assembled prose. **The composer is that missing transform.** It reads a page manifest, loads each named section, strips the author-facing `<!-- SECTION … -->` opinion comment, applies the house voice and the target language, and concatenates the sections in order under the page H1 into a publishable page. Monoliths stay as a verbatim fallback, so nothing that worked before regresses. Design + rationale: the [Wiki Composer design](https://github.com/alexherrero/crickets/wiki/wiki-composer) (`launched`).

### Added

- **Section file shape v2 (`parse_section`)** — a parser for each reusable section file's frontmatter (`section`, `reusable`, `applies-to`) + scaffold + baked-in `<!-- SECTION … -->` opinion comment. Strictly additive over v1: the existing 25-file section library parses unchanged, proven by an additive-across-the-library test.
- **The composer (`compose_page`)** — loads a manifest's `sections:` list, resolves each name against the section library, strips opinion comments, runs the voice step (reuses the skill's `style_resolver`, graceful-degrades when no style resolves), and concatenates deterministically under the H1. A reserved `lang` seam carries the translate-downstream i18n contract — English-only first cut; the Spanish translate-pass stays deferred to its own design.
- **`author.py` manifest dispatch** — `/diataxis author` now routes a `component-overview` manifest through the composer; the other three manifest page-types (`home`, `plugin-home`, `section-index`) are wired but raise `NotImplementedError` (deferred). Anything that isn't a manifest falls back to the verbatim monolith path.
- **`check-wiki` structural enforcement for composed pages** — rule **(m)** required sections appear in manifest-relative order; rule **(n)** every `##` heading is a required section or a declared optional heading-variant; rule **(o)** a surviving `<…>` placeholder in prose is a finding (hard; `--strict` promotes per DC-4, after stripping inline-code spans + fenced blocks). Rules (m)/(n) emit `soft` on live pages during the taxonomy-migration interim (DC-6); the committed proof-slice fixtures assert all three hard in the unit suite.

### Internal

- **Four-part design pipeline** (`/design author → translate → sequence`, then four `/work` plans): `section-schema → compose-core → author-wiring → enforcement`, shipped in dependency order; all four PLANs completed and archived. 39 section-enforcement tests (`unittest`) + 2 placeholder-free proof-slice fixtures (`scripts/fixtures/component-overview/Sample-Component.md`, `Sample-Guarded-Component.md`).
- Composer logic lands in the diataxis-author skill's `section_schema.py` · `composer.py` · `author.py` and in `wiki-maintenance`'s `check-wiki.py`, and regenerates byte-identically into both host plugins (`generate.py check` drift-gate green); plugins stay `0.1.0` per the repo-level versioning model.
- **Closing docs for the seven-section taxonomy also land in this tag** — [ADR 0020](https://github.com/alexherrero/crickets/wiki/0020-seven-section-wiki-taxonomy) (seven-section wiki taxonomy), the "declare a project's Architecture" how-to, the authoring-spec README §3 reframe, and the [Wiki Section Taxonomy design](https://github.com/alexherrero/crickets/wiki/wiki-section-taxonomy)'s own `final → launched`. These are documentation closers for the scaffolder capability already shipped in v3.2.1 — no new runtime surface — and the paired agentm-wiki migration remains a separate-repo concern (no paired agentm release here).

## [v3.2.1] — 2026-06-11 — The seven-section wiki frame + per-project Architecture manifest

**PATCH — a significant `wiki-maintenance` scaffolder refinement (an existing plugin, no new surface), with one migration note.** `wiki-maintenance`'s scaffolder graduates from the flat `do/` · `why/` · `get-started/` layout to a prescriptive **seven-section frame** — How-to · Reference · Architecture · Designs · Explanation · Decisions · Operational — two of which are *conditional*: **Architecture** renders only when the repo declares a `wiki/architecture.yml`, and **Operational** only for private/internal audiences (public wikis suppress it). The frame is dogfooded the honest way — this repo's own `wiki/` was restructured in place onto it, and `wiki-init` against crickets is now a **proven no-op**: the generator and the hand-built sidebars agree, locked forward by a structural battery check. Architecture + rationale: the [Wiki Section Taxonomy design](https://github.com/alexherrero/crickets/wiki/wiki-section-taxonomy) (`final`). The sibling agentm wiki migration and the closing how-to/ADR are the pipeline's remaining parts — no paired agentm release yet.

### Added

- **The static seven-section frame** — `wiki_init` scaffolds `how-to · reference · architecture · designs · explanation · decisions · operational` (each with a section landing + per-folder `_Sidebar.md`), replacing the old `do`/`why`/`get-started` defaults. `SECTION_META` carries each section's title, landing basename, and folder mode.
- **Per-project Architecture manifest** (`wiki/architecture.yml`) — a `Component {slug, title, summary, overview}` model the scaffolder reads to build the Architecture section. Components are declared in order; recurring shapes toggle as `pillars:` (host-adapters · sibling-interface · distribution) and the rest free-form. Fail-closed: a malformed manifest writes nothing and exits non-zero; the `yaml` import stays lazy so the no-manifest path is dependency-free.
- **Nested Architecture render + conditional sections** — the root sidebar's Architecture bullet expands one sub-bullet per component, in manifest order; `active_sections()` + `renders_operational()` gate the two conditional sections (Architecture on manifest presence; Operational on `--visibility`, public/unknown suppressing it conservatively).
- **A no-op lock** — `TestCricketsDogfoodLock` asserts the full planned scaffold against crickets' real manifest is empty (generator matches the hand-built tree), that the rendered root-sidebar component refs structurally equal the generator's output, and that drift is caught loudly. This is the part of the design that proves the generator and the operator-authored sidebars never silently diverge.

### Changed

- **Migration (restructure + reinstall):** the default frame changed, so an existing wiki on the old `do/`/`why/`/`get-started/` layout will newly fail `check-wiki` until its folders are renamed to the frame (`do→how-to`, `why→explanation`, fold `get-started` into `how-to`). `wiki-init` itself is gap-fill — it never deletes — so the migration is a rename, not a rebuild. Reinstall `wiki-maintenance` from the updated marketplace to pick up the new scaffolder.
- **This repo's wiki, restructured in place** — `do/`→`how-to/`, `why/`→`explanation/`, standalone `plugins/`→`architecture/plugins/` (all `git mv`, history preserved); a new Architecture section with five component landings (Plugins · Customization model · Build & distribution · Host adapters · Harness interface) that link out to Reference rather than duplicating it; root + per-folder sidebars reordered to the frame; Home brought into frame order.
- **`check-wiki`** — `_FOLDER_MODE` reshaped to the new intent-folders (every page under `architecture/` is index-mode, including nested component-detail pages). A cross-design `docs-adr` basename collision (GitHub Wiki resolves links by flat basename) was resolved by namespacing the colliding part file.

### Internal

- **Four-part dogfood pipeline** (parts 1–4 of the wiki-section-taxonomy design): static frame → architecture manifest → nested render + visibility gate → crickets dogfood. Generator surfaces (1–3) are unit-tested; part 4's proof is the e2e crickets no-op plus the structural sidebar-equals-generator battery check.
- Generator/scaffolder changes land in `src/wiki-maintenance/scripts/{wiki_init.py,check-wiki.py}` and regenerate byte-identically into both host plugins (`generate.py check` drift-gate green); plugins stay `0.1.0` per the repo-level versioning model.

## [v3.2.0] — 2026-06-10 — The wiki-maintenance plugin + the wiki overhaul

**MINOR — one breaking rename (the `wiki` stub → `wiki-maintenance`), with migration.** Bucket ④'s second critical plugin: a wiki maintainer that authors and repairs pages against a prescriptive template library in the operator's voice — and **gets closer to that voice every time it's used**, via an operator-in-the-loop learning loop. The plugin shipped across five parts and was validated the honest way: its own dogfood finale rewrote this repo's entire wiki (two waves, ~40 pages), with every lesson the operator taught captured into the voice overlay and the first proven lesson **promoted into the committed base**. Architecture + rationale: the [Wiki-Maintenance design](https://github.com/alexherrero/crickets/wiki/wiki-maintenance-design) (`launched`) + the new [Wiki](https://github.com/alexherrero/crickets/wiki/wiki-design) and [Continuous Integration](https://github.com/alexherrero/crickets/wiki/continuous-integration) designs. No paired agentm release — the docs portion of the V5 ⑤ slim is unblocked but not performed.

### Added

- **The `wiki-maintenance` plugin, complete** (8 primitives): the `diataxis-author` authoring/learning engine + `wiki-author` dispatch skill; the `documenter` write-executor wired to the developer-workflows phase boundaries via a `documentation` capability probe; the **wiki-watcher (W1)** — `wiki-watch` skill + command, one idempotent cooldown-gated cycle, PR-default; the `diataxis-evaluator` + `style-scope-evaluator` read-only agents; `recent-wiki-changes`.
- **The style layer**: a committed base style guide ⊕ learned voice overlays (global / per-project / per-repo, on-demand), **edit-driven lesson capture** from operator diffs, and the operator-gated **`/diataxis promote`** that graduates a proven overlay lesson into the committed base (preview-first, `src/`-only, never auto-commits). The first real promotion shipped in this release: the llm-tell-vocabulary lesson (+5 machine-checkable banned terms).
- **The Plugins wiki section** — a per-plugin page for all six plugins (plugin-home shape: install · what it ships · how it composes · why it works).
- **New references**: [CI gates](https://github.com/alexherrero/crickets/wiki/CI-Gates) · [Troubleshooting](https://github.com/alexherrero/crickets/wiki/Troubleshooting) (symptom-first) · [Repo layout](https://github.com/alexherrero/crickets/wiki/Repo-Layout) · the [Add-A-Plugin](https://github.com/alexherrero/crickets/wiki/Add-A-Plugin) how-to.
- **Two codified designs**: [Continuous Integration](https://github.com/alexherrero/crickets/wiki/continuous-integration) + [Wiki](https://github.com/alexherrero/crickets/wiki/wiki-design) (both `draft`, operator-review lifecycle).

### Changed

- **BREAKING (migration: reinstall):** the `wiki` stub group is renamed **`wiki-maintenance`** and its composition flips to `standalone: true` + `enhances: developer-workflows` (capability-targeted). Operators with the old `wiki` plugin install `wiki-maintenance` from the updated marketplace.
- **The wiki's information architecture** ([ADR 0018](https://github.com/alexherrero/crickets/wiki/0018-per-folder-sidebars)): intent-grouped folders with per-folder sidebars (collapse/expand nav on GitHub's nearest-sidebar rendering), section landing pages, and a **case-insensitive basename guard** (two silently-shipped page collisions found + fixed; user-facing pages own clean names, design pages take `-design`).
- **Every user-facing page rewritten** for the v3 model and the house voice; the Agent-M memory-architecture design docs relocated to the agentm wiki; the README rebuilt capabilities-first (five sections); stale v2.x how-tos (Add-A-Skill, Purpose-And-Scope, …) rewritten or retired.
- The base style guide gains the promoted banned-terms class (`first-class`, `seamless`, `robust`, `leverage`, `comprehensive`).

### Internal

- **CI hardening (from the new CI design's review):** `test_ci_consistency.py` mechanically enforces the battery↔workflow both-places rule + the aggregate's filename coupling; all third-party actions **SHA-pinned**; the **toolchain gates extended to all three OSes** (`PYTHONUTF8` pinned on Windows) — and Windows' first `validate` run immediately caught a real bug: `Path.write_text()` newline translation made the generator non-byte-deterministic, fixed structurally with byte writes (`write_utf8`, all 11 emit sites).
- `check-no-pii.sh` gains a separate **line-level allowlist** (scoped to SHA-pinned `uses:` lines) so context patterns can't mask real findings.
- `check-wiki.py` grows per-folder mode defaults, the `index` landing mode, case-insensitive rule-g, and rule-l README governance; `wiki-sync.yml` ships per-folder sidebars with a case-insensitive dupe-check.
- Twelve design-doc authoring conventions codified into the `/design` template + skill (plain titles, 3–4-sentence objectives, platform-first infrastructure charts, omit-N/A sections, one history row per day, …).

## [v3.1.0] — 2026-06-04 — The developer-plugin suite + `enhances:` soft composition

**MINOR — one breaking removal (the transitional `developer` seed), with migration.** v3.0 stood up the generator and a single seed `developer` plugin; this wave (bucket ④, the first build step of the V5 "unbundling") extracts the operator's opinionated developer process into a **suite of composable native plugins**. Where v3.0 modelled only *hard* dependencies (`requires:` / `standalone:`), v3.1 adds **soft composition** — a new `enhances:` manifest field so a plugin can *augment* another when both are installed while staying fully usable alone. The monolithic `developer` seed splits into three standalone plugins that compose through `enhances:`, and a deterministic capability probe makes the composition engage at runtime. Architecture + rationale: the [Developer Plugin Suite design](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/developer-plugin-suite.md) (`launched`) + [ADR 0017](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0017-enhances-soft-composition.md). Dogfood-proven on Claude Code + Antigravity across `agentm` / `crickets` / `sherwood`.

### Added

- **`developer-workflows`** — the phase-gated loop as a standalone plugin: the six phase commands `/setup` `/plan` `/work` `/review` `/release` `/bugfix` (self-contained — the agentm-kernel plumbing is stripped to graceful-skip per the memory↔process seam) + the `explorer` and `evaluator` sub-agents + the `harness-context` SessionStart hook (Claude-only). Declares `capabilities: [setup, plan, work, review, release, bugfix]`.
- **`developer-safety`** — the universal control layer (usable in any session): the `kill-switch` / `steer` / `commit-on-stop` hooks + the `commit-no-coauthor` / `worktrees-never-auto` conventions; `enhances: [developer-workflows]`.
- **`code-review`** — standalone adversarial review of any diff/PR: the `adversarial-reviewer` + cross-model `adversarial-reviewer-cross` agents + the `evidence-tracker` hook + a new **`/code-review <diff|PR>`** command; `enhances: [{group: developer-workflows, capability: review}]`.
- **`enhances:` + `capabilities:`** soft-composition manifest fields (orthogonal to `requires:`/`standalone:`), lint-validated and carried into both hosts' marketplaces; `bootstrap.sh` suggests installing a declared enhancer.
- **Runtime composition** — a deterministic local capability probe (`capability_probe.py`) wires the thin `/review` to dispatch the adversarial reviewers when `code-review` is installed, else gates-only (the interim fallback for the agentm V5-8 capability-discovery API).
- **Generator capabilities** — discovery of `command` and `snippet` primitives, and group-level `scripts/` verbatim asset-bundling (e.g. `cross-review.sh`).

### Changed

- **Breaking (only for `developer` adopters): the `#40 developer` seed plugin is retired.** Its contents moved into the new plugins (the `evaluator` agent → `developer-workflows`; the control hooks → `developer-safety`). `github-ci` and `wiki` now `requires: [developer-workflows]`. The recommended set is now **six** plugins: `developer-workflows`, `developer-safety`, `code-review`, `github-ci`, `pii`, `wiki`.
- `capabilities`/`enhances` are emitted to the **marketplace entry only** on both hosts (Claude's `plugin.json` rejects unrecognized keys); only `requires`→`dependencies` lands in `plugin.json`.

### Migration

If you installed the v3.0 `developer` plugin, migrate to the suite:

```bash
claude plugin marketplace update crickets
claude plugin install developer-workflows@crickets --scope user
claude plugin install developer-safety@crickets --scope user
claude plugin install code-review@crickets --scope user
claude plugin uninstall developer@crickets
```

(`github-ci` / `pii` / `wiki` are unchanged; after installing `developer-workflows` their dependency resolves.) Antigravity: `agy plugin install <plugin>@crickets` for the three new plugins.

### Internal

- Host limitations carried + documented (not worked around): Antigravity plugin hooks are observe/side-effect-only (`kill-switch`/`steer`/`evidence-tracker` are Claude-only-effective; `commit-on-stop` works on both); Claude drops `snippet` instruction files (conventions reach Antigravity `rules/` + the operator-global config).
- agentm's baked-in workflow/agent/hook copies are **untouched** (parallel-run) — removing the duplicates is the V5 ⑤ slim, gated on this wave's dogfood proof.
- Two dogfood/CI-caught fixes: the `plugin.json` unrecognized-keys rejection (above); a `__pycache__` leak into bundled `scripts/` assets (the asset copy now excludes it).

### Cross-references

- [Developer Plugin Suite design](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/developer-plugin-suite.md) (`launched`) + its six part files.
- [ADR 0017](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0017-enhances-soft-composition.md) — `enhances:` soft composition + the three-way split + the local-probe→agentm-V5-8 hand-off.
- agentm `ROADMAP-AgentMemoryV5.md` — **V5-8** (the host capability-discovery API that retires the local probe) + the **⑤ V5 slim** (the dev-loop portion is unblocked by this wave; bucket ④'s Wiki/docs + project-management plugins still precede the full V5 split).

## [v3.0.0] — 2026-06-02 — Native host plugins from a single source of truth

**MAJOR — breaking.** Crickets stops shipping a bespoke installer. For two years the toolkit dispatched customizations into host paths with a custom `install.sh` that parsed per-primitive YAML and copied files, and it kept its `lib/install/` layer byte-identical with `agentm` via `sync-lib.sh` + a `check-lib-parity` gate. Both target hosts have since shipped native plugin systems that already do dispatch, dependency resolution, and distribution. v3.0 (#40) retires the dispatcher entirely: every customization is authored once under `src/<group>/`, and a deterministic generator emits **committed native plugins** — a Claude Code plugin *and* an Antigravity plugin per functional group — plus each host's marketplace. Installation moves onto the hosts' own machinery in three modes (one-liner / marketplace / manual). This also **decouples `agentm` and `crickets`**: the shared `lib/install/` byte-sync is gone, closing the re-audit [ADR 0006](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0006-gemini-cli-host-removal.md) anticipated — the two repos now release independently. Proven by dogfooding the generated plugins on Claude Code + Antigravity across `agentm` / `crickets` / `sherwood`. Architecture + rationale: the [native-plugins HLD](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/crickets-v3-native-plugins.md) (`launched`) + ADRs [0013](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0013-bundles-native-plugins.md) / [0014](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0014-install-decoupling.md) / [0015](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0015-partial-revision-36.md).

### Added

- **Source-of-truth tree (`src/<group>/`)** — folder-per-group layout; each group carries a `group.yaml` (`name` / `description` / `category` / `requires` / `standalone`) and its primitive folders (`skills/`, `agents/`, `hooks/`, …). Four groups, seven primitives: **developer** (evaluator agent + kill-switch / steer / commit-on-stop hooks), **github-ci** (dependabot-fixer), **pii** (pii-scrubber), **wiki** (diataxis-evaluator).
- **The generator (`scripts/generate.py`)** — deterministic, stdlib-only `src/ → dist/`. Per-host emitters (`emit_claude.py`, `emit_antigravity.py`) write committed native plugins under `dist/<host>/plugins/<group>/` + each host's marketplace. `generate.py check` is a CI drift gate that fails if committed `dist/` diverges from a fresh build (replaces `check-lib-parity.sh`). `lint_src.py` validates the `src/` tree.
- **Three install modes** — (1) one-line `bootstrap.sh` (`curl … | bash`, detects hosts, installs the generator-emitted default set); (2) marketplace, including the one-word `claude plugin marketplace add alexherrero/crickets` from GitHub, backed by a **repo-root marketplace pointer** that the `check` gate covers so it can't drift; (3) manual `claude --plugin-dir` / `agy plugin install <path>`.
- **Docs** — ADRs 0013 (bundles = native plugins) / 0014 (#40 install-decoupling) / 0015 (#36 partial-revision); how-tos [Install crickets plugins](https://github.com/alexherrero/crickets/wiki/Install-Into-Project) + [Develop a crickets plugin locally](https://github.com/alexherrero/crickets/wiki/Develop-A-Plugin-Locally).

### Changed

- **Hooks resolve the workspace from the host's hook-input contract, not cwd.** Claude Code runs hooks from the project root; Antigravity runs them from the plugin dir and passes the workspace on stdin as `workspacePaths[]`. The developer hooks (`kill-switch` / `steer` / `commit-on-stop`) now read that contract (stdin JSON via `python3`, falling back to `$CLAUDE_PROJECT_DIR` / cwd) so they operate on the real workspace on both hosts. Regression-tested; fixed mid-release (`5c307a6`).
- **Antigravity composition is thin-separate** (confirmed at dogfood — `agy` 1.0.2 exposes no native cross-plugin `dependencies`): Claude plugins carry native `dependencies`; AG plugins carry only their own primitives with `requires` documented in the marketplace.

### Removed

- **`install.sh` / `install.ps1`** (the per-host dispatch installer) and its smoke/integrity tests.
- **`lib/install/`** and the `agentm`↔`crickets` byte-sync — `check-lib-parity.sh` + the CI `lib-parity` job + the `install-smoke` CI job. Parity is now `generate.py check`.
- **`validate-manifests.py`** (vestigial after the dir migration; `lint_src.py` validates `src/`).
- **The old top-level `skills/` / `agents/` / `hooks/` / `commands/` dirs** — migrated into `src/<group>/`.

### Known limitations

- **Antigravity plugin hooks are observe/side-effect-only** in this host build (`agy` 1.0.2 ignores a hook's exit code *and* never reads its stdout). So `kill-switch` / `steer` fire but cannot veto/inject on Antigravity — they are Claude-Code-only-effective there; `commit-on-stop` (a side-effect hook) works on both. Shipped + documented ([ADR 0013](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0013-bundles-native-plugins.md), [Compatibility](https://github.com/alexherrero/crickets/wiki/Compatibility)). Re-audit if Antigravity ships hook-veto support.

### Migration

- **From a v2.x `install.sh` install →** install the native plugins (`bash ~/Antigravity/crickets/bootstrap.sh`, or `claude plugin marketplace add alexherrero/crickets` + `claude plugin install <group>@crickets`; `agy plugin install <path>` on Antigravity), then remove any old `~/.claude/{skills,agents,hooks}` symlinks that pointed into the crickets clone. The pre-push PII hook is no longer installed by an installer — copy it in (`cp templates/hooks/pre-push .git/hooks/ && chmod +x .git/hooks/pre-push`).

### Deferred (bucket ④, per ADR 0015)

- The #36 skill relocations (`design` / `diataxis-author` / `ship-release`), the full Developer-base composition, and the new bundles (Testing / Releasing / knowledge). #40 proves the architecture on the existing primitives; the catalog build is the next bucket.

### Cross-references

- **`agentm` decoupled independently** (no paired release required — that's the point of this one): the auto-clone+bootstrap block removed from agentm's installer + `sync-lib.sh` patched local-only ([`9dc4189`](https://github.com/alexherrero/agentm/commit/9dc4189)); docs pointed at native install ([`21ab3ea`](https://github.com/alexherrero/agentm/commit/21ab3ea)). agentm keeps its own `lib/install/` and releases on its own cadence.
- A cwd-portability hook bug found during the both-hosts dogfood was fixed via the full bugfix pipeline (`5c307a6`, two adversarial review passes).

## [v2.2.0] — 2026-05-30 — commit-on-stop: non-disruptive snapshot model

**MINOR.** Behavior change (not a bug fix) to the `commit-on-stop` Stop hook: it no longer mutates the working tree or switches branches to record a safety commit. The v0.7.0 design stashed the dirty tree, created an `auto-save/<ts>` **branch**, checked out to it, committed, then checked back — which parked in-flight edits off the current branch on every Stop (multi-turn agents saw it as "my edits got reverted") and switched the branch for the *whole* working tree, making it unsafe the instant two agents — or an orchestrator and its sub-agents — share one tree. It could also abort mid-checkout when two Stop events collided in the same second. The rewrite records a **snapshot** instead: it builds a tree from the full dirty state (tracked + untracked, `.gitignore` honored) in a temporary index, `commit-tree`s it parented on HEAD, and publishes to the hidden side ref `refs/auto-save/<iso-ts>` via `update-ref` — never touching HEAD, the current branch, the index, or the working tree. Snapshots are concurrency-safe (independent Stop events write independent refs, even in a shared tree), stay out of `git branch`, auto-prune to the most recent 10, and recover via `git checkout refs/auto-save/<ts> -- .`. The fix is already live on source-mode installs (the hook is symlinked from this clone), so this release is distribution + release hygiene rather than an urgent functional change.

### Changed

- **`commit-on-stop` hook rewritten to a non-disruptive snapshot model** (manifest `0.1.0 → 0.2.0`; `commit-on-stop.sh`, `commit-on-stop.ps1`, `hook.md`). Drops the stash → branch → checkout → commit → checkout-back flow for a temporary-index + `commit-tree` + `update-ref` flow that writes a snapshot to `refs/auto-save/<ts>` and leaves HEAD, the current branch, the real index, and the working tree byte-identical. Fixes three problems with the old design at once: **working-tree mutation** (in-flight edits now survive across turns — no park-and-clean surprise), **branch switching** (a ref write can't yank the tree out from under a concurrent agent), and **same-second collision** (independent refs instead of a branch-name race that aborted the hook). Also removes a possible gpg-signing hang — `commit-tree` ignores `commit.gpgsign`, unlike `commit`. Verified in a temp repo: tree byte-identical after the hook, snapshot captures tracked+untracked while honoring `.gitignore`, clean-tree no-op, prune-to-10.

- **ADR 0003 amended** ([`0003-base-operator-hooks.md`](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0003-base-operator-hooks.md)) — decision §3 (commit-on-stop safety-branch strategy) is now superseded by a dated **branch → snapshot redesign** amendment carrying the three-problem rationale, the multi-agent-safety motivation, "why not the alternative" for each call (side refs vs branches, temp-index vs stash, `commit-tree` vs `commit`), and re-audit triggers. The original v0.7.0 decision is preserved as rationale-of-record. This also resolves the original ADR's open "safety-branch sprawl / auto-cleanup is a future improvement" question (now auto-pruned to 10).

### Migration

- **Old installs keep their `auto-save/*` branches.** Sessions that ran the v0.1.0 hook left real branches under `refs/heads/auto-save/`; they are not migrated automatically. Delete them with `git branch | grep auto-save/ | xargs git branch -D`. New snapshots live under the hidden `refs/auto-save/` namespace and never appear in `git branch`. The hook.md carries the same migration note.

### Cross-references

- Local source commit [`eb86e90`](https://github.com/alexherrero/crickets/commit/eb86e90) (`feat(commit-on-stop): non-disruptive snapshot model for multi-agent safety`).
- The paired `agentm`-local cleanup deletes the 4 stale `auto-save/*` **branches** that the old hook design left in that repo — purely local housekeeping, no `agentm` release.

## [v2.1.2] — 2026-05-29 — gitignore `.harness/` ephemeral state

**PATCH.** Single-line `.gitignore` fix surfaced during a `/doctor` dogfood audit. The `memory-recall-session-start` hook writes a `.harness/session-id-<uuid>.start` marker on every session boot, and that marker carries a personal transcript path (`/Users/<name>/.claude/projects/…`). agentm already gitignores `.harness/`; crickets didn't — so in this **public** repo the marker showed up as untracked and was sweepable into `git add -A`. Mirrors agentm's `.gitignore`; the pre-push PII hook stays the enforcing backstop. No code changes.

### Fixed

- **`.gitignore` now excludes `.harness/`** — closes the one path by which a SessionStart hook could leak a personal home path into the public repo. Matches the agentm `.gitignore` entry.

### Cross-references

- [agentm v4.7.0](https://github.com/alexherrero/agentm/releases/tag/v4.7.0) — companion release from the same `/doctor` audit; among other installer hardening it stops symlinking the loose `harness/skills/*.md` specs that surfaced the cruft alongside this marker.
- **lib-parity follow-up** — agentm v4.7.0's `install_symlinks.py` loose-`.md` fix is not yet mirrored into crickets's byte-identical `lib/install/`; a `sync-lib.sh` pass is the separate follow-up (no functional impact on crickets-as-toolkit, which installs *from* agentm).

## [v2.1.1] — 2026-05-29 — Catch-up + wiki hygiene + CI gate

**PATCH.** Cross-repo lib-parity catch-up (5 `sync-lib.sh` passes since v2.1.0 carrying agentm's installer evolution into crickets, including the Windows-symlink normalization fix surfaced during dev-machine-setup dogfood), CI hygiene (`check-wiki --strict` gate now runs in crickets's `validate` job, mirroring agentm; gitleaks shallow-checkout fragility on multi-commit pushes fixed), wiki cleanup (5 stub how-tos for skills that moved to AgentM in v2.0.0 deleted with inbound refs cleaned), and multi-subsection HLD updates tracking agentm's V4.5 → V4.7 arc. No public-API changes — entirely catch-up work bringing crickets to parity with the agentm-side primitive evolution that's been landing since v2.1.0.

### Added

- **`check-wiki --strict` CI gate** — new `Lint wiki (Diátaxis)` step in `.github/workflows/tests-linux.yml`'s `validate` job, mirroring agentm's pattern. Linux-only (the lint is deterministic; no per-OS variance). Closes the pre-existing crickets-side gap that let 23 structural errors accumulate in the wiki unnoticed before this gate landed.

- **`install_migrate` primitive** (via `sync-lib.sh` from agentm V4 #30 plan 3 tasks 2+3) — `lib/install/python/install_migrate.py` now ships byte-identical between agentm + crickets; covers the install-mode migration recipe operators run when promoting a release-mode install to source-mode (or vice-versa).

- **Orphan-symlink reaping** in `install_symlinks.symlink_customizations()` (via sync from agentm `8c5af42`) — when a skill / agent / command / hook is deleted upstream from a source clone, the prior install's dangling symlink under `<install-prefix>/` is now reaped on the next run. The result dict gains a `reaped: []` key alongside the existing `created` / `repointed` / `skipped` / `conflicts`. Operator-placed real files and external symlinks left untouched (DC-8 preserved).

### Changed

- **5 wiki stub how-tos removed** (`wiki/how-to/Add-A-Plugin.md`, `Use-Diataxis-Author.md`, `Use-The-Design-Skill.md`, `Use-The-Evidence-Tracker-Hook.md`, `Use-The-Memory-Skill.md`). Each was a "moved-to-Agent-M" pointer note for a skill / hook / authoring flow that relocated to AgentM in v2.0.0 (V4 #36 reorg). The pages were genuinely explanation-mode content — move rationale + cross-refs, not step-by-step recipes — so adding placeholder Steps would have either duplicated AgentM's docs (drift risk) or been degenerate. Deletion + inbound-reference cleanup (~23 refs across 11 files) was the right shape; ADR/HLD narrative references replaced with AgentM wiki URLs so cross-references still resolve to canonical operational docs.

- **`Home.md` + `_Sidebar.md` nav** — added `device-wide-architecture` to the Explanation sections. `Home.md`'s How-to section gained a generic "moved to AgentM" pointer block covering plugin authoring + the 3 skills + the hook, replacing per-page redirect entries.

- **HLD subsections published**: V4.5 (`agentm v4.4.0` wiki I/O foundation), V4.6 (`agentm v4.5.0` migration tooling), V4.7 (`agentm v4.6.0` documenter vault-context resolution). Each subsection tracks a paired-pair release arc that materially extended the device-wide-architecture model.

- **`install_state.py` schema v2** + filename rename (via sync from agentm) + persisted `--fragments-file` CLI flag for hook-fragment-tracking install state.

- **Windows-path normalization** in `_reap_orphan_symlinks` (via sync from agentm) — the orphan-reap path-comparison logic now handles `\\?\` extended-path prefix asymmetry, Windows case-insensitivity, and separator mixing via a new `_normalize_path_str` helper. Closes a silent failure where dead symlinks were never reaped on Windows even though the symlink-creation side worked correctly.

### Internal

- **`gitleaks` shallow-checkout fragility fixed** in `tests-linux.yml`'s `pii-guardrails` job — `actions/checkout@v4`'s default `fetch-depth: 1` couldn't resolve the parent commit needed for gitleaks's `git log <parent>^..<HEAD>` range scan; multi-commit pushes failed deterministically. Job now uses `fetch-depth: 0`. Other jobs keep their fast shallow clones.

- **Cross-repo lib parity** — `lib/install/python/install_symlinks.py` + `install_state.py` + `install_migrate.py` synced byte-identically with agentm (5 `sync-lib.sh` passes this release cycle); `lib/install/.checksums.txt` regenerated on each pass.

### Cross-references

- Paired with agentm v4.4 → v4.6.x (multiple agentm releases since crickets v2.1.0; sync-lib.sh passes track each).
- Wiki cleanup driven by plan `<vault>/projects/crickets/_harness/PLAN.md` ("crickets wiki cleanup — close the check-wiki gap"), planned 2026-05-28, executed + closed 2026-05-29.
- [HLD V4.5/V4.6/V4.7 subsections](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/agent-memory-evolution.md#v4-release-milestones).

## [v2.1.0] — 2026-05-27 — Global install + `--scope user` (paired with agentm v4.3.0)

**MINOR.** ROADMAP-V4 item #30 (plan 1 of 3). Paired pair #12 with [agentm v4.3.0](https://github.com/alexherrero/agentm/releases/tag/v4.3.0). Toolkit-first ordering per `[[paired-pair-toolkit-first-ordering]]`. The first install-model overhaul: `--scope user` flag added to `install.sh` (pwsh dispatch deferred). When `--scope user` is passed, customizations install into `~/.claude/` once, drawn by every operator-repo on the device — no more per-project `<project>/.claude/{skills,hooks,agents,commands}/` footprint. Default scope stays `--scope project` for v2.1.0 backward compat; flips to `--scope user` in a future release once real-use validates. The locked operator insight from 2026-05-24: "the only thing repos need is to be aware of them and how to interact/write/read plans from them" — anything else lives globally. See [HLD § V4.4 release milestones](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/agent-memory-evolution.md#v4-release-milestones) + [device-wide-architecture v0.4](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/device-wide-architecture.md#lifecycle) for the architectural arc.

### Added

- **`lib/install/python/` subdir** — 3 new cross-repo Python helpers byte-identical between agentm + crickets (sync via `scripts/sync-lib.sh`; parity enforced via `lib/install/.checksums.txt`):
  - `install_state.py` — probe canonical source-clone paths; persist `{mode, source_clones, installed_at, harness_version, installer_source}` to `<install-prefix>/.agentm-install-state.json`. CLI: `detect`/`persist`/`read`.
  - `install_symlinks.py` — source-mode primitive. Symlinks the customizations subset per locked DC-7 (skill dirs + agent .md + command .md + hook bundles). Cross-platform: `os.symlink` with Windows junction fallback (`cmd /c mklink /J`). Idempotent + `--force` for conflict replacement.
  - `install_copy.py` — release-mode primitive. SHA256-aware copy with conservative divergence detection — never silently overwrites operator-edited content.

- **`install.sh` `--scope user` dispatch** — install prefix = `$AGENTM_INSTALL_PREFIX` or `$HOME/.claude`; probes mode; source mode → symlinks; release mode → copies from crickets's own source tree; persists install-state with `installer_source` recorded. Pwsh `-Scope` parameter dispatch deferred to follow-up.

- **`lib/install/CONTRACT.md`** updated with `python/` subdir entries.

### Changed

- **`install.sh` + `install.ps1`** invoke `lib/install/python/install_state.py persist` at end-of-install. Silent best-effort.

- **`scripts/check-no-pii.sh`** SELF_SKIP_PATHS includes `lib/install/.checksums.txt` (generated SHA256 file; hex substrings false-positive on phone-us regex).

- **Wiki sweep — dev-setup mentions** — 5 wiki design + ADR files rephrased to remove explicit `dev-setup` references from new-user-facing surfaces. ADR 0012 (the policy doc itself) preserved per FOLLOWUPS exemption.

### Internal

- **Cross-repo lib parity** — `sync-lib.sh` now propagates `lib/install/python/` byte-identically; `check-lib-parity.sh` verifies 6 files (was 3): bash + pwsh primitives + 3 new Python helpers + CONTRACT.md.

- **Mid-build dogfood findings from paired agentm plan #22 task 11**: install_symlinks bundle-walk gap (agentm harness/skills + harness/hooks missing); Windows path-handling fixes (POSIX-normalize + samefile compare); bash-only tests Windows-skipped.

### Backward-compat

- **Default scope = `project`** for v2.1.0. Existing per-project install unchanged; the default flip is queued for a future release once real-use confirms the new path.

### Cross-references

- Paired with [agentm v4.3.0](https://github.com/alexherrero/agentm/releases/tag/v4.3.0) (toolkit-first ordering).
- [HLD V4.4 subsection](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/agent-memory-evolution.md#v4-release-milestones).
- [device-wide-architecture v0.4](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/device-wide-architecture.md#lifecycle).
- ADR 0012 § 6 (dev-setup invisibility policy — preserved).
- FOLLOWUPS 2026-05-27 (auto-stay-in-sync default-on; no `--dev` flag).

### Deferred

- Full `--scope user` default flip — future release.
- `install.ps1` `-Scope user` dispatch in crickets — minimal scaffold only.
- Settings.json hook-registration migration to user-scope — per-repo `.harness/hooks/` references intact so safe to defer.
- Pwsh launcher + hook test coverage.
- Bundle-walk unit test fixture (mapping gap surfaced only at real-vault smoke).

## [v2.0.0] — 2026-05-27 — V4 #36 reorg: catalog narrowed to base primitives

**MAJOR — BREAKING.** V4 #36 reorganization. Compound skills (`memory`, `design`, `diataxis-author`, `ship-release`), memory hooks (`memory-recall-session-start`, `memory-recall-prompt-submit`, `memory-reflect-stop`, `memory-reflect-idle`), the `evidence-tracker` hook, the `memory-idea-researcher` sub-agent, the `plugins/` tree (including `example-plugin` and the `install-plugin.sh` user-global plugin installer), and the `bundles/` namespace (including `quality-gates` + `example-bundle`) **all moved to [AgentM](https://github.com/alexherrero/agentm) v4.0.0**. Crickets v2.0.0 is base primitives only — the toolkit-cricket split now mirrors the design call locked in ADR 0012 (device-wide-by-default): Crickets owns universal primitives any project can use; AgentM owns the agentic memory + compound flows + plugins that make the harness a full agentic learning environment. Paired with **agentm v4.0.0** — see the [AgentM v4.0.0 release notes](https://github.com/alexherrero/agentm/releases/tag/v4.0.0) for the full V4 device-wide context.

### Added

- **`wiki/how-to/Quality-Gates-Recipe.md`** — operator-facing recipe documenting which primitives form the quality-gates set (`evaluator` + `kill-switch` + `steer` + `commit-on-stop` + `evidence-tracker`, the last sourced from AgentM post-reorg). `bash install.sh <target>` default install gives all of Crickets's contribution to that set.

### Changed [BREAKING]

- **Catalog narrowed to base primitives.** Public surface shrinks from 6 skills / 1 sub-agent / 4 hooks / 2 bundles (v1.x) to **2 skills + 3 sub-agents + 3 hooks** (v2.0.0):
  - **Skills (2):** `pii-scrubber`, `dependabot-fixer`.
  - **Sub-agents (3):** `evaluator`, `adapt-evaluator`, `diataxis-evaluator`.
  - **Hooks (3):** `kill-switch`, `steer`, `commit-on-stop`.
- **`kind: bundle` + `kind: plugin` reserved-future.** Both kinds remain in the manifest enum (manifest schema unchanged from v1.2.0; still 13 kinds total) but no bundles or plugins ship in v2.0.0. The `quality-gates` bundle pattern moved to a docs-only how-to recipe per design call Q of plan #19. The `--bundle <name>` installer flag still parses but no-ops when no bundles are present.
- **`install.sh` + `install.ps1` python-deps section slimmed.** `requirements.txt` is now `pyyaml` only. `sqlite-vec` + `sentence-transformers` (with their transitive `torch`/`transformers`/`tokenizers` chain — the ~1.3GB BGE-large download nag in the v1.x install log) moved to AgentM's `requirements.txt` since they were memory-skill deps.
- **`install.sh` + `install.ps1` `index_personal_skills` removed.** The personal-skills auto-indexer's script (`skills/memory/scripts/index_skills.py`) moved with the memory skill to AgentM. AgentM's installer owns this step post-reorg. The `--no-skill-index` / `-NoSkillIndex` flag is preserved as a backward-compat no-op so existing CI invocations don't break.
- **Smoke install tests rewritten.** `scripts/smoke-install-bash.sh` + `scripts/smoke-install-pwsh.ps1` were ~95% memory-skill functional tests (`/memory save`, `/memory evolve`, recall engine, embedding queue, reflection mining, ideas surfacing, permeable boundary, Diátaxis classify/author/check/repair/migrate, etc.) — all of which moved to AgentM with the skill. New shape covers only what Crickets still ships; expected-files arrays, idempotent re-run, `--update` wipe + recreate, `--no-pre-push-hook`, `--no-legacy-cleanup`, kill-switch sentinel end-to-end, validate-manifests gemini-cli rejection, and post-install integrity all preserved.

### Internal

- **`bundles/` namespace removed.** `bundles/quality-gates/` + `bundles/example-bundle/` both deleted. The `install_bundles` function in both installer scripts is retained (no-ops over an empty `bundles/*` glob); kept for forward-compat if the catalog ever grows enough to warrant bundles again.
- **`plugins/` namespace + `scripts/install-plugin.sh` moved to AgentM** (now at `agentm/harness/plugins/` + `agentm/scripts/install-plugin.sh`). The Crickets-side plugin documentation cross-links to AgentM's location.
- **ADR 0010 (quality-gates-bundle) deleted.** Per design call Q of plan #19, no supersession marker — the decision was project-internal and the recipe replaces it. ADR audit confirmed no other ADRs reference 0010 inbound.
- **HLD V4.2 subsections added** to both `wiki/explanation/designs/agent-memory-evolution.md` (Architecture section) and `wiki/explanation/designs/device-wide-architecture.md` (Lifecycle section). The V4.x evolution chain so far: V4.1 was crickets v1.2.0 (Antigravity 2.0 host support); V4.2 is this reorg; V4.3+ will be AgentM's continuing state migration + auto-detect work.

### Migration

**For v1.x users with compound skills installed (`memory`, `design`, `diataxis-author`, `ship-release`) or memory hooks running:**

The compound surface moved to AgentM. The simplest upgrade path:

1. Install AgentM (if you don't already have it):
   ```bash
   git clone https://github.com/alexherrero/agentm.git ~/Antigravity/agentm
   bash ~/Antigravity/agentm/install.sh <target-project>
   ```
2. Re-install Crickets at v2.0.0:
   ```bash
   cd ~/Antigravity/crickets && git pull && git checkout v2.0.0
   bash install.sh --update <target-project>
   ```

AgentM's installer dispatches the compound skills + memory hooks to your target's `.claude/skills/`, `.claude/hooks/`, and `.agents/skills/` paths — the same destinations Crickets v1.x used. Your vault content (`<vault>/personal-private/`, `<vault>/_meta/embedding-queue.jsonl`, the vec-index database) is untouched; the skill scripts that read/write it just live at a different on-disk source path now. Re-running the SessionStart hook on first invocation under v4.0.0 re-anchors the recall loop without any vault-side migration.

**For v1.x users with `--bundle quality-gates`:** the bundle is gone but the recipe lives on. See [Quality-Gates-Recipe.md](https://github.com/alexherrero/crickets/blob/main/wiki/how-to/Quality-Gates-Recipe.md). Default `bash install.sh <target>` installs Crickets's contribution to the set (evaluator + kill-switch + steer + commit-on-stop); pair with `bash agentm/install.sh <target>` to add the evidence-tracker hook that completes the set.

### Cross-references

- **Paired sibling release:** [AgentM v4.0.0](https://github.com/alexherrero/agentm/releases/tag/v4.0.0) — the "device-wide era" opens.
- **HLD updates:** `agent-memory-evolution.md` (Architecture § V4.2), `device-wide-architecture.md` (Lifecycle § V4.2).
- **ADRs referenced:** ADR 0012 (device-wide-by-default — locked the decision; this release implements it on the Crickets side).
- **Plan:** `agentm` `.harness/PLAN.md` plan #19 — coordinated paired release pair #11.

---

## [v1.2.0] — 2026-05-25 — Antigravity 2.0 + Antigravity CLI (agy) host support + `kind: plugin`

Minor — **Antigravity 2.0 + Antigravity CLI host support**. Google launched Antigravity 2.0 (desktop) + Antigravity CLI (`agy`, Go-built) on 2026-05-19 at I/O. Antigravity CLI replaces Gemini CLI (which we removed in v0.9.0); consumer Gemini CLI sunsets 2026-06-18. Paired with `agentm` v3.2.0 (harness-side doctor probes for new primitives) — see [agentm v3.2.0 release notes](https://github.com/alexherrero/agentm/releases/tag/v3.2.0).

The new CLI and 2.0 desktop **share the same agent harness** — single `antigravity` slug in crickets manifests, but the dispatch path and primitive surface have evolved.

### Added

- **New `kind: plugin` customization type** — Antigravity-2.0-style bundle (JSON `plugin.json` manifest at root + 1-N nested `SKILL.md` skills). Adds the 13th customization kind to the toolkit catalog.
- **Reference plugin** at `plugins/example-plugin/` showing the manifest format + nested skill layout.
- **New `scripts/install-plugin.sh`** — installs crickets plugins to Antigravity's user-global plugins directory (`~/.gemini/config/plugins/<name>/`). Generates `plugin.json` from the toolkit-side YAML frontmatter at install time. Modes: install (default), `--uninstall <name>`, `--list`.
- **New wiki how-to**: `Add-A-Plugin.md` — full plugin authoring walkthrough.
- **New ADR 0011** — Antigravity 2.0 + Antigravity CLI host support (the umbrella decision record).
- **Compatibility.md "Known gaps" section** — documents the 3 Antigravity 2.0 surfaces (hooks / scheduled-tasks / multi-agent orchestration) that have no file-based authoring path; FOLLOWUP candidates captured for future Python sidecar integration.

### Changed

- **Antigravity dispatch path moved from `.agent/` (singular) to `.agents/` (plural)** — agy v1.0.2 binary scans `{workspace}/.agents/skills/<skill_name>/SKILL.md`. **Breaking change for v1.0.x users** with Antigravity 1.x installs: re-run `bash install.sh --update <target-project>` to migrate. The installer's `legacy_cleanup` detects pre-existing `.agent/skills/` from Antigravity 1.x installs and offers backup-then-remove with operator confirmation; new install populates `.agents/skills/`. Same path applies to `kind: agent` dispatch (sub-agent-as-skill).
- **Sub-agent-as-skill pattern preserved** — Antigravity 2.0 still has no `.subagents/` first-class slot; subagents remain SDK runtime constructs spawned via the built-in `start_subagent` tool. `kind: agent` continues to dispatch to `.agents/skills/<name>/SKILL.md` on Antigravity (path updated; pattern unchanged). See ADR 0002 v1.2.0 amendment.
- **Updated `Per-Host-Paths.md`** with the new `.agents/` convention + new `kind: plugin` row.
- **Updated `Manifest-Schema.md`** with `kind: plugin` in the enum (now 13 entries) + plugin frontmatter schema section.
- **Updated `Compatibility.md`** with Antigravity 2.0 + Antigravity CLI as first-class hosts; out-of-scope hosts section notes Gemini CLI consumer sunset 2026-06-18; per-customization compatibility table refreshed (6 skills + 4 agents + 8 hooks + 2 bundles + 1 plugin).
- **Updated wiki tutorials, how-tos, and references** (`Use-The-Evaluator.md`, `Add-A-Skill.md`, `Use-The-Base-Hooks.md`, `Use-The-Memory-Skill.md`, `Customization-Types.md`, `Installer-CLI.md`, `01-First-Customization.md`) to reflect the new `.agents/` path convention.
- **ADR 0002 (evaluator-design)** amended with v1.2.0 confirmation: sub-agent-as-skill pattern still correct; only the install destination path moved.
- **ADR 0009 (evidence-tracker-hook)** re-audit trigger met; outcome captured: hooks stay `[claude-code]`-only because Antigravity hooks are Python SDK decorators with no file-based surface. Python sidecar adapter tracked as FOLLOWUP candidate.

### Internal

- `validate-manifests.py` accepts `kind: plugin` (added to `KIND_ENUM`).
- `install.sh` + `install.ps1` updated: skill / agent dispatch for Antigravity host moved from `.agent/skills/` to `.agents/skills/`; `legacy_cleanup_gemini_cli` detection switched from `.agents/skills/` (the v0.8.x Gemini-CLI path that coincidentally matches the new agy path) to `.agent/skills/` (the Antigravity 1.x path). `MANAGED_PARENTS` updated.
- `install-plugin.sh` reads YAML frontmatter from `plugins/<name>/plugin.md` (via pyyaml), generates `plugin.json`, copies nested `skills/` + optional `references/` / `examples/` / `policies/` dirs. Writes `installed_version.json` for parity with agy-installed plugins.
- Smoke install verified: fresh install to `/tmp/crickets-smoke` populates `.agents/skills/` (plural) for 11 skills + 4 sub-agents-as-skill; `.agent/` (singular) NOT created (correctly absent post-migration).

### Cross-references

- Paired sibling release: [agentm v3.2.0](https://github.com/alexherrero/agentm/releases/tag/v3.2.0) — harness-side doctor probes for new primitives.
- Plan #16 (operator-local; `agentm/.harness/PLAN.md`) — the implementation plan.
- [Gemini CLI → Antigravity CLI transition](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/) — upstream announcement. Consumer Gemini CLI sunsets 2026-06-18.

### Migration for v1.0.x users with Antigravity 1.x installs

If you have crickets v1.0.x installed against an Antigravity project with `.agent/` (singular) layout:

```bash
cd <your-target-project>
bash /path/to/crickets/install.sh . --update
```

The installer prompts to back up the old `.agent/skills/` directory (move to `.agent/skills.crickets-bak.<timestamp>/`) and populates the new `.agents/skills/` path. Pass `--no-legacy-cleanup` to skip the prompt; the new path gets populated either way.

## [v1.1.0] — 2026-05-25 — Repo rename agent-toolkit → crickets + cross-ref sweep

Minor — **repo rename release**. The GitHub repo for this project is now `alexherrero/crickets` (was `alexherrero/agent-toolkit`). Brand name (Crickets) was always the operator-facing label; the rename brings the URL slug + clone path in line with the brand. Paired with `alexherrero/agentm` v3.1.0 (the harness, was agentic-harness) — see [agentm v3.1.0 release notes](https://github.com/alexherrero/agentm/releases/tag/v3.1.0).

GitHub installs HTTP redirects from the old URLs to the new ones automatically — existing clones, links, and bookmarks keep working without action. New clones should use `https://github.com/alexherrero/crickets.git`.

### Changed

- **Repo URL** github.com/alexherrero/agent-toolkit → github.com/alexherrero/crickets. Old URL 301-redirects to new permanently.
- **Recommended local sibling-clone path** ~/Antigravity/agent-toolkit/ → ~/Antigravity/crickets/. Operators with the old path can `mv` locally + `git remote set-url origin` to migrate.
- **All cross-references** to the old name swept across the repo: README.md, wiki/ pages, AGENTS.md, CLAUDE.md, CONTRIBUTING.md, scripts/, lib/, templates/, .github/workflows/, CHANGELOG.md historical entries, extensionless files (templates/hooks/pre-push, wiki/.diataxis, .gitleaks.toml, requirements.txt). ~640+ occurrences across ~145 files; zero remaining post-sweep verification.
- **One ADR file renamed**: 0001-agent-toolkit-purpose.md → 0001-crickets-purpose.md (via `git mv`).
- **CI badge URLs** still resolve correctly (point at new URL + GitHub's auto-redirect handles the old).
- **Manifest schema** unchanged; `supported_hosts:` field semantics unchanged; no API-shape changes.

### Internal

- Mass sed sweep `s/agent-toolkit/crickets/g` + `s/agentic-harness/agentm/g` across all text files in both repos.
- `lib/install/` resynced via the canonical `scripts/sync-lib.sh` from the agentm side (propagates byte-identical lib + regenerates parity checksums on both sides).
- Sibling repo's `~/.claude/CLAUDE.md` global Claude Code import paths updated to point at `~/Antigravity/agentm/AGENTS.md` + `~/Antigravity/crickets/AGENTS.md` (operator-local; lives in `dev-setup/configs/claude/CLAUDE.md` via symlink).
- Vault dirs `personal-projects/agentic-harness/` + `personal-projects/agent-toolkit/` renamed to `agentm/` + `crickets/` respectively; ~43 vault files / 157 occurrences swept.
- Pre-push PII hook (templates/hooks/pre-push) updated to search `~/Antigravity/crickets/scripts/check-no-pii.sh` instead of the old `agent-toolkit` path.

### Cross-references

- Paired sibling release: [agentm v3.1.0](https://github.com/alexherrero/agentm/releases/tag/v3.1.0) — the harness (was agentic-harness)
- Plan #15 task 11 — README refresh closing task (final task of plan)

## [v1.0.2] — 2026-05-24 — Fix Crickets transparent-variant assets (toolkit-only PATCH)

Patch — **hotfix for the v1.0.1 Crickets logo hero**. The 6 `crickets-transparent-{64 / 128 / 256 / 512 / 1024 / 2048}.png` files shipped in v1.0.1 had the design-tool's transparency-indicator checker pattern **baked into the PNG itself** (visible by inspecting the asset directly; visible on the live GitHub README hero as a grey checker around the disc). Operator flagged the mismatch with AgentM's clean visual after v1.0.1 shipped.

**Fix:** regenerated all 6 transparent variants from the clean `crickets-disc-2048.png` source via PIL high-quality resize. New transparent set has real transparent surround (bbox padding matches AgentM's `clean-transparent` ratio at ~10%). README hero reference stays `crickets-transparent-512.png` — file content replaced in place; live render auto-corrects on push.

### Changed

- **`assets/crickets/crickets-transparent-{64 / 128 / 256 / 512 / 1024 / 2048}.png`** — regenerated. File sizes shrunk ~3× (e.g. 512px went from 282KB → 96KB; no more checker overlay inflating the file). Visual now matches AgentM's clean-silhouette-on-transparent-surround pattern.

### Internal

- 1 commit on this side: this v1.0.2 release commit (combined: regenerated PNGs + CHANGELOG entry).
- **Source for regeneration**: `crickets-disc-2048.png` (the largest clean disc variant). PIL `Image.LANCZOS` resampling for each target size.
- **Not regenerated** (intentionally left alone): the 9 `crickets-{16 / 32 / 48 / 64 / 128 / 256 / 512 / 1024 / 2048}.png` standard variants have the same checker-baked-in issue, but no README currently references them. Operator can re-export from Claude design at their convenience; not blocking.
- **Diagnosis trail**: live GitHub render still showed checker artifact → PIL bbox analysis confirmed content reached all canvas edges (bbox = (0,0,512,512)) → contrast with clean disc variant (bbox = (75,75,437,436)) confirmed the checker was baked into the broken files, not a rendering artifact. Fix regenerates from the clean source.

## [v1.0.1] — 2026-05-24 — Crickets logo hero + brand-name clarification (toolkit-only PATCH)

Patch — **first visual brand iteration on the Crickets side**, mirroring the [`agentm v3.0.1`](https://github.com/alexherrero/agentm/releases/tag/v3.0.1) AgentM logo pass from earlier today. Adds the Crickets logo asset set and refreshes `README.md` + `wiki/Home.md` with the brand-aligned visual hero. Toolkit-only PATCH (no paired harness release this round — harness already shipped v3.0.1 with the AgentM hero; this matches it on the Crickets side).

**Brand-name clarification — singular "Cricket" → plural "Crickets" across all surfaces.** The brand was always meant to be plural (per the asset directory `assets/crickets/` shipped here and `<title>Crickets — Asset Set</title>` in the operator's brand artifacts); earlier CHANGELOG entries / READMEs introduced the singular form by typo. This release corrects retroactively — CHANGELOG entries for `v1.0.0` (and harness v3.0.0 / v3.0.1 on the harness side) read "Crickets" consistently end-to-end. **GitHub release pages preserved as-shipped** (those are immutable in practice).

### Added

- **`assets/crickets/`** — Crickets logo asset set in 4 treatments (standard / transparent / on-black / disc) × multiple PNG sizes (16 / 32 / 48 / 64 / 128 / 256 / 512 / 1024 / 2048) + SVG wrapper. ~33 asset files.
- **`assets/crickets/banner-1600.png`** + **`banner-3200.png`** — wide banner format (1600×640 — common GitHub README banner ratio).
- **`assets/crickets-index.html`** — brand-asset preview page showing all variants on light / dark / checkered backgrounds.
- **`assets/banner.html`** — preview page for the banner format.

### Changed

- **Brand name clarified Cricket → Crickets** everywhere in this repo's `CHANGELOG.md` (v1.0.0 entry retroactively), `README.md`, `wiki/Home.md`. Asset directory was already `assets/crickets/` (plural) — the rename aligns text with directory.
- **`README.md` hero** — centered logo hero (`assets/crickets/crickets-transparent-512.png` at displayed 256px), italic tagline (*"Small agent primitives that punch above their weight."*), and reorganized badge layout into two centered blocks (test/release/license + host-compat). H1 swapped from markdown `#` to `<h1 align="center">` for visual coherence with the centered hero. Rest of the README untouched.
- **`wiki/Home.md`** lead paragraph updated for Crickets branding (singular → plural).

### Internal

- 1 commit on this side: `<pending>` (assets + rename + README hero + wiki Home) + this v1.0.1 release commit.
- **Toolkit-only PATCH** — harness reference cleanup (singular Cricket → plural Crickets in harness README + CHANGELOG + Completed-Features) rides as a separate harness docs commit (no harness version bump this round; harness already shipped v3.0.1).
- **Same brand palette + typography as AgentM** — `--ink: #0a0a0a` + `--paper: #f4efe6` + Inter Tight + JetBrains Mono. Brand-system coherence is real; operator delivered both sets from Claude.ai Artifacts.
- Establishes `assets/` as the brand-asset convention on the Crickets side (matches the convention already established on the AgentM side).
- **Operator-review-gated** per [[docs-prose-style]] workflow; explicit approve-and-ship green-light received before push.

## [v1.0.0] — 2026-05-24 — Crickets 1.0 (paired with agentm v3.0.0 — AgentM V3 close-out)

Major — **1.0 commitment** after the V3 arc validates the customization surface. The toolkit is now **Crickets** — the noisy cricket of the system, small primitives that punch above their weight. Paired with [`agentm v3.0.0`](https://github.com/alexherrero/agentm/releases/tag/v3.0.0) which ships **AgentM V3** — the agentic memory system that the harness + Crickets + vault folder together compose.

**What 1.0 commits to** (stable public API surface):

- **Manifest schema** — YAML frontmatter contract (`name` / `kind` / `description` / `supported_hosts` / `version` / `install_scope` / `deprecated` / `contents`). Stable. Breaking changes require a 2.0.
- **Installer flags** — `--skill <name>`, `--agent <name>`, `--hook <name>`, `--bundle <name>`, `--update`, `--hooks` (verification hooks), `--no-pre-push-hook`. Stable.
- **`bundles/` namespace** — bundles are manifests pointing at standalone primitives (sibling-reference dispatch); the `contents:` schema is stable.
- **11 customization kinds** — `skill` / `command` / `agent` / `hook` / `mcp-server` / `bundle` / `status-line` / `output-style` / `workflow` / `rule` / `snippet` / `settings-fragment`. Adding kinds is non-breaking; removing or renaming is a 2.0.
- **Per-host install paths** — destinations per kind per host (see [wiki/reference/Per-Host-Paths](wiki/reference/Per-Host-Paths.md)). Stable.

**What stays pre-1.0 in spirit** (internal surface, may evolve):

- **`scripts/`** — `validate-manifests.py`, `check-lib-parity.sh`, `check-syntax.sh`, `check-no-pii.sh`, `check-wiki.py`, etc. Used by Crickets' own CI; not part of the public contract.
- **`lib/install/`** — shared install plumbing copied byte-identical between Crickets + `agentm`. Internal to both repos.

### What shipped across the V3 arc (v0.5.0 → v1.0.0)

13 paired releases over ~12 days. Headline customizations:

| Layer | What Crickets ships today |
|---|---|
| **Skills** (6) | `pii-scrubber`, `dependabot-fixer`, `ship-release`, `design`, `memory`, `diataxis-author` |
| **Sub-agents** (1) | `evaluator` (+ `adapt-evaluator` write-allowlist-scoped helper) |
| **Hooks** (4) | `kill-switch`, `steer`, `commit-on-stop`, `evidence-tracker` |
| **Bundles** (2) | `quality-gates` (real-substance), `example-bundle` (reference skeleton) |
| **ADRs** (9) | 0001 purpose, 0002 evaluator, 0003 base hooks, 0004 design skill, 0006 Gemini-CLI removal, 0007 MemoryVault Discovery + Mining, 0008 diataxis-author, 0009 evidence-tracker, 0010 quality-gates |

Plus the wiki — Diátaxis four-mode (tutorials / how-to / reference / explanation) with the V3 retrospective + AgentM evolution HLD shipped fresh in this release pair.

### Added

- **`README.md`** — Crickets brand-framed rewrite. Lead paragraph names Crickets, the catalog table covers what ships today, install commands paired with AgentM, architecture-history pointers go to the HLD + V3 retrospective.
- **`wiki/Home.md`** — Crickets lead paragraph above the Diátaxis nav.
- **`wiki/explanation/v3-retrospective.md`** (new, 1749 words) — what shipped across the V3 arc, what we learned, what's deferred. 7 sections: scope / what shipped / architecture themes that crystallized / repeat lessons / operator-driven mid-plan pivots / deferred items + rationale / TBD frontiers heading into V4.
- **`wiki/explanation/designs/agent-memory-evolution.md`** (new, ~3000 words) — AgentM V1→V4 HLD. 8 sections: Goals / Background / Architecture / Constitutional Schema / Autonomous Workflows / Background Automations / Commands Reference + See also. Forward-looking V4 framing covers role split (raw yours / wiki agent's / schema joint), three-stage pipeline (raw / inbox / wiki), file-back compile loop, multi-domain scope (AgentM for coding, vacation, cooking, crafting, research, learning), universal sub-dirs, first-class binary assets, domain-as-tag, cross-project layers, entry content rule, synthesis primitive, auto-save default, tighter guardrails. V4.5 (harness rework for any domain) noted as separate future design.

### Changed

- **Brand**: the toolkit is now **Crickets** in operator-facing prose. The `crickets` repo name + `crickets/` path literal stay as code-side names (renaming the repo would break every existing install). Per the locked branding convention.

### Internal

- **4 commits on this side** since v0.13.0: `6cea91d` (V3 retrospective), `33dc752` (AgentM HLD + Home/Sidebar/retrospective back-links), `e30fbef` (cross-ref fix — `.harness/` paths are gitignored, so GitHub URLs to them resolve to 404; demoted to inline path mentions), `d22ea0d` (Crickets README + wiki Home rewrite), plus this v1.0.0 release commit.
- **Paired-release ordering**: this toolkit release tagged first; harness v3.0.0 release notes URL-link this release per `[[coordinated-release-order]]` convention.
- **8th consecutive paired-release pair** (after v0.9.0/v0.9.2/v0.10.0/v0.11.0/v0.11.1/v0.12.0/v0.13.0). First MAJOR.

## [v0.13.0] — 2026-05-23 — quality-gates bundle (paired with agentm v2.6.1)

Minor — **first real-substance bundle** in the toolkit after the `example-bundle` stub. Ships [`quality-gates`](bundles/quality-gates/bundle.md) — one-command install for the 4 base operator-control + verification primitives that earn their keep on every agentm `/work` session: `evaluator` sub-agent + `kill-switch` / `steer` / `commit-on-stop` / `evidence-tracker` hooks. Paired with [`agentm v2.6.1`](https://github.com/alexherrero/agentm/releases/tag/v2.6.1) (paired-doc-only — bundle is pure toolkit packaging).

**Why this earns its keep**: pre-#10, operators adopting harness `/work` had to install each of the 5 primitives individually + remember they all wanted the full set. Real-world adopters routinely missed one — usually `commit-on-stop`, the safety net you only notice when a session crashes mid-task. The "I forgot to install commit-on-stop and lost an hour" failure mode was predictable + recurring. The bundle closes that gap: one `--bundle quality-gates` install lands all 5 primitives at the right `.claude/` paths + merges all 4 settings.json registrations (3 PreToolUse + 1 Stop) atomically.

**Notable design call — operator-driven mid-plan pivot from COPY to sibling-reference.** Initial plan (matching the existing `example-bundle` precedent) was to copy each primitive's files into `bundles/quality-gates/{agents,hooks}/` + add a CI parity gate to catch drift. Operator pushed back: *"wait why did we make a bunch of copies?"* The example-bundle precedent was set by a one-stub-skill toy + didn't survive contact with a real 5-primitive set. Pivoted to **sibling-reference**: bundle directory contains only `bundle.md`; the installer's `install_bundles()` / `Install-Bundles` dispatch resolves each `contents:` entry against the standalone toolkit primitive location (`<TOOLKIT_ROOT>/<kind>s/<name>/`), with bundle-local fallback preserving example-bundle's stub-only-in-bundle role. Net: -1992 lines vs. the COPY pivot; zero ongoing maintenance burden; bundle is metadata pointing at standalone primitives, single source of truth.

Decision rationale + 2 locked design calls Q1-Q2 + 4 load-bearing assumptions with re-audit triggers in the new [ADR 0010 — quality-gates bundle](wiki/explanation/decisions/0010-quality-gates-bundle.md).

### Added

- **`bundles/quality-gates/bundle.md`** (~85 lines) — manifest with `contents:` listing 5 entries (1 agent + 4 hooks); `kind: bundle`; `supported_hosts: [claude-code]`; `version: 0.1.0`; body documents what / why / install / version-bump convention / sibling-reference invariant + how-it-works section.
- **`install.sh` `install_bundles()` extension** (~50 lines) — contents-driven dispatch: parses `bundle.md` `contents:` via inline `python3 -c` + for each `kind: name` entry, resolves source path (standalone-first; bundle-local fallback); invokes the existing per-kind `install_*` dispatch.
- **`install.ps1` `Install-Bundles` extension** (~50 lines) — PowerShell mirror of the bash logic.
- **`scripts/validate-manifests.py` `check_contents()` update** — accepts either standalone OR bundle-local path resolution for bundle contents.
- **Smoke install tests (bash + pwsh)** — `==> quality-gates bundle install test` block in both `scripts/smoke-install-bash.sh` + `smoke-install-pwsh.ps1`. 3 assertions per OS: [a] 6 expected files land (1 agent + 4 hook .sh/.ps1 + evidence_tracker.py sidecar); [b] settings.json shape — exactly 3 PreToolUse + 1 Stop with correct script references; [c] kill-switch sentinel works end-to-end against the bundle-installed `.sh` (touch `.harness/STOP` → exit 2).
- **New [ADR 0010 — quality-gates bundle](wiki/explanation/decisions/0010-quality-gates-bundle.md)** (~1500 words) — full Status block + Context + Decision Q1-Q2 + Consequences positive/negative/load-bearing with re-audit triggers + Related. Documents the COPY→sibling-reference pivot as the key design call.
- **New [`wiki/how-to/Use-The-Quality-Gates-Bundle.md`](wiki/how-to/Use-The-Quality-Gates-Bundle.md)** (~570 words, under 600 soft ceiling) — operator-facing: when-to-use guide; install command for bash + pwsh; post-install state tree; verification commands; troubleshooting that cross-links to per-primitive how-tos rather than duplicating.
- **`wiki/Home.md` + `wiki/_Sidebar.md`** references added for both new entries.

### Changed

- **`install.sh` + `install.ps1`** — bundle dispatch is now contents-driven (was alphabetical-from-directory-listing). Install order = `contents:` order in the manifest. For bundles like quality-gates this is deterministic + explicit.
- **`validate-manifests.py`** — bundle `contents:` entries validate against either standalone or bundle-local primitive paths.

### Internal

- **6 commits across plan #10** on this side: `325481c` (initial COPY pivot — reverted) + `62a38a7` (COPY→sibling-reference pivot; -1992 lines) + `62230ca` (smoke tests) + `2667348` (pwsh `mkdir` fix — Windows CI failure) + `16d55e4` (UTF-8 fix — Windows cp1252 failure) + `45a23e9` (how-to + ADR 0010) + this v0.13.0 release commit.
- **2 cross-platform Python gotchas caught + fixed mid-plan**: (a) `Join-Path` constructs path strings but doesn't `mkdir` on pwsh — bash `mktemp -d` implicitly creates the dir, so tests passed locally but Windows failed. (b) Inline `python3 -c "open(file)..."` uses cp1252 on Windows → `UnicodeDecodeError` on UTF-8 bundle.md (em dashes + arrows). Same family as the plan #13 `→`-arrow + cp1252 stdout bugs; defensive fix in both install.sh + install.ps1. Lesson logged: when extending toolkit installers with inline Python, audit for `encoding='utf-8'` explicit on every `open()`.
- **Paired-release ordering**: this toolkit release tagged first; harness v2.6.1 release notes URL-link this release per `[[coordinated-release-order]]` convention.
- **7th consecutive paired-release pair** (after v0.9.0/v0.9.2/v0.10.0/v0.11.0/v0.11.1/v0.12.0). First real-substance MINOR since v0.12.0.

## [v0.12.0] — 2026-05-23 — evidence-tracker hook (paired with agentm v2.6.0)

Minor — **4th base hook** in the toolkit after kill-switch / steer / commit-on-stop (ADR 0003). Ships [`evidence-tracker`](hooks/evidence-tracker/hook.md) — a `PreToolUse` hook that enforces a **default-FAIL evidence contract** on harness `/work` task closeouts. The agent must demonstrably *read* (via the `Read` tool, which the hook observes) a spec/test/evidence file matching the task's requirement *before* a `Write`/`Edit` that flips PLAN.md `[ ]` → `[x]` is allowed. Hook blocks (exit 2) otherwise with a helpful stderr message + 3 recovery paths. Paired with [`agentm v2.6.0`](https://github.com/alexherrero/agentm/releases/tag/v2.6.0) which ships the corresponding `/work` §5b spec amendment.

**Why this matters**: today's `/work` trusts the agent to *verify* before flipping a task `[x]`. The verification step is in the contract but not *observable* — sometimes the agent claims completion based on partial signals (passing tests that didn't cover the new code; "looks good" judgments on diffs the agent didn't actually read against the spec). The cwc-long-running-agents pattern, paraphrased: *"The only evidence that counts is a file matching the patterns."* This hook makes that observable + enforced.

**Evidence resolution is HYBRID** (per Q1 in the new ADR 0009):
- **HEURISTIC** by default — file under `tests/` / `spec/` / matching `*.spec.*` / `*.test.*` / `*_test.py` / `test_*.py` with a code extension (markdown explicitly excluded — `tests/README.md` does NOT satisfy evidence), OR any path literally named in the task's `**Verification:**` text.
- **Per-task override** via `**Evidence:** <glob-or-paths>` task-body annotation.
- **Explicit opt-out** via `**Evidence:** none — <rationale>` (rationale mandatory; becomes audit trail).

**Granularity** (Q2): per-task PLAN.md `[ ]` → `[x]` flips only; `features.json passes:true` is `/release`'s domain.
**Bypass** (Q3): explicit opt-out only; no auto-detection (would let lazy refactor commits dodge via .md-only-touch).

Decision rationale + 3 locked design calls (Q1-Q3) + 4 load-bearing assumptions with re-audit triggers in the new [ADR 0009 — evidence-tracker hook](wiki/explanation/decisions/0009-evidence-tracker-hook.md).

### Added

- **`hooks/evidence-tracker/evidence_tracker.py`** (~720 lines, stdlib-only) — core resolver + state-file management + checkbox-flip detector. 5 core functions (parse_plan / resolve_evidence_requirement / matches_heuristic / matches_list / state-file-mgmt + check_evidence_met + would_flip_checkbox) + CLI dispatcher (`--mode check|reset|self-test`). **61 unit tests** across 9 classes covering all paths including the negative blocking case. Fictitious-path bypass blocked at CLI level (only existing files recorded).
- **`hooks/evidence-tracker/{hook.md, evidence-tracker.sh, evidence-tracker.ps1, settings-fragment-bash.json, settings-fragment-pwsh.json}`** — manifest + thin shell + pwsh entry points (just shell out to the Python helper via stdin pipe-through) + settings registrations for PreToolUse on `Read|Write|Edit` matcher.
- **Smoke install tests (bash + pwsh)** — 6 evidence-tracker sub-tests in both `scripts/smoke-install-bash.sh` + `smoke-install-pwsh.ps1` covering happy path / opt-out / heuristic / per-task override / state reset / blocking-with-helpful-stderr.
- **CI step** added to all 3 OS workflows (`tests-linux.yml`, `tests-mac.yml`, `tests-windows.yml`): `python3 hooks/evidence-tracker/evidence_tracker.py --mode self-test`.
- **New [ADR 0009 — evidence-tracker hook](wiki/explanation/decisions/0009-evidence-tracker-hook.md)** — full Status block + Context + Decision Q1-Q3 + Consequences positive/negative/load-bearing with re-audit triggers + Related. Matches ADR 0007/0008 shape.
- **New [`wiki/how-to/Use-The-Evidence-Tracker-Hook.md`](wiki/how-to/Use-The-Evidence-Tracker-Hook.md)** — operator-facing per-hook walkthrough: when-it-fires per-tool table + 3 worked scenarios + 3 recovery paths + 6-row troubleshooting table + dogfood walkthrough. Length-justified inline.
- **`wiki/Home.md` + `wiki/_Sidebar.md`** references added for the new how-to + ADR.

### Changed

- **`install.sh` + `install.ps1`** — `install_hook` / `Install-Hook` extended to copy any sibling `*.py` files in the hook source dir to `.claude/hooks/` alongside the `.sh`/`.ps1` entry. Lets hooks ship a Python helper without requiring it to live in a separate skill dir. Plan #9 introduced this pattern; ~7 lines per installer.
- **`scripts/check-integrity-bash.sh` + `check-integrity-pwsh.ps1`** — `.claude/hooks/` integrity assertion updated to permit `.py` files (previously only `.sh`/`.ps1` allowed; would reject the new sibling helper layout).

### Internal

- **8 commits across plan #9 on this side**: `8c6419f` (evidence_tracker.py + 61 tests) + `6e875d5` (hook scaffolding + installer + integrity-check extension) + `e6f4411` (integrity-check fix for sibling-.py pattern caught by CI) + `83fb3e7` + `a3100ab` (smoke tests + variable-name fix caught by CI) + `4569c20` (how-to) + `8793237` (wiki baseline drift cleanup — 21 → 0 structural errors) + `ecd8d6c` (ADR 0009) + this v0.12.0 release commit.
- **2 in-flight scope expansions caught + fixed mid-plan**: (a) installer needed to copy sibling `.py` helpers (not original scope; necessary for the new hook design) + corresponding integrity-check update; (b) toolkit-side check-wiki baseline drift accumulated from plans #7b/#13/#8 not refreshing Home.md/Sidebar.md — surfaced when adding the new how-to + ADR; fixed in `8793237`. Both expansions were necessary for the task; documented in commit messages.
- **Paired-release ordering**: this toolkit release tagged first; harness v2.6.0 release notes URL-link this release per `[[coordinated-release-order]]` convention.
- **6th consecutive paired-release pair** (after v0.9.0/v0.9.2/v0.10.0/v0.11.0/v0.11.1). First real-substance toolkit MINOR since v0.11.0 (intervening v0.11.1 was wiki-only).

## [v0.11.1] — 2026-05-22 — Cross-Repo Memory Protocol doc (paired with agentm v2.5.0)

Patch — wiki-only release paired with [`agentm v2.5.0`](https://github.com/alexherrero/agentm/releases/tag/v2.5.0). Substantive change ships entirely on the harness side: new `scripts/harness_memory.py` dispatcher + phase-spec amendments wire MemoryVault read + write into every harness phase command (`/setup` `/plan` `/work` `/review` `/release` `/bugfix`) at natural boundaries.

This toolkit-side release adds the **companion documentation** describing the cross-repo contract: what the harness expects from `skills/memory/scripts/save.py` (+ planned `recall.py query`), what stability guarantees the toolkit makes, and how graceful-skip works in both directions when one side isn't installed.

**5th consecutive paired-release-as-documentation pair** (after v2.4.0/v2.4.1/v2.4.2/v2.4.3) — but **first non-doc-only pair** in the run when measured from the harness side (harness ships real new phase behavior, not just docs).

### Added

- **New `wiki/explanation/Cross-Repo-Memory-Protocol.md`** (~80 lines) — documents the harness↔toolkit memory contract:
  - **What the harness expects** from `save.py` — CLI flag stability (`--vault-path` / `--group` / `--body-file -`), body-via-stdin, exit-0-on-success, deduplication contract.
  - **What the toolkit guarantees** — 5 stability points that anchor the harness's `_invoke_toolkit_save()` function in `scripts/harness_memory.py`.
  - **Phase-boundary integration map** — table showing which toolkit script each harness phase calls + which vault paths get read vs. written.
  - **Graceful-skip protocol** — both directions: toolkit-absent + harness-present (manual `/memory save` still works), harness-present + toolkit-absent (phases run unchanged with stderr `[harness_memory] toolkit not installed — recorded intent only` notice), and vault-missing (harness short-circuits before invoking toolkit).
  - **Versioning + compatibility note** — explicit "soft contract" framing; neither repo's CI verifies the cross-repo integration. Harness ships smoke tests against a fixture toolkit stub (`TestOfferSaveBehavior` + `TestOfferSaveToolkitAbsent` in `scripts/test_harness_memory.py`).

- **`wiki/Home.md`** reference added under "Want to know why?" → Cross-Repo Memory Protocol.

### Changed

- None — no skill code, no installer changes, no manifest schema changes. Toolkit `skills/memory/` is byte-identical to v0.11.0.

### Internal

- **1 commit** (`9176bc2`) — wiki-only addition.
- **No CI changes** — wiki page lints clean against the toolkit's `check-wiki.py`; the 22 pre-existing soft errors in toolkit-side check-wiki output are unchanged baseline drift (not gated in toolkit CI).
- **Paired-release ordering**: this toolkit release tagged first; harness v2.5.0 release notes URL-link this release per `[[coordinated-release-order]]` convention.

## [v0.11.0] — 2026-05-22 — diataxis-author skill (paired with agentm v2.4.3)

Minor — second major skill in the toolkit after `memory`. Ships [`diataxis-author`](skills/diataxis-author/SKILL.md) — one skill, five sub-commands covering the full Diátaxis-wiki lifecycle (author + maintain + migrate). Encodes the operator's preferred conventions from [agentm ADR 0004](https://github.com/alexherrero/agentm/blob/main/wiki/explanation/decisions/0004-diataxis-documentation-spec.md) into proactive authoring guidance + ongoing drift detection + repair + one-shot migration. Subsumes harness's `migrate-to-diataxis` predecessor (deprecated 2026-05-22; predecessor file removal in follow-up harness PATCH after dogfood). Second real dogfood of plan #6's `/design` skill (after MemoryVault). Paired with [`agentm v2.4.3`](https://github.com/alexherrero/agentm/releases/tag/v2.4.3) (paired-doc-only on harness side — 4th consecutive paired-release-as-documentation pair after v2.4.0/v2.4.1/v2.4.2).

**Why this shape**: the operator maintains three Diátaxis-shaped wikis (agentm + crickets + dev-setup) plus the just-shipped MemoryVault parent design — Diátaxis discipline is real, ongoing, but previously supported only by `check-wiki.py --strict` (catch violations post-write) + `documenter` sub-agent (sweep at `/release`) + `migrate-to-diataxis` (one-shot legacy migration). The gap: live authoring guidance + ongoing drift detection + repair. This skill ships the missing layer + subsumes the predecessor + repurposes `documenter` as the skill's mechanical-write worker (same orchestration-skill + worker-sub-agent pattern as `/memory adapt-skills` + `adapt-evaluator` from #7b task 4).

Decision rationale + 4 locked design calls (Q1-Q4) + 4 load-bearing assumptions with re-audit triggers in the new [ADR 0008 — diataxis-author skill](wiki/explanation/decisions/0008-diataxis-author.md). Parent design at [wiki/explanation/designs/diataxis-author.md](wiki/explanation/designs/diataxis-author.md) (Status: launched as of this release per `/design` lifecycle).

### Added

- **`skills/diataxis-author/SKILL.md`** (~700 lines) — manifest + body covering all 5 sub-commands (`/diataxis author`, `/diataxis check`, `/diataxis repair`, `/diataxis migrate`, `/diataxis classify`). Cross-refs to parent design + ADR 0004 + predecessor + sibling `memory` skill + `adapt-evaluator` as design precedent.
- **`skills/diataxis-author/scripts/classify.py`** (~250 lines) — Tier-1 heuristic mode-classification engine: regex + heading-shape rules mirroring `check-wiki.py` + ADR 0004's machine-enforceable rules. Per-mode scoring (tutorial 0.0-0.95 / how-to 0.0-0.85 with rationale-section penalty / reference 0.0-0.9 with quickref + table-ratio signals / explanation = 1.0-max(others)). Mode-mixed detection: ≥1 other mode within 0.2 + above 0.5. `--threshold` (default 0.7; AgentMemory-tunable) / `--no-subagent` / `--stub` flags.
- **`skills/diataxis-author/scripts/author.py`** (~200 lines) — invocation entry for `/diataxis author`. Resolves mode (`--mode` > `--intent` → classify.py > error); loads template; applies filename style (AgentMemory-tunable; default `CamelCase-With-Dashes`); writes skeleton via `write_bytes` (LF-only Windows portability). Mode-to-dir mapping: `tutorial → tutorials/` (plural per Diátaxis); others singular. Collision-refuse by default.
- **`skills/diataxis-author/scripts/check.py`** (~270 lines) — drift detection. Wraps `check-wiki.py` (harness-side) as subprocess via auto-detect sibling-clone; adds 4 skill-side heuristics: `mode-mixed` (catches both `mode_mixed:true` + `needs_subagent:true` to handle penalty-masked cases), `stale-cross-ref` (wiki-link resolution), `template-shape-drift` (page lives in mode-dir X but classifies as Y with confidence ≥0.7), `convention-drift` (v1 stub; full handling part 5 with AgentMemory). Structured JSON report grouped by rule.
- **`skills/diataxis-author/scripts/repair.py`** (~270 lines) — interactive fix-application loop; preview-first per finding. Dispatches `documenter` sub-agent for mode-mixed splits (CLI emits marker; skill body dispatches; `--stub` mode for CI). Non-TTY defaults to skip (never-silent-action). `--limit N` caps; `--findings <json>` replays.
- **`skills/diataxis-author/scripts/migrate.py`** (~360 lines) — ports harness's `migrate-to-diataxis` predecessor. 6 classification rules + precondition checks (clean tree + wiki exists + no `.diataxis` marker + ≥1 legacy mode-dir) + `--skip-precheck` testing escape. `git -C <repo_root>` cwd-independent invocation. Never `git commit`. `.diataxis-conventions.md` auto-seeded with operator-editable conventions.
- **`skills/diataxis-author/scripts/agentmemory_conventions.py`** (~200 lines) — AgentMemory read + write integration. 3-tier fallback chain: per-repo `<wiki>/.diataxis-conventions.md` > vault `_always-load/diataxis-*.md` > ADR 0004 hardcoded defaults. Recognizes both plain + `**bold**`-wrapped convention keys via shared `_parse_conventions_text()` helper. `confirm_save_convention()` routes through `permeable_boundary` for operator-confirmed write-back. Falls back to direct write if `save.py` import fails.
- **`skills/diataxis-author/templates/{tutorial,how-to,reference,explanation}.md`** — 4 Diátaxis templates per ADR 0004 mode definitions. Tutorial has mandatory `## What you learned` + `## Next`. How-to excludes `## Rationale|Why|Background|Context`. Reference leads with `## ⚡ Quick Reference`. Explanation is prose-heavy with `## Context` + `## Tradeoffs`.
- **`agents/diataxis-evaluator.md`** (~135 lines) — read-only sub-agent stub with caller-supplies-inline-rubric pattern. Tool allowlist `Read, Glob, Grep, WebFetch` with **NO Write/Edit** (zero filesystem write scope — stricter than `adapt-evaluator`'s scoped-write).
- **[ADR 0008 — diataxis-author skill](wiki/explanation/decisions/0008-diataxis-author.md)** — 4 locked design calls Q1-Q4 (scope = author+maintain+migrate; AgentMemory = read+write conventions; documenter = worker via dispatch; single skill with 5 sub-commands) + 4 load-bearing assumptions with re-audit triggers.
- **[`wiki/how-to/Use-Diataxis-Author.md`](wiki/how-to/Use-Diataxis-Author.md)** — comprehensive how-to covering all 5 sub-commands + 5 worked scenarios + AgentMemory integration walkthrough + per-repo `.diataxis-conventions.md` override pattern + troubleshooting (8 entries including Windows UnicodeEncodeError fixed in this release).
- **Parent design** at [wiki/explanation/designs/diataxis-author.md](wiki/explanation/designs/diataxis-author.md) — Status: final (operator-approved 2026-05-22 via `/design author` fast-path); transitions to `launched` post-release per `/design` skill lifecycle.
- **5 part files** at [wiki/explanation/designs/diataxis-author/parts/](wiki/explanation/designs/diataxis-author/parts/) — `skill-scaffold` + `author-classify` + `check-repair` + `migrate-subsume` + `agentmemory-docs-release`.
- **Smoke install tests (bash + pwsh)**: ~30 new sub-tests across 4 test blocks (author+classify: 10; check+repair: 7; migrate: 5; AgentMemory integration verified via existing test fixtures + dry-run testing).

### Changed

- **`scripts/smoke-install-bash.sh` + `smoke-install-pwsh.ps1`** — expected-files list grew with 17 new paths (`.claude/skills/diataxis-author/{SKILL.md,scripts/*,templates/*}` + `.agent/skills/diataxis-author/{...same...}` + `.claude/agents/diataxis-evaluator.md` + `.agent/skills/diataxis-evaluator/SKILL.md`). Rerun-log regex extended for new sub-agent.

### Internal

- **8 commits across plan #13**: `095b688` (Part 1 scaffold) + `9d619db` (Part 2 author + classify + 4 templates) + `caf3c5a` (Part 2 Windows pwsh Start-Process fix) + `45eecd6` (Part 3 check + repair) + `c5b32fd` (Part 4 migrate) + `d4d4adf` (Part 4 harness deprecation) + `79cf283` (Part 4 Windows UTF-8 stdout fix) + this v0.11.0 release commit (Part 5 AgentMemory + docs + ADR + CHANGELOG).
- **3 Windows-specific CI failures caught + fixed mid-plan** per `[[wake-on-ci-pattern]]` scope-expansion convention: (1) `caf3c5a` — pwsh `Start-Process -ArgumentList` splits multi-word args; switched to `& python3` direct invocation. (2) `79cf283` — Windows Python `cp1252` stdout encoding can't encode `→` arrow in migrate preview; switched to `sys.stdout.reconfigure(encoding='utf-8')` at module load. (3) prior `ead1f8d` from v0.9.2 set the pattern (CRLF line endings → `write_bytes` for operator-facing files). Pattern locked: cross-platform Python scripts must defensively configure encoding + line endings + invocation patterns.
- **Subsumes `migrate-to-diataxis` predecessor** (harness-side); harness commit `d4d4adf` adds NOTE-WARNING deprecation block + redirect. Predecessor file stays through v1 dogfood; removal in follow-up harness PATCH release.

## [v0.10.0] — 2026-05-22 — MemoryVault Discovery + Mining (paired with agentm v2.4.2)

Minor — second roadmap item under the MemoryVault parent design closes (ROADMAP item #7b). **Four new sub-commands** turn the vault from a static curated store into a living surface: `/memory index-skills` (auto-indexer for installed SKILL.md files), `/memory reflect corpus` (historical-transcript-backlog mining), `/memory discover-skills` (cadence-checked internet skill-discovery scan), `/memory adapt-skills` (Pass 1 Python rubric + Pass 2 LLM sub-agent judgment), `/memory watchlist` (promote/dismiss/defer review surface). All implementations are stdlib-only (no new third-party deps); GitHub API access via unauthenticated `urllib.request` with graceful-skip on the 60/hr rate limit. Paired with [`agentm v2.4.2`](https://github.com/alexherrero/agentm/releases/tag/v2.4.2) (paired-doc-only on the harness side).

**Why this shape**: plan #7a (MemoryVault Core, closed 2026-05-20) shipped the static curation surface — auto-recall via hooks + reflection sidecar + tri-modal routing + idea ledger + seed-pass. #7b's mandate was the *living* surface: indexing installed skills as recall context, mining the historical transcript backlog for durable patterns the manual seed pass missed, scanning curated internet sources for skill-shaped patterns, and gating adoption through a deterministic Python rubric + LLM sub-agent judgment with **adapt-don't-import architectural enforcement** (sub-agent write allowlist physically prevents auto-fork to `crickets/skills/`).

Decision rationale + 7 locked design calls + 4 load-bearing assumptions with re-audit triggers in the new [ADR 0007 — MemoryVault Discovery + Mining](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0007-memoryvault-discovery.md). The parent [MemoryVault design doc](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/memoryvault.md) gets Document History row 11 covering the additive layer.

### Added

- **`skills/memory/scripts/index_skills.py`** (~440 lines) — walks SKILL.md files across `--skill-path` (repeatable) + `MEMORY_SKILL_PATHS` env. Writes one `kind: skill-pointer` entry per skill to `<vault>/personal-skills/<repo>/<skill-name>.md`. Repo-name auto-detect via `.git/` or `AGENTS.md` ancestor walk (kebab-normalized); override via `--repo-name`. Idempotent: `_entry_needs_refresh()` no-ops when `skill_version` + description match.
- **`skills/memory/scripts/reflect.py corpus` subcommand** (~404 net new lines) — batched paced walk over `~/.claude/projects/*/<session>.jsonl` with skip-resume state file. **Dry-run by default** — first invocation counts + estimates without writing. Atomic state writes; single-session resume granularity. Subcommand dispatch via `argv[0]=="corpus"` preserves existing single-transcript CLI path.
- **`skills/memory/scripts/discover_skills.py`** (~380 lines) — periodic fetcher over operator-editable source whitelist at `<vault>/personal-private/skill-discovery-sources.md`. Auto-seeds 4 sources in operator's confirmed priority order: Anthropic Cookbook → awesome-claude-code → awesome-mcp-servers → awesome-llm-apps. Per-source dated snapshot + diff cache. `--cadence-check` (default 7d) self-throttles for idle-hook integration. Stdlib-only urllib; graceful-skip on 4xx/5xx/timeout/DNS.
- **`hooks/memory-reflect-idle/{memory-reflect-idle.sh,.ps1}` extension** — appends `discover_skills.py --cadence-check` call. Restructured early-exit so the discover call still fires when there's no orphan work.
- **`skills/memory/scripts/adapt_skills.py`** (~480 lines) — Pass 1 of adapt-don't-import. Parses candidates from cached diffs; applies 6-rule rubric (R1 new-tool +1 / R2 complements-convention +1 / R3 agent-building-context +1 / R4 names-primitive +1 / R5 experimental-flag -1 / R6 cross-vendor-proprietary -2; thresholds 3+ HIGH / 1-2 MEDIUM / ≤0 LOW). Enriches with **GitHub metadata** (owner/repo/stars/archived/last_commit/license SPDX/html_url via unauth API) + **trustworthiness signals** (operator-editable trusted-orgs whitelist + cross-citation count + activity-recent / permissive-license / high-stars / low-stars / archived-warning). Writes enriched candidate JSONs for Pass 2.
- **`agents/adapt-evaluator.md`** (~120 lines) — read-only Pass 2 sub-agent. Tool allowlist Read+Glob+Grep+Write; **write allowlist physically scoped to `_skill-watchlist/<source-slug>/<pattern-slug>.md` only** — adapt-don't-import architectural enforcement. Caller-supplies-inline-rubric pattern. Renders final HIGH/MEDIUM/LOW + adaptation_notes; writes watchlist entry only for HIGH+MEDIUM.
- **`skills/memory/scripts/watchlist_review.py`** (~350 lines) — review surface. Subcommands: `list` / `review` (interactive) / `promote <slugs>` / `dismiss <slugs>` / `defer <slugs> --until YYYY-MM-DD [--reason]`. **Promote = annotation-only**; **dismiss = archive** (never rm); **defer = snooze** with deferred_until + optional reason. Non-TTY stdin defaults all prompts to skip (never-silent-action contract).
- **Trusted-sources whitelist** at `<vault>/personal-private/trusted-sources.md` — operator-editable in Obsidian. Auto-seeded with 18 default orgs (anthropics / google / microsoft / hashicorp / openai / github / modelcontextprotocol / huggingface / pytorch / etc.). Used by `adapt_skills.py` for `+1 trustworthiness` flag.
- **Sub-command bodies** for all 5 new commands in `skills/memory/SKILL.md` (~500 lines net). At-a-glance + when-to-use tables grow 5→10 rows.
- **`install.sh` + `install.ps1` wiring** for `index_skills.py`: `--no-skill-index` / `-NoSkillIndex` escape hatch; runs after `install_python_deps`; silently skipped when `MEMORY_VAULT_PATH` unset.
- **Installer dispatch** for `adapt-evaluator` agent → `.claude/agents/adapt-evaluator.md` (Claude Code) + `.agent/skills/adapt-evaluator/SKILL.md` (Antigravity skill-wrap).
- **[ADR 0007 — MemoryVault Discovery + Mining](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0007-memoryvault-discovery.md)** — 7 locked design calls + 4 load-bearing assumptions with re-audit triggers.
- **`wiki/how-to/Use-The-Memory-Skill.md` discovery + mining section** (~200 lines) — worked invocations for all 5 new sub-commands + cache layouts + trustworthiness signal table + cadence + idle-hook integration.
- **27 new smoke install sub-tests** (bash + pwsh) across 5 test blocks: index-skills 7 / reflect-corpus 6 / discover-skills 6 / adapt-skills 7 / watchlist-review 7. Local stdlib `http.server` fixture for discover-skills lifecycle managed via `trap "kill -9 $PID; rm -rf $DSTMP" EXIT INT TERM`.

### Changed

- **`skills/memory/SKILL.md`** — at-a-glance + when-to-use tables grow 5→10 rows + 5 new sub-command bodies appended.
- **MemoryVault design doc** Document History row 11 captures the discovery + mining additive layer; cross-links ADR 0007.

### Internal

- **8 commits across plan #7b**: `76ec580` (task 1 index_skills + 7 smoke sub-tests) + `bf8ccbb` (task 2 reflect corpus + 6 smoke sub-tests) + `a911ce0` (task 3 discover_skills + 6 smoke sub-tests + idle-hook extension) + `8c9402c` (task 4 adapt_skills + adapt-evaluator + 7 smoke sub-tests) + `ead1f8d` (task 4 Windows CRLF fix per `[[wake-on-ci-pattern]]` scope expansion) + `5d9474c` (task 5 watchlist + 7 smoke sub-tests) + this v0.10.0 release commit (task 6 docs + ADR 0007 + CHANGELOG).
- **First Windows-specific CRLF bug** caught by CI on `8c9402c`: `_seed_trusted_sources` used `Path.write_text` which on Windows translates `\n` → `\r\n`; pwsh `(?m)^${org}$` regex didn't match CRLF lines. Fixed in `ead1f8d` by switching to `write_bytes` for LF-only output (matches established convention in `save.py` + `ideas_surface.py`).

## [v0.9.2] — 2026-05-20 — Local-only embeddings; BGE-large default (paired with agentm v2.4.1)

Patch — embedding-mode collapse + default model upgrade. **Drops the Voyage/Anthropic API embedding mode entirely; local `sentence-transformers` is now the only production mode.** Default model upgraded from `all-MiniLM-L6-v2` (384-d, MTEB English 56.3) to `BAAI/bge-large-en-v1.5` (1024-d, MTEB English 64.2). `EMBEDDING_DIM` bumped 384 → 1024. Triggered by [ROADMAP item #18](https://github.com/alexherrero/agentm/blob/main/.harness/ROADMAP.md) (inserted mid-flight of plan #7a part 5 / seed-pass on 2026-05-20). Implemented as plan #18 (7 tasks across 8 toolkit commits). Paired with [`agentm v2.4.1`](https://github.com/alexherrero/agentm/releases/tag/v2.4.1) (doc-only on the harness side).

**Why this shape**: the primary operator is a Claude Ultra subscriber without a separate Anthropic / Voyage API key — the API path was unreachable for the toolkit's actual user. Dual-mode added surface area (mode resolution, env-var contract, dim-truncation, two test paths) without value for the personal-dev-env use case. Modern small-to-mid local models (BGE-large family, mxbai, nomic-embed) deliver near-SOTA MTEB results on desktop-class hardware (M-series + 64GB RAM) — the quality gap that motivated dual-mode is no longer load-bearing. Plan #18 was inserted mid-flight of plan #7a part 5 (seed-pass) because task 6 (validate via sample recalls) needs a worthwhile embedding model for validation signal to be meaningful; seed-pass resumes at task 6 with the new model after this release pair ships.

Decision rationale + 4 load-bearing assumptions with re-audit triggers in [ADR 0001's 2026-05-20 amendment](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0001-crickets-purpose.md#amendment-2026-05-20) (operator decision: amend rather than write new ADR 0007). The parent [MemoryVault design doc](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/designs/memoryvault.md) body was rewritten in-place across 12 substantive references to match the v0.9.2 state; Document History row 10 captures the rewrite scope.

### Added

- **`AGENT_TOOLKIT_EMBEDDING_MODEL` env var escape hatch** in `skills/memory/scripts/embed.py` — operators on low-spec hosts swap the BGE-large default for a smaller local model (e.g. `all-MiniLM-L6-v2`) without code changes. Still local-only — no API option ever.
- **`rebuild` subcommand** in `skills/memory/scripts/vec_index.py` — drops `entries` virtual table + `entry_meta` table + recreates at current `EMBEDDING_DIM`. Preserves the embedding queue file. Returns stats dict (`old_dim`, `new_dim`, `entries_dropped`, `queue_preserved`) or `{skipped: true, ...}` for graceful-skip. Exit 0 on success / exit 2 on graceful-skip (matches `size` pattern).
- **Dim-mismatch detection** in `vec_index.py`'s `_open_index()` — introspects existing virtual-table schema via `sqlite_master` + the new `_DIM_REGEX`; on mismatch prints `[vec_index] dim mismatch ... rebuild required: python3 vec_index.py rebuild --vault-path <path>` to stderr + closes conn + returns None (graceful-skip; never blocks the prompt). Same path fires from `drain_queue` so dim-mismatch surfaces there too.
- **`requirements.txt`** at repo root with the canonical Python dep list: `pyyaml>=6.0`, `sqlite-vec>=0.1.0`, `sentence-transformers>=2.0`. Comments document manual install + PEP 668 escape (`--break-system-packages`) + virtualenv pattern.
- **`--no-python-deps` / `-NoPythonDeps` flag** in `install.sh` + `install.ps1` — operator escape hatch for operators who manage Python deps via virtualenv / conda / system packages, or for CI to avoid the ~1.3GB sentence-transformers download per workflow run.
- **`install_python_deps()` function** in `install.sh` (+ `Install-PythonDeps` in `install.ps1`) — best-effort pip-install of `requirements.txt` after the customization install loop. Idempotent quick-path checks importability before attempting install. Non-fatal failure with operator-facing hint for PEP 668 systems.
- **Local-mode integration test** in `scripts/smoke-install-{bash.sh,pwsh.ps1}` guarded by `SKIP_LOCAL_MODE_INTEGRATION` env var (set by all 3 OS CI workflows to skip the BGE-large download). Operators with sentence-transformers installed run the test locally — invokes `embed.py --mode local`, asserts 1024-d JSON list, asserts all numeric values.
- **[ADR 0001's 2026-05-20 amendment](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0001-crickets-purpose.md#amendment-2026-05-20)** (43 new lines) — the v0.9.2 amendment block following the existing 2026-05-17 amendment shape. WHY narrowing + WHY NOT 4 alternatives + 5 operational changes + 4 load-bearing assumptions with re-audit triggers.

### Changed

- **`skills/memory/scripts/embed.py` rewrite** (109 ins / 115 del; 216 lines net). Removed: `_embed_api()` function + `_VOYAGE_ENDPOINT` / `_VOYAGE_MODEL` constants + dim-truncation logic + `_resolve_mode()`'s API branch + `MEMORY_USE_API_EMBEDDINGS` / `VOYAGE_API_KEY` / `ANTHROPIC_API_KEY` env var reads. Added: `_DEFAULT_LOCAL_MODEL = "BAAI/bge-large-en-v1.5"`, `EMBEDDING_DIM = 1024`, `_resolve_model()` with `AGENT_TOOLKIT_EMBEDDING_MODEL` env var override, informative `ValueError` for `"api"` invocations pointing at v0.9.2 + ADR amendment. CLI `--mode` choices reduced from `["api","local","stub"]` to `["local","stub"]`.
- **`skills/memory/scripts/vec_index.py`** (209 ins / 18 del). Schema dim 384 → 1024. `_open_index()` extended with dim-mismatch detection. `drain_queue()` switched to use `_open_index()` as gating probe so dim-mismatch surfaces from drain. New `rebuild_index()` function + `rebuild` CLI subcommand.
- **`skills/memory/scripts/recall.py` + `vec_index.py` CLI `--mode` choices** reduced from `["api","local","stub"]` to `["local","stub"]` (alignment with embed.py).
- **`install.sh` + `install.ps1`** install Python deps from `requirements.txt` by default (was: not installed at all; operators followed wiki docs to install manually). Same default-on-with-opt-out pattern as `--no-pre-push-hook`.
- **MemoryVault design doc body rewritten in-place** across 12 substantive references (overview, infrastructure, recall engine, dependencies, tech debt #2 + #9, security network surface, reliability, privacy opt-out, latency budgets, project management § DD #7, operations monitoring). Each rewritten section cross-links to ADR 0001's amendment. Document History row 10 captures the rewrite scope. Old dual-mode narrative preserved only in the pre-existing 2026-05-15 / 2026-05-16 / 2026-05-17 Document History rows as historical record.
- **`wiki/how-to/Use-The-Memory-Skill.md` updates** — Prereqs callout updated; § Embedding mode (was "Embedding modes" plural) rewritten with BGE-large + model swap escape hatch; troubleshooting entries for "embedding skipped" + "embedding unavailable" updated for local-only state; offline-capable recall paragraph updated.
- **Design doc parts files** (`write-primitives.md`, `recall-loop.md`) updated to match v0.9.2 state — references to `memory.use_api_embeddings` flag + Anthropic API replaced with single-mode local sentence-transformers narrative + ADR amendment cross-refs.

### Internal

- **Smoke install bash + pwsh tests updated**: all 5 install.sh + 5 install.ps1 invocations pass `--no-python-deps` / `-NoPythonDeps` so CI doesn't pay the ~1.3GB sentence-transformers download × 5 install scenarios × 3 OS per workflow run. Default-mode-resolution test changed from `'api'` expectation to `'local'`; new tests for v0.9.2 `--mode api` ValueError, `EMBEDDING_DIM=1024`, `AGENT_TOOLKIT_EMBEDDING_MODEL` escape hatch, stub-mode 1024-d output, `rebuild` subcommand happy + graceful-skip paths, `_DIM_REGEX` parse correctness.
- **8 commits across plan #18**: `222fea6` (embed.py refactor) + `6f0383b` + `ce5b110` (task-1 CI fixups) + `18941ae` + `fb83437` (task-2 vec_index.py + CI fixup) + `4a9c74a` (task-3 local-mode integration test) + `6633943` (task-4 install scripts) + `1b956f2` (task-5 ADR amendment) + this v0.9.2 release commit.

## [v0.9.0] — 2026-05-17 — Gemini-CLI host removal (host-scope reduction)

Minor — host-scope reduction. **Drops standalone Gemini CLI from supported hosts.** Keeps Claude Code + Antigravity (Gemini-in-Antigravity is a different surface — IDE-level integration, not standalone CLI). Triggered by [ROADMAP item #15](https://github.com/alexherrero/agentm/blob/main/.harness/ROADMAP.md). Implemented as plan #15 (7 tasks across 5 toolkit commits + 1 harness commit). Paired with [`agentm v2.4.0`](https://github.com/alexherrero/agentm/releases/tag/v2.4.0) (doc-only on the harness side).

**Why this shape**: in practice the operator (one person) runs Claude Code + Antigravity. Standalone Gemini CLI was added defensively in v0.1.0 but never grew into the workflow; the Gemini usage that does happen lives inside Antigravity's IDE-level integration. Maintaining a third host destination, dispatch arms in `install.{sh,ps1}`, a third column in `Per-Host-Paths.md`, and three case-arms in every dispatch function was carrying maintenance cost without observed payoff. Plan #7a part 1 (memory skill scaffold, shipped 2026-05-16) was the first new skill that opted out of the three-host scope from day 1; v0.9.0 sweeps the rest of the toolkit to match.

Decision rationale + 4 load-bearing assumptions with re-audit triggers in the new [ADR 0006 — Gemini CLI host removal](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0006-gemini-cli-host-removal.md). ADRs 0001 + 0002 also get amendments (preserve original text + audit trail per the convention established by ADR 0004's 2026-05-16 external-review-handoff amendment).

### Added

- **[ADR 0006 — Gemini CLI host removal](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0006-gemini-cli-host-removal.md)** (1652 words) — full host-scope-reduction rationale with Context (4 forces), Decision (concrete sub-decisions with why-not-the-alternative for each), 5+/4- consequences, 4 load-bearing assumptions with re-audit triggers (Antigravity covers Gemini use cases; operators distinguish toolkit-managed vs unmanaged content; backup-not-hard-delete pattern; Gemini-CLI successor doesn't ship within ~6 months).
- **Legacy `.agents/skills/` + `.gemini/agents/` auto-cleanup primitive** in `install.sh` + `install.ps1`. Detects pre-existing toolkit-managed legacy entries from prior installs (matched against current manifest names); prompts operator with N default (`"Move to backup .agents/skills.crickets-bak.<ts>/ and remove from active install path? [y/N]"`); on opt-in moves (not hard-deletes) to timestamped backups per the pre-push hook backup convention. Non-interactive stdin auto-defaults to N with explanatory notice. New `--no-legacy-cleanup` / `-NoLegacyCleanup` flag suppresses for CI / scripted installs.
- **Validator `REMOVED_HOSTS` dict** in `scripts/validate-manifests.py` — keyed by removed host name → actionable error message that points operator at the v0.9.0 CHANGELOG and clarifies Antigravity (Gemini-in-IDE) stays supported. `require_supported_hosts()` surfaces removed-host errors before unknown-host errors for better next-step text.
- **Smoke install negative-existence assertions** (`scripts/smoke-install-{bash.sh,pwsh.ps1}`) — `.agents/` + `.gemini/` MUST NOT exist after install. Catches regressions if the gemini-cli dispatch arms ever come back. Two new automated tests: `--no-legacy-cleanup` flag suppression + validator-rejects-gemini-cli with v0.9.0 message (bypasses normal walk via importlib inline driver for in-isolation testing).
- **ADR amendments** preserving original ADR text + audit trail: [0001-crickets-purpose](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0001-crickets-purpose.md) (Amendment 2026-05-17) + [0002-evaluator-design](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0002-evaluator-design.md) (Amendment 2026-05-17). Same shape as ADR 0004's 2026-05-16 amendment for external-review-handoff.
- **MemoryVault parent design Document History row 8** noting the fleet-wide sweep is done — closes the row-7 thread opened 2026-05-16 ("until #15 sweeps them in one coordinated patch" → "v0.9.0 swept them"). Memory skill's architecture is unchanged; host-scope correction is operator-driven implementation detail, not a parent-design pivot.

### Changed

- **Every customization manifest** now ships with `supported_hosts: [claude-code, antigravity]`: 4 skills (`pii-scrubber`, `dependabot-fixer`, `ship-release`, `design`) + 1 agent (`evaluator`) + 1 bundle (`example-bundle`) + `AGENTS.md` schema example. Memory skill was already correct (shipped post-#15-decision in plan #7a part 1 task 1). Hooks (`kill-switch`, `steer`, `commit-on-stop`) were already `[claude-code]`-only — no change.
- **Validator `HOST_ENUM`** tightened: `{claude-code, antigravity, gemini-cli}` → `{claude-code, antigravity}`. Any manifest still listing `gemini-cli` errors with the v0.9.0 CHANGELOG-pointer message.
- **Installer dispatch arms** in `install_skill` / `install_hook` / `install_agent` (both `install.sh` + `install.ps1`) dropped the `gemini-cli` case-arms; collapsed `antigravity|gemini-cli` no-hook-surface arms to `antigravity` only.
- **Managed parents** (`MANAGED_PARENTS` / `$ManagedParents`) dropped `.agents/skills` + `.gemini/agents` — `--update` true-sync no longer touches those paths.
- **`Per-Host-Paths.md`** Quick Reference table dropped the 3rd column; revisit-triggers updated.
- **`Manifest-Schema.md`** allowed-values description tightened to `[claude-code, antigravity]`; 2 example manifests updated.
- **`Customization-Types.md`** Hosts column dropped gemini-cli across all rows; implementation-status table notes the v0.9.0 removal per row.
- **`Installer-CLI.md`** `--update` wipe-set updated; new `--no-legacy-cleanup` flag documented; sibling-tool collision note narrowed; legacy-cleanup [!NOTE] block added.
- **How-tos swept**: `Add-A-Skill.md` + `Add-A-Bundle.md` (manifest examples) + `Install-Into-Project.md` (`ls` verifications + `--update` narrative) + `Use-The-Design-Skill.md` ("three hosts" → "both supported hosts") + `Use-The-Evaluator.md` (rubric example).
- **Tutorial** `01-First-Customization.md` swept: manifest example + installer output + `ls` verifications + `--update` output + "what you learned" summary all aligned with 2-host scope.
- **MemoryVault parent design + 3 part files** (`memoryvault.md` + `write-primitives.md` + `recall-loop.md` + `reflection-and-recovery.md`) updated: manifest examples + "3 host destinations" → "2 host destinations" + cross-links to ROADMAP #15 + ADR 0006.
- **`README.md`** mermaid diagram dropped `.agents/skills/` box; "What's inside" version bumped `v0.8.1 → v0.9.0`; ROADMAP #15 + ADR 0006 cross-link added.
- **`skills/memory/SKILL.md` body** host-scope-rationale paragraph updated to past-tense post-#15 framing.
- **Wiki Sidebar + Home** gained ADR 0006 link in the Decisions section.

### Removed

- **Standalone Gemini CLI host support** entirely. The toolkit no longer dispatches to `.agents/skills/<name>/` (skills) or `.gemini/agents/<name>.md` (agents). Antigravity (Gemini-in-IDE) stays as a supported host — different surface than standalone CLI.
- **`.agents/skills/` + `.gemini/agents/` install destinations**. Pre-existing user installs with these dirs trigger the interactive legacy-cleanup-with-confirmation flow at next install time.

### Internal

- First **dogfood-driven host-scope reduction** in toolkit history. Pattern: surface the gap during real work (memory skill plan #7a part 1 task 1 chose 2-host scope; #15 added to ROADMAP same session); plan + execute the cross-cutting sweep across installer + manifests + tests + wiki + ADRs; ship as coordinated cross-repo MINOR release pair. 7-task plan, 5 toolkit commits (e1b477e + 5af1a59 + b216043 + 13109fa + 7a4162f) + 1 harness commit (the paired v2.4.0 doc-only update).
- **Defense-in-depth against regressions** active across multiple layers: validator's `REMOVED_HOSTS` dict catches manifest re-additions; smoke-install negative-existence assertions catch installer dispatch re-additions; `--no-legacy-cleanup` flag test catches flag-plumbing regressions; HOST_ENUM tightening catches enum re-admissions.
- **5 ADR amendments total** since toolkit shipped — pattern: append amendment at the bottom of the existing ADR rather than rewriting (per ADR 0004's 2026-05-16 amendment shape). This commit's amendments (0001 + 0002) bring the total to ADR 0001 amended × 1, ADR 0002 amended × 1, ADR 0004 amended × 1.
- **Operators with pre-v0.9.0 installs** see the interactive cleanup prompt at next install. Backup directories accumulate at `.agents/skills.crickets-bak.<ts>/` if operator opts in repeatedly across multiple install runs; GC recipe (`find .agents/ -name 'skills.crickets-bak.*' -mtime +30 -exec rm -rf {} \;`) documented in ADR 0006 + the Installer CLI reference. Auto-deletion of user filesystem is deliberately deferred — operators validate the backup before manually `rm -rf`ing.

## [v0.8.1] — 2026-05-16 — `/design` external-review-handoff option (dogfood-driven amendment)

Patch — additive only, no breaking changes. Adds an **external-review-handoff option** as an alternative to the block-by-block inline review in the `/design` skill. Dogfood-driven amendment from plan #6's first real design exercise (MemoryVault, design doc at `wiki/explanation/designs/memoryvault.md`): the 6-chunk inline walk of a ~7200-word design surfaced a real UX gap. Antigravity IDE's native inline-comment UI + Gemini-applies-comments pattern is dramatically better for review-style work on long content; the new option lets operators hand off to that workflow.

Three skill points get the option:

- `/design author` Step 5 (alternative to "Ready for review" inline transition)
- `/design author` Step 6 (alternative to per-section Approve/Revise/Skip walk on `Status: review` docs)
- `/design translate` Step 4 (alternative to inline Reshape commands on proposed part split)

Paired with [`agentm v2.3.1`](https://github.com/alexherrero/agentm/releases/tag/v2.3.1), which adds the same external-review-handoff option to the harness's `/plan` phase. Shared template, shared workflow shape, shared cleanup discipline across both repos.

### Mechanics

1. **Pre-handoff snapshot** at `<target-doc>.pre-handoff-<YYYYMMDDhhmmss>.md` — full copy of the doc as it stands when the operator picks "Hand off". Claude uses this on resume to diff against the externally-revised version.
2. **Transfer-context file** at `<project>/.harness/transfer/<doc-slug>-<YYYYMMDDhhmmss>.md` from the new template at `skills/design/templates/transfer-context.md`. Inlines: operator intent, recent decisions to honor, dev-flow conventions (since Antigravity-Gemini won't see device-global `~/.claude/CLAUDE.md`), doc-type-specific guardrails (10-section template lock, 11 QA sub-attrs N/A-with-rationale discipline, Status lifecycle, Visibility routing, Document History append-only), and explicit MUST-NOT rules to prevent silent drift.
3. **Handoff prompt** output to the operator with explicit Antigravity steps: open target doc + transfer-context, add inline comments via Antigravity's native UI, ask Gemini to apply per the transfer-context. Gemini revises + writes a change-summary log at `<target-doc>.diff.md`.
4. **Resume flow** (`/design author <slug> --resume-external-review` or natural "review complete on <slug>"): Claude reads revised doc + change-summary log, diffs against pre-handoff snapshot, surfaces findings (applied changes / frontmatter modifications / "Recent decisions" overrides / Gemini's adjacent-issue suggestions), asks Accept / Iterate / Discard. Accept archives snapshot + transfer-context to `.harness/transfer/_archive/`; Iterate regenerates transfer-context for another round; Discard restores from snapshot.

Decision rationale captured in the new [ADR 0004 amendment (2026-05-16)](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0004-design-skill.md#amendment--2026-05-16-v081-external-review-handoff-option) covering: rejection of the comment-marker-convention alternative (Antigravity has native inline-comment UI; inventing a marker convention adds friction); pre-handoff snapshot as the silent-drift safety net; multi-round iteration support via transfer-context regeneration. Includes 4 load-bearing assumptions with explicit re-audit triggers.

### Added

- **`skills/design/SKILL.md`** — new `#### External-review handoff (alternative to inline block-by-block review — added in v0.8.1)` section (~80 lines) under `/design author` documenting when the option is offered, what the skill does on handoff, the transfer-context generation, the handoff prompt output, and the resume flow with diff-on-resume + Accept/Iterate/Discard. `/design author` Step 5 + Step 6 + `/design translate` Step 4 each gain the new option as an alternative branch.
- **`skills/design/templates/transfer-context.md`** — NEW template (~110 lines) defining the handoff artifact's structural shape. Placeholders for `DOC_TITLE` / `DOC_TYPE` / `OPERATOR_INTENT_PARAGRAPH` / `RECENT_DECISIONS_BULLETS` / `INLINED-CONVENTIONS-dev-flow` / `INLINED-GUARDRAILS-FOR-{DOC_TYPE}` get filled at handoff time. Includes explicit MUST-NOT list (don't change frontmatter; don't add new sections; don't remove sections; don't modify pre-handoff Document History rows; don't revert "Recent decisions to honor" without explicit override comment; don't apply silent improvements beyond inline comments).
- **`wiki/how-to/Use-The-Design-Skill.md`** — new "Scenario 4 — External-review handoff (long-doc Antigravity-Gemini workflow, v0.8.1+)" walked end-to-end. Includes decision rubric (when to pick external vs. inline) + 5-step worked flow + trade-offs (context-switch overhead; silent-drift risk; artifacts to manage).
- **[ADR 0004 amendment (2026-05-16)](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0004-design-skill.md#amendment--2026-05-16-v081-external-review-handoff-option)** — captures the dogfood-driven framing, the decision + rationale + alternatives-rejected, 5+/5- consequences, 4 load-bearing assumptions with re-audit triggers (Gemini respects MUST-NOT list / regeneration prevents stale-context drift / snapshot+diff catches silent drift / operators tolerate context-switch overhead).

### Changed

- `README.md` "What's inside" — version bump `v0.8.0 → v0.8.1` (no row change; the new option is captured under the existing `/design` skill row).

### Internal

- Implementation lives entirely in skill body documentation + template content + how-to + ADR. No script changes, no manifest changes, no installer changes. The skill body documents what the agent does at handoff time; the agent reads the skill body + executes the flow.
- First dogfood-driven amendment to a shipped toolkit skill. The pattern: ship v1, dogfood on a real exercise, surface gaps, ship a small patch with the amendment captured in the ADR. Re-audit triggers in the amendment fire after the next 3-5 real external-review handoffs.

## [v0.8.0] — 2026-05-15 — `/design` skill: human-facing design pipeline → agent execution handoff

The first toolkit skill that ships its own custom multi-stage workflow. The `/design` skill walks a human through a precise 10-section design-doc template, gates on review approval, splits the approved design into structural parts, and generates one `PLAN.md` per part for the harness's `/work` + `/review` flow to execute. Published designs surface in `wiki/Home.md` as the canonical "Why we built X" entry point.

Three sub-commands:

- **`/design author <slug> [--visibility]`** — interactive section-by-section authoring of the 10-section template (Frontmatter + Context + Design + Alternatives Considered + Dependencies + Migrations + Tech Debt & Risks + Quality Attributes [11 sub-attrs] + Project management + Operations + Document History). Forces explicit N/A-with-rationale on each Quality Attribute sub-attr. Drives Status `draft → review → final`.
- **`/design translate <slug>`** — consumes a `Status: final` design doc and proposes a structural-part split (one part per Detailed Design subsection by default; grouping rule for tightly-coupled subsections; ~6-part soft cap with `--allow-large-design` override). Human approves via table with Reshape (merge/split/rename/reorder) sub-loop. Writes `<doc-dir>/parts/<part-slug>.md` per part with inherited frontmatter + part-specific fields (`parent_design`, `part_slug`, `dependencies`, `estimated_scope`).
- **`/design sequence <slug>`** — topologically sorts parts (Kahn's BFS with deterministic alphabetical tie-breaking; cycle detection) and generates one `PLAN.md` per part using the harness's existing `templates/PLAN.md` shape. First part activates at `<project>/.harness/PLAN.md`; subsequent parts queue at `<project>/.harness/designs/<doc-slug>/queued-plans/<part-slug>.PLAN.md`. Until v2.3.0 of the harness installs alongside, operators manually promote next queued plan via `mv`; v2.3.0's `/release` §1b auto-promotes.

Stage 5 (per-part execution) reuses the harness's existing `/work` + `/review` flow — no new execution primitives. The harness's deterministic gates + adversarial-reviewer + evaluator (v0.6.0) + kill-switch/steer/commit-on-stop (v0.7.0) all participate in the per-part execution loop.

Paired with [`agentm v2.3.0`](https://github.com/alexherrero/agentm/releases/tag/v2.3.0), which lands the harness-side `/release` §1b lifecycle hook (plan promotion + design `final → launched` Status transition + `wiki/Home.md` + `_Sidebar.md` surfacing for launched published designs) and `/setup` §7 scaffolding for the `wiki/explanation/designs/` landing dir.

Decision rationale captured in the new [ADR 0004 — Design skill design](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0004-design-skill.md): 7 locked design calls with rationale + "why not the alternative" + 5 positive / 5 negative consequences + 4 load-bearing assumptions with explicit re-audit triggers.

### Added

- **`skills/design/SKILL.md`** — full skill spec (692 lines) covering all three sub-commands with input contracts / step-by-step flows / tool allowlists / hard gates / worked examples / failure modes / anti-patterns. Manifest: `name: design`, `kind: skill`, `supported_hosts: [claude-code, antigravity, gemini-cli]`, `version: 0.1.0`, `install_scope: project`.
- **`skills/design/templates/design-doc.md`** — locked 10-section template (299 lines). User-provided structure codified verbatim 2026-05-14, with Alternatives Considered added same day. Each section has an italic prompt + HTML-comment guidance covering "what goes here" + "what N/A looks like" per the locked design call that Quality Attributes force explicit N/A.
- **`wiki/how-to/Use-The-Design-Skill.md`** — practical recipe (1741 words). At-a-glance table; when-to-reach-for-`/design`-vs-`/plan` decision table; three worked scenarios end-to-end (blank-slate feature design with Reshape demo; mid-execution revision with `--force-replace`; confidential design routing to `.harness/designs/`); Status lifecycle table; wiki integration explanation; manual-equivalents for Antigravity + Gemini CLI; 5 troubleshooting scenarios.
- **[ADR 0004 — Design skill design](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0004-design-skill.md)** — captures Context (4 forces driving the new primitive + 7 open design questions resolved 2026-05-14), Decision (7 locked design calls: hybrid decomposition; 10-section template locked verbatim; design doc as canonical wiki entry; Status lifecycle 4-state machine; Visibility routing; one-PLAN.md-per-part; skill ships in toolkit not harness; tool allowlist; mid-execution audit-trail via Document History), Consequences (5+/5-/4 load-bearing assumptions with re-audit triggers tied to plans #7 + #8 first-dogfood-surfacing-gaps + retrospective #12).
- **First real consumer of multi-stage skill workflow** in the toolkit. Earlier skills (`pii-scrubber`, `dependabot-fixer`, `ship-release`) ship a single workflow; the `evaluator` agent ships a single grading contract; the base hooks ship single-event triggers. `/design` is the first toolkit customization with multiple sub-commands that hand off between each other to drive a multi-stage workflow.

### Changed

- **README.md** — `What's inside (v0.7.0)` → `(v0.8.0)`; new row in the inventory table for the `design` skill with input → output one-liner noting the three sub-commands + the wiki surfacing trigger; new bullet in "Adding your own customizations" for Use-The-Design-Skill.
- **`wiki/Home.md`** — `🔧 Trying to do something specific?` section gains a Use-The-Design-Skill row; `💡 Architecture decisions` gains ADR 0004 row.
- **`wiki/_Sidebar.md`** — `🔧 How-to` + Decisions lists both extended with new entries.
- **`wiki/reference/Customization-Types.md`** — "When to use a skill vs. command vs. agent" table's skill row gains `design` + `pii-scrubber` as concrete example links.
- **`scripts/smoke-install-{bash,pwsh}.{sh,ps1}`** — expected-files list +6 entries (design/SKILL.md + design/templates/design-doc.md × 3 host destinations); idempotent re-run assertions extended.

### Internal

- **6-task implementation in `agentm/.harness/PLAN.md` plan #6** (crickets-side): task 1 (lock template + scaffold skill home); task 2 (`/design author` 192-line body); task 3 (`/design translate` 240-line body); task 4 (`/design sequence` 201-line body); task 6 (docs pass — how-to + ADR + cross-refs). Task 5 landed in the harness (`/release` §1b lifecycle hook). Task 7 is this release pair.
- **First real consumer of `kind: skill` with templates/ subdir.** Earlier skills don't ship templates because they don't author files at runtime. The design skill's `/design author` consumes `templates/design-doc.md` to seed new design docs. The skill dir's `cp_managed_dir` install handles the templates/ subdir transparently — no installer changes needed.
- **All five toolkit gates green on every commit** in the v0.7.0..v0.8.0 range. Soft length warnings on the new how-to (1741w) and ADR (2266w) explicitly accepted per the codified dev-flow convention from `~/.claude/CLAUDE.md`: comprehensive content (three worked scenarios + Quality Attributes guidance + Operations guidance + troubleshooting) is load-bearing for design-skill discoverability; splitting would fragment the reader experience.

[v0.8.0]: https://github.com/alexherrero/crickets/releases/tag/v0.8.0

## [v0.7.0] — 2026-05-14 — Three base operator-control hooks + first-class `kind: hook` installer support

Three new hook customizations for long-running Claude Code sessions, lifted from the cwc-long-running-agents pattern:

- **`kill-switch`** — `touch .harness/STOP` to halt all tool calls; `rm` to resume. PreToolUse hook, exit 2 + halt-message stderr.
- **`steer`** — write `.harness/STEER.md` with a "do it this way instead" instruction; next tool call picks it up (contents → agent context); file renamed to `STEER.consumed-<iso-ts>.md` for audit trail.
- **`commit-on-stop`** — Stop-event hook; if working tree is dirty at turn-end, creates `auto-save/<iso-ts>` branch and commits the work there. Returns HEAD to original branch with a clean tree. Never modifies the current branch; never pushes to remote.

Paired with [`agentm v2.2.0`](https://github.com/alexherrero/agentm/releases/tag/v2.2.0), which adds new optional sections to `/work` and `/release` phase specs documenting how to dispatch the three hooks alongside the existing phase workflow. The harness still works standalone without the toolkit — the new sections graceful-skip when crickets is absent.

**First real consumer of `kind: hook`** in the toolkit's manifest schema. This release lands first-class `kind: hook` installer support: per-host paths dispatch (`.claude/hooks/<name>.{sh,ps1}`) **plus** idempotent deep-merge of each hook's `settings-fragment-{bash,pwsh}.json` into `.claude/settings.json` via a new Python helper. Same dogfood pattern as `kind: agent` in v0.6.0 — building real hooks forces the installer + validator + per-host paths machinery end-to-end.

Decision rationale captured in the new [ADR 0003 — base operator-control hooks](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0003-base-operator-hooks.md): per-repo file locations (device-scope deferred); STEER.md audit-trail rename (not delete); safety-branch (not current-branch) for commit-on-stop; Stop-event-only triggers for v0.7.0 (N-consecutive-errors deferred); alphabetical-install-order hook ordering (kill-switch fires before steer in PreToolUse — load-bearing invariant); claude-code-only host scope (Antigravity + Gemini CLI documented as manual equivalents); Python helper for settings.json merge (not jq — reuses python3 prereq).

### Added

- **`hooks/kill-switch/`** — operator emergency halt. PreToolUse, matcher `.*`, timeout 5s. Manifest + bash + pwsh scripts + bash/pwsh settings fragments. `touch .harness/STOP` → exit 2 + halt-message stderr (Claude Code surfaces to agent + blocks tool call). `rm` to resume.
- **`hooks/steer/`** — mid-run redirect. PreToolUse, matcher `.*`, timeout 5s. Writes `.harness/STEER.md` → contents on stdout (Claude Code injects into next tool call's context) + file renamed to `.harness/STEER.consumed-<iso-ts>.md` for audit trail.
- **`hooks/commit-on-stop/`** — safety-branch commit at session end. Stop event, matcher `.*`, timeout 30s. Dirty tree → stash → create `auto-save/<iso-ts>` branch → switch + pop + commit with greppable message `auto-save: stop at <ts> on branch <original-branch>` → switch back to original branch with clean tree. Identity scoped to single commit via `git -c user.email=commit-on-stop@crickets.local`; gpg signing disabled.
- **First-class `kind: hook` installer dispatch** across both installers (`install.sh` + `install.ps1`). New `--hook` / `-Hook` flag (mirrors `--skill` / `--agent`); `install_hook` / `Install-Hook` helper dispatches per host (claude-code only in v0.7.0; antigravity + gemini-cli warn-and-skip — no first-class hook surface today); `install_standalone_hooks` / `Install-StandaloneHooks` walker iterates `hooks/*/hook.md`; bundle loops extended to dispatch inner-bundle hooks from `bundles/<b>/hooks/<n>/hook.md`.
- **`scripts/merge-settings-fragment.py`** — new Python helper for idempotent deep-merge of hook settings fragments into target `.claude/settings.json`. Reads existing settings.json (or `{}` if missing); for each `hooks.<event>` in the fragment, dedups on the first inner hook's `command` field; appends only new entries to the existing array; preserves all other top-level keys (user's `permissions`, third-party hooks, etc.). Uses `Path.as_posix()` for cross-platform output normalization. Idempotent on re-run.
- **MANAGED_PARENTS extended** with `.claude/hooks` in both bash + pwsh installers for true-sync `--update` orphan cleanup. **`.claude/settings.json` is NOT a managed parent** — it's user-state-merged; the toolkit re-merges its fragments idempotently each install run.
- **`validate-manifests.py` knows hooks** — new `validate_standalone_hook` walker; `hooks/*/hook.md` discovery; bundle `check_contents` handles `kind=hook` (resolves to `bundle_dir/hooks/<n>/hook.md`); for claude-code in `supported_hosts`, asserts four companion files exist (`<name>.sh` + `<name>.ps1` + `settings-fragment-bash.json` + `settings-fragment-pwsh.json`); summary line counts hooks.
- **[ADR 0003 — base operator-control hooks](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0003-base-operator-hooks.md)** — captures Context (3 forces driving the new primitives + 7 open design questions resolved), Decision (7 locked design calls), Consequences (5 positive + 6 negative + 5 load-bearing assumptions with explicit re-audit triggers).
- **[How to use the base hooks](https://github.com/alexherrero/crickets/blob/main/wiki/how-to/Use-The-Base-Hooks.md)** — practical recipe with at-a-glance reference table, when-to-reach-for-each decision table, three worked scenarios (halt runaway loop, mid-run redirect, crash recovery with 3 recovery options), hook-ordering invariant, file conventions, cleanup patterns, manual equivalents for Antigravity + Gemini CLI, and a 5-section troubleshooting guide.
- **`--hook <name>` / `-Hook <name>` flag** for selective install. Mirrors the existing `--skill` / `--agent` flags. Documented in the [Installer-CLI reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Installer-CLI.md).
- **`smoke-install-{bash,pwsh}.{sh,ps1}` + `check-integrity-{bash,pwsh}.{sh,ps1}`** extended for the hook kind: expected-files list gains 4 new destinations (`.claude/hooks/{kill-switch,steer,commit-on-stop}.{sh,ps1}` + `.claude/settings.json`); idempotent re-run + `--update` assertions extended (re-running settings.json merge reports "kept (fragment entries already present)", treating "merged on re-run" as a regression); new integrity sections validate `.claude/hooks/` shape (only `.sh`/`.ps1` files; `.sh` scripts executable on POSIX) and `.claude/settings.json` parses + hooks shape valid.

### Changed

- **[Customization Types reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Customization-Types.md)** — `hook` row in the implementation-status table flipped from ⚠️ "not yet supported" to ✅ "v0.7.0 supported (claude-code only)"; bundle row notes `skill`, `agent`, and `hook` kinds are all wired inside bundles as of v0.7.0; "What it is" column links to the new how-to with the three concrete examples.
- **[Installer CLI reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Installer-CLI.md)** — Quick Reference + Synopsis + Flags table gain `--hook` / `-Hook`; Installed-paths table gains 3 new rows (`.claude/hooks/<name>.sh` POSIX + `.claude/hooks/<name>.ps1` Windows + `.claude/settings.json` idempotent-merge entry); `--update` parent list extended with `.claude/hooks`; sibling-tool collision note updated for hooks.
- **[Home](https://github.com/alexherrero/crickets/blob/main/wiki/Home.md) + [Sidebar](https://github.com/alexherrero/crickets/blob/main/wiki/_Sidebar.md)** — new how-to row + ADR 0003 row in their reader-intent sections.
- **README "What's inside" table** — bumped from `v0.6.0` framing to `v0.7.0`; three new hook rows added with one-line descriptions of trigger + effect; "Adding your own customizations" list gains Use-The-Base-Hooks link.

### Internal

- **4-task implementation in `agentm/.harness/PLAN.md`** plan #4 (crickets-side): task 1 (kind=hook installer + settings.json merge with fixture); task 2 (author the three hooks, replacing the fixture); task 4 (documentation pass — how-to + ADR + cross-refs). Task 3 landed in the harness (the `/work` + `/release` graceful-skip sections + `EXTERNAL_CUSTOMIZATIONS` extension).
- **Two real cross-platform bugs surfaced + fixed via CI** during plan #4: (1) commit b9d8c79 passed Linux + Mac but failed Windows because Python's `Path.__str__()` returns native-separator paths on Windows (`.claude\settings.json` not `.claude/settings.json`); fix in commit 8918967 uses `Path.as_posix()` for display output. (2) PII guardrail caught `commit-on-stop@crickets.local` synthetic commit identity as a false-positive email match in commit b9d8c79's pre-push; added `@crickets\.local` to both `scripts/check-no-pii.sh` allowlist patterns and `.gitleaks.toml` allowlist regexes. Third such cross-platform-byte-difference fix in project history (after LC_ALL=C sort + CRLF/sha256sum from plan #1).
- **commit-on-stop scope reduction from plan**: ships **Stop event only** for v0.7.0; the N-consecutive-errors trigger (`PostToolUse` with state-tracking + `COMMIT_ON_STOP_ERROR_THRESHOLD` env var) is deferred to a follow-up plan. Stop covers the load-bearing case (session end with uncommitted work); the N-errors variant requires hook-side state machinery that's significantly more complex.
- **First real consumer of `kind: hook`** in the toolkit's manifest schema. Future hook customizations drop into the same installer + validator + per-host paths machinery; the hook kind is no longer a future-proofing stub.

[v0.7.0]: https://github.com/alexherrero/crickets/releases/tag/v0.7.0

## [v0.6.0] — 2026-05-13 — `evaluator` agent + first-class `kind: agent` installer support

First customization beyond skills: the `evaluator` sub-agent — a read-only fresh-context grader that takes an artifact reference and an explicit rubric, returns a structured `PASS` / `NEEDS_WORK` verdict with per-rubric-item reasoning. Tool allowlist is `[Read, Glob, Grep]` only (no `Bash`, no `Write`, no `Edit`) so the "fresh context that never saw the build" framing is structurally protected.

Paired with [`agentm v2.1.0`](https://github.com/alexherrero/agentm/releases/tag/v2.1.0), which adds a new optional §3b "evaluator augmentation" section to `/review` documenting how to dispatch the evaluator alongside the existing `adversarial-reviewer`. The two are complementary, not competing: adversarial finds defects ("the code contains bugs"); evaluator grades against an explicit rubric ("did this satisfy claims 1–5?"). The harness still works standalone without the toolkit installed — the §3b section graceful-skips when `crickets` is absent.

Decision rationale captured in the new [ADR 0002 — evaluator design](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0002-evaluator-design.md): standalone agent in the toolkit (not a harness primitive); tight read-only allowlist (no `Bash` → caller pre-runs tests and supplies output as artifact); caller-supplied inline rubric (no `rubric.md` file convention); coexist with adversarial-reviewer rather than replacing; structured PASS/NEEDS_WORK output mirroring adversarial-reviewer's structured-output convention.

### Added

- **`agents/evaluator.md`** — the fresh-context grader. Frontmatter (`kind: agent`, `supported_hosts: [claude-code, antigravity, gemini-cli]`, `version: 0.1.0`, `install_scope: either`); body with Purpose / When to reach / Tool allowlist + rationale / Input contract (ARTIFACT + RUBRIC labeled sections) / Output contract (PASS or NEEDS_WORK header + per-rubric-item PASS/FAIL line + Verdict line) / Workflow (5 steps) / 4 Failure modes with literal output templates (input contract violation / artifact unreadable / rubric item unfalsifiable / rubric item out of scope) / 7 Anti-patterns / 2 Worked examples (one PASS with 4-item rubric against parser code/tests/spec, one NEEDS_WORK finding scope creep + untested code path).
- **First-class `kind: agent` installer dispatch** across both installers (`install.sh` + `install.ps1`). New `--agent` / `-Agent` flag mirrors `--skill`; new `install_agent` / `Install-Agent` helper dispatches per the locked per-host paths table — claude-code → `.claude/agents/<name>.md` (single file via `cp_managed`); antigravity → `.agent/skills/<name>/SKILL.md` (sub-agent-as-skill wrap); gemini-cli → `.gemini/agents/<name>.md` (single file). New `install_standalone_agents` / `Install-StandaloneAgents` walker iterates `agents/*.md`. Bundle loops extended to dispatch inner-bundle agents from `bundles/<bundle>/agents/*.md`.
- **`MANAGED_PARENTS` extended** with `.claude/agents` + `.gemini/agents` (symmetric with the harness's managed-parents list) for true-sync `--update` orphan cleanup of toolkit-managed agent files. Sibling-tool collision note added to [Installer-CLI reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Installer-CLI.md): when both repos are installed into the same target, the later-run installer's `--update` wins the parent dir per the existing pattern (which already applied to `.claude/skills/` etc.).
- **`validate-manifests.py` knows agents** — new `validate_standalone_agent` checker; `agents/*.md` walk in main; bundle `check_contents` handles `kind: agent` (resolves to `bundle_dir/agents/<name>.md`); inner-bundle agents validated with relaxed schema (name + description only); summary line counts agents alongside bundles and skills.
- **[ADR 0002 — evaluator design](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0002-evaluator-design.md)** — captures Context (3 forces driving the new primitive), Decision (5 locked design calls), Consequences (5 positive + 4 negative + 3 load-bearing assumptions with re-audit triggers).
- **[How to use the evaluator](https://github.com/alexherrero/crickets/blob/main/wiki/how-to/Use-The-Evaluator.md)** — practical recipe with the dispatch prompt template, three worked rubrics (code-change for `/review`, docs-rubric for `/release`, release-readiness pre-tag check), output interpretation, four common failure modes with symptoms + fixes, and the tool-allowlist rationale.
- **`--agent <name>` / `-Agent <name>` flag** for selective install. Mirrors the existing `--skill` / `-Skill` flag. Documented in [Installer-CLI reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Installer-CLI.md).
- **`scripts/smoke-install-{bash,pwsh}.{sh,ps1}` + `check-integrity-{bash,pwsh}.{sh,ps1}`** extended for the agent kind: expected-files list gains 3 new destinations (`.claude/agents/evaluator.md`, `.agent/skills/evaluator/SKILL.md`, `.gemini/agents/evaluator.md`); new integrity section validates agent `.md` frontmatter; new integrity section catches stray subdirs / non-`.md` files under agent managed parents; idempotent re-run + `--update` assertions extended to the agent path.

### Changed

- **[Customization Types reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Customization-Types.md)** — `agent` row in the implementation-status table flipped from ⚠️ "not yet supported" to ✅ "v0.6.0 supported"; bundle row notes both `skill` and `agent` kinds are now wired inside bundles. "When to use" table's evaluator example now links to the how-to.
- **[Installer CLI reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Installer-CLI.md)** — Quick Reference + Synopsis + Flags table gain `--agent` / `-Agent`; Installed-paths table gains rows for `.claude/agents/<name>.md` + `.gemini/agents/<name>.md`; sibling-tool collision note added.
- **[Home](https://github.com/alexherrero/crickets/blob/main/wiki/Home.md) + [Sidebar](https://github.com/alexherrero/crickets/blob/main/wiki/_Sidebar.md)** — new how-to and ADR 0002 rows in their reader-intent sections.
- **README "What's inside" table** — bumped from `v0.1.0` framing to `v0.6.0`; new evaluator agent row added with one-line description noting its role at `/review` + feed to design skill + quality-gates bundle.

### Internal

- **4-task implementation in `agentm/.harness/PLAN.md`** plan #3 (crickets-side): task 1 (installer + validator + smoke/integrity scripts for `kind: agent`); task 2 (author the evaluator body, replacing the task-1 fixture); task 4 (documentation pass — how-to + ADR + cross-refs). Task 3 landed in the harness (the `/review` §3b section + `EXTERNAL_SKILLS` → `EXTERNAL_CUSTOMIZATIONS` rename).
- **First real consumer of `kind: agent`** in the toolkit's manifest schema. Future agent customizations drop into the same installer + validator + per-host paths machinery; the agent kind is no longer a future-proofing stub.

[v0.6.0]: https://github.com/alexherrero/crickets/releases/tag/v0.6.0

## [v0.5.0] — 2026-05-12 — Initial public release: sibling toolkit for `agentm`

First public release of `crickets` — a sibling repo to [`agentm`](https://github.com/alexherrero/agentm) holding personal agent customizations (skills, sub-agents, hooks, MCP servers, slash commands, bundles, etc.) that ride on top of the harness's phase-gated workflow. Released alongside [`agentm v2.0.0`](https://github.com/alexherrero/agentm/releases/tag/v2.0.0), which migrated `dependabot-fixer` + `ship-release` here as part of the split. Version chosen as `v0.5.0` (rather than a fresh `v0.1.0`) because the first cut already ships substantial scope — full Diátaxis wiki, three skills, an example bundle, three-OS CI matrix, byte-identical shared install plumbing, and three-layer PII guardrails — so `v0.5.0` signals the toolkit's actual maturity at launch.

The split decision and its rationale are captured in two parallel ADRs: [crickets ADR 0001](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0001-crickets-purpose.md) (this repo, purpose + scope framing) and [agentm ADR 0006](https://github.com/alexherrero/agentm/blob/main/wiki/explanation/decisions/0006-crickets-split.md) (harness side, parity-tax + harness-identity rationale).

### Added

- **Repo scaffold** — 12 customization-type subdirs (`skills/`, `commands/`, `agents/`, `hooks/`, `mcp-servers/`, `bundles/`, `status-line/`, `output-styles/`, `workflows/`, `rules/`, `snippets/`, `settings-fragments/`) covering every primitive the three supported hosts know about. Plus `lib/install/` (shared install plumbing), `scripts/` (validators + CI helpers + PII detector), `templates/hooks/` (pre-push hook template), `wiki/` (Diátaxis-shaped dogfood docs), and `.github/workflows/`. Top-level files: `LICENSE` (MIT), `.gitignore`, `.gitleaks.toml` (gitleaks config with allowlist for the `alexherrero` public handle + RFC 2606 reserved domains + NANP fiction phone numbers + placeholder strings), `README.md`, `AGENTS.md` (universal entry), `CLAUDE.md` (Claude Code overlay), `CONTRIBUTING.md` (full PII guardrails section + local-gate commands + override protocol), and this `CHANGELOG.md`.
- **Working installers** — `install.sh` (POSIX bash) and `install.ps1` (PowerShell 7+). Flags: `--bundle <name>`, `--skill <name>`, `--all` (default), `--update`, `--no-pre-push-hook`, `--help`. Both source the shared install primitives from `lib/install/` (byte-identical with `agentm/lib/install/`). Discovery walks `bundles/*/bundle.md` + `skills/*/SKILL.md`, reads each manifest's YAML frontmatter, dispatches each primitive to the right host-specific path per the [Per-Host Paths reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Per-Host-Paths.md). `--update` mode runs `sync_managed_parents` (true-sync wipe-and-recreate) on `.claude/skills/`, `.agent/skills/`, `.agents/skills/`. Pre-push hook installation is on by default; `--no-pre-push-hook` opts out. Backs up existing non-matching `.git/hooks/pre-push` to `.crickets-bak.<timestamp>` rather than clobbering.
- **Manifest schema + validator** — every customization carries YAML frontmatter with required fields `name`, `description`, `kind`, `supported_hosts`, `version`; optional fields `install_scope` (`user` | `project` | `either`) and `deprecated`. Bundles additionally require `contents`. The `kind` enum has 12 entries covering every customization type. `scripts/validate-manifests.py` walks the repo, parses each manifest, asserts schema conformance + that bundle `contents` resolve inside the bundle dir, exits non-zero with `file:line` on first failure. See the [Manifest Schema reference](https://github.com/alexherrero/crickets/blob/main/wiki/reference/Manifest-Schema.md).
- **PII guardrails (three enforcement layers, since this repo is public).**
  - **`scripts/check-no-pii.sh`** — bash regex scanner catching email addresses, personal paths (`/Users/<name>/`, `C:\Users\<name>\`, `/home/<name>/`), API key shapes (OpenAI, GitHub, GitLab, AWS), and US phone numbers. Configurable allowlist for known-safe matches (e.g. the public `alexherrero` handle). Modes: `--all` (whole tree), `--staged` (staged diff), `--diff <range>` (pre-push range). Exits 0 on clean, 1 with `file:line` per finding.
  - **`skills/pii-scrubber/SKILL.md`** — agent-facing interactive skill. Scans the current diff before commit, presents each finding as `file:line: <kind> match: <redacted-snippet>`, proposes redactions, offers remediate/allowlist/override choices, logs every override with reason to `.harness/.pii-overrides.log`. Loops until clean. Hard rule: cannot silently bypass findings.
  - **`templates/hooks/pre-push`** — mandatory enforcer. Runs the detector against every push range; blocks non-zero. Installed into target projects' `.git/hooks/pre-push` by `install.sh` unless `--no-pre-push-hook` is passed. Multi-path lookup for the detector script (`$AGENT_TOOLKIT_PATH` env → `~/Antigravity/crickets/` → `~/dev/crickets/` → sibling-of-current-repo) so the hook works regardless of where the toolkit lives.
  - **CI gate** (defense in depth) — `tests-linux.yml` runs both `check-no-pii.sh` and the official `gitleaks/gitleaks-action@v2` on every push.
- **Three skills shipping in v0.5.0.**
  - **`pii-scrubber`** (new in this release) — see above.
  - **`dependabot-fixer`** — migrated from `agentm` v1.x. Interactive harness for Dependabot PR migration recipes; reads per-project `.harness/known-migrations.md`. Carried over as `version: 1.0.0` since it's a mature skill, not a fresh one.
  - **`ship-release`** — migrated from `agentm` v1.x. Auto-sized semver releases from conventional commits; writes CHANGELOG, tags, pushes, creates the GitHub release. Aborts on dirty tree, unpushed default branch, or existing tag. Carried over as `version: 1.0.0`.
- **`example-bundle/`** — dogfood reference content showing how to package a multi-primitive customization (bundle.md + inner `skills/example-skill/SKILL.md`). Explicitly framed as "safe to delete in your fork" to prevent rot.
- **Shared install plumbing** — `lib/install/bash/primitives.sh` (6 functions: `ensure_boundary_src`, `cp_user`, `cp_managed`, `cp_user_walk`, `cp_managed_dir`, `sync_managed_parents`), `lib/install/pwsh/primitives.ps1` (8 functions; pwsh equivalents + `Copy-AdapterFiles`/`Copy-AdapterDirs` for the harness-side use case), `lib/install/CONTRACT.md` (caller-contract docs: `UPDATE_MODE`/`$Update` flag + `BOUNDARY_ROOTS`/`$BoundaryRoots` array + six behavior invariants), `lib/install/.checksums.txt` (SHA-256 manifest). Byte-identical with `agentm/lib/install/` — cross-repo updates flow through `agentm/scripts/sync-lib.sh`, and `scripts/check-lib-parity.sh` in each repo asserts self-consistency in CI.
- **Cross-platform CI** — three per-OS workflows (`tests-linux.yml`, `tests-mac.yml`, `tests-windows.yml`) running install-smoke + validate-manifests + check-syntax + check-lib-parity + check-no-pii + gitleaks on every push. Plus `wiki-sync.yml` mirroring the harness's wiki-publish pattern. The cross-platform debugging surfaced four real cross-platform issues (case-insensitive `sort` on Mac, `$host` collision in PowerShell, missing `shasum` in Git Bash on Windows, autocrlf + binary-mode SHA-256 difference) — all fixed before this release tag.
- **Diátaxis-shaped wiki** — 12 pages covering all four modes. Tutorials (1): hello-world walkthrough of a first customization. How-to (3): install into project, add a skill, add a bundle. Reference (4): manifest schema, customization types (12-kind subdir/host mapping), per-host paths (the full dispatch table), installer CLI (flag reference + exit codes + pre-push hook behavior). Explanation (1): purpose and scope, with sibling-repo ASCII diagram. Decisions (1): [ADR 0001 — crickets purpose](https://github.com/alexherrero/crickets/blob/main/wiki/explanation/decisions/0001-crickets-purpose.md), capturing the sibling-repo decision from the toolkit's side. `scripts/check-wiki.py` (copied from agentm) enforces the 11-rule Diátaxis lint in CI.
- **`no-Co-Authored-By` convention** documented in `AGENTS.md` + `CLAUDE.md`. Host-agnostic rule: agents do not append `Co-Authored-By:` trailers naming the model or host. Mirrors the harness's convention.

### Internal

- **7-task plan (#1)** tracked in `agentm/.harness/PLAN.md`: task 1 (repo scaffold + PII guardrails), task 2 (shared `lib/install/` + byte-identity gate), task 3 (real installers + manifest validator + per-host paths), task 4 (CI matrix + PII gate), task 5 (migrate `dependabot-fixer` + `ship-release` from harness), task 6 (full Diátaxis wiki + cross-repo ADRs), task 7 (this release pair).
- **End-to-end dogfooding** — the pre-push hook ran on every crickets push during development and reported clean; the byte-identity flow was exercised across nine commits between the two repos; manifest validator + check-syntax + check-lib-parity gates all green from task 4 onward.

[v0.5.0]: https://github.com/alexherrero/crickets/releases/tag/v0.5.0
