---
name: snooze
description: The /snooze and /snoozes commands. /snooze sets sessions of the Claude desktop app aside until a time you choose, then wakes each one with your note, moves it to a sidebar section, or shows it as unread. /snoozes lists them in a panel. Both run as code, so no model reads the command, the panel or the wake-up.
kind: hook
supported_hosts: [claude-code]
version: 0.1.0
---

# snooze: set sessions aside until later

`/snooze [sessions, or a note] <time>[: note, or move to <section>]`

- `/snooze overnight`: this session shows as unread at 8 in the morning.
- `/snooze wait for the build in 2 hours`: this session gets that note in 2 hours.
- `/snooze 235 and 214 until 8am: check the overnight run`: both get that note at 8.
- `/snooze Friday: move to Later, then ask how it went`: this one moves and gets a note.

`/snoozes` opens a panel with every snooze that waits, runs or failed. A waiting one has "Do it now" and "Cancel", a failed one its reasons and "Clear".

It only looks for another session when you name one. Words before the time that name none are a note for the session you're in. A full name, a number such as `235`, or a name in quotes is a session. Words that are only part of a name, as in `/snooze follow up in 2 hours`, could be either, so it asks. If the words look like half a time, as in `next Friday`, it sets nothing and says how to type it.

## Now, Soon, Later and Whenever

If your sidebar has a section named Now, a session goes there by itself when it starts work: you write in it, a timer or another session wakes it, or a background job reports back. That covers sessions in Soon, Later, Whenever or no section. One in any other section stays where it is, and so do a pinned one, a nested one, and a scheduled task's run that nobody has written in. Without a section named Now, nothing moves.

## How it works

- `register.tsx` answers the command and takes the wake-up run's prompt before a model reads it.
- `request.ts` and `when.ts` read what was typed. They are plain functions and change nothing.
- `snooze.ts` keeps one record per snooze in the plugin's store, sets one one-time task on the app's schedule, and does the work when that task runs.
- `sort.ts` sends the session it runs in to Now when it starts work.
- `panel.tsx` draws the panel, and reads the records and the schedule again every 10 seconds while it's open.
- `app.ts` is the only file that calls the app's tools. They have no published contract, so a refusal is passed on in the app's own words.

The run archives itself when everything worked. If something failed, a model repeats the report in the run, which stays in the sidebar until you clear it in the panel.

## Host support

Claude Code only, and only in the desktop app: a terminal has no sidebar and no schedule to use. There both commands say so. On Antigravity, `commands/snooze.md` says it and points to `/schedule`, which wakes the conversation it's typed in while that stays open.

Claude Code may not run code from plugins on every account yet. This was only tried on one where it does.
