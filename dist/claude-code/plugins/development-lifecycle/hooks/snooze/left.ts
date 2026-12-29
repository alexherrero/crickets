// A session that stops while a command or helper it started still runs hasn't
// finished. The app doesn't always show that, but the session itself is told when
// its turn ends. So it leaves a note for whoever waits for it: that something
// runs and since when, and nothing about what.
import type { EngineInterface } from 'claude-code'

import { type Activity, activity, isOpen, ownMark } from './app'
import type { Problem } from './github'

/** How long that can keep a session from being finished. */
const MOST = 60 * 60_000

/** `since`: when it stopped. `isMarkOld`: a question from an earlier turn was still marked on its row. */
type Left = { since: number; isMarkOld: boolean }
const keyOf = (id: string) => `left:${id}`

/** Notes, at the end of this session's turn, that something still runs. `hasAsked`: it asked you something in this turn. */
export async function noteLeft($: EngineInterface, hasAsked: boolean) {
  const { id, needsYou } = await ownMark($)
  // The turn still runs, so a mark that's there already is about an earlier one.
  await $.store.set(keyOf(id), { since: await $.clock.now(), isMarkOld: needsYou && !hasAsked } satisfies Left)
}

/** Drops this session's note, unless it's from after `at`. Nobody waits for it, and if the app can't answer yet, it tries again after each of `waits`. */
export function forgetLeft($: EngineInterface, at: number, [wait, ...waits]: number[] = [3000, 15_000, 60_000]) {
  void drop($, at).catch(() => wait && $.clock.after(wait, () => forgetLeft($, at, waits)))
}

async function drop($: EngineInterface, at: number) {
  const key = keyOf((await ownMark($)).id)
  const { value, version } = await $.store.get(key, { isVersioned: true })
  // A new one may come in between. One that can't be read goes too.
  if (value && !((value as Left).since > at)) await $.store.delete(key, { ifVersion: version })
}

/** What a session is doing now. With something it left running, it's at work for up to an hour, unless it failed or needs you. */
export async function doing($: EngineInterface, id: string): Promise<Activity | Problem> {
  const now = await activity($, id)
  if ('problem' in now || now.isInTurn || now.isArchived) return now
  const left = (await $.store.get(keyOf(id))) as Left | undefined
  const isNews = now.state === 'failed' || (now.state === 'needs_input' && !left?.isMarkOld)
  if (!left || isNews || !(await isOpen($, id))) return now
  // Also when it can't be read, or is from a clock that was set back since.
  const isOver = !(Math.abs((await $.clock.now()) - left.since) < MOST)
  // What still runs may count as activity in the app, but the session did nothing since.
  return { ...now, state: isOver ? 'idle' : 'working', activeAt: left.since, hasLeft: true }
}
