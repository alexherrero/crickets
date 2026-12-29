// Checks what snoozes wait for, and brings a session back when it has happened.
// Every running session runs this on a timer. The first one to claim a check
// does it, and the rest skip it. The app closes sessions nobody uses, at any
// moment, so all that matters is in the store: a claim lapses by itself, and
// what one session leaves half done, the next one finishes.
import type { EngineInterface } from 'claude-code'

import { thisSession } from './app'
import { NO_GH, askGitHub } from './github'
import type { Outcome } from './happened'
import { type Snooze, carryOut, doNow, isWaiting, readSnooze, wasLeft } from './snooze'
import { WATCH, type Wait, type Watch, changeWatch, howItStands, watchOf } from './wait'
import { whenOf } from './when'

/** The least time between two checks of one pull request. */
const EVERY = 2 * 60_000
/** And of one session: it can take a check more to tell that it has a question open, and that costs GitHub nothing. */
const EVERY_SESSION = 60_000
/** How often each session looks whether a check is due. With one claim lost, that's 4 and a half minutes at most. */
const LOOK_MS = 15_000
/** How often the deadline's run looks for another session's answer, a second apart. A hook's own pauses may take 10 seconds in all; waiting for GitHub isn't one. */
const LOOKS = 4

/** What one session remembers. It may be closed at any moment, so nothing depends on it. */
export type Checker = {
  /** Until when it leaves pull requests to the others. */
  restsUntil: number
  /** Its checks, and bringing back what they found. */
  busy: Promise<unknown>
  /** Whether a turn of its own is open. */
  isInTurn: boolean
  /** When it last started or ended one. 0: not since its process started. */
  workedAt: number
  /** Its id, once it has asked. */
  id?: string
}

const alsoBusy = (self: Checker, work: Promise<void>) => {
  self.busy = Promise.all([self.busy, work.catch(() => undefined)]).then(() => undefined)
}

/** Checks by itself from now on. The first time isn't at once: a scheduled run looks at its own snooze first, and the app's tools need a moment. */
export function keepChecking($: EngineInterface, self: Checker) {
  const tick = () => alsoBusy(self, checkDue($, self))
  $.clock.after(3000, tick)
  $.clock.every(LOOK_MS, tick)
}

/** Does every check that is due, and brings back the sessions it's over for. */
export async function checkDue($: EngineInterface, self: Checker) {
  await finish($, await look($, self))
}

/** Whether a key is about a pull request, and not a session. */
const isPull = (key: string) => key.includes('#')

/** A turn of its own starts or ends. The turn doesn't wait for the note about that. */
export function noteTurn($: EngineInterface, self: Checker, isInTurn: boolean, at: number) {
  Object.assign(self, { isInTurn, workedAt: at })
  void tellWork($, self).catch(() => undefined)
}

/** Notes for whoever waits for this session when it last started or ended a turn, or 0 for "not since you wait", and whether one is open. From then on, what is only typed here between turns is no work. */
async function tellWork($: EngineInterface, self: Checker, keys?: string[]) {
  // Nobody waits for any session: then the app isn't even asked which one this is.
  if (!(keys ?? (await $.store.keys())).some(key => key.startsWith(WATCH) && !isPull(key))) return
  self.id ??= (await thisSession($)).id
  await changeWatch($, WATCH + self.id, watch => {
    // As it is by now: this may be a second try, after its turn has ended.
    const { isInTurn } = self
    // What it noted before it was closed and opened again still holds.
    const workedAt = Math.max(self.workedAt, watch?.workedAt ?? 0)
    return watch && (watch.workedAt !== workedAt || watch.isInTurn !== isInTurn) ? { ...watch, workedAt, isInTurn } : undefined
  })
}

type Over = Pick<Snooze, 'id' | 'came'>

async function finish($: EngineInterface, over: Over[]) {
  // One by one: a note that wakes its session can have the app close this one.
  for (const { id, came } of over) await doNow($, id, came).catch(() => undefined)
}

/** Does every check that is due. Returns the snoozes that are over. */
async function look($: EngineInterface, self: Checker): Promise<Over[]> {
  const keys = await $.store.keys()
  // At every look, in case it failed when it happened. If it fails again, the checks go on without it.
  await tellWork($, self, keys).catch(() => undefined)
  const at = await $.clock.now()
  const due: Due[] = []
  for (const key of keys) {
    if (!key.startsWith(WATCH) || (isPull(key) && at < self.restsUntil)) continue
    const { value, version } = await $.store.get(key, { isVersioned: true })
    const watch = value as Watch | undefined
    if (watch && at - watch.at >= (isPull(key) ? EVERY : EVERY_SESSION)) due.push({ key, watch, version })
  }
  if (!due.length) return []
  // A session in a terminal shares the store, but can't bring anyone back. This throws there.
  const by = (await thisSession($)).id
  return (await Promise.all(due.map(one => check($, one, { at, by }, self).catch(() => [])))).flat()
}

/** A thing to check, as it was read. */
type Due = { key: string; watch: Watch; version: number }

/** Checks one thing, if no other session got there first. Returns the snoozes it's over for. */
async function check($: EngineInterface, { key, watch, version }: Due, { at, by }: { at: number; by: string }, self: Checker): Promise<Over[]> {
  const claim = await $.store.set(key, { ...watch, at, by }, { ifVersion: version })
  if (!claim.isSet) return []

  const waiting: (Snooze & { until: Wait })[] = []
  const over: Over[] = []
  let isRunning = false
  for (const id of Object.keys(watch.saw)) {
    const snooze = await readSnooze($, id)
    if (snooze?.until && isWaiting(snooze)) waiting.push({ ...snooze, until: snooze.until })
    isRunning ||= snooze?.state === 'running'
    if (snooze && wasLeft(snooze, at)) over.push(snooze)
  }
  // Someone who joins in the meantime changes the version, and then it stays.
  if (!waiting.length && !isRunning) {
    await $.store.delete(key, { ifVersion: claim.version })
    return []
  }

  const [first] = waiting
  const pull = first && first.until.what !== 'finishes' ? await askGitHub($, first.until, Math.min(...waiting.map(s => s.until.since))) : undefined
  const saw: Watch['saw'] = {}
  for (const { id, until } of waiting) {
    const came = await howItStands($, until, pull, watch.isInTurn ? undefined : watch.workedAt)
    saw[id] = { ...came, at }
    if (came.is === 'happened' || came.is === 'stuck') over.push({ id, came })
  }
  // GitHub was never asked, so the next session to look may do it at once.
  const isUnasked = !!pull && 'problem' in pull && pull.problem === NO_GH
  if (isUnasked) self.restsUntil = at + EVERY
  // Not if another session has claimed it since.
  await changeWatch($, key, now => (now?.at === at && now.by === by ? { ...now, at: isUnasked ? watch.at : at, saw: { ...now.saw, ...saw } } : undefined))
  return over
}

/** What the app's scheduled run is for: the time has come, or the deadline. */
export async function runOut($: EngineInterface, id: string, self: Checker): ReturnType<typeof carryOut> {
  const snooze = await readSnooze($, id)
  if (!snooze?.until || !isWaiting(snooze)) return carryOut($, id, snooze?.came)
  const over = await look($, self).catch(() => [])
  const ended = await carryOut($, id, await lastSeen($, id, snooze.until))
  alsoBusy(self, finish($, over.filter(other => other.id !== id)))
  return ended
}

/** How it stands at the deadline. A check that another session has just started gets a few seconds. */
async function lastSeen($: EngineInterface, id: string, until: Wait): Promise<Outcome> {
  for (let looks = 0; ; looks++) {
    const watch = (await $.store.get(watchOf(until))) as Watch | undefined
    const seen = watch?.saw[id]
    if (seen && seen.at >= watch.at) return seen
    if (looks === LOOKS) return { is: "can't tell", why: seen ? `The last check was on ${whenOf(seen.at)}: ${seen.why}` : 'It was never checked.', link: seen?.link }
    await $.clock.sleep(1000)
  }
}
