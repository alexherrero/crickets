// A session that stops while a command or helper it started still runs hasn't
// finished. The app doesn't always show that, but the session itself is told when
// its turn ends. So it leaves a note for whoever waits for it: that something
// runs and since when, and nothing about what.
import type { EngineInterface } from 'claude-code'

import { type Activity, activity, isOpen, ownMark } from './app'
import type { Problem } from './github'

/** How long that can keep a session from being finished. */
const MOST = 60 * 60_000
/** How long the end of a turn waits for the app, at most. */
const PATIENCE = 5000

/** `since`: when it stopped. `isMarkOld`: a question from an earlier turn was still marked on its row. */
type Left = { since: number; isMarkOld: boolean }
const keyOf = (id: string) => `left:${id}`
/** When it was written. A damaged one has no time, and NaN is neither before nor after anything. */
function sinceOf(left: unknown) {
  const since = (left as Partial<Left> | undefined)?.since
  return typeof since === 'number' ? since : NaN
}

/** Notes that something still runs. The end of this session's turn waits for it: after that, another session may look. `hasAsked`: it asked you something in this turn. */
export async function noteLeft($: EngineInterface, hasAsked: boolean) {
  const since = await $.clock.now()
  const note = async () => {
    const { id, needsYou } = await ownMark($)
    // Too late: by now the mark may be about how this turn ended, and other turns may have followed.
    if ((await $.clock.now()) - since >= PATIENCE) return
    // The turn still runs, so a mark that's there already is about an earlier one.
    await $.store.set(keyOf(id), { since, isMarkOld: needsYou && !hasAsked } satisfies Left)
  }
  await Promise.race([note().catch(() => undefined), $.clock.sleep(PATIENCE)])
}

/** Drops this session's note, unless it's from after `at`. Nobody waits for it, and if the app can't answer yet, it tries again after each of `waits`. */
export function forgetLeft($: EngineInterface, at: number, [wait, ...waits]: number[] = [3000, 15_000, 60_000]) {
  void drop($, at).catch(() => wait && $.clock.after(wait, () => forgetLeft($, at, waits)))
}

async function drop($: EngineInterface, at: number) {
  const key = keyOf((await ownMark($)).id)
  const { value, version } = await $.store.get(key, { isVersioned: true })
  const since = sinceOf(value)
  const isNewer = since > at && since <= (await $.clock.now())
  // Another new one may come in between.
  if (value && !isNewer) await $.store.delete(key, { ifVersion: version })
}

/** What a session is doing now. With something it left running, it's at work for up to an hour, unless it failed or needs you. */
export async function doing($: EngineInterface, id: string, isResting?: boolean): Promise<Activity | Problem> {
  const now = await activity($, id, isResting)
  if ('problem' in now || now.isInTurn || now.isArchived) return now
  const left = (await $.store.get(keyOf(id))) as Left | undefined
  const isNews = now.state === 'failed' || (now.state === 'needs_input' && !left?.isMarkOld)
  if (!left || isNews || !(await isOpen($, id))) return now
  const age = (await $.clock.now()) - sinceOf(left)
  // It can't be read, or the clock was set back: then it says nothing.
  if (!(age >= 0)) return now
  // What still runs may count as activity in the app, but the session did nothing since.
  return { ...now, state: age < MOST ? 'working' : 'idle', activeAt: left.since, hasLeft: true }
}
