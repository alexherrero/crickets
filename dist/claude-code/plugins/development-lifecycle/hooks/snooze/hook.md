---
name: snooze
description: The /snooze and /snoozes commands. /snooze sets sessions of the Claude desktop app aside until a time you choose, or until a pull request or another session gets somewhere. Then it wakes each one with your note, moves it to a sidebar section, or shows it as unread. Claude reads what you type, in your own words, and code checks it. /snoozes lists them in a panel. No model runs while a snooze waits, when it comes back or in the panel.
kind: hook
supported_hosts: [claude-code]
version: 0.1.0
---

# snooze: set sessions aside until later

Type `/snooze` and say what you want in your own words, in any language and with typing mistakes. Claude reads that one line:

- `/snooze here for 24 hours, and when you wake up run the tests again`: this session gets that note in 24 hours.
- `/snooze overnight`: this session shows as unread at 8 in the morning.
- `/snooze 235 and 214 until 8am: check the overnight run`: both get that note at 8.
- `/snooze Friday: move to Later, then ask how it went`: this one moves and gets a note.

Times such as `tonight`, `after lunch`, `in half an hour`, `next Monday` or `the 5th` work. Without am or pm, `4:15` is whichever comes next. On a day you name, an hour before 6 is in the afternoon, so `tomorrow at 2:30` is 2:30 PM. The reply starts with "Snoozed until" and the day and hour, then names each session, where it went and your note.

It's about the session you're in, unless you name others. A part of a name or a number in it is enough, such as `235`.

`/snoozes` opens a panel with every snooze that waits, runs or failed. A waiting one has "Do it now" and "Cancel", a failed one its reasons and "Clear". One that waits for something shows its deadline and its last check, and stays listed for a day after it came back.

## When it isn't sure

It asks, in the app's question box, and sets nothing until you answer. You can pick a choice, type your pick (`the second one`, `both`, a name or a folder) or answer in your own words. It asks when:

- you gave no time, or one that has gone: `/snooze hide this for a bit`
- it can't watch for what you want to wait for, such as an approval or `until the build is green`, you named two things, or it should come back again and again
- a name fits several sessions, or none
- you mean all your sessions, as in `everything but this one`. It names them, and you say yes
- the sidebar has no section with the name you typed, or several
- its set rules, described below, read another time in the line than Claude did, or another thing to wait for. Then you pick one of the two.

If it still isn't clear after your answer, or you close the question or type `cancel`, the reply starts with "Not snoozed" and says why. It also repeats what you typed, so you can correct it.

## What Claude sees

Only the line you type, and the date and time. That's one short call to Sonnet for each `/snooze`. If it has to ask when, or you answer a question in your own words, a second call also gets that question and your answer. Claude never sees the names of your sessions or sections, your folders and repositories, or what's in a session. A session's name can hold someone else's words, and this way they can't change what Claude reads. A question on your screen may list names, but Claude only gets the one you typed.

Claude gives back the names the way you typed them, and code looks them up: first a session with exactly that name, then one that has all its words, then one that works in a folder with that name. If none fits, one slip in a word is fine, but never in a number. Sections are found by their name the same way.

Code checks the answer before anything is set. The sessions and the section have to exist, the time has to be ahead, and you have to have typed every name, the pull request and the note yourself. The note is sent just as you typed it, with at most the time left out of the middle. Claude can still get your own words wrong, such as by leaving out the end of a note. So the reply repeats the time, the sessions, the section and the note.

No model runs while a snooze waits, when it comes back or in the panel. A session that gets a note starts a turn of its own, as with any message.

If Claude can't be reached or takes longer than 10 seconds, set rules read the line instead. They know this form, and everyday times:

`/snooze [sessions, or a note] [in Soon] <time>[: note, or move to <section>]`

If they can't read it either, the reply says that Claude couldn't be reached, and nothing is set.

## Until something happens

It can wait for four things. Say them in your own words too:

| You type | The session comes back when |
|---|---|
| `/snooze until PR 371 is ready to merge` | GitHub says it can merge, and every check has finished without failing |
| `/snooze until PR 371 is merged` | It's merged, or closed without merging |
| `/snooze until PR 371 has news` | Someone else comments, reviews or pushes. Bots and your own account don't count |
| `/snooze until NAS finishes` | The session called NAS stops working, because it's done, it failed or it needs you |

- **Which pull request:** `PR 371` is in the repository of the session you're typing in. For another one, use its link, `owner/repo#371`, `371 in owner/repo` or `owner/repo's PR 371`. `the PR` is this session's own.
- **Deadline:** add `or Friday`, or any other time. Without one it's 7 days. Then the session comes back and is told that it hasn't happened yet.
- **Stuck:** a pull request you want ready brings the session back early when a check failed, there's a conflict, a reviewer asked for changes, it's behind its base branch or it was closed. Being behind only counts once it's out of draft. While Auto-fix is on for it, a failed check or a conflict doesn't count.
- **One thing at a time:** with two, such as `when NAS and Plex are both done`, it asks for a time instead.
- **Nothing is set** when it has already happened, the pull request doesn't exist or GitHub can't be read. The reply says which.
- **What the session is told:** what happened, with a link, and then your note. It never gets the text of what other people wrote. For a session it waited for, the message says "the other session", because that one's name may hold someone else's words. Without a note it only shows as unread.

It comes back within 5 minutes of it happening, while the app is open, the Mac is awake and at least one session is running. Pull requests need the `gh` command, signed in to GitHub.

A session that stops while a command or helper it started still runs hasn't finished yet. It has when it next stops with nothing running, or after an hour. If it failed or needs you, that counts straight away.

A session that isn't working yet is waited for until the next time it works and stops. A command you only type there doesn't count as work, unless the session is waiting for your answer in the middle of a turn. Then the snooze comes back early and says that it needs you.

## Now, Soon, Later and Whenever

If your sidebar has a section named Now, a session goes there by itself when it starts work: you write in it, a timer or another session wakes it, or a background job reports back. That covers sessions in Soon, Later, Whenever or no section. One in any other section stays where it is, and so do a pinned one, a nested one, and a scheduled task's run that nobody has written in. Without a section named Now, nothing moves by itself, and `/snooze` works as described above.

With one, `/snooze` also puts sessions in the other three:

- `/snooze 235 until 3pm`: it goes to Soon straight away, and back to Now at 3.
- `/snooze 235 in Later until Monday 9am`: it goes to Later first. Whenever works too.
- `/snooze 235 to Whenever`: it only moves. No wake-up is set.
- `/snooze 235 Friday: move to House`: it goes to Soon, and on Friday to House instead of Now.

If your sidebar has Now but no Soon, a session stays where it is unless you name a section, and the reply says so.

A session in any other section, such as House, stays there and still wakes, unless you name a section for it. Nested sessions and pinned ones never move, but they still wake. A scheduled task's run that nobody has written in never moves, and can only be sent a note. The reply says where each session went, or why it stayed. Going back to Now depends on where the session is by then: one you dragged to House in the meantime stays there. A `move to` you asked for happens wherever it is.

## How it works

- `register.tsx` answers the command and takes the wake-up run's prompt before a model reads it.
- `claude.ts` has Claude read what was typed. It holds the instructions, the form of the answer and the time limit, and reads a pick from a list without Claude.
- `answer.ts` finds the sessions and sections that were named, checks that answer and turns it into a snooze or a question.
- `request.ts`, `when.ts` and `until.ts` are the set rules that read a line without Claude. They also check the time of every line. They are plain functions and change nothing.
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
