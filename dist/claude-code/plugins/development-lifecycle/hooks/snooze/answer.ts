// Turns Claude's answer about a line into what `request.ts` makes of one, or into
// a question. Plain functions: nothing here calls Claude or the app. Claude has seen
// only what was typed, so this is where a typed name becomes a session, a section or
// a pull request. What an answer names has to be typed, and the time has to be ahead.
import { HERE, LONGEST_WAIT, NOTE_ONLY, type Reading, type Request, type Section, type Session, type Settled, matching, planFor, readRequest, sessionChoices, wordsOf } from './request'
import { code } from './text'
import { HAPPENS, type Until, isRepoIn, pullRequestIn } from './until'
import { MORNING, readWhen, whenOf } from './when'

export const WAITS = ['ready', 'merged', 'news', 'finishes'] as const
export const UNCLEAR = ['several', 'wait', 'gone', 'time'] as const

/** What Claude answers. Every name in it is one that was typed, or "this" for the session it was typed in. */
export type Answer = {
  /** With `is_all`, the ones to leave out. */
  sessions: string[]
  is_all: boolean
  after_minutes: number | null
  date: string | null
  time: string | null
  wait_for: (typeof WAITS)[number] | null
  pull_request: string | null
  wait_session: string | null
  put_in: string | null
  move_to: string | null
  note: string
  unclear: (typeof UNCLEAR)[number] | null
}

/** What the person said: the line and a typed answer, and the ids of the choices they picked, by the question's key. */
export type Said = { typed: string[]; picks: Record<string, string[]> }

/** `why`: why nothing is set when it stays open. `isAboutTime`: its answer says when. `inShort`: what Claude hears of it, when it lists titles. */
export type Question = Extract<Reading, { kind: 'question' }> & { why: string; isAboutTime?: boolean; inShort?: string }
type Ready = Extract<Reading, { kind: 'ready' }>

const asks = (key: string, question: string, why: string, choices: Question['choices'] = []): Question => ({ kind: 'question', key, question, why, choices })

const WHEN = {
  time: ['When should it come back?', "It isn't clear when it should come back."],
  gone: ['That time has gone. When should it come back?', 'That time has gone.'],
  wait: ["It can't watch for that. When should it come back instead?", "It can't watch for that."],
  several: ['It can wait for one thing only. When should it come back?', 'It can wait for one thing only.'],
} as const
const TIMES = ['In an hour', 'In 3 hours', 'Tomorrow morning', 'Next week'].map(label => ({ id: label, label }))
function askWhen(what: keyof typeof WHEN): Question {
  const [question, why] = WHEN[what]
  return { ...asks(what, question, why, TIMES), isAboutTime: true }
}

/** Asks which session a typed name stands for. */
function askWho(name: string, found: Session[], { text, sessions }: Request): Question {
  const why = (name: string) => (found.length ? `Several sessions fit ${name}.` : `No session fits ${name}.`)
  return asks(`session:${name}`, `${why(`"${name}"`)} Which one do you mean?`, why(code(name)), sessionChoices(text, found, sessions))
}

function askWhere(name: string, found: Section[], sections: Section[]): Question {
  const why = (name: string) => (found.length ? `Several sections fit ${name}.` : `The sidebar has no section called ${name}.`)
  const choices = [...(found.length ? found : sections).map(s => ({ id: s.id, label: s.name })), { id: NOTE_ONLY, label: 'No section' }]
  return asks(`section:${name}`, `${why(`"${name}"`)} Which one do you mean?`, why(code(name)), choices)
}

/** Asks about "everything". It names every session, and a yes counts for those and no others. */
export const SURE = 'sure'
const idsOf = (chosen: Session[]) => chosen.map(s => s.id).join(' ')
const askSure = (chosen: Session[]): Question => ({
  ...asks(SURE, `Do you mean these ${chosen.length} sessions: ${chosen.map(s => `"${s.title.replace(/["“”\s]+/g, ' ').trim()}"`).join(', ')}?`, "It isn't clear which sessions you mean.", [{ id: idsOf(chosen), label: 'Yes' }]),
  inShort: 'Do you mean all of these sessions?',
})

/** The pull request of this session. */
const OWN = 'own'
const askPull = () =>
  asks('pull', 'Which pull request do you mean? Type its number or its link.', "It isn't clear which pull request you mean.", [{ id: OWN, label: "This session's own" }])

/** Words that may stand around a name: `the garden one`, `my NAS session`. */
const AROUND = /^(?:the|a|an|my|our|this|that|ones?|sessions?|chats?|sections?)$/
/** Words that name nothing by themselves: `not that one`, `the other one`, `no, wait`. */
const IDLE = /^(?:no|not|none|neither|either|any|other|another|different|same|else|but|except|only|just|please|wait|actually|sorry|well|oh|yes|ok|okay|and|or|of|for|in|on|at|to|with|is|it|i|you|what|which|why|how|nein|nicht|non|pas|ni|não)$/
/** The words of a name without those that may stand around it. */
const coreOf = (name: string) => wordsOf(name).filter(word => !AROUND.test(word))

/** Whether two words are the same but for one slip: a letter too many or too few, a wrong one, or two that changed places. A number has none. */
function isClose(a: string, b: string) {
  if (a === b) return true
  const [short, long] = a.length < b.length ? [a, b] : [b, a]
  if (/\d/.test(a + b) || short.length < 3 || long.length - short.length > 1) return false
  const from = [...short].findIndex((letter, i) => letter !== long[i])
  const [x, y] = from < 0 ? ['', ''] : [short.slice(from), long.slice(from)]
  if (short.length < long.length) return x === y.slice(1)
  return (short.length > 3 && x.slice(1) === y.slice(1)) || (x.slice(2) === y.slice(2) && x[0] === y[1] && x[1] === y[0])
}

/** The sessions that fit a typed name: those today's matching finds, or else those whose title or folder fits but for a slip. */
export function called(name: string, sessions: Session[]): Session[] {
  const words = coreOf(name)
  // Unless a title is just that.
  if (words.every(word => IDLE.test(word))) return sessions.filter(s => name.trim() && s.title.trim().toLowerCase() === name.trim().toLowerCase())
  const fits = (text: string) => words.every(word => wordsOf(text).some(its => isClose(word, its)))
  for (const way of [() => matching(name, sessions), () => matching(words.join(' '), sessions), () => sessions.filter(s => fits(s.title) || fits(s.folder))]) {
    const found = way()
    if (found.length) return found
  }
  return []
}
/** Sections, or the choices of a question, to find by their name. */
export const byName = (all: { id: string; name?: string; label?: string }[]): Session[] => all.map(({ id, name, label = name! }) => ({ id, title: label, folder: '' }))

const MINUTE = 60_000
const DAY_MINUTES = 24 * 60
const isSame = (a: number, b: number) => Math.abs(a - b) < MINUTE
/** Whether a whole number stands in a text, also right behind a letter, as in `pr371`. */
const hasNumber = (text: string, number: number) => new RegExp(String.raw`(?<!\d)${number}(?!\d)`).test(text)

/** When an answer says it comes back. Undefined: it names no time. */
function whenIn({ after_minutes: minutes, date, time }: Answer, now: number, typed: string): number | 'gone' | 'time' | undefined {
  const named: string[] = []
  if (minutes !== null) {
    // 3 days on it's the same hour, also when the clocks change. 24 hours are 24 hours.
    const days = minutes / DAY_MINUTES
    const isInDays = Number.isInteger(days) && !hasNumber(typed, days * 24)
    named.push(isInDays ? `in ${days} days` : `in ${minutes} minutes`)
  }
  if (date || time) named.push(`${date} ${time}`)
  const moments: number[] = []
  for (const words of named) {
    const when = readWhen(words, now)
    if (when === undefined) return 'time'
    if (when === 'past' || 'gone' in when) return 'gone'
    moments.push(when.at)
  }
  const [at, other = at] = moments
  return at === undefined || isSame(at, other!) ? at : 'time'
}

/** Some languages put nothing between words, so there each letter counts as one. */
const UNSPACED = String.raw`[\p{sc=Han}\p{sc=Hira}\p{sc=Kana}\p{sc=Thai}\p{sc=Lao}\p{sc=Khmr}\p{sc=Mymr}]`
const WORD = new RegExp(String.raw`${UNSPACED}|(?:(?!${UNSPACED})[\p{L}\p{M}\p{N}])+`, 'gu')
const placesOf = (text: string) => [...text.matchAll(WORD)].map(({ 0: word, index }) => ({ word: word.toLowerCase(), from: index, to: index + word.length }))
const inRow = (words: { word: string }[]) => ` ${words.map(w => w.word).join(' ')} `
/** Whether the words of `part` stand in a row in something that was typed. */
const isTyped = (part: string, typed: string[]) => placesOf(part).length > 0 && typed.some(text => inRow(placesOf(text)).includes(inRow(placesOf(part))))

/**
 * What a name that was typed stands for. Claude leaves out a "the" or "session", also one that belongs to
 * a title. So a title that was typed in full comes first: `budget session` is Budget session and not Budget review.
 */
function meant(name: string, all: Session[], typed: string[]): Session[] {
  if (!isTyped(name, typed)) return []
  const whole = all.filter(s => coreOf(s.title).join(' ') === coreOf(name).join(' ') && isTyped(s.title, typed))
  return whole.length ? whole : called(name, all)
}

/** How many words a time in the middle of a note has at most. */
const LONGEST_GAP = 12

/**
 * A note the way it was typed. Claude leaves the time out of it, also when that stands in the
 * middle. Anything else it left out there is put back. Undefined when it isn't what was typed.
 */
function noteIn(note: string, text: string, now: number, at?: number): string | undefined {
  const [noted, words] = [placesOf(note), placesOf(text)]
  if (!noted.length) return undefined
  // The marks around it stay when they were typed there too, as in `npm test`.
  const [open, close] = [note.slice(0, noted[0]!.from), note.slice(noted.at(-1)!.to)]
  const cut = (from: number, to: number, kept = text.slice(from, to)) => (text.endsWith(open, from) ? open : '') + kept + (text.startsWith(close, to) ? close : '')
  const found = inRow(words).indexOf(inRow(noted))
  if (found >= 0) {
    const first = inRow(words).slice(0, found + 1).split(' ').length - 2
    return cut(words[first]!.from, words[first + noted.length - 1]!.to)
  }
  /** How many of the note's first words stand from word `i` on, and how many of its last ones end there. */
  const heads = words.map((_, i) => noted.findIndex(({ word }, n) => words[i + n]?.word !== word))
  const tails = words.map((_, i) => noted.findIndex((_, n) => words[i - n]?.word !== noted[noted.length - 1 - n]!.word))
  let whole: string | undefined
  for (let i = 0; i < words.length; i++) {
    const head = heads[i]!
    for (let gap = 1; head > 0 && gap <= LONGEST_GAP; gap++) {
      const end = i + noted.length + gap - 1
      const tail = tails[end] ?? 0
      if (!tail || head + tail < noted.length) continue
      // In `deploy in 2 hours in staging` the first "in" is the time's.
      for (let n = head; n >= noted.length - tail; n--) {
        const [before, after] = [words[i + n - 1]!, words[i + n + gap]!]
        const [, left, marks] = /^(.*?)([^\p{L}\p{N}]*)$/su.exec(text.slice(before.to, after.from))!
        const when = readWhen(left!.replace(/^[^\p{L}\p{N}]+/u, '').replace(/^(?:first\s+thing|early|late)\s+/i, ''), now)
        const moment = typeof when === 'object' && 'at' in when ? when.at : NaN
        // A day alone may have its hour elsewhere: `call Ana tomorrow about the car at 3pm`.
        const isTheDay = at !== undefined && new Date(moment).getHours() === MORNING.hour && new Date(moment).toDateString() === new Date(at).toDateString()
        const isTheTime = isTheDay || (at !== undefined && isSame(moment, at))
        // A bracket that opened in front of the time goes with it.
        if (!isTheTime) continue
        const between = /[([]/.test(left!) ? marks!.replace(/^[)\]]/, '') : marks!
        return cut(words[i]!.from, words[end]!.to, text.slice(words[i]!.from, before.to) + between + text.slice(after.from, words[end]!.to))
      }
      whole ??= cut(words[i]!.from, words[end]!.to)
    }
  }
  return whole
}

/** What an answer comes to. */
export function readAnswer(answer: Answer, request: Request, { typed, picks }: Said): Settled | Question {
  const { now, self, sessions, sections } = request
  if (answer.unclear) return askWhen(answer.unclear)

  const picked = (name: string) => picks[`session:${name}`]
  const fitting = (name: string) => {
    const ids = picked(name)
    if (ids) return sessions.filter(s => ids.includes(s.id))
    return HERE.test(name.trim()) ? [self] : meant(name, sessions, typed)
  }
  const named = new Set<string>()
  for (const name of answer.sessions) {
    const found = fitting(name)
    if (!found.length || (found.length > 1 && !picked(name))) return askWho(name, found, request)
    for (const { id } of found) named.add(id)
  }
  const chosen = answer.is_all ? sessions.filter(s => !named.has(s.id)) : named.size ? sessions.filter(s => named.has(s.id)) : [self]
  if (!chosen.length) return { kind: 'refusal', text: 'That leaves no session.' }

  const places: (Section | undefined)[] = []
  for (const name of [answer.put_in, answer.move_to]) {
    const ids = !name ? [NOTE_ONLY] : (picks[`section:${name}`] ?? meant(name, byName(sections), typed).map(s => s.id))
    const found = sections.filter(s => ids.includes(s.id))
    if (found.length !== 1 && ids[0] !== NOTE_ONLY) return askWhere(name!, found, sections)
    places.push(found[0])
  }
  const [into, section] = places

  const when = whenIn(answer, now, typed.join('\n'))
  let until: Until<Session> | undefined
  if (answer.wait_for === 'finishes') {
    const found = fitting(answer.wait_session ?? '')
    if (found.length > 1 && !picked(answer.wait_session!)) return askWho(answer.wait_session!, found, request)
    if (found.length === 1) until = { what: answer.wait_for, session: found[0]! }
    // Once someone has heard that it can't watch for that, the time they gave is enough.
    else if (typed.length < 2 || when === undefined) return askWhen(found.length ? 'several' : 'wait')
  } else if (answer.wait_for) {
    const pr = picks.pull ? OWN : pullRequestIn(answer.pull_request ?? '')
    if (!pr || (pr !== OWN && !(hasNumber(typed.join('\n'), pr.number) && (!pr.repo || typed.some(text => isRepoIn(pr.repo!, text)))))) return askPull()
    until = { what: answer.wait_for, pr }
  }

  if (typeof when === 'string') return askWhen(when)
  const given = picks.note ? '' : answer.note.trim()
  // With no time, a section is where it goes now.
  const to = when === undefined && !until && !given && !(into && section) ? into || section : undefined
  if (when === undefined && !until && !to) return askWhen('time')
  // `check the logs`, and `tomorrow, and restart it` as the answer, are one note together.
  const note = given && noteIn(given, typed.join(' '), now, when)
  if (note === undefined) return asks('note', 'What should the note say?', "It isn't clear what the note should say.", [{ id: 'no note', label: 'No note' }])

  if (answer.is_all && picks[SURE]?.[0] !== idsOf(chosen)) return askSure(chosen)
  if (to) return { kind: 'move', sessions: chosen, into: to }
  const deadline = readWhen(LONGEST_WAIT, now) as { at: number }
  return planFor(chosen, { at: when ?? deadline.at, note, section, into, until }, request)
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
  return { ...asks('times', 'That could mean two times. Which one do you mean?', 'That could mean two times.', choices), isAboutTime: true }
}
