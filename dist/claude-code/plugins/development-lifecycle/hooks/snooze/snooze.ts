// One snooze: its record, setting it and carrying it out.
import type { EngineInterface } from 'claude-code'

import { markUnread, moveTo, schedule, sendNote, taskIds, unschedule } from './app'
import type { Action, Section } from './request'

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
  state: 'waiting' | 'running' | 'done' | 'failed'
  /** When it started to run, or ended. */
  changedAt?: number
  tasks: Task[]
}

const PREFIX = 'snooze:'
const key = (id: string) => PREFIX + id
const taskId = (id: string) => `snooze-${id}`

const words = (error: unknown) => String((error as Error)?.message ?? error)

export const whenOf = (at: number) =>
  new Date(at).toLocaleString('en-US', { weekday: 'long', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit' })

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
export async function setSnooze($: EngineInterface, at: number, actions: Action[]): Promise<{ snooze: Snooze; mayAsk: boolean }> {
  const setAt = await $.clock.now()
  const snooze: Snooze = {
    id: `${setAt.toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
    setAt,
    at,
    state: 'waiting',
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

/** Takes a waiting snooze, for one caller only: nobody else can run it after. */
async function claim($: EngineInterface, id: string): Promise<Snooze | 'missing' | 'taken'> {
  const held = await $.store.get(key(id), { isVersioned: true })
  const snooze = held.value as Snooze | undefined
  if (!snooze) return 'missing'
  if (snooze.state !== 'waiting') return 'taken'
  const claimed: Snooze = { ...snooze, state: 'running', changedAt: await $.clock.now() }
  const { isSet } = await $.store.set(key(id), claimed, { ifVersion: held.version })
  return isSet ? claimed : 'taken'
}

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
  if (move) await attempt(`It wasn't moved to ${move.name}`, () => moveTo($, task.id, move))
  if (note) await attempt("It didn't get your note", () => sendNote($, task.id, messageFor(snooze, note)))
  if (!move && !note) await attempt("It wasn't marked unread", () => markUnread($, task.id))
  return failures.length ? { ...task, failed: failures.join(' ') } : task
}

/** Does what a snooze is for. `taken`: it already ran, or is running. */
export async function carryOut($: EngineInterface, id: string): Promise<Snooze | 'missing' | 'taken'> {
  const snooze = await claim($, id)
  if (typeof snooze === 'string') return snooze
  const tasks: Task[] = []
  for (const task of snooze.tasks) tasks.push(await doTask($, snooze, task))
  const ended: Snooze = {
    ...snooze,
    state: tasks.some(t => t.failed) ? 'failed' : 'done',
    changedAt: await $.clock.now(),
    tasks,
  }
  await $.store.set(key(id), ended)
  return ended
}

/**
 * Takes the tasks of earlier snoozes that went well off the app's schedule. The
 * app won't let a run remove its own, so the next one does. Removing a task also
 * archives its run, so one that failed keeps its task.
 */
export async function clearSpentTasks($: EngineInterface, own: string) {
  for (const name of await taskIds($)) {
    const id = /^snooze-(.+)$/.exec(name)?.[1]
    if (!id || id === own) continue
    const snooze = (await $.store.get(key(id))) as Snooze | undefined
    if (snooze?.state === 'done') await unschedule($, name).catch(() => undefined)
  }
}
