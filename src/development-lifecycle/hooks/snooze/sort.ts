// Moves sessions between the sidebar sections Now, Soon, Later and Whenever:
// to Now when one starts work or a snooze ends, and out of it when `/snooze` is
// asked to. Having a section called Now is what turns all of it on.
import type { EngineInterface } from 'claude-code'

import { isUntouchedRun, moveTo, sections, sessionBy } from './app'
import { type Section, type Session, sectionCalled } from './request'
import { code, words } from './text'

/** A session in a section other than these is left where it is. */
const SORTED = ['now', 'soon', 'later', 'whenever']

const plain = (name: string) => name.trim().toLowerCase()

/** Whether a session that starts work there goes to Now. */
export const isSorted = (section: string) => SORTED.includes(plain(section))

/** Whether a session may be moved without anyone naming a section for it. */
export const mayMove = ({ nested, pinned, section }: Session) =>
  !nested && !pinned && section !== undefined && (section === null || isSorted(section))

/** The section Now, if that is where a session that starts work goes. */
export function goesTo(session: Session, sections: Section[]): Section | undefined {
  if (!mayMove(session) || (session.section && plain(session.section) === 'now')) return undefined
  return sectionCalled('Now', sections)
}

/** How often to look, a second apart, while the app doesn't know yet where a session is. */
const LOOKS = 5

/** A session, once the app knows where it is, or as it is when that takes too long. */
async function located($: EngineInterface, id: string): Promise<Session> {
  let session = await sessionBy($, id)
  for (let look = 1; session.section === undefined && look < LOOKS; look++) {
    await $.clock.sleep(1000)
    session = await sessionBy($, id)
  }
  return session
}

let starts = 0

/** Moves the session this runs in to Now, if that is where it goes. */
export async function sortSelf($: EngineInterface) {
  const mine = ++starts
  const all = await sections($)
  if (!sectionCalled('Now', all)) return
  const now = goesTo(await located($, 'self'), all)
  // A newer turn looks for itself. After it, a session someone dragged away must stay there.
  if (now && mine === starts) await moveTo($, 'self', now)
}

/** Moves a session whose snooze is over to Now, by the same rule. */
export async function bringBack($: EngineInterface, id: string) {
  const all = await sections($)
  if (!sectionCalled('Now', all)) return
  const now = goesTo(await located($, id), all)
  if (now && !(await isUntouchedRun($, id))) await moveTo($, id, now)
}

/** Moves a session whose snooze is over to the section asked for, unless it was pinned since. */
export async function takeTo($: EngineInterface, id: string, section: Section) {
  if ((await sessionBy($, id)).pinned) throw new Error("it's pinned, and the app unpins what it moves.")
  await moveTo($, id, section)
}

/** Where a session is after `/snooze`, and what to say of that. */
export type Placed = { session: Session; moved: boolean; said: string }

/**
 * Moves a session to the section someone named, or else to Soon if it may move
 * at all. It never throws: the snooze is set by then, so a failure is only told.
 */
export async function setAside(
  $: EngineInterface,
  known: Session,
  sections: Section[],
  into?: Section,
): Promise<Placed> {
  const to = into ?? sectionCalled('Soon', sections)
  let session = known
  const stays = (said: string) => ({ session, moved: false, said })
  try {
    // Someone may have moved it while a question was open.
    session = { ...(await sessionBy($, known.id)), scheduled: known.scheduled }
  } catch (error) {
    return stays(`wasn't moved, because the app said ${code(words(error).replace(/\.$/, ''))}.`)
  }
  const { id, nested, pinned, scheduled, section } = session
  if (nested) {
    // The parent may be closed, so it isn't always among the sessions read before.
    const parent = session.parent && (await sessionBy($, session.parent).catch(() => undefined))
    return stays(`stays under its parent${parent ? ` ${code(parent.title)}` : ''}.`)
  }
  if (pinned) return stays('stays pinned, because the app unpins what it moves.')
  if (scheduled) return stays('stays where it is, because a schedule started it.')
  if (!into && section === undefined) return stays("stays where it is, because the app doesn't say which section it's in.")
  if (section && ((!into && !mayMove(session)) || section === to?.name)) return stays(`stays in ${code(section)}.`)
  if (!to) return stays('stays where it is, because the sidebar has no section called `Soon`.')
  try {
    await moveTo($, id, to)
  } catch (error) {
    return stays(`wasn't moved to ${code(to.name)}, because the app said ${code(words(error).replace(/\.$/, ''))}.`)
  }
  return { session: { ...session, section: to.name }, moved: true, said: `went to ${code(to.name)}.` }
}
