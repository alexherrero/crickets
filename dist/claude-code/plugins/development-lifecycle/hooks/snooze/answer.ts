// Turns Claude's answer about a line into what `request.ts` makes of one, or into
// a question. Plain functions: nothing here calls Claude or the app. An answer is
// only used once it holds: the sessions and the section exist, the time is ahead,
// and the note is made of words that were typed.
import { LONGEST_WAIT, NOTE_ONLY, type Reading, type Request, type Section, type Session, type Settled, planFor, readRequest, sectionCalled, sessionChoices } from './request'
import { type Until, pullRequestIn } from './until'
import { readWhen, whenOf } from './when'

export const WAITS = ['ready', 'merged', 'news', 'finishes'] as const
export const UNCLEAR = ['session', 'several', 'wait', 'gone', 'time'] as const

/** What Claude answers. A session is only ever named by its number in the list. */
export type Answer = {
  sessions: number[]
  after_minutes: number | null
  date: string | null
  time: string | null
  wait_for: (typeof WAITS)[number] | null
  pull_request: string | null
  wait_session: number | null
  put_in: string | null
  move_to: string | null
  note: string
  /** The sessions that a name fits equally well. */
  fits: number[]
  unclear: (typeof UNCLEAR)[number] | null
}

/** `why`: why nothing is set when it stays open. `isAboutTime`: its answer says when. */
export type Question = Extract<Reading, { kind: 'question' }> & { why: string; isAboutTime?: boolean }
type Ready = Extract<Reading, { kind: 'ready' }>

const asked = (key: string, question: string, why: string, choices: Question['choices'] = []): Question => ({ kind: 'question', key, question, why, choices })

const WHEN = {
  time: ['When should it come back?', "It isn't clear when it should come back."],
  gone: ['That time has gone. When should it come back?', 'That time has gone.'],
  wait: ["It can't watch for that. When should it come back instead?", "It can't watch for that."],
  several: ['It can wait for one thing only. When should it come back?', 'It can wait for one thing only.'],
} as const
const TIMES = ['In an hour', 'In 3 hours', 'Tomorrow morning', 'Next week'].map(label => ({ id: label, label }))
function askWhen(what: keyof typeof WHEN): Question {
  const [question, why] = WHEN[what]
  return { ...asked(what, question, why, TIMES), isAboutTime: true }
}

/** Asks which session is meant. By name: a number in Claude's list says nothing to anyone else. */
function askWho(fits: number[], { text, sessions }: Request): Question {
  const found = sessions.filter((_, i) => fits.includes(i + 1))
  const choices = sessionChoices(text, found, sessions)
  if (found.length === 1) return asked('session', 'Is this the session you mean?', "It isn't clear which session you mean.", choices)
  const why = found.length ? 'That name fits several sessions.' : 'No session has that name.'
  return asked('session', `${why} Which one do you mean?`, why, choices)
}

function askWhere(typed: string, sections: Section[]): Question {
  const why = `The sidebar has no section called "${typed}".`
  return asked(`section:${typed}`, `${why} Which one do you mean?`, why, [
    ...sections.map(s => ({ id: s.id, label: s.name })),
    { id: NOTE_ONLY, label: 'No section' },
  ])
}

const MINUTE = 60_000
const DAY_MINUTES = 24 * 60
const isSame = (a: number, b: number) => Math.abs(a - b) < MINUTE

/** When an answer says it comes back. Undefined: it names no time. */
function whenIn({ after_minutes: minutes, date, time }: Answer, now: number, typed: string): number | 'gone' | 'time' | undefined {
  const named: string[] = []
  if (minutes !== null) {
    // 3 days on it's the same hour, also when the clocks change. 24 hours are 24 hours.
    const days = minutes / DAY_MINUTES
    const isInDays = Number.isInteger(days) && !new RegExp(String.raw`(?<!\d)${days * 24}(?!\d)`).test(typed)
    named.push(isInDays ? `in ${days} days` : `in ${minutes} minutes`)
  }
  if (date || time) named.push(`${date} ${time}`)
  const found = named.map(words => readWhen(words, now))
  const moments: number[] = []
  for (const when of found) {
    if (when === undefined) return 'time'
    if (when === 'past' || 'gone' in when) return 'gone'
    moments.push(when.at)
  }
  const [at, other = at] = moments
  return at === undefined || isSame(at, other!) ? at : 'time'
}

const wordsOf = (text: string): string[] => text.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []
/** Whether a note only holds words that were typed, in the order they were typed in. Some languages put nothing between words. */
function isTyped(note: string, typed: string) {
  if (typed.includes(note)) return true
  const words = wordsOf(typed)
  const noted = wordsOf(note)
  let from = 0
  return noted.length > 0 && noted.every(word => (from = words.indexOf(word, from) + 1) > 0)
}

/** What an answer comes to. `typed`: the line, and what was answered to a question about it. */
export function readAnswer(answer: Answer, request: Request, typed: string): Settled | Question {
  const { now, sessions, sections } = request
  if (answer.unclear) return answer.unclear === 'session' ? askWho(answer.fits, request) : askWhen(answer.unclear)
  const chosen = [...new Set(answer.sessions)].map(n => sessions[n - 1])
  if (!chosen.length || !chosen.every(s => s !== undefined)) return askWho([], request)

  const [into, section] = [answer.put_in, answer.move_to].map(name => name?.trim() && (sectionCalled(name, sections) ?? askWhere(name.trim(), sections)))
  if (into && 'kind' in into) return into
  if (section && 'kind' in section) return section

  let until: Until<Session> | undefined
  if (answer.wait_for === 'finishes') {
    const session = sessions[(answer.wait_session ?? 0) - 1]
    if (!session) return askWho([], request)
    until = { what: answer.wait_for, session }
  } else if (answer.wait_for) {
    const pr = pullRequestIn(answer.pull_request ?? '')
    if (!pr) {
      const why = "It isn't clear which pull request you mean."
      return asked('pull', 'Which pull request do you mean? Type its number or its link.', why, [{ id: 'own', label: "This session's own" }])
    }
    until = { what: answer.wait_for, pr }
  }

  const note = answer.note.trim()
  const when = whenIn(answer, now, typed)
  if (typeof when === 'string') return askWhen(when)
  if (when === undefined && !until) {
    // With no time, a section is where it goes now.
    const to = into || section
    return to && !(into && section) && !note ? { kind: 'move', sessions: chosen, into: to } : askWhen('time')
  }
  if (!isTyped(note, typed)) return asked('note', 'What should the note say?', "It isn't clear what the note should say.", [{ id: 'none', label: 'No note' }])
  const deadline = readWhen(LONGEST_WAIT, now) as { at: number }
  return planFor(chosen, { at: when ?? deadline.at, note, section: section || undefined, into: into || undefined, until }, request)
}

/**
 * What today's matching makes of a request, if that comes back at another moment than `reading`.
 * `until`: what it waits for according to the rest of the line, when the request holds only an answer.
 */
export function otherTime(reading: Ready, request: Request, until?: Ready['until']): Ready | undefined {
  const picks: Record<string, string> = {}
  let matched = readRequest({ ...request, picks })
  // It asks about names, never about the time, so any choice will do. Only the session it waits for would count.
  while (matched.kind === 'question' && matched.choices[0] && !(matched.key in picks)) {
    if (matched.key.startsWith('finishes:')) return undefined
    picks[matched.key] = matched.choices[0].id
    matched = readRequest({ ...request, picks })
  }
  if (matched.kind !== 'ready') return undefined
  // One waits only for its time, and the other for something before that.
  const other = { ...matched, until: matched.until ?? until }
  return isSame(other.at, reading.at) && !other.until === !reading.until ? undefined : other
}

/** The choice that keeps the time Claude read. */
export const THIS_TIME = 'this'
export function whichTime(reading: Ready, other: Ready): Question {
  const said = ({ at, until }: Ready) => (until ? `When it happens, or ${whenOf(at)}` : whenOf(at))
  const choices = [{ id: THIS_TIME, label: said(reading) }, { id: 'other', label: said(other) }]
  return { ...asked('times', 'That could mean two times. Which one do you mean?', 'That could mean two times.', choices), isAboutTime: true }
}
