// Sends a session to the sidebar section Now when it starts work. Having a
// section with that name is what turns this on.
import type { EngineInterface } from 'claude-code'

import { moveTo, sections, thisSession } from './app'
import type { Section, Session } from './request'

/** A session in a section other than these is left where it is. */
const SORTED = ['now', 'soon', 'later', 'whenever']

const plain = (name: string) => name.trim().toLowerCase()

export const sectionCalled = (name: string, sections: Section[]) => sections.find(s => plain(s.name) === plain(name))

/** Whether a session may be moved without anyone naming a section for it. */
export const mayMove = ({ nested, pinned, section }: Session) =>
  !nested && !pinned && section !== undefined && (section === null || SORTED.includes(plain(section)))

/** The section Now, if that is where a session that starts work goes. */
export function goesTo(session: Session, sections: Section[]): Section | undefined {
  if (!mayMove(session) || (session.section && plain(session.section) === 'now')) return undefined
  return sectionCalled('Now', sections)
}

/** Moves the session this runs in to Now, if that is where it goes. */
export async function sortSelf($: EngineInterface) {
  const now = goesTo(await thisSession($), await sections($))
  if (now) await moveTo($, 'self', now)
}
