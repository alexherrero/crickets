// Turns what was typed after `/snooze` into a snooze, or into a question or a
// refusal. Plain functions: nothing here calls the app or stores anything.
import { code } from './text'
import { readWhen } from './when'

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
  /** `into`: the section to put the sessions in until then, when one was named. */
  | { kind: 'ready'; at: number; actions: Action[]; stuck: Stuck[]; into?: Section }
  /** Only a move, right now: no time was typed. */
  | { kind: 'move'; sessions: Session[]; into: Section }
  /** Every session was left out, each for its own reason. */
  | { kind: 'nothing'; stuck: Stuck[] }
  /** Put the answer in `picks[key]`, a choice's id or typed words, and read again. */
  | { kind: 'question'; key: string; question: string; choices: { id: string; label: string }[] }
  /** Ready to show: what was typed is in code marks. */
  | { kind: 'refusal'; text: string }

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

const EXAMPLE = 'For example: /snooze 235 and 214 until 8am: check the overnight run'

/** The section with this name, in any capitals. */
export const sectionCalled = (name: string, sections: Section[]) => sections.find(s => same(s.name, name))

const wordsOf = (text: string) => text.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []
const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase()
const holds = (text: string, words: string[]) => {
  const all = new Set(wordsOf(text))
  return words.length > 0 && words.every(word => all.has(word))
}

type Ending = { when: ReturnType<typeof readWhen>; before: string }

/** The longest ending of `text` that is a time, one that has gone included. */
function timeAtEnd(typed: string, now: number): Ending | undefined {
  const text = typed.trimEnd()
  // Only the last few words can be a time, so a long note costs nothing here.
  const tail = text.slice(-LONGEST_TIME)
  for (const { index } of tail.matchAll(/[^\s,]+/g)) {
    const from = text.length - tail.length + index
    if (from > 0 && !/[\s,]/.test(text[from - 1]!)) continue
    const when = readWhen(text.slice(from), now)
    if (when !== undefined) return { when, before: text.slice(0, from).trim() }
  }
  return undefined
}

/** The hour in `until 8`, which could be morning or evening. */
const bareHour = (text: string) => /(?:^|[\s,])(?:until|till|at)\s+0?(1[0-2]|[1-9])\s*$/i.exec(text)?.[1]

/** Splits at the first colon that has a time right before it. */
function splitAtColon(text: string, now: number) {
  const quoted = [...text.matchAll(/["“”][^"“”]*["“”]/g)].map(m => [m.index, m.index + m[0].length] as const)
  for (const { index } of text.matchAll(/:/g)) {
    if (quoted.some(([from, to]) => index > from && index < to)) continue
    if (/\d$/.test(text.slice(0, index)) && /^\d/.test(text.slice(index + 1))) continue
    const left = text.slice(0, index)
    if (timeAtEnd(left, now) || bareHour(left)) return { left, right: text.slice(index + 1).trim() }
  }
  return { left: text, right: '' }
}

/** The sessions `name` fits: by exact title, else by words in the title, else by folder. */
function matching(name: string, sessions: Session[]): Session[] {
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
const HERE = /^(?:here|it|me|this|this\s+one|(?:(?:this|the)\s+)?(?:current\s+)?(?:session|chat|conversation))$/i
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
const BARE_TIME = new RegExp(String.raw`^(?:\d|noon|morning|${WEEKDAY}|${MONTH}\s)`, 'i')
/** Complete by itself, so a note in front of it may end in any words: `in 2 hours`. */
const SPAN = /^(?:(?:until|till|at|on)\s+)?(?:in|for)\s+(?:\d|an?\s)/i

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
  (reading.kind === 'question' && reading.key.startsWith('section:')) ||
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

/** Asks which session `typed` means. `name` is what was first typed for it. */
function sessionQuestion(name: string, typed: string, found: Session[], sessions: Session[], mayBeNote: boolean): Reading {
  // None fits: offer the ones that share a word with it first.
  const words = new Set(wordsOf(typed))
  const near = (s: Session) => wordsOf(`${s.title} ${s.folder}`).some(word => words.has(word))
  const offered = found.length ? found : [...sessions.filter(near), ...sessions.filter(s => !near(s))]
  const repeated = (s: Session) => offered.some(other => other !== s && same(other.title, s.title))
  return {
    kind: 'question',
    key: `session:${name}`,
    question:
      found.length === 1
        ? `One session matches "${typed}". Do you mean that one?`
        : `${found.length ? `${found.length} sessions match` : 'No session matches'} "${typed}". Which one do you mean?`,
    choices: [
      ...offered.map(s => ({ id: s.id, label: repeated(s) ? `${s.title} (${s.folder})` : s.title })),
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
  const noneFits = !names.some(name => find(name).length > 0)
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
      if (found.length !== 1 || !areNames) return sessionQuestion(name, pick ?? name, found, sessions, mayBeNote)
      if (!chosen.some(s => s.id === found[0]!.id)) chosen.push(found[0]!)
    }
    return chosen.length ? chosen : [self]
  }
  return { mayBeNote, pickedNote, noneFits, likeNames, isNote: pickedNote || (!areNames && noneFits && !likeNames), choose }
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

export function readRequest(request: Request): Reading {
  const { text, now, sections, picks = {} } = request
  // A section called Now is what turns the other three on.
  const files = !!sectionCalled('Now', sections)
  const { left, right } = splitAtColon(text.trim(), now)
  const ending = timeAtEnd(left, now)
  if (!ending?.when) {
    const move = files && !right ? readMove(left, request) : undefined
    if (move) return move
    const hour = bareHour(left)
    return {
      kind: 'refusal',
      text: hour
        ? `Is that ${hour} in the morning or the evening? Type it as ${hour}am or ${hour}pm.`
        : `Type when it should come back, such as overnight, until 8am, Friday or in 3 hours. ${EXAMPLE}`,
    }
  }
  if (ending.when === 'past') {
    const gone = left.trim().slice(ending.before.length).trim()
    return { kind: 'refusal', text: `"${gone}" has already gone. Type a time that is still ahead.` }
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
  const lent = mayBeNote && !into ? /^(?:on|at)(?=\s+(?:overnight|today|tomorrow|in|for)(?:\s|$))/i.exec(time)?.[0] : undefined
  const words = lent ? `${before} ${lent}` : before.replace(/(?:[\s,:;]|(?<=^|[\s,])and(?=[\s,:;]|$))+$/i, '')

  // Half a time would set the wrong one, so it never becomes a note or a name.
  const half = SPAN.test(time) ? /\sor$/i.test(words) : HALF_TIME.test(words) || (LEANS_ON_TIME.test(words) && BARE_TIME.test(time))
  if (who.noneFits && half && !pickedNote && !QUOTED.test(before)) {
    return {
      kind: 'refusal',
      text:
        `Is ${code(words)} part of the time? Type a time such as Friday 8am, Dec 25 8am or in 3 hours.` +
        (mayBeNote ? ` If it's a note, put it after the time: ${code(`/snooze ${time}: ${words}`)}` : ''),
    }
  }

  const chosen = isNote ? [request.self] : who.choose()
  if (!Array.isArray(chosen)) return chosen
  // Only now is it certain that the words name a section.
  if (into && 'kind' in into) return into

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
    if (typed !== undefined && why) {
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
  return { kind: 'ready', at: ending.when.at, actions, stuck, ...(into && { into }) }
}
