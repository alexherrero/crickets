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

/** How often to look, a second apart, while the app doesn't know yet where a session is. */
const LOOKS = 5
let starts = 0

/** Moves the session this runs in to Now, if that is where it goes. */
export async function sortSelf($: EngineInterface) {
  const mine = ++starts
  const all = await sections($)
  let self = await thisSession($)
  for (let look = 1; self.section === undefined && look < LOOKS; look++) {
    await $.clock.sleep(1000)
    self = await thisSession($)
  }
  const now = goesTo(self, all)
  // A newer turn looks for itself. After it, a session someone dragged away must stay there.
  if (now && mine === starts) await moveTo($, 'self', now)
}
