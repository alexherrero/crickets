// Turns what was typed after `/snooze` into a snooze, or into a question or a
// refusal. Plain functions: nothing here calls the app or stores anything.
import { code } from './text'
import { THE_FOUR, UNTIL, type Until, type Waiting, waitAtEnd } from './until'
import { type When, readPlainWhen, readWhen, whenOf } from './when'

export type Session = {
  id: string
  title: string
  /** The folder it works in, by its last name. */
  folder: string
  /** The app won't move a session nested under another. */
  nested?: boolean
  /** The id of the session it's nested under. A side chat has none. */
  parent?: string
  /** The app unpins any session it moves. */
  pinned?: boolean
  /** The section it's in, by name. Null: in none. Left out: the app doesn't say. */
  section?: string | null
  /** The app won't move or mark a run that a schedule started. */
  scheduled?: boolean
}
export type Section = { id: string; name: string }

/** What one session does when the time comes. Neither: it shows as unread. */
export type Action = { session: Session; move?: Section; note?: string }
export type Stuck = { session: Session; why: string }

export type Reading =
  /**
   * `into`: the section to put the sessions in until then, when one was named.
   * `until`: what they wait for, and then `at` is the deadline.
   */
  | { kind: 'ready'; at: number; actions: Action[]; stuck: Stuck[]; into?: Section; until?: Until<Session> }
  /** Only a move, right now: no time was typed. */
  | { kind: 'move'; sessions: Session[]; into: Section }
  /** Every session was left out, each for its own reason. */
  | { kind: 'nothing'; stuck: Stuck[] }
  /** Put the answer in `picks[key]`, a choice's id or typed words, and read again. */
  | { kind: 'question'; key: string; question: string; choices: { id: string; label: string }[] }
  /** Ready to show: what was typed is in code marks. */
  | { kind: 'refusal'; text: string }

/** A reading that leaves nothing to ask. */
export type Settled = Exclude<Reading, { kind: 'question' }>

export type Request = {
  text: string
  now: number
  /** The session it was typed in. */
  self: Session
  /** Every session, most recent first, this one included. */
  sessions: Session[]
  sections: Section[]
  picks?: Record<string, string>
}

// Not a word someone would type as an answer.
export const NOTE_ONLY = 'note-only'

/** Longer than any time someone would type, in characters. */
const LONGEST_TIME = 60
/** The deadline of a snooze that waits for something, when none was typed. */
export const LONGEST_WAIT = 'in 7 days'

const WHAT_TO_TYPE =
  'Type when it should come back, such as overnight, until 8am, Friday or in 3 hours. ' +
  `Or type what to wait for: ${THE_FOUR}, with \`or Friday\` after it for a deadline. ` +
  'For example: /snooze 235 and 214 until 8am: check the overnight run'

/** The section with this name, in any capitals. */
export const sectionCalled = (name: string, sections: Section[]) => sections.find(s => same(s.name, name))
/** A section called Now is what turns the other three on. */
const hasFour = ({ sections }: Request) => !!sectionCalled('Now', sections)

export const wordsOf = (text: string): string[] => text.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []
function same(a: string, b: string) {
  const [one, other] = [a.trim(), b.trim()]
  // In lowercase a text is at most twice as long, so a very long one is told apart without a closer look.
  if (one.length > 2 * other.length || other.length > 2 * one.length) return false
  return one.toLowerCase() === other.toLowerCase()
}
/** Whether all of `words` are in `text`. */
const holds = (text: string, words: string[]) => {
  const all = new Set(wordsOf(text))
  return words.length > 0 && words.every(word => all.has(word))
}

type Ending = { when: When; before: string }

/** The longest ending of `text` that `read` knows as a time, one that has gone included. */
function timeAtEnd(typed: string, request: Request, read: typeof readWhen): Ending | undefined {
  const text = typed.trimEnd()
  // Only the last few words can be a time, so a long note costs nothing here.
  const tail = text.slice(-LONGEST_TIME)
  for (const { index } of tail.matchAll(/[^\s,]+/g)) {
    const from = text.length - tail.length + index
    if (from > 0 && !/[\s,]/.test(text[from - 1]!)) continue
    const when = read(text.slice(from), request.now)
    if (when === undefined) continue
    const before = text.slice(0, from).trim()
    // In `235 in later today`, Later is the section. In `check in later today` it isn't.
    const isAfterIn = /^later[\s,]/i.test(text.slice(from)) && /(?:^|\s)in$/i.test(before)
    const isSection = isAfterIn && (text[from] === 'L' || areOnlyNames(before.slice(0, -2).trim(), request))
    if (!isSection) return { when, before }
  }
  return undefined
}

/** The hour in `until 8`, which could be morning or evening. */
const bareHour = (text: string) => /(?:^|[\s,])(?:until|till|at)\s+0?(1[0-2]|[1-9])\s*$/i.exec(text)?.[1]

/** The sessions `name` fits: by exact title, else by words in the title, else by folder. */
export function matching(name: string, sessions: Session[]): Session[] {
  const words = wordsOf(name)
  for (const fits of [
    (s: Session) => same(s.title, name),
    (s: Session) => holds(s.title, words),
    (s: Session) => holds(s.folder, words),
  ]) {
    const found = sessions.filter(fits)
    if (found.length) return found
  }
  return []
}

/** Ways to say the session it was typed in. */
export const HERE = /^(?:here|it|me|this|this\s+one|(?:(?:this|the)\s+)?(?:current\s+)?(?:session|chat|conversation))$/i
/** `253`, `#253` or `task 253`: a session by its number. */
const NUMBERED = /^(?:(?:task|session)\s+)?#?\d+$/i
/** A bare `3` may be an hour, or chance: it is a word of `v2.3.0` too. */
const SHORT_NUMBER = /^\d{1,2}$/
/** A number in front of more: `235 & 214`, `235 please`, `235: check it`. */
const NUMBER_FIRST = /^(?:(?:tasks?|sessions?)\s+)?(#?\d+)(?=$|[\s,;&+/]|:(?!\d))/i
/** A name in quotes that stands by itself, unlike the quotes in `check the "build" log`. */
const QUOTED = /(?:^|,|\sand\s)\s*["“”][^"“”]*["“”]\s*(?:$|,|and\s)/i

const MONTH = '(?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec|january|february|march|april|august|september|october|november|december)'
const WEEKDAY = '(?:mon|tues?|weds?|thu(?:rs?)?|fri|sat|sun|(?:mon|tues|wednes|thurs|fri|satur|sun)day)'
/** Ends like half a time: `the day after` in front of `tomorrow`, `in 3 days` in front of `at 9am`. */
const HALF_TIME = new RegExp(
  String.raw`(?:^|[\s,])(?:${[
    'until|till|by|from|after|before|between|or|the|of|than|to|through|as',
    'early|late|later|later on|first thing|sometime|maybe|starting|beginning|the following|the first|other',
    'today|tonight|tomorrow|tmrw|overnight|from now|noon|midday|midnight|dawn|dusk|sunrise|sunset|morning|afternoon|evening|night|weekend',
    'eod|eow|cob|breakfast|lunch|lunchtime|dinner|dinner time|bedtime|after work|christmas|new year(?:[\'’]s)?|a fortnight',
    'daily|weekly|weekdays|weekends',
    String.raw`(?<=^|(?:until|till|at|by)\s)(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)`,
    String.raw`\d+\s?(?:m|mins?|h|hrs?|d)`,
    String.raw`(?:until|till|at|by|on|from|the)\s+\d{1,2}`,
    String.raw`\d{1,2}(?:[:.]\d{2})?\s*[ap]\.?m\.?|\d{1,2}[:.]\d{2}|\d{1,2}(?:st|nd|rd|th)|\d{1,4}[/-]\d{1,2}(?:[/-]\d{1,4})?|\d{1,2}\s+o['’]?clock`,
    'minutes|hours|days|weeks|months',
    String.raw`(?:an?|one|\d+|next|this|last|every|each|of|of\s+the)\s+(?:minute|hour|day|week|month|year)`,
    String.raw`${WEEKDAY}\.?(?:\s+\d{1,2})?`,
    String.raw`${MONTH}\.?(?:\s+\d{1,2}(?:st|nd|rd|th)?)?(?:,?\s+\d{4})?`,
  ].join('|')})$`,
  'i',
)
/** Belongs to a day or an hour right after it: `next Friday`, `about 8am`. */
const LEANS_ON_TIME = /(?:^|[\s,])(?:come|this|next|last|every|each|about|around|past|half)$/i
const BARE_TIME = new RegExp(String.raw`^(?:\d|noon|midnight|morning|${WEEKDAY}|${MONTH}\s)`, 'i')
/** Complete by itself, so a note in front of it may end in any words: `in 2 hours`. `Friday in 2 weeks` is one time. */
const SPAN = /^(?:(?:until|till|at|on)\s+)?(?:in|for)(?!\s+the\s|.*\sweeks?\b)\s/i
/** A length of time with no `in` in front, so it may be half of one: `an hour`, `5 minutes`. */
const LENGTH = /^(?!(?:(?:until|till|at|on)[\s,]+)?(?:in|for|after|next|end)[\s,]).*(?:\b(?:m|mins?|minutes?|h|hrs?|hours?|d|days?|weeks?)|\d[mhd])(?:\s+from\s+now)?$/i
/** Belongs to a length right after it: `about an hour`, `twice an hour`. */
const LEANS_ON_LENGTH =
  /(?:^|[\s,])(?:next|last|every|each|about|around|past|half|over|under|within|least|most|exactly|roughly|nearly|almost|just|only|another|once|twice|times|hundred|(?:in|for|after)\s+\d+|[–—-])$/i
/** The `on` or `at` in front of a time that needs none, so it's the end of a note: `see what's going on tonight`. */
const lentIn = (time: string) =>
  LENGTH.test(time) || /^(?:(?:on|at)\s+(?:overnight|today|tomorrow|in|for|tonight|this|later|after|end|next\s+(?:week|month))|on\s+midnight)(?:\s|$)/i.test(time)
    ? /^(?:on|at)(?=\s)/i.exec(time)?.[0]
    : undefined

/** The sections that `in` and `to` put sessions in. */
const ASIDE = ['Soon', 'Later', 'Whenever']
/** `in Soon`, right before the time. */
const IN_SECTION = new RegExp(String.raw`(?:^|[\s,])in\s+(${ASIDE.join('|')})[\s,]*$`, 'i')
/** `to Soon` or `move to Soon`, with no time after it. */
const TO_SECTION = new RegExp(String.raw`(?:^|[\s,:])(?:move\s+)?to\s+(${ASIDE.join('|')})$`, 'i')
/** Stands in for a sidebar that can't be read, to find out whether a request names a section. */
export const STAND_IN: Section[] = ['Now', ...ASIDE].map(name => ({ id: name, name }))
/** Whether a request names a section, by what was read from it. */
export const namesSection = (reading: Reading) =>
  reading.kind === 'move' ||
  (reading.kind === 'question' && reading.key.startsWith('section')) ||
  // A scheduled run is also left out when no section was named.
  (reading.kind === 'ready' && (!!reading.into || reading.stuck.some(s => !s.session.scheduled) || reading.actions.some(a => a.move)))

/** The names in `text`: quoted ones whole, the rest split on commas and `and`. */
function namesIn(text: string, sessions: Session[]): string[] {
  const names: string[] = []
  for (const [part, quoted] of text.matchAll(/["“”]([^"“”]*)["“”]|[^,"“”]+/g)) {
    if (quoted !== undefined) {
      names.push(quoted.trim())
      continue
    }
    const plain = part.trim().replace(/^(?:and(?:\s+|$))+|(?:(?:^|\s+)and)+$/gi, '')
    names.push(...(matching(plain, sessions).length ? [plain] : plain.split(/(?:\s+and)+\s+/i)))
  }
  return names.filter(Boolean)
}

/** The app's question dialog holds this many choices, and adds "Other" itself. */
const MOST_CHOICES = 4
/** The choices that fit on the screen. The way out of a section question comes last, and always shows. */
export function onScreen<Choice extends { id: string }>(choices: Choice[]): Choice[] {
  const wayOut = choices.filter(c => c.id === NOTE_ONLY)
  return [...choices.filter(c => c.id !== NOTE_ONLY).slice(0, MOST_CHOICES - wayOut.length), ...wayOut]
}

/** The sessions to offer for `typed`: those `found`, or else all, the ones that share the most words with it first. */
export function sessionChoices(typed: string, found: Session[], sessions: Session[]) {
  const words = new Set(wordsOf(typed))
  const shared = (s: Session) => new Set(wordsOf(`${s.title} ${s.folder}`).filter(word => words.has(word))).size
  const offered = found.length ? found : sessions.toSorted((a, b) => shared(b) - shared(a))
  const repeated = (s: Session) => offered.some(other => other !== s && same(other.title, s.title))
  return offered.map(s => ({ id: s.id, label: repeated(s) ? `${s.title} (${s.folder})` : s.title }))
}

/** Asks which session `typed` means. */
function sessionQuestion(key: string, typed: string, found: Session[], sessions: Session[], mayBeNote: boolean): Reading {
  return {
    kind: 'question',
    key,
    question:
      found.length === 1
        ? `One session matches "${typed}". Do you mean that one?`
        : `${found.length ? `${found.length} sessions match` : 'No session matches'} "${typed}". Which one do you mean?`,
    choices: [
      ...sessionChoices(typed, found, sessions),
      ...(mayBeNote ? [{ id: NOTE_ONLY, label: "None, it's a note for this session" }] : []),
    ],
  }
}

/** Asks which section `typed` means. */
function sectionQuestion(typed: string, sections: Section[]): Reading {
  const names = sections.map(s => s.name).join(', ')
  return {
    kind: 'question',
    key: `section:${typed}`,
    question: `The sidebar has no section called "${typed}". ${names ? `It has ${names}. ` : ''}Which one do you mean?`,
    choices: [
      ...sections.map(s => ({ id: s.id, label: s.name })),
      { id: NOTE_ONLY, label: "None, it's part of the note" },
    ],
  }
}

// What may stand between a section's name and a note: commas, new lines, and
// `and` or `then` as whole words, so `and/or` and `if-then` stay with the note.
const JOIN = String.raw`(?:[\s,;]|(?:and|then)(?=[\s,;]|$))`
const JOIN_NEXT = new RegExp(String.raw`^(?:\s*(?:[,;\n]|$)|\s+(?:and|then)(?=[\s,;]|$))`, 'i')
const JOINS_FIRST = new RegExp(`^${JOIN}+`, 'i')
const JOINS_LAST = new RegExp(String.raw`(?:[\s,;]|(?<=^|[\s,;])(?:and|then)(?=[\s,;]|$))+$`, 'i')

/** What was typed after the colon: a section to move to, by name, and a note. */
function readAction(text: string, sections: Section[]): { section?: string; note: string } {
  const asked = /^move to\s+/i.exec(text)
  if (asked) {
    const rest = text.slice(asked[0].length)
    // A real name first, the longest that fits, since one may hold a comma or `and`.
    const real = sections
      .map(s => rest.slice(0, s.name.length))
      .filter((typed, i) => same(typed, sections[i]!.name) && JOIN_NEXT.test(rest.slice(typed.length)))
      .sort((a, b) => b.length - a.length)[0]
    const section = real ?? rest.split(/[,;\n]|\s+(?:and|then)(?=[\s,;]|$)/i)[0]!
    if (!section.trim()) return { note: text }
    return { section: section.trim(), note: rest.slice(section.length).replace(JOINS_FIRST, '') }
  }
  // Or last, as in `check it, and move to House`.
  const last = [...text.matchAll(/move to\s+/gi)].at(-1)
  const before = text.slice(0, last?.index ?? 0)
  const section = last ? text.slice(last.index + last[0].length).trim() : ''
  const lead = before.trimEnd()
  const joined = /(?:[,;]|[\s,;](?:and|then))$/i.test(lead.slice(-10)) || before.slice(lead.length).includes('\n')
  if (joined && section && !section.includes('\n')) {
    return { section, note: before.replace(JOINS_LAST, '') }
  }
  return { note: text }
}

/** What the words in front of the time or the section are: sessions, or a note. */
function readWho(before: string, hasNote: boolean, { self, sessions, picks = {} }: Request) {
  const names = namesIn(before, sessions)
  const mayBeNote = !hasNote && before !== ''
  const titled = (name: string) => sessions.some(s => same(s.title, name))
  const find = (name: string) => (HERE.test(name) && !titled(name) ? [self] : matching(name, sessions))
  // Part of a title may be chance: `resume` and `follow up` can be either, so they ask.
  const given = (name: string) =>
    titled(name) || HERE.test(name) || !!picks[`session:${name}`] || (NUMBERED.test(name) && !SHORT_NUMBER.test(name) && find(name).length > 0)
  const areNames = !mayBeNote || QUOTED.test(before) || names.some(given)
  const areAllNames = areNames && names.every(given)
  const noneFits = !names.some(name => find(name).length > 0)
  // `the` in `the next week` is in many titles, and means none of them.
  const allFit = names.every(name => given(name) || (find(name).length > 0 && !HALF_TIME.test(name)))
  const pickedNote = Object.entries(picks).some(([key, pick]) => key.startsWith('session:') && pick === NOTE_ONLY)
  // These read like sessions even when none fits as typed, so they ask as well.
  const first = NUMBER_FIRST.exec(before)?.[1]
  const likeNames =
    names.some(name => NUMBERED.test(name)) || /\s(?:sessions?|chats?)$/i.test(before) ||
    (!!first && (first.startsWith('#') || matching(first, sessions).length > 0))

  /** The sessions the names mean, or what to ask or say first. */
  const choose = (): Session[] | Reading => {
    const chosen: Session[] = []
    for (const name of names) {
      const pick = picks[`session:${name}`] || undefined
      const picked = sessions.filter(s => s.id === pick)
      const found = picked.length ? picked : find(pick ?? name)
      if (pick && !found.length) return { kind: 'refusal', text: `No session matches ${code(pick)}.` }
      if (found.length !== 1 || !areNames) return sessionQuestion(`session:${name}`, pick ?? name, found, sessions, mayBeNote)
      if (!chosen.some(s => s.id === found[0]!.id)) chosen.push(found[0]!)
    }
    return chosen.length ? chosen : [self]
  }
  return { mayBeNote, pickedNote, noneFits, allFit, likeNames, areAllNames, isNote: pickedNote || (!areNames && noneFits && !likeNames), choose }
}

type Refusal = Extract<Reading, { kind: 'refusal' }>

/** The section called `name`, or a refusal when the sidebar has none. */
function sectionFor(name: string, sections: Section[]): Section | Refusal {
  const known = ASIDE.find(aside => same(aside, name))!
  return sectionCalled(known, sections) ?? { kind: 'refusal', text: `The sidebar has no section called ${code(known)}.` }
}

/** Whether the last name in `text` is a full title: a session may be called `Look in Soon`. */
const endsInTitle = (text: string, sessions: Session[]) => {
  const last = namesIn(text, sessions).at(-1)
  return last !== undefined && sessions.some(s => same(s.title, last))
}

/** In small letters, `in soon` after a note is part of the note. */
const hasCapital = (name: string) => /^[A-Z]/.test(name)

/** Reads `235 to Soon`, which has no time. Undefined when it isn't that. */
function readMove(text: string, request: Request): Reading | undefined {
  const asked = TO_SECTION.exec(text)
  if (!asked || endsInTitle(text, request.sessions)) return undefined
  const who = readWho(text.slice(0, asked.index).trim(), true, request)
  if (who.noneFits && !who.likeNames && asked.index > 0 && !hasCapital(asked[1]!)) return undefined
  const sessions = who.choose()
  if (!Array.isArray(sessions)) return sessions
  const into = sectionFor(asked[1]!, request.sections)
  return 'kind' in into ? into : { kind: 'move', sessions, into }
}

/** Whether words are only sessions, named in full, and maybe a section. No words are too. `allFit`: part of a title will do. */
function areOnlyNames(words: string, request: Request, how: 'areAllNames' | 'allFit' = 'areAllNames') {
  const section = hasFour(request) && IN_SECTION.exec(words)
  return readWho(words, false, request)[how] || (!!section && readWho(words.slice(0, section.index).trim(), false, request)[how])
}

type Split = {
  left: string
  right: string
  /** What `left` ends in, when that is a thing to wait for and not a time. */
  waiting?: Waiting & { when: When }
  /** `until <words>:` that is neither a time nor a thing to wait for. */
  isUnclear?: boolean
  /** What was typed as a deadline, and is no time. */
  unread?: string
}

/** Splits at the first colon that has a time, or a thing to wait for, right before it. */
function split(text: string, request: Request, read: typeof readWhen): Split {
  const { now, sessions } = request
  let unread: string | undefined
  const isTitle = (name: string) => sessions.some(s => same(s.title, name))
  // A session may be called `Wait until NAS finishes`.
  const isInTitle = (words: string) => {
    const last = namesIn(words, sessions).at(-1) ?? ''
    return isTitle(last) && last.search(UNTIL) > 0
  }
  const waitIn = (left: string) => {
    const waiting = waitAtEnd(left, isTitle)
    if (!waiting || isInTitle(`${waiting.before} ${waiting.said}`)) return undefined
    const when = readWhen(waiting.by ?? LONGEST_WAIT, now)
    if (!when) unread ??= waiting.by
    return when && { ...waiting, when }
  }

  const quoted = [...text.matchAll(/["“”][^"“”]*["“”]/g)].map(m => [m.index, m.index + m[0].length] as const)
  const time = timeAtEnd(text, request, read)
  const last = read === readPlainWhen ? timeAtEnd(text, request, readWhen) : time
  const from = text.search(UNTIL)
  let isUnclear: boolean | undefined
  let noted: Split | undefined
  for (const { index } of text.matchAll(/:/g)) {
    if (quoted.some(([from, to]) => index > from && index < to)) continue
    if (/\d$/.test(text.slice(0, index)) && /^\d/.test(text.slice(index + 1))) continue
    // In `until PR 371 is merged: tomorrow`, what's after the colon is no note.
    const isTimeAlone = !!last && last.before.length <= index + 1
    const left = text.slice(0, index)
    const parts = { left, right: text.slice(index + 1).trim() }
    const waiting = waitIn(left)
    if (waiting && (waiting.by || (!isTimeAlone && areOnlyNames(waiting.before, request)))) return { ...parts, waiting }
    if (timeAtEnd(left, request, read) || bareHour(left)) return parts
    // Words in front may be a note, and then a time further on is what counts.
    if (waiting && !isTimeAlone) noted ??= { ...parts, waiting }
    // The first colon after it ends `until <words>:`.
    if (from >= 0 && from < index && !parts.right.startsWith('//'))
      isUnclear ??= !isTimeAlone && !isInTitle(left) && areOnlyNames(text.slice(0, from).trim(), request)
  }
  const waiting = waitIn(text)
  const whole = { left: text, right: '', unread }
  if (waiting?.by) return { ...whole, waiting }
  if (time) return { ...whole, isUnclear }
  return noted ?? { ...whole, waiting }
}

/** Half a time would set the wrong one, so it never becomes a note or a name. `words` are in front of `time`, at the end of `left`. */
function refuseHalfTime(words: string, time: string, left: string, mayBeNote: boolean, now: number): Refusal | undefined {
  const isLength = LENGTH.test(time)
  const isHalf = SPAN.test(time)
    ? /\sor$/i.test(words)
    : HALF_TIME.test(words) ||
      (LEANS_ON_TIME.test(words) && BARE_TIME.test(time)) ||
      // `1,5 hours` is one time, and `fix issue 42, 5 minutes` isn't.
      (isLength && (LEANS_ON_LENGTH.test(words) || (/\d$/.test(words) && left.endsWith(`,${time}`)))) ||
      (/(?:^|\s)(?:mid|middle|end)$/i.test(words) && /^next\s/i.test(time)) ||
      // v10.5.0 sets a plain time after it: `past tomorrow`.
      (/(?:^|\s)past$/i.test(words) && !readPlainWhen(time, now))
  if (!isHalf) return undefined
  return {
    kind: 'refusal',
    text:
      `Is ${code(words)} part of the time? Type a time such as Friday 8am, Dec 25 8am or in 3 hours.` +
      (mayBeNote ? ` If it's a note, put it after the time: ${code(`/snooze ${time}: ${words}`)}` : ''),
  }
}

/** Refuses words in front of a thing to wait for that would make a wrong note. `said`: the thing. `right`: the note after it. */
function refuseInFront(words: string, said: string, right: string, mayBeNote: boolean, request: Request): Refusal | undefined {
  const aside = hasFour(request) && readMove(words, request) ? TO_SECTION.exec(words) : null
  if (aside) {
    const typed = `${words.slice(0, aside.index)} in ${aside[1]} ${said}${right && `: ${right}`}`.trim()
    return { kind: 'refusal', text: `To put it there until then, type \`in\`: ${code(`/snooze ${typed}`)}` }
  }
  if (!timeAtEnd(words, request, readWhen) && !/(?:^|\s)or$/i.test(words) && words.search(UNTIL) < 0) return undefined
  return {
    kind: 'refusal',
    text:
      `It can wait for one thing, so ${code(words)} can't be in front of ${code(said)}. A deadline goes after it, such as \`or Friday\`.` +
      (mayBeNote ? ` If it's a note, put it after a colon: ${code(`/snooze ${said}: ${words}`)}` : ''),
  }
}

/** The session `until <name> finishes` means, or what to ask or say first. */
function readFinishes(name: string, { self, sessions, picks = {} }: Request): Session | Reading {
  const pick = picks[`finishes:${name}`] || undefined
  const picked = sessions.find(s => s.id === pick)
  if (picked) return picked
  const plain = pick ?? name.replace(/^["“”]|["“”]$/g, '').trim()
  const isTitle = sessions.some(s => same(s.title, plain))
  const isHere = HERE.test(plain) && !isTitle
  // `it` is more likely what the note is about than this session.
  const found = !isHere ? matching(plain, sessions) : /^this\s/i.test(plain) ? [self] : []
  if (!found.length) return { kind: 'refusal', text: `No session matches ${code(plain)}. ${WHAT_TO_TYPE}` }
  const isSure = !!pick || plain !== name || isTitle || isHere || (NUMBERED.test(plain) && !SHORT_NUMBER.test(plain))
  return found.length === 1 && isSure ? found[0]! : sessionQuestion(`finishes:${name}`, plain, found, sessions, false)
}

type Plan = { at: number; section?: Section; note: string; into?: Section; until?: Until<Session> }

/** What each session does at its time, and why one is left out. `section`: where to move them then. */
export function planFor(chosen: Session[], { at, section, note, into, until }: Plan, request: Request): Settled {
  const files = hasFour(request)
  const stuck: Stuck[] = []
  const actions: Action[] = []
  for (const session of chosen) {
    const why = session.scheduled
      ? "a schedule started it, and the app won't move those"
      : session.nested
        ? "it's nested under another session, and the app won't move those"
        : files && session.pinned
          ? "it's pinned, and the app unpins what it moves"
          : undefined
    const move = why ? undefined : section
    if (section && why) {
      stuck.push({ session, why })
      // With the four sections it still wakes: it shows as unread.
      if (!note && (!files || session.scheduled)) continue
    } else if (!move && !note && session.scheduled) {
      stuck.push({ session, why: "a schedule started it, and the app won't mark those unread" })
      continue
    }
    actions.push({ session, ...(move && { move }), ...(note && { note }) })
  }
  if (!actions.length) return { kind: 'nothing', stuck }
  return { kind: 'ready', at, actions, stuck, ...(into && { into }), ...(until && { until }) }
}

function readWith(read: typeof readWhen, request: Request): Reading {
  const { text, now, sections, picks = {} } = request
  const files = hasFour(request)
  const { left, right, waiting, isUnclear, unread } = split(text.trim(), request, read)
  const ending: Ending | undefined = waiting ?? timeAtEnd(left, request, read)
  const theFour: Refusal = { kind: 'refusal', text: `${unread ? `${code(unread)} isn't a time it can read. ` : ''}${WHAT_TO_TYPE}` }
  if (!ending || isUnclear) {
    const move = files && !right && !isUnclear ? readMove(left, request) : undefined
    if (move) return move
    const hour = bareHour(left) ?? bareHour(`at ${unread}`)
    return hour ? { kind: 'refusal', text: `Is that ${hour} in the morning or the evening? Type it as ${hour}am or ${hour}pm.` } : theFour
  }
  if (!(typeof ending.when === 'object' && 'at' in ending.when)) {
    const typed = waiting?.by ?? left.trim().slice(ending.before.length).trim()
    if (ending.when === 'past') return { kind: 'refusal', text: `"${typed}" has already gone. Type a time that is still ahead.` }
    const { gone } = ending.when
    const why = gone > now ? "isn't today any more" : 'has already gone'
    return { kind: 'refusal', text: `"${typed}" means ${whenOf(gone)}, and that ${why}. Type a time that is still ahead.` }
  }

  // Words before the time are a session only when they name one. The rest is a
  // note for this session, unless a note follows the time.
  let { before } = ending
  const time = left.trim().slice(before.length).replace(/^[\s,]+/, '')
  let who = readWho(before, !!right, request)
  let into: Section | Refusal | undefined
  const named = files && !endsInTitle(before, request.sessions) ? IN_SECTION.exec(before) : null
  if (named) {
    const rest = before.slice(0, named.index).trim()
    const others = readWho(rest, !!right, request)
    if (!others.isNote || hasCapital(named[1]!)) {
      into = sectionFor(named[1]!, sections)
      before = rest
      who = others
    }
  }
  const { mayBeNote, pickedNote, isNote } = who

  // `on` in `see what's going on overnight` is the note's, not the time's.
  const lent = mayBeNote && !into ? lentIn(time) : undefined
  const words = lent ? `${before} ${lent}` : before.replace(/(?:[\s,:;]|(?<=^|[\s,])and(?=[\s,:;]|$))+$/i, '')

  // `235 until the build is green or Friday`: no question about names helps.
  const fitsNone = !waiting && /(?:^|[\s,])(?:until|till)\s.*\sor$/is.test(words)
  if (who.noneFits && !pickedNote && !QUOTED.test(before)) {
    const refused = waiting ? refuseInFront(words, time, right, mayBeNote, request) : refuseHalfTime(words, time, left.trim(), mayBeNote, request.now)
    if (refused) return fitsNone ? theFour : refused
  }

  const chosen = isNote ? [request.self] : who.choose()
  if (!Array.isArray(chosen)) return fitsNone ? theFour : chosen
  // Only now is it certain that the words name a section.
  if (into && 'kind' in into) return into
  const thing = waiting?.thing
  const finishes = thing?.what === 'finishes' ? readFinishes(thing.name, request) : undefined
  if (finishes && 'kind' in finishes) return finishes
  const until: Until<Session> | undefined = thing?.what === 'finishes' ? { what: thing.what, session: finishes! } : thing

  const action = isNote ? words : right
  // Someone who says it's a note doesn't mean a move.
  let { section: typed, note } = pickedNote ? { section: undefined, note: action } : readAction(action, sections)
  let section: Section | undefined
  const pick = picks[`section:${typed}`] || undefined
  if (pick === NOTE_ONLY) {
    typed = undefined
    note = action
  } else if (typed !== undefined) {
    section = sections.find(s => s.id === pick) ?? sectionCalled(pick ?? typed, sections)
    if (!section && pick) return { kind: 'refusal', text: `The sidebar has no section called ${code(pick)}.` }
    if (!section) return sectionQuestion(typed, sections)
  }

  return planFor(chosen, { at: ending.when.at, section, note, into, until }, request)
}

/** Whether a time stands right before the first colon that has one, with nothing but sessions in front: `235 tonight: run it tomorrow`. */
function hasTimeInFront(request: Request) {
  const text = request.text.trim()
  const { left, right } = split(text, request, readWhen)
  const ending = right ? timeAtEnd(left, request, readWhen) : undefined
  if (!ending || !areOnlyNames(ending.before, request, 'allFit')) return false
  // In `Tonight: deploy tomorrow`, a session may be called `Tonight: deploy`.
  const from = left.length - left.slice(ending.before.length).trimStart().length
  return !request.sessions.some(({ title }) => {
    const name = title.trim().toLowerCase()
    const at = text.toLowerCase().lastIndexOf(name, from)
    return at >= 0 && at + name.length >= left.trimEnd().length
  })
}

/** Reads what was typed. An everyday time may stand in a note, so what plain times set or move by themselves stays as it was. */
export function readRequest(request: Request): Reading {
  let hasEveryday = false
  const reading = readWith((text, now) => {
    const when = readWhen(text, now)
    if (when && !readPlainWhen(text, now)) hasEveryday = true
    return when
  }, request)
  if (!hasEveryday || hasTimeInFront(request)) return reading
  const plain = readWith(readPlainWhen, request)
  return plain.kind === 'refusal' || plain.kind === 'question' ? reading : plain
}
