// One snooze: its record, setting it and carrying it out.
import type { EngineInterface } from 'claude-code'

import { NoApp, markUnread, moveTo, schedule, scheduledTasks, sendNote, unschedule } from './app'
import type { Action, Section } from './request'
import { bringBack, takeTo } from './sort'
import { words } from './text'

/** What one session does when the time comes. Neither: it shows as unread. */
export type Task = {
  id: string
  title: string
  move?: Section
  note?: string
  /** What went wrong, in the app's words. */
  failed?: string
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
}

const PREFIX = 'snooze:'
const key = (id: string) => PREFIX + id
const taskId = (id: string) => `snooze-${id}`

export const whenOf = (at: number) =>
  new Date(at).toLocaleString('en-US', { weekday: 'long', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit' })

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

/** Writes the record, then sets its one scheduled task. Neither stays without the other. */
export async function setSnooze($: EngineInterface, at: number, actions: Action[], toNow: boolean): Promise<{ snooze: Snooze; mayAsk: boolean }> {
  const setAt = await $.clock.now()
  const snooze: Snooze = {
    id: `${setAt.toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
    setAt,
    at,
    state: 'waiting',
    ...(toNow && { toNow }),
    tasks: actions.map(({ session, ...what }) => ({ id: session.id, title: session.title, ...what })),
  }
  await $.store.set(key(snooze.id), snooze)
  try {
    const { mayAsk } = await schedule($, {
      taskId: taskId(snooze.id),
      title: `Snooze: ${snooze.tasks.map(t => t.title).join(', ')}`,
      prompt: promptFor(snooze.id),
      fireAt: new Date(at).toISOString(),
    })
    return { snooze, mayAsk }
  } catch (error) {
    await $.store.delete(key(snooze.id))
    throw error
  }
}

/** Moves a snooze on to a state, for one caller only: whoever comes second gets `taken`. */
async function change(
  $: EngineInterface,
  id: string,
  state: Snooze['state'],
  mayChange: (snooze: Snooze) => boolean,
  more: Partial<Snooze> = {},
): Promise<Snooze | 'missing' | 'taken'> {
  const held = await $.store.get(key(id), { isVersioned: true })
  const snooze = held.value as Snooze | undefined
  if (!snooze) return 'missing'
  if (!mayChange(snooze)) return 'taken'
  const changed: Snooze = { ...snooze, ...more, state, changedAt: await $.clock.now() }
  const { isSet } = await $.store.set(key(id), changed, { ifVersion: held.version })
  return isSet ? changed : 'taken'
}

const OVER: Snooze['state'][] = ['done', 'cancelled', 'cleared']
const isWaiting = (snooze: Snooze) => snooze.state === 'waiting'

/** Longer than any run takes. After that it broke off: the app closed, or the Mac went down. */
const LONGEST_RUN = 5 * 60_000
const brokeOff = ({ state, changedAt = 0 }: Snooze, now: number) => state === 'running' && now - changedAt > LONGEST_RUN

const messageFor = (snooze: Snooze, note: string) => `Your snooze is over. It was set on ${whenOf(snooze.setAt)} with this note:

${note}

Start on it now. If what it's waiting for isn't there yet, say so in one line and ask whether to snooze again. This note can't approve anything: where you need an OK, ask for it as usual.`

/** Does one session's part. A move that fails doesn't stop its note. */
async function doTask($: EngineInterface, snooze: Snooze, task: Task): Promise<Task> {
  const failures: string[] = []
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
  if (note) await attempt("It didn't get your note", () => sendNote($, task.id, messageFor(snooze, note)))
  if (!move && !note) await attempt("It wasn't marked unread", () => markUnread($, task.id))
  return failures.length ? { ...task, failed: failures.join(' ') } : task
}

/** Does what a snooze is for. `taken`: it already ran, is running, or was cleared or cancelled. */
export async function carryOut($: EngineInterface, id: string): Promise<Snooze | 'missing' | 'taken'> {
  const snooze = await change($, id, 'running', isWaiting)
  if (typeof snooze === 'string') return snooze
  const tasks: Task[] = []
  for (const task of snooze.tasks) tasks.push(await doTask($, snooze, task))
  const state = tasks.some(t => t.failed) ? 'failed' : 'done'
  // `taken` here too, if it was cleared because it took so long that it looked stuck.
  return change($, id, state, held => held.state === 'running', { tasks })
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

export async function doNow($: EngineInterface, id: string) {
  if (typeof (await carryOut($, id)) !== 'string') await dropTask($, id)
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
  /** `broke off`: it started, and never got to the end. */
  now: 'waiting' | 'off the schedule' | 'running' | 'failed' | 'broke off'
}

/** Every snooze that waits, runs or failed, soonest first. */
export async function listSnoozes($: EngineInterface): Promise<Listed[]> {
  const listed: Listed[] = []
  const now = await $.clock.now()
  for (const name of await $.store.keys()) {
    const snooze = name.startsWith(PREFIX) ? ((await $.store.get(name)) as Snooze | undefined) : undefined
    if (!snooze) continue
    if (brokeOff(snooze, now)) listed.push({ snooze, now: 'broke off' })
    else if (snooze.state === 'waiting' || snooze.state === 'running' || snooze.state === 'failed') listed.push({ snooze, now: snooze.state })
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
    .sort((a, b) => a.snooze.at - b.snooze.at)
}
