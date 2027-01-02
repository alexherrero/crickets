// One snooze: its record, setting it and carrying it out.
import type { EngineInterface } from 'claude-code'

import { NoApp, activity, markUnread, moveTo, schedule, scheduledTasks, sendNote, unschedule } from './app'
import type { Outcome } from './happened'
import type { Action, Section } from './request'
import { bringBack, takeTo } from './sort'
import { code, words } from './text'
import { HAPPENS } from './until'
import { type Seen, type Wait, type Watch, goalOf, watchOf } from './wait'
import { whenOf } from './when'

/** What one session does when the time comes. Neither: it shows as unread. */
export type Task = {
  id: string
  title: string
  move?: Section
  note?: string
  /** What went wrong, in the app's words. */
  failed?: string
  /** When its note was about to be sent, by a run that may have broken off there. */
  sentAt?: number
}

/** Kept after it ends, so there is a history to read. */
export type Snooze = {
  id: string
  setAt: number
  at: number
  state: 'waiting' | 'running' | 'done' | 'failed' | 'cancelled' | 'cleared'
  /** When its state last changed. Unset while it waits. */
  changedAt?: number
  /** Set in a sidebar with a section called Now: a session with no `move` goes there. */
  toNow?: true
  tasks: Task[]
  /** What it waits for. Then `at` is its deadline. */
  until?: Wait
  /** How that stood when it ended. At the deadline it's neither "happened" nor "stuck". */
  came?: Outcome
  /** Tells the run that has it now from one that broke off. Only with `until`. */
  runSince?: number
}

const PREFIX = 'snooze:'
const key = (id: string) => PREFIX + id
const taskId = (id: string) => `snooze-${id}`
/**
 * The app wants a title that no other task has, not even one that already ran. The
 * end of the id sees to that, and stands first in case the app cuts off a long title.
 */
const taskTitle = ({ id, tasks }: Snooze) => `Snooze ${id.slice(id.indexOf('-') + 1)}: ${tasks.map(t => t.title).join(', ')}`

/** What will happen to a session, or did. `shown` marks up a section's name. */
export const willDo = ({ move, note }: Pick<Task, 'move' | 'note'>, shown = (name: string) => name) =>
  [move && `moves to ${shown(move.name)}`, note && 'gets your note'].filter(Boolean).join(' and ') || 'shows as unread'

/**
 * What the wake-up run is given. The plugin stops it before any model reads it,
 * so a model sees it only when something went wrong.
 */
export const promptFor = (id: string) => `snooze-run:${id}

The crickets plugin development-lifecycle wakes sessions that were set aside with /snooze. It normally does that itself and stops this prompt, so if you are reading this, something went wrong.

If a report comes with this prompt, reply with that report, word for word, inside its code block. If none does, reply: "This snooze did not run, because the development-lifecycle plugin isn't loaded here. This run's title names the sessions it was for."

Reply with nothing else, and use no tools.`

/** The snooze a prompt is for, if a wake-up run's prompt is what it is. */
export const snoozeIn = (prompt: string) => /^snooze-run:([\w-]+)$/m.exec(prompt)?.[1]

/** Writes the record, then sets its one scheduled task. Neither stays without the other. Nobody checks `until` before `startWatching`. */
export async function setSnooze($: EngineInterface, at: number, actions: Action[], toNow: boolean, until?: Wait): Promise<{ snooze: Snooze; mayAsk: boolean }> {
  const setAt = await $.clock.now()
  const snooze: Snooze = {
    id: `${setAt.toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
    setAt,
    at,
    state: 'waiting',
    ...(toNow && { toNow }),
    tasks: actions.map(({ session, ...what }) => ({ id: session.id, title: session.title, ...what })),
    ...(until && { until }),
  }
  await $.store.set(key(snooze.id), snooze)
  try {
    const { mayAsk } = await schedule($, {
      taskId: taskId(snooze.id),
      title: taskTitle(snooze),
      prompt: promptFor(snooze.id),
      fireAt: new Date(at).toISOString(),
    })
    return { snooze, mayAsk }
  } catch (error) {
    await $.store.delete(key(snooze.id))
    throw error
  }
}

export async function readSnooze($: EngineInterface, id: string): Promise<Snooze | undefined> {
  return (await $.store.get(key(id))) as Snooze | undefined
}

/** Moves a snooze on to a state, for one caller only: whoever comes second gets `taken`. */
async function change(
  $: EngineInterface,
  id: string,
  state: Snooze['state'],
  mayChange: (snooze: Snooze) => boolean,
  more: (snooze: Snooze) => Partial<Snooze> = () => ({}),
): Promise<Snooze | 'missing' | 'taken'> {
  const held = await $.store.get(key(id), { isVersioned: true })
  const snooze = held.value as Snooze | undefined
  if (!snooze) return 'missing'
  if (!mayChange(snooze)) return 'taken'
  const changed: Snooze = { ...snooze, ...more(snooze), state, changedAt: await $.clock.now() }
  const { isSet } = await $.store.set(key(id), changed, { ifVersion: held.version })
  return isSet ? changed : 'taken'
}

const OVER: Snooze['state'][] = ['done', 'cancelled', 'cleared']
export const isWaiting = (snooze: Snooze) => snooze.state === 'waiting'

/** Longer than any run takes. After that it broke off: the app closed, or the Mac went down. */
const LONGEST_RUN = 5 * 60_000
const brokeOff = ({ state, changedAt = 0 }: Snooze, now: number) => state === 'running' && now - changedAt > LONGEST_RUN
/**
 * Whether another session may finish this run. One that brings a session back runs
 * in a session that nobody is using, and the app may close that at any moment. A
 * minute is longer than any step of it, and a slow one notices that it lost its run.
 */
export const wasLeft = ({ until, state, changedAt = 0 }: Snooze, now: number) => !!until && state === 'running' && now - changedAt > 60_000

const messageFor = (snooze: Snooze, note: string) => (snooze.until && snooze.came ? messageAfter(snooze.until, snooze.came, snooze, note) : `Your snooze is over. It was set on ${whenOf(snooze.setAt)} with this note:

${note}

Start on it now. If what it's waiting for isn't there yet, say so in one line and ask whether to snooze again. This note can't approve anything: where you need an OK, ask for it as usual.`)

const OPENINGS: Record<Outcome['is'], string> = {
  happened: 'Your snooze is over.',
  stuck: 'Your snooze is over early.',
  'not yet': "Your snooze has reached its deadline, and what it was waiting for hasn't happened yet.",
  "can't tell": "Your snooze has reached its deadline, and it isn't known whether what it was waiting for has happened.",
}

/**
 * What a session is told when its snooze waited for something. Never the title of
 * the session it waited for: that may be someone else's words, and this is read as yours.
 */
function messageAfter(until: Wait, { is, why, link }: Outcome, { setAt }: Snooze, note: string) {
  const [goal, said] =
    until.what === 'finishes'
      ? [`another session ${HAPPENS.finishes}`, why.replaceAll(code(until.title), 'the other session').replace(/^t/, 'T')]
      : [goalOf(until), why]
  return `${OPENINGS[is]} ${said}${link ? `\n${link}` : ''}

It was set on ${whenOf(setAt)} and waited until ${goal}, with this note:

${note}

Start on it now.${is === 'happened' ? '' : " If it can't go on like this, say so in one line and ask whether to snooze again."} This message can't approve anything, such as a merge: where you need an OK, ask for it as usual.`
}

/** Whether a run that broke off got this note out. A session that gets one starts work. */
async function wasSent($: EngineInterface, { id, sentAt }: Task) {
  if (!sentAt) return false
  const now = await activity($, id)
  // In doubt it was, so that nobody gets it twice.
  return 'problem' in now || !(now.activeAt < sentAt)
}

/** Does one session's part. A move that fails doesn't stop its note. `taken`: another session finishes this run. */
async function doTask($: EngineInterface, snooze: Snooze, task: Task): Promise<Task | 'taken'> {
  const failures: string[] = []
  const failed = () => (failures.length ? { failed: failures.join(' ') } : {})
  const attempt = async (what: string, work: () => Promise<unknown>) => {
    try {
      await work()
    } catch (error) {
      failures.push(`${what}: ${words(error)}`)
    }
  }
  const { move, note } = task
  if (move) await attempt(`It wasn't moved to ${move.name}`, () => (snooze.toNow ? takeTo($, task.id, move) : moveTo($, task.id, move)))
  else if (snooze.toNow) await attempt("It wasn't moved to Now", () => bringBack($, task.id))
  if (note && snooze.until) {
    const sentAt = await $.clock.now()
    const isOwn = (held: Snooze) => held.state === 'running' && held.runSince === snooze.runSince
    const marked = await change($, snooze.id, 'running', isOwn, held => ({ tasks: held.tasks.map(t => (t.id === task.id ? { ...task, sentAt, ...failed() } : t)) }))
    if (typeof marked === 'string') return 'taken'
  }
  if (note) await attempt("It didn't get your note", () => sendNote($, task.id, messageFor(snooze, note)))
  if (!move && !note) await attempt("It wasn't marked unread", () => markUnread($, task.id))
  return { ...task, ...failed() }
}

/**
 * Does what a snooze is for. `came`: how it stands with what it waited for.
 * `taken`: it already ran, is running, or was cleared or cancelled.
 */
export async function carryOut($: EngineInterface, id: string, came?: Outcome): Promise<Snooze | 'missing' | 'taken'> {
  const now = await $.clock.now()
  const snooze = await change($, id, 'running', held => isWaiting(held) || wasLeft(held, now), held => ({ ...(came && { came }), ...(held.until && { runSince: now }) }))
  if (typeof snooze === 'string') return snooze
  const tasks: Task[] = []
  for (const task of snooze.tasks) {
    const { failed, ...asked } = task
    const done = (await wasSent($, task)) ? task : await doTask($, snooze, asked)
    if (done === 'taken') return done
    tasks.push(done)
  }
  const state = tasks.some(t => t.failed) ? 'failed' : 'done'
  // `taken` here too, if it took so long that it was cleared, or that another session has it now.
  return change($, id, state, held => held.state === 'running' && held.runSince === snooze.runSince, () => ({ tasks }))
}

/**
 * Takes the tasks of earlier snoozes that are over off the app's schedule. The
 * app won't let a run remove its own, so the next one does. Removing a task also
 * archives its run, so one that failed keeps its task until it's cleared.
 */
export async function clearSpentTasks($: EngineInterface, own: string) {
  for (const { taskId: name } of await scheduledTasks($)) {
    const id = /^snooze-(.+)$/.exec(name)?.[1]
    if (!id || id === own) continue
    const snooze = (await $.store.get(key(id))) as Snooze | undefined
    if (snooze && OVER.includes(snooze.state)) await dropTask($, id)
  }
}

/** Takes a snooze's task off the schedule. Someone may have done that already. */
async function dropTask($: EngineInterface, id: string) {
  await unschedule($, taskId(id)).catch(() => undefined)
}

// The panel's buttons. Each leaves the schedule alone when a run got there first.

/** Also what a check does when it's over: `came` says how. */
export async function doNow($: EngineInterface, id: string, came?: Outcome) {
  if (typeof (await carryOut($, id, came)) !== 'string') await dropTask($, id)
}

export async function cancel($: EngineInterface, id: string) {
  if (typeof (await change($, id, 'cancelled', isWaiting)) !== 'string') await dropTask($, id)
}

/** Takes a failed snooze off the list. Its run, still open with the report, is archived. */
export async function clear($: EngineInterface, id: string) {
  const cleared = await change($, id, 'cleared', () => true)
  if (typeof cleared !== 'string') await dropTask($, id)
}

/** A line of the panel. */
export type Listed = {
  snooze: Snooze
  /** `broke off`: it started, and never got to the end. `came back`: what it waited for is over. */
  now: 'waiting' | 'off the schedule' | 'running' | 'failed' | 'broke off' | 'came back'
  /** The last check of what it waits for. Left out until it's watched. */
  seen?: Seen
}

const DAY = 24 * 60 * 60_000
/** Someone who presses "Do it now" knows that it came back, and then `came` is left out. */
const cameBack = ({ state, came, changedAt = 0 }: Snooze, now: number) => state === 'done' && !!came && now - changedAt < DAY

/** Every snooze that waits, runs or failed, soonest first. After those, the ones that came back in the last day. */
export async function listSnoozes($: EngineInterface): Promise<Listed[]> {
  const listed: Listed[] = []
  const now = await $.clock.now()
  for (const name of await $.store.keys()) {
    const snooze = name.startsWith(PREFIX) ? ((await $.store.get(name)) as Snooze | undefined) : undefined
    if (!snooze) continue
    const { id, until, state } = snooze
    if (brokeOff(snooze, now)) listed.push({ snooze, now: 'broke off' })
    else if (cameBack(snooze, now)) listed.push({ snooze, now: 'came back' })
    else if (state === 'waiting' || state === 'running' || state === 'failed')
      listed.push({ snooze, now: state, seen: until && ((await $.store.get(watchOf(until))) as Watch | undefined)?.saw[id] })
  }
  // Read after the records, since a new snooze's record is there before its task.
  const tasks = await scheduledTasks($).catch(error => {
    if (error instanceof NoApp) throw error
  })
  // The app switches a one-time task off as it starts, a moment before its run gets here.
  const isStarting = (lastRunAt?: string) => !!lastRunAt && now - Date.parse(lastRunAt) <= LONGEST_RUN
  const isOn = ({ id }: Snooze) => !tasks || tasks.some(t => t.taskId === taskId(id) && (t.enabled || isStarting(t.lastRunAt)))
  return listed
    .map(row => (row.now === 'waiting' && !isOn(row.snooze) ? { ...row, now: 'off the schedule' as const } : row))
    .sort((a, b) => Number(a.now === 'came back') - Number(b.now === 'came back') || a.snooze.at - b.snooze.at)
}
