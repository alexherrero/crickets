// Turns Claude's answer about a line into what `request.ts` makes of one, or into
// a question. Plain functions: nothing here calls Claude or the app. An answer is
// only used once it holds: the time is ahead, the sessions and the section exist,
// and the note, the section and the pull request were typed. Someone else may have
// written a title that Claude read, so a title alone never decides any of those.
import { LONGEST_WAIT, NOTE_ONLY, type Reading, type Request, type Section, type Session, type Settled, planFor, readRequest, sectionCalled, sessionChoices, wordsOf } from './request'
import { code } from './text'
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

/** `typed`: the section's name, as someone typed it. */
function askWhere(sections: Section[], typed?: string): Question {
  const choices = [...sections.map(s => ({ id: s.id, label: s.name })), { id: NOTE_ONLY, label: 'No section' }]
  if (!typed) return asked('section', 'Which section do you mean?', "It isn't clear which section you mean.", choices)
  const lacks = (name: string) => `The sidebar has no section called ${name}.`
  return asked(`section:${typed}`, `${lacks(`"${typed}"`)} Which one do you mean?`, lacks(code(typed)), choices)
}

/** The choice that says Claude picked the right sessions. */
export const SURE = 'sure'
/** Asks about sessions that nobody named, such as the ones "everything" stands for. It names them all, since a yes counts for each. */
function askSure(found: Session[]): Question {
  const names = found.map(s => `"${s.title}"`).join(', ')
  const question = found.length === 1 ? `Do you mean ${names}?` : `Do you mean these ${found.length} sessions: ${names}?`
  return asked(SURE, question, "It isn't clear which session you mean.", [{ id: SURE, label: 'Yes' }])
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

const WORD = /[\p{L}\p{M}\p{N}]+/gu
const IN_WORD = /[\p{L}\p{M}\p{N}]/u
/** These put nothing between words. */
const UNSPACED = /[\p{sc=Han}\p{sc=Hira}\p{sc=Kana}\p{sc=Thai}\p{sc=Lao}\p{sc=Khmr}\p{sc=Mymr}]/u
const isInsideWord = (text: string, at: number) => [text[at - 1], text[at]].every(c => c !== undefined && IN_WORD.test(c) && !UNSPACED.test(c))
/** Where `part` stands last in `text` without starting or ending inside a word. -1: nowhere. */
function placeOf(part: string, text: string) {
  let at = text.lastIndexOf(part)
  while (at >= 0 && (isInsideWord(text, at) || isInsideWord(text, at + part.length))) at = at ? text.lastIndexOf(part, at - 1) : -1
  return at
}
/** What was typed apart from the note: `clean the house` names no section. */
const without = (note: string | undefined, typed: string[]) =>
  typed.map(text => {
    const at = note ? placeOf(note, text) : -1
    return at < 0 ? text : `${text.slice(0, at)} ${text.slice(at + note!.length)}`
  })
/** Right before a note, this turns it around: `don't merge`. One too many only costs a question. */
const NEGATION = /(?:n['’]t|(?<!\p{L})(?:not|cannot|never|no|nor|without|(?:do|does|did|wo|would|ca|could|must|should|need|is|are|was|were|has|have|had)nt))[^\p{L}\p{N}]*$/iu

/** Whether `text` only says when, also in words that today's matching doesn't take. */
function saysWhen(text: string, now: number) {
  const time = text.replace(/^[^\p{L}\p{N}]+/u, '').replace(/^(?:first\s+thing|early|late|sometime|again)\s+/i, '').trim()
  return /^(?:at|by|until|till|around|about)\s+\d{1,2}$/i.test(time) || readWhen(time, now) !== undefined
}

/**
 * A note the way it was typed: whole words in a row, with at most a time left
 * out of the middle. Undefined when nobody typed it.
 */
function noteIn(note: string, typed: string[], now: number): string | undefined {
  const noted = note.toLowerCase().match(WORD) ?? []
  for (const text of typed) {
    const at = placeOf(note, text)
    if (at >= 0 && !NEGATION.test(text.slice(0, at))) return note
    if (!noted.length) continue
    const words = [...text.matchAll(WORD)].map(({ 0: word, index }) => ({ word: word.toLowerCase(), from: index, to: index + word.length }))
    /** How many words of the note, from its `done`th on, stand in a row from word `i`. */
    const inRow = (i: number, done = 0) => {
      let n = 0
      while (done + n < noted.length && words[i + n]?.word === noted[done + n]) n++
      return n
    }
    for (const [i, { from }] of words.entries()) {
      if (NEGATION.test(text.slice(0, from))) continue
      const most = inRow(i)
      if (most && most === noted.length) return text.slice(from, words[i + most - 1]!.to)
      // In `deploy in 2 hours in staging` the first "in" is the time's.
      for (let n = most; n > 0; n--) {
        const { to } = words[i + n - 1]!
        const rest = words.findIndex((_, j) => j > i + n && n + inRow(j, n) === noted.length)
        if (rest < 0) continue
        const [, left, marks] = /^(.*?)([^\p{L}\p{N}]*)$/su.exec(text.slice(to, words[rest]!.from))!
        // A bracket that opened in front of the time goes with it.
        const kept = /[([]/.test(left!) ? marks!.replace(/^[)\]]/, '') : marks!
        if (saysWhen(left!, now)) return text.slice(from, to) + kept + text.slice(words[rest]!.from, words[rest + noted.length - n - 1]!.to)
      }
    }
  }
  return undefined
}

/**
 * Whether a section was typed as one. In the line that is after "in" or "to",
 * with "section" beside it, on its own, or in its own capitals: `clean the house`
 * names none. In what was typed or picked after a question, the name is enough.
 */
function isNamed(name: string, sections: Section[], [line = '', ...answers]: string[]) {
  const shown = sectionCalled(name, sections)?.name ?? name
  const gap = String.raw`[^\p{L}\p{N}]+`
  const words = wordsOf(name).join(gap)
  if (!words) return [line, ...answers].some(text => text.includes(name))
  const typed = `(?<![\\p{L}\\p{N}])${words}(?![\\p{L}\\p{N}])`
  const asSection = new RegExp(String.raw`(?<!\p{L})(?:in|into|to|under|section)(?:\s+(?:the|my))?(?:\s+section)?${gap}${typed}|${typed}\s+section\b|^[^\p{L}\p{N}]*${typed}[^\p{L}\p{N}]*$`, 'iu')
  return asSection.test(line) || (/\p{Lu}/u.test(shown) && placeOf(shown, line) >= 0) || answers.some(text => new RegExp(typed, 'iu').test(text))
}

const NUMBER = String.raw`#?(?<number>\d+)`
const REPO = String.raw`(?:https?://(?:www\.)?github\.com/)?(?<repo>(?=[\w.-]*[a-z])[\w.-]+/(?=[\w.-]*[a-z])[\w.-]*\w)/?(?![\w/#])`
/** `PR 371 is merged in the acme/app repo`, and `acme/app's PR 371`. */
const IN_REPO = [
  String.raw`(?<![\w/:.-])${NUMBER}(?:\s+(?!(?:and|then)\b)[\p{L}'’]+){0,5}?\s+(?:in|on|of|from|at)\s+(?:the\s+)?${REPO}`,
  String.raw`(?<![\w/.-])${REPO}(?:['’]s)?(?:\s+repo(?:sitory)?)?\s+(?:PR\s*|pull(?:\s+request)?\s*|(?=#))${NUMBER}`,
].map(words => new RegExp(words, 'giu'))

/**
 * The pull requests that may be meant by `text`. A number belongs to a repository
 * only when they are typed together. `isApart`: it has a repository without a number.
 */
function pullsIn(text: string) {
  const pulls: { number: number; repo?: string }[] = []
  let isApart = false
  let rest = text
  for (const typed of IN_REPO) {
    for (const { groups } of rest.matchAll(typed)) pulls.push({ number: Number(groups!.number), repo: groups!.repo })
    rest = rest.replace(typed, ' ')
  }
  rest = rest.replace(/\S*\/\S*/g, typed => {
    const word = typed.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '')
    const pr = pullRequestIn(word)
    if (pr && pr !== 'own') pulls.push(pr)
    else isApart ||= new RegExp(`^${REPO}`, 'iu').test(word)
    return ' '
  })
  for (const [number] of rest.matchAll(/\d+/g)) pulls.push({ number: Number(number) })
  return { pulls, isApart }
}

/** Whether two words are the same but for one letter too many, or for the order of the letters: NSA and NAS. */
function isClose(a: string, b: string) {
  if (a === b) return true
  if (/\d/.test(a + b)) return false
  const left = [...b]
  const extra = [...a].filter(letter => !left.includes(letter) || !left.splice(left.indexOf(letter), 1))
  return Math.min(a.length, b.length) > 2 && extra.length + left.length <= 1
}

/** Words that name nothing, so a title that shares one with the line isn't named by it. */
const SAYS_NOTHING = /^(?:an?|and|for|in|is|it|of|on|or|the|to|until)$/

/** What counts as said by the person: the texts they typed, and the sessions, by id, that they meant for sure. */
export type Said = { typed: string[]; meant: string[] }

/** What an answer comes to. */
export function readAnswer(answer: Answer, request: Request, said: Said): Settled | Question {
  const reading = settle(answer, request, said.typed)
  if (reading.kind === 'question') return reading
  const telling = (text: string) => wordsOf(text).filter(word => !SAYS_NOTHING.test(word))
  const words = said.typed.flatMap(telling)
  const unsure = namedIn(answer, request).filter(({ id }) => !said.meant.includes(id))
  const isTyped = ({ title }: Session) => telling(title).some(part => words.some(word => isClose(part, word)))
  return unsure.every(isTyped) ? reading : askSure(unsure)
}

/** Every session that an answer names. */
export function namedIn({ sessions, wait_for, wait_session }: Answer, request: Request): Session[] {
  const numbers = new Set([...sessions, ...(wait_for === 'finishes' ? [wait_session!] : [])])
  return [...numbers].map(n => request.sessions[n - 1]).filter(s => s !== undefined)
}

function settle(answer: Answer, request: Request, typed: string[]): Settled | Question {
  const { now, sessions, sections } = request
  if (answer.unclear) return answer.unclear === 'session' ? askWho(answer.fits, request) : askWhen(answer.unclear)
  const chosen = [...new Set(answer.sessions)].map(n => sessions[n - 1])
  if (!chosen.length || !chosen.every(s => s !== undefined)) return askWho([], request)

  const given = answer.note.trim()
  const note = given && noteIn(given, typed, now)
  const outside = without(note, typed)
  const [into, section] = [answer.put_in, answer.move_to].map(put => {
    const name = put?.trim()
    if (!name) return undefined
    return isNamed(name, sections, outside) ? (sectionCalled(name, sections) ?? askWhere(sections, name)) : askWhere(sections)
  })
  if (into && 'kind' in into) return into
  if (section && 'kind' in section) return section

  let until: Until<Session> | undefined
  if (answer.wait_for === 'finishes') {
    const session = sessions[(answer.wait_session ?? 0) - 1]
    if (!session) return askWho([], request)
    until = { what: answer.wait_for, session }
  } else if (answer.wait_for) {
    const pr = pullRequestIn(answer.pull_request ?? '')
    const isIn = (text: string) => pr === 'own' || pullsIn(text).pulls.some(({ number, repo }) => number === pr?.number && repo?.toLowerCase() === pr.repo?.toLowerCase())
    // A repository that stands elsewhere in the line may be the one of this number.
    const isSure = pr === 'own' || !!pr?.repo || !pullsIn(outside[0]!).isApart || typed.slice(1).some(isIn)
    if (!pr || !typed.some(isIn) || !isSure) {
      const why = "It isn't clear which pull request you mean."
      return asked('pull', 'Which pull request do you mean? Type its number or its link.', why, [{ id: 'own', label: "This session's own" }])
    }
    until = { what: answer.wait_for, pr }
  }

  const when = whenIn(answer, now, typed.join('\n'))
  if (typeof when === 'string') return askWhen(when)
  if (when === undefined && !until) {
    // With no time, a section is where it goes now.
    const to = into || section
    return to && !(into && section) && !given ? { kind: 'move', sessions: chosen, into: to } : askWhen('time')
  }
  if (note === undefined) return asked('note', 'What should the note say?', "It isn't clear what the note should say.", [{ id: 'none', label: 'No note' }])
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
  // One may wait for something before its time, and the other for nothing, or for something else.
  const other = { ...matched, until: matched.until ?? until }
  return isSame(other.at, reading.at) && goalOf(other.until) === goalOf(reading.until) ? undefined : other
}

const HAPPENS = { ready: 'is ready to merge', merged: 'is merged', news: 'has news', finishes: 'finishes' } as const
/** What it waits for, in words. */
function goalOf(until: Ready['until']) {
  if (!until) return undefined
  const { what } = until
  if (what === 'finishes') return `"${until.session.title}" ${HAPPENS[what]}`
  const { pr } = until
  return `${pr === 'own' ? 'the PR' : pr.repo ? `${pr.repo.toLowerCase()}#${pr.number}` : `PR ${pr.number}`} ${HAPPENS[what]}`
}

/** The choice that keeps the time Claude read. */
export const THIS_TIME = 'this'
export function whichTime(reading: Ready, other: Ready): Question {
  const goal = reading.until && other.until && goalOf(reading.until) !== goalOf(other.until) ? goalOf : () => 'it happens'
  const said = ({ at, until }: Ready) => (until ? `When ${goal(until)}, or ${whenOf(at)}` : whenOf(at))
  const choices = [{ id: THIS_TIME, label: said(reading) }, { id: 'other', label: said(other) }]
  return { ...asked('times', 'That could mean two times. Which one do you mean?', 'That could mean two times.', choices), isAboutTime: true }
}
