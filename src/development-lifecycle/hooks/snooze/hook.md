---
name: snooze
description: The /snooze and /snoozes commands. /snooze sets sessions of the Claude desktop app aside until a time you choose, or until a pull request or another session gets somewhere. Then it wakes each one with your note, moves it to a sidebar section, or shows it as unread. /snoozes lists them in a panel. Both run as code, so no model reads the command, the panel or the wake-up.
kind: hook
supported_hosts: [claude-code]
version: 0.1.0
---

# snooze: set sessions aside until later

`/snooze [sessions, or a note] [in Soon] <time>[: note, or move to <section>]`

- `/snooze overnight`: this session shows as unread at 8 in the morning.
- `/snooze wait for the build in 2 hours`: this session gets that note in 2 hours.
- `/snooze 235 and 214 until 8am: check the overnight run`: both get that note at 8.
- `/snooze Friday: move to Later, then ask how it went`: this one moves and gets a note.

Everyday times work too, such as `tonight`, `after lunch`, `in half an hour`, `next Monday` or `the 5th`. The reply always names the day and the hour.

`/snoozes` opens a panel with every snooze that waits, runs or failed. A waiting one has "Do it now" and "Cancel", a failed one its reasons and "Clear". One that waits for something shows its deadline and its last check, and stays listed for a day after it came back.

It only looks for another session when you name one. Words before the time that name none are a note for the session you're in. A full name, a number such as `235`, or a name in quotes is a session. Words that are only part of a name, as in `/snooze follow up in 2 hours`, could be either, so it asks. If the words look like half a time, as in `the day after tomorrow`, it sets nothing and says how to type it. Whenever it sets nothing because of what you typed, it repeats the line, so you can correct it.

## Until something happens

`/snooze [sessions, or a note] [in Soon] until <what> [or <time>][: note, or move to <section>]`

| You type | The session comes back when |
|---|---|
| `/snooze until PR 371 is ready to merge` | GitHub says it can merge, and every check has finished without failing |
| `/snooze until PR 371 is merged` | It's merged, or closed without merging |
| `/snooze until PR 371 has news` | Someone else comments, reviews or pushes. Bots and your own account don't count |
| `/snooze until NAS finishes` | The session called NAS stops working, because it's done, it failed or it needs you |

- **Which pull request:** `PR 371` is in the repository of the session you're typing in. For another one, use its link or `owner/repo#371`. `the PR` is this session's own.
- **Deadline:** add `or Friday`, or any other time. Without one it's 7 days. Then the session comes back and is told that it hasn't happened yet.
- **Stuck:** a pull request you want ready brings the session back early when a check failed, there's a conflict, a reviewer asked for changes, it's behind its base branch or it was closed. Being behind only counts once it's out of draft. While Auto-fix is on for it, a failed check or a conflict doesn't count.
- **Nothing is set** when it has already happened, the pull request doesn't exist or GitHub can't be read. The reply says which.
- **What the session is told:** what happened, with a link, and then your note. It never gets the text of what other people wrote. Without a note it only shows as unread.

It comes back within 5 minutes of it happening, while the app is open, the Mac is awake and at least one session is running. Pull requests need the `gh` command, signed in to GitHub.

A session that stops while a command or helper it started still runs hasn't finished yet. It has when it next stops with nothing running, or after an hour. If it failed or needs you, that counts straight away.

A session that isn't working yet is waited for until the next time it works and stops. A command you only type there doesn't count as work, unless the session is waiting for your answer in the middle of a turn. Then the snooze comes back early and says that it needs you.

## Now, Soon, Later and Whenever

If your sidebar has a section named Now, a session goes there by itself when it starts work: you write in it, a timer or another session wakes it, or a background job reports back. That covers sessions in Soon, Later, Whenever or no section. One in any other section stays where it is, and so do a pinned one, a nested one, and a scheduled task's run that nobody has written in. Without a section named Now, nothing moves by itself, and `/snooze` works as described above.

With one, `/snooze` also puts sessions in the other three:

- `/snooze 235 until Monday 9am`: it goes to Later straight away, and back to Now on Monday at 9.
- `/snooze 235 in Soon until 3pm`: it goes to Soon first. Whenever works too.
- `/snooze 235 to Whenever`: it only moves. No wake-up is set.
- `/snooze 235 Friday: move to House`: it goes to Later, and on Friday to House instead of Now.

A session in any other section, such as House, stays there and still wakes, unless you name a section for it. Nested sessions and pinned ones never move, but they still wake. A scheduled task's run that nobody has written in never moves, and can only be sent a note. The reply says where each session went, or why it stayed. Going back to Now depends on where the session is by then: one you dragged to House in the meantime stays there. A `move to` you asked for happens wherever it is.

`in soon` after a note, in small letters, is part of the note: `/snooze get back in soon in 2 hours`. Write `in Soon` to name the section.

## How it works

- `register.tsx` answers the command and takes the wake-up run's prompt before a model reads it.
- `request.ts`, `when.ts` and `until.ts` read what was typed. They are plain functions and change nothing.
- `snooze.ts` keeps one record per snooze in the plugin's store, sets one one-time task on the app's schedule, and does the work when that task runs. Each task's title starts with its own short code, because the app allows no two tasks with the same title, not even when one has already run.
- `wait.ts` looks at what you want to wait for before anything is set, and keeps it in the snooze's record. A session that others wait for notes there when it starts and ends a turn, because the app can't tell a turn from a typed command. While a turn is open the app's activity time counts, as only that shows a second question.
- `check.ts` does the checking. Every running session looks every 15 seconds whether a check is due. They share the plugin's store, so one does it and the rest skip it: a pull request at most every 2 minutes, a session at most every minute. If the app closes that session, the next one takes over.
- `github.ts` is the only file that runs `gh`. One request covers all three questions about a pull request, and it never asks for the text of a comment.
- `left.ts` keeps a note while a session has something it started still running. The session writes it as its turn ends. The note says since when, and nothing about what runs.
- `happened.ts` decides whether it has happened. When it can't tell, it hasn't.
- `sort.ts` moves sessions between Now, Soon, Later and Whenever: to Now when one starts work or its snooze ends, and out of it when you snooze it.
- `panel.tsx` draws the panel, and reads the records and the schedule again every 10 seconds while it's open.
- `app.ts` is the only file that calls the app's tools. They have no published contract, so a refusal is passed on in the app's own words.

The run archives itself when everything worked. If something failed, a model repeats the report in the run, which stays in the sidebar until you clear it in the panel.

## Host support

Claude Code only, and only in the desktop app: a terminal has no sidebar and no schedule to use. There both commands say so. On Antigravity, `commands/snooze.md` says it and points to `/schedule`, which wakes the conversation it's typed in while that stays open.

Claude Code may not run code from plugins on every account yet. This was only tried on one where it does.
