// Turns Claude's answer about a line into what `request.ts` makes of one, or into
// a question. Plain functions: nothing here calls Claude or the app. An answer is
// only used once it holds: the time is ahead, the sessions and the section exist,
// and the note, the section and the pull request were typed. Someone else may have
// written a title that Claude read, so a title alone never decides any of those.
import { LONGEST_WAIT, NOTE_ONLY, type Reading, type Request, type Section, type Session, type Settled, planFor, readRequest, sectionCalled, sessionChoices, wordsOf } from './request'
import { code } from './text'
import { HAPPENS, type Until, pullRequestIn } from './until'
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
/** Stand where the note and a time were, so that no words around them are read as one. */
const CUT = 'ⁿ'
const TIME = '·'
/** What was typed apart from the note: `clean the house` names no section. */
const without = (note: string | undefined, typed: string[]) =>
  typed.map(text => {
    const at = note ? placeOf(note, text) : -1
    return at < 0 ? text : `${text.slice(0, at)} ${CUT} ${text.slice(at + note!.length)}`
  })
/** In front of a note, this turns it around: `don't just merge it`. One too many only costs a question. */
const NEGATION = new RegExp(
  String.raw`(?:n['’]t|(?<!\p{L})(?:not|cannot|never|no|nor|without|(?:do|does|did|wo|would|ca|could|must|should|need|is|are|was|were|has|have|had)nt))(?!\s+forget)` +
    String.raw`(?:[^\p{L}\p{N}]*|(?:[^\p{L}\p{N}.,:;!?]+\p{L}+){1,2}[^\p{L}\p{N}.,:;!?]+)$`,
  'iu',
)
/** After a note, this says that there was more to it: `merge it tomorrow if Ana says yes`. `or if` is when it comes back. */
const CONDITION = /(?<!\p{L})(?:(?<!(?<!\p{L})or\s+)if|unless|except|without)(?!\p{L})/iu

/** The time that `text` says, and nothing else. */
const timeOf = (text: string, now: number) => readWhen(text.replace(/^[^\p{L}\p{N}]+/u, '').replace(/^(?:first\s+thing|early|late)\s+/i, '').trim(), now)
const isSameDay = (when: ReturnType<typeof readWhen>, at?: number) =>
  at !== undefined && typeof when === 'object' && 'at' in when && new Date(when.at).toDateString() === new Date(at).toDateString()
/** How many words a time has at most. */
const LONGEST_TIME = 6
/** `text` with a mark in place of each time: the 5 of `january 5` is no pull request, and `later today` no section. An "after" stays, for `soon after lunch`. */
function withoutTimes(text: string, now: number) {
  const words = [...text.matchAll(/[\p{L}\p{N}](?:\S*[\p{L}\p{N}])?/gu)].map(({ 0: word, index }) => ({ from: index, to: index + word.length }))
  let rest = ''
  let done = 0
  for (let i = 0; i < words.length; i++) {
    const { from } = words[i]!
    const last = words.slice(i, i + LONGEST_TIME).findLastIndex(({ to }) => timeOf(text.slice(from, to), now) !== undefined)
    if (last < 0) continue
    rest += text.slice(done, from) + (/^after\s/i.test(text.slice(from)) ? 'after ' : '') + TIME
    done = words[(i += last)]!.to
  }
  return rest + text.slice(done)
}

/** How many words and letters a note is compared with at most. A long note takes some thousands. In a line that repeats itself it could be billions. */
const MOST_LOOKS = 1_000_000
/** The longest time left out of the middle of a note, in letters. */
const LONGEST_GAP = 80

/**
 * A note the way it was typed: whole words in a row. If it isn't typed in one piece, a
 * time in the middle is left out when it's the one being set, `at`, and anything else
 * in between stays in. Undefined when nobody typed it, or when it takes too long to find.
 */
function noteIn(note: string, typed: string[], now: number, at?: number): string | undefined {
  const noted = note.toLowerCase().match(WORD) ?? []
  let whole: string | undefined
  let looks = MOST_LOOKS
  for (const text of typed) {
    /** Whether what stands around it leaves it as it is. */
    const isWhole = (from: number, to: number) => (looks -= text.length) > 0 && !NEGATION.test(text.slice(0, from)) && !CONDITION.test(text.slice(to))
    const words = [...text.matchAll(WORD)].map(({ 0: word, index }) => ({ word: word.toLowerCase(), from: index, to: index + word.length }))
    /** How many words of the note, from its `done`th on, stand in a row from word `i`. */
    const inRow = (i: number, done = 0) => {
      let n = 0
      while (looks-- > 0 && done + n < noted.length && words[i + n]?.word === noted[done + n]) n++
      return n
    }
    const place = placeOf(note, text)
    const pieces = words.flatMap(({ from }, i) => (noted.length && inRow(i) === noted.length ? [{ from, to: words[i + noted.length - 1]!.to }] : []))
    if (place >= 0) pieces.unshift({ from: place, to: place + note.length })
    const piece = pieces.find(({ from, to }) => isWhole(from, to))
    if (piece) return text.slice(piece.from, piece.to)
    if (pieces.length) continue
    for (const [i, { from }] of words.entries()) {
      const most = inRow(i)
      // In `deploy in 2 hours in staging` the first "in" is the time's.
      for (let n = Math.min(most, noted.length - 1); n > 0 && looks > 0; n--) {
        const { to } = words[i + n - 1]!
        const rest = words.findIndex((_, j) => j > i + n && n + inRow(j, n) === noted.length)
        if (rest < 0) continue
        const end = words[rest + noted.length - n - 1]!.to
        const [, left, marks] = /^(.*?)([^\p{L}\p{N}]*)$/su.exec(text.slice(to, words[rest]!.from))!
        // A bracket that opened in front of the time goes with it.
        const kept = /[([]/.test(left!) ? marks!.replace(/^[)\]]/, '') : marks!
        if (!isWhole(from, end)) continue
        if (left!.length <= LONGEST_GAP && isSameDay(timeOf(left!, now), at)) return text.slice(from, to) + kept + text.slice(words[rest]!.from, end)
        whole ??= text.slice(from, end)
      }
    }
  }
  return whole
}

/**
 * Whether a section was typed as one: after a word such as "in" or "with", beside
 * "section", or with nothing but marks or the time around it. `clean the house` names
 * none. Right after the note, only a time behind it tells that it isn't the end of the
 * note. After a colon, where the note stands, it takes "put", or "move" for when it
 * comes back. In what was typed or picked after a question, the name is enough.
 */
function isNamed(name: string, isBack: boolean, [typedLine = '', ...answers]: string[]) {
  const gap = String.raw`[^\p{L}\p{N}]+`
  const words = wordsOf(name).join(gap)
  if (!words) return [typedLine, ...answers].some(text => text.includes(name))
  const typed = `(?<![\\p{L}\\p{N}])${words}(?![\\p{L}\\p{N}])`
  const place = String.raw`(?<!\p{L})(?:in|into|to|under|with|section|en|dans|nach|em)(?:\s+(?:the|my))?(?:\s+section)?${gap}${typed}`
  const until = (words: string) => `(?:${TIME}|(?:until|till|once|when|${words})(?!\\p{L}))`
  const alone = String.raw`(?:^|[^\p{L}\p{N}\s])\s*${typed}(?=\s*(?:$|[^\p{L}\p{N}\s])|\s+${until('as\\s+soon')})`
  const line = typedLine.replace(new RegExp(String.raw`${CUT}\s+${place}(?!(?:\s+section)?,?\s*${until('as\\s+soon|after')})`, 'iu'), CUT)
  const colon = line.search(/(?<!section):\s/i)
  const [front, note] = colon < 0 ? [line, ''] : [line.slice(0, colon), line.slice(colon)]
  const has = (words: string, text: string) => new RegExp(words, 'iu').test(text)
  const verb = isBack ? 'move|put|goes?|send|back' : 'put'
  return has(`${place}|${typed}\\s+section(?!\\p{L})|${alone}`, front) || has(String.raw`(?<!\p{L})(?:${verb})(?!\p{L})[^.;:,]{0,20}${place}`, note) || answers.some(text => has(typed, text))
}

/** A number that isn't a time, such as `24 hours` or `8am`. */
const NUMBER = String.raw`#?(?<number>\d+)(?![\d:.]*\d|\s*(?:[ap]\.?m|m|mins?|minutes?|h|hrs?|hours?|d|days?|weeks?|months?|years?)(?!\p{L}))`
const REPO = String.raw`(?:https?://(?:www\.)?github\.com/)?(?<repo>(?=[\w.-]*[a-z])[\w.-]+/(?=[\w.-]*[a-z])[\w.-]*\w)/?(?![\w/#])`
/** `acme/app's PR 371`, and `PR 371 is merged in the acme/app repo` with at most five words in between. */
const IN_REPO = [
  String.raw`(?<![\w/.-])${REPO}(?:['’]s)?(?:\s+repo(?:sitory)?)?\s+(?:PR\s*|pull(?:\s+request)?\s*|(?=#))${NUMBER}`,
  String.raw`(?<![\w/:.#-])${NUMBER}(?:\s+(?!(?:and|then|${CUT})(?!\p{L}))(?:${TIME}|[\p{L}'’]+)){0,5}[\s,(]+${REPO}`,
].map(words => new RegExp(words, 'giu'))

/**
 * The pull requests that may be meant by `text`, which has no times in it. A number
 * belongs to a repository only when they are typed together. `isApart`: it has a
 * repository without a number.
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
  for (const { groups } of rest.matchAll(new RegExp(String.raw`(?<![\d:.])${NUMBER}`, 'giu'))) pulls.push({ number: Number(groups!.number) })
  return { pulls, isApart }
}
/** Says to wait for the pull request of this session: "PR", or an "until" with no time, number or link after it. */
const OWN = new RegExp(String.raw`(?<!\p{L})(?:(?:PRs?|pull)(?!\p{L})|(?:until|till|once|when|after)\s+(?!(?:you|that|${CUT})(?!\p{L}))\p{L})`, 'iu')
const NUMBERED = /(?<!\p{L})(?:PRs?|pull(?:\s+requests?)?)\s*#?\d+|\S*[/#]\S*/giu
const waitsForOwn = (text: string) => OWN.test(text.replace(NUMBERED, TIME))

/** Whether two words are the same but for one letter too many, or for the order of the letters: NSA and NAS. The first letter is never the wrong one: "part" isn't "art". */
function isClose(a: string, b: string) {
  if (a === b) return true
  if (/\d/.test(a + b) || a[0] !== b[0]) return false
  const left = [...b]
  const extra = [...a].filter(letter => !left.includes(letter) || !left.splice(left.indexOf(letter), 1))
  return Math.min(a.length, b.length) > 2 && extra.length + left.length <= 1
}

/** Small words and times name nothing, so a title that shares one with the line isn't named by it. */
const SAYS_NOTHING = new RegExp(
  `^(?:${[
    String.raw`\p{L}|an|and|for|in|is|it|of|on|or|the|to|until|till|at|by|with|when|then|this|that|them|they|me|my|you|we|us|up|do|go|so|no|not|be|as|if|all|but|one|out`,
    'after|before|next|last|back|now|later|today|tonight|tomorrow|overnight|morning|afternoon|evening|night|noon|midnight|weekend',
    '(?:minute|hour|day|week|month|year)s?|(?:mon|tues|wednes|thurs|fri|satur|sun)day',
  ].join('|')})$`,
  'u',
)
/** The words in `text` that can name a session. */
const telling = (text: string) => wordsOf(text.replace(/\d+(?=\s*(?:[ap]\.?m|m|mins?|minutes?|h|hrs?|hours?|d|days?|weeks?|months?|years?)(?!\p{L}))/giu, ' ')).filter(word => !SAYS_NOTHING.test(word))
/** Whether `texts` name a session: by all of its title, or by a word of it. */
function isTitled({ title }: Session, texts: string[]) {
  const words = texts.flatMap(telling)
  return texts.some(text => placeOf(title.toLowerCase(), text.toLowerCase()) >= 0) || telling(title).some(part => words.some(word => isClose(part, word)))
}

/** What counts as said by the person: the texts they typed, and the sessions, by id, that they meant for sure. */
export type Said = {
  typed: string[]
  meant: string[]
  /** The key of the question that they typed an answer to. If that answer names nothing, such as "mine" or "the first", Claude says what it means. */
  about?: string
}

/** Every session that an answer names. */
export function namedIn({ sessions, wait_for, wait_session }: Answer, request: Request): Session[] {
  const numbers = new Set([...sessions, ...(wait_for === 'finishes' ? [wait_session!] : [])])
  return [...numbers].map(n => request.sessions[n - 1]).filter(s => s !== undefined)
}

/** What an answer comes to. */
export function readAnswer(answer: Answer, request: Request, { typed, meant, about = '' }: Said): Settled | Question {
  const { now, sessions, sections } = request
  if (answer.unclear) return answer.unclear === 'session' ? askWho(answer.fits, request) : askWhen(answer.unclear)
  const chosen = [...new Set(answer.sessions)].map(n => sessions[n - 1])
  if (!chosen.length || !chosen.every(s => s !== undefined)) return askWho([], request)

  const when = whenIn(answer, now, typed.join('\n'))
  const given = answer.note.trim()
  const note = given && noteIn(given, typed, now, typeof when === 'number' ? when : undefined)
  const outside = without(note, typed)
  const reply = typed.at(-1)!
  let isPlace = about.startsWith('section') && !sections.some(s => isNamed(s.name, false, ['', reply]))
  const timeless = answer.put_in || answer.move_to || answer.pull_request ? outside.map(text => withoutTimes(text, now)) : outside
  const [into, section] = [answer.put_in, answer.move_to].map((put, i) => {
    const name = put?.trim()
    if (!name) return undefined
    const section = sectionCalled(name, sections)
    // In `in Later today at 3pm`, "later today" only looks like a time.
    if ([timeless, outside].some(texts => isNamed(name, i === 1, texts))) return section ?? askWhere(sections, name)
    if (!section || !isPlace) return askWhere(sections)
    isPlace = false
    return section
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
    const [line, ...answers] = timeless
    const [inLine, inAnswers, inNotes] = [[pullsIn(line!)], answers.map(pullsIn), typed.map(text => pullsIn(withoutTimes(text, now)))]
    const isIn = (found: typeof inLine, isAny = false) => pr && pr !== 'own' && found.some(({ pulls }) => pulls.some(({ number, repo }) => number === pr.number && (isAny || repo?.toLowerCase() === pr.repo?.toLowerCase())))
    const isOwn = about === 'pull' && !inAnswers.at(-1)!.pulls.length
    // The note counts only for a number that stands nowhere else: `check PR 371 when it's merged`.
    const isTyped = isIn([...inLine, ...inAnswers]) || (isIn(inNotes) && !isIn(inLine, true))
    // A repository that stands elsewhere in the line may be the one of this number.
    const isSure = pr === 'own' ? isOwn || timeless.some(waitsForOwn) : isTyped && (!!pr!.repo || !inLine[0]!.isApart || isIn(inAnswers))
    if (!pr || !isSure) {
      const why = "It isn't clear which pull request you mean."
      return asked('pull', 'Which pull request do you mean? Type its number or its link.', why, [{ id: 'own', label: "This session's own" }])
    }
    until = { what: answer.wait_for, pr }
  }

  if (typeof when === 'string') return askWhen(when)
  // With no time, a section is where it goes now.
  const to = when === undefined && !until && !given && !(into && section) ? into || section : undefined
  if (when === undefined && !until && !to) return askWhen('time')
  if (note === undefined) return asked('note', 'What should the note say?', "It isn't clear what the note should say.", [{ id: 'none', label: 'No note' }])

  const unsure = namedIn(answer, request).filter(s => !meant.includes(s.id))
  // A word of the note names nothing to snooze, only what to wait for: `tell me when NAS finishes`.
  if (!unsure.every(s => isTitled(s, until?.what === 'finishes' && until.session === s ? typed : outside)))
    // A yes counts for every session that is set, so it names them all.
    return askSure(chosen.some(s => unsure.includes(s)) ? [...new Set([...chosen, ...unsure])] : unsure)
  if (to) return { kind: 'move', sessions: chosen, into: to }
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
