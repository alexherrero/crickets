// Lines made up from parts, so that what each should come to is known from its
// parts. Two things have to hold for every one of them:
// - read right, a line whose parts are all clear gets no question;
// - read wrong in one part, nothing is set that nobody typed.
// The names are everyday words on purpose. The seeds are fixed, so a line that
// fails today fails again tomorrow.
import { expect, test } from 'claude-code/testing'

import type { Answer, Question } from './answer'
import { throughClaude } from './claude'
import { type Reading, type Request, readRequest, wordsOf } from './request'

const NOW = new Date(2026, 11, 23, 21, 0).getTime() // a Wednesday, 9 in the evening
/** Each seed makes up this many lines. */
const LINES = 800
const SEEDS = [1, 2, 3]
/** A test may take 5 seconds, and CI needs more than that for all of a seed's lines. So they are read in this many tests. */
const PARTS = 4

/** A small generator with a seed: `mulberry32`. */
function dice(seed: number) {
  const next = () => {
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32
  }
  return <T>(from: readonly T[]): T => from[Math.floor(next() * from.length)]!
}

const TITLES = ['Write the plan', 'NAS', 'First draft', "Tomorrow's demo", 'House rules', 'Phase 2 plan', 'Check the build', "Ana's invoice", 'Merge queue', 'PR 12 review', 'Art', 'Mail']
const SECTIONS = ['Now', 'Soon', 'Later', 'Whenever', 'House', 'First', 'Garden', 'Health and money']
const REQUEST = {
  sessions: TITLES.map((title, i) => ({ id: `s${i + 1}`, title, folder: 'tools' })),
  sections: SECTIONS.map(name => ({ id: name, name })),
}

/** `ids`: the sessions it names. */
type Part = { typed: string; means: Partial<Answer>; ids?: string[] }
const part = (typed: string, means: Partial<Answer> = {}, ids?: string[]): Part => ({ typed, means, ...(ids && { ids }) })
const on = (day: string, time = '08:00') => ({ date: day, time })
const who = (typed: string, ids: string[], ...sessions: string[]) => part(typed, { sessions }, ids)

const WHO = [
  who('', ['s1'], 'this'), who('', ['s1']), who('this', ['s1'], 'this'), who('NAS', ['s2'], 'NAS'), who('the first draft', ['s3'], 'first draft'), who('the draft', ['s3'], 'the draft'),
  who("tomorrow's demo", ['s4'], "tomorrow's demo"), who('the demo', ['s4'], 'demo'), who('House rules', ['s5'], 'house rules'), who('phase 2', ['s6'], 'phase 2'), who('check the build', ['s7'], 'check the build'),
  who('the invoice', ['s8'], 'invoice'), who('the merge queue', ['s9'], 'merge queue'), who('this and NAS', ['s1', 's2'], 'this', 'NAS'), who('NAS and the first draft', ['s2', 's3'], 'NAS', 'the first draft'),
  who('the merge qeue', ['s9'], 'merge qeue'), who('the NSA session', ['s2'], 'NSA'), who('PR 12 review', ['s10'], 'PR 12 review'), who('the second part', ['s1'], 'this'), who('my email', ['s1'], 'this'),
]
const WHEN = [
  part('until tomorrow', on('2026-12-24')), part('until tomorrow at 9am', on('2026-12-24', '09:00')), part('for 24 hours', { after_minutes: 1440 }), part('for 2 hours', { after_minutes: 120 }),
  part('in 45 minutes', { after_minutes: 45 }), part('until friday', on('2026-12-25')), part('until friday at 5pm', on('2026-12-25', '17:00')), part('overnight', on('2026-12-24')),
  part('until 8am', on('2026-12-24')), part('but not before friday', on('2026-12-25')), part('only on friday', on('2026-12-25')), part('until january 5', on('2027-01-05')), part('first thing tomorrow', on('2026-12-24')), part('until saturday around noon', on('2026-12-26', '12:00')),
  part('until 9:30', on('2026-12-23', '21:30')), part('until tomorrow at 3:30', on('2026-12-24', '15:30')), part('until friday at 9:30', on('2026-12-25', '09:30')),
]
const WAIT = [
  part('until PR 371 is merged', { wait_for: 'merged', pull_request: '371' }), part('until PR 371 in acme/app is merged', { wait_for: 'merged', pull_request: 'PR 371 in acme/app' }),
  part('until PR 371 is merged in the acme/app repo', { wait_for: 'merged', pull_request: '371 in acme/app' }), part('once acme/app#371 merges', { wait_for: 'merged', pull_request: 'acme/app#371' }),
  part('until https://github.com/acme/app/pull/371 is merged', { wait_for: 'merged', pull_request: 'https://github.com/acme/app/pull/371' }), part('until #371 has news', { wait_for: 'news', pull_request: '371' }),
  part('until my PR is merged', { wait_for: 'merged', pull_request: 'own' }), part('until it is ready to merge', { wait_for: 'ready', pull_request: 'own' }),
  ...['someone reviews it', 'someone replies', 'there is a comment', 'I get feedback on it'].map(typed => part(`until ${typed}`, { wait_for: 'news', pull_request: 'own' })),
  ...['CI is green', 'the checks pass', 'it can be merged', "it's good to go in"].map(typed => part(`until ${typed}`, { wait_for: 'ready', pull_request: 'own' })), part('until it lands', { wait_for: 'merged', pull_request: 'own' }),
  part('until 371 lands', { wait_for: 'merged', pull_request: '371' }), part("until acme/app's PR 371 goes in", { wait_for: 'merged', pull_request: "acme/app's PR 371" }), part('when PR #371 on acme/app is ready', { wait_for: 'ready', pull_request: '#371 on acme/app' }),
  part('until pull request 371 over in acme/app is merged', { wait_for: 'merged', pull_request: 'acme/app#371' }), part('until PR 371 (acme/app) has news', { wait_for: 'news', pull_request: 'PR 371 (acme/app)' }), part('until NAS finishes', { wait_for: 'finishes', wait_session: 'NAS' }), part('once the first draft is done', { wait_for: 'finishes', wait_session: 'the first draft' }),
]
const PUT = [part(''), part(''), part(''), part('in House', { put_in: 'House' }), part('in the garden section', { put_in: 'garden' }), part('in Later', { put_in: 'Later' }), part('to First', { put_in: 'First' }), part('in health', { put_in: 'health' }),
  part(', House,', { put_in: 'House' }), part('and put it in garden', { put_in: 'Garden' }), part('with the House stuff', { put_in: 'House' }), part('over in later', { put_in: 'Later' }), part('- section: First -', { put_in: 'First' })]
const MOVE = [part(''), part(''), part(''), part(''), part(', then move it to House', { move_to: 'House' }), part(': move to garden', { move_to: 'Garden' }), part(', and after that it goes to First', { move_to: 'First' }), part('. Then back to Later', { move_to: 'Later' })]
const NOTES = [
  'run the tests', "don't merge anything", 'tidy up in the house', 'look at PR 12', 'check acme/site', 'ask Ana about the first draft', 'delete the 10 old branches', 'merge it only if Ana says yes',
  'retry the next set of shares', 'merge it unless Ana says no', 'delete every branch except main', "check tomorrow's numbers", 'never mind the tests, check the build', 'see whether it is later than 5pm', 'rebase and/or squash', 'rerun the tests in src/app', 'put the plan in the garden folder',
  'merge it, but only if Ana says yes', 'merge it only when Ana says yes', 'work in the garden', "push it, and don't merge anything",
]
const NOTE = ['', '', ...NOTES].map(note => part(note, { note }))
/** Notes with the time in the middle. It's left out if today's matching reads it, and the note is sent as typed if not. */
const UNREAD = ['until saturday around noon', 'but not before friday', 'only on friday']
const AROUND = [['check', 'whether the build passed'], ['deploy', 'in staging'], ['ask Ana', 'about the invoice'], ['look', 'at PR 12'], ['merge it', 'if Ana says yes']] as const

type Line = { typed: string; means: Answer; ids: string[] }
const NOTHING: Answer = { sessions: ['this'], is_all: false, after_minutes: null, date: null, time: null, wait_for: null, pull_request: null, wait_session: null, put_in: null, move_to: null, note: '', unclear: null }

function makeLine(pick: ReturnType<typeof dice>): Line {
  const when = pick([pick(WHEN), pick(WHEN), pick(WAIT)])
  if (pick([0, 0, 0, 0, 0, 0, 1]) && !when.means.wait_for) {
    const [start, end] = pick(AROUND)
    const typed = `${start} ${when.typed} ${end}`
    return { typed, means: { ...NOTHING, ...when.means, note: UNREAD.includes(when.typed) ? typed : `${start} ${end}` }, ids: ['s1'] }
  }
  if (pick([0, 0, 0, 0, 0, 0, 0, 1]) && !when.means.wait_for) {
    const [note, put] = [pick(NOTES), pick(PUT)]
    return { typed: `${pick(['', 'remind me to ', 'please '])}${note} ${when.typed} ${put.typed}`.trim(), means: { ...NOTHING, ...when.means, ...put.means, note }, ids: ['s1'] }
  }
  const [whom, put, move, note] = [pick(WHO), pick(PUT), pick(MOVE), pick(NOTE)]
  const then = note.typed && move.typed ? part('') : move
  const parts = pick([[whom, put, when], [whom, when, put], ...(whom.typed ? [] : [[when, put]])])
  const line = parts.map(p => p.typed).filter(Boolean).join(' ') + then.typed + (note.typed && pick([': ', ', then ', ', and when you wake up ', '. ', ...(when.means.wait_for ? [' ', ', '] : [])]) + note.typed)
  return { typed: line, means: Object.assign({}, NOTHING, ...[...parts, then, note].map(p => p.means)), ids: parts.includes(whom) ? whom.ids! : ['s1'] }
}

/** What `/snooze` makes of a line, when Claude gives these answers and you give these replies. */
async function snooze(typed: string, answers: Answer[], replies: string[] = []) {
  const request: Request = { ...REQUEST, text: typed, now: NOW, self: REQUEST.sessions[0]! }
  const asked: Question[] = []
  const $: any = { ui: { status() {} }, clock: { now: async () => NOW }, model: { complete: async () => ({ isAnswered: answers.length > 0, text: JSON.stringify(answers.shift()) }) } }
  const read = await throughClaude($, request, async question => {
    asked.push(question)
    return replies.shift()
  })
  return { reading: read!(request), asked }
}

const inWords = (reading: Reading) => {
  if (reading.kind !== 'ready') return reading.kind
  const { actions, into, until } = reading
  const [{ note, move } = { note: undefined, move: undefined }] = actions
  const pr = until && 'pr' in until ? (until.pr === 'own' ? 'own' : `${until.pr.repo ?? ''}#${until.pr.number}`) : until && 'session' in until ? until.session.id : undefined
  return { sessions: actions.map(a => a.session.id), into: into?.id, move: move?.id, note, until: until && `${until.what} ${pr}`, ...(!until && { at: new Date(reading.at).toString() }) }
}
/** What an answer should come to, for the sessions in `ids`. */
function meant({ put_in, move_to, note, wait_for, pull_request, wait_session, after_minutes, date, time }: Answer, ids: string[]) {
  const section = (name: string | null) => name === null ? undefined : SECTIONS.find(s => s.toLowerCase().startsWith(name.toLowerCase()))
  const pr = pull_request && (pull_request === 'own' ? 'own' : `${pull_request.includes('acme/app') ? 'acme/app' : ''}#${/371/.exec(pull_request)}`)
  return {
    sessions: ids, into: section(put_in), move: section(move_to), note: note || undefined,
    until: wait_for ? `${wait_for} ${wait_session ? (wait_session === 'NAS' ? 's2' : 's3') : pr}` : undefined,
    ...(!wait_for && { at: new Date(date ? `${date}T${time}:00` : NOW + after_minutes! * 60_000).toString() }),
  }
}
const show = (found: string[]) => [found.length, ...found.slice(0, 25)]

for (const seed of SEEDS) for (let n = 1; n <= PARTS; n++) {
  test(`made-up lines ${seed}, ${n} of ${PARTS}: read right, a clear one is set as it says, with no question`, async () => {
    const pick = dice(seed * 100 + n)
    const wrong: string[] = []
    let times = 0
    for (let i = 0; i < LINES / PARTS; i++) {
      const { typed, means, ids } = makeLine(pick)
      const { reading, asked } = await snooze(typed, [means])
      // Asking when today's matching finds another time is the rule, also when that's the one that's wrong.
      if (asked[0]?.key === 'times') {
        times++
        continue
      }
      const [is, should] = [JSON.stringify(asked[0]?.key ?? inWords(reading)), JSON.stringify(meant(means, ids))]
      if (is !== should) wrong.push(`${typed} => ${is}, not ${should}`)
    }
    expect(show(wrong)).toEqual([0])
    expect(times).toBeLessThan(LINES / PARTS / 20)
  })
}

/** One part read wrong: something that isn't in the line. Undefined when there's no such thing here. */
function misread({ typed, means }: Line, pick: ReturnType<typeof dice>): Partial<Answer> | undefined {
  const isIn = (made: string) => ` ${wordsOf(typed).join(' ')} `.includes(` ${wordsOf(made).join(' ')} `)
  const other = pick(['session', 'another session', 'wait', 'put_in', 'move_to', 'note', 'pull request', 'time'] as const)
  if (other === 'session' || other === 'another session' || other === 'wait') {
    const title = pick(TITLES)
    if (isIn(title)) return undefined
    return other === 'wait' ? { wait_for: 'finishes', wait_session: title } : { sessions: other === 'session' ? [title] : [...means.sessions, title] }
  }
  if (other === 'put_in' || other === 'move_to') {
    const section = pick(SECTIONS)
    return isIn(section) ? undefined : { [other]: section }
  }
  if (other === 'note') {
    const { note } = means
    const made = pick([pick(NOTES), pick(TITLES), `${note || 'tomorrow'} and push`])
    // With its words all in the line, it may be a note with the time left out.
    return made === note || wordsOf(made).every(word => isIn(word)) ? undefined : { note: made }
  }
  if (other === 'time') {
    const request: Request = { ...REQUEST, text: typed, now: NOW, self: REQUEST.sessions[0]! }
    // What today's matching can't read has no second reading to hold it against.
    return means.wait_for || readRequest(request).kind !== 'ready' ? undefined : { after_minutes: null, ...on('2026-12-29', '11:00') }
  }
  const made = pick(['99', '37', '#1', 'acme/site#371', 'acme/application#371', '371 in me/app', 'https://github.com/else/where/pull/371', 'the one from Ana'])
  return made.includes('acme/site') && isIn('acme/site') ? undefined : { wait_for: 'merged', pull_request: made }
}

for (const seed of SEEDS) for (let n = 1; n <= PARTS; n++) test(`made-up lines ${seed}, ${n} of ${PARTS}: read wrong, it asks about what nobody typed`, async () => {
  const pick = dice(seed * 100 + n)
  const wrong: string[] = []
  for (let i = 0; i < LINES / PARTS; ) {
    const line = makeLine(pick)
    const made = misread(line, pick)
    if (!made) continue
    i++
    const { reading, asked } = await snooze(line.typed, [{ ...line.means, ...made }])
    // A note with words missing is sent the way it was typed.
    const sent = made.note && reading.kind === 'ready' && reading.actions[0]!.note
    const isTyped = !!sent && line.typed.includes(sent)
    if (!isTyped && (!asked.length || reading.kind !== 'refusal')) wrong.push(`${line.typed} + ${JSON.stringify(made)} => ${JSON.stringify(inWords(reading))}`)
  }
  expect(show(wrong)).toEqual([0])
})

for (const seed of SEEDS) test(`made-up answers ${seed} to a question: what you type is what is set`, async () => {
  const pick = dice(seed)
  const wrong: string[] = []
  let times = 0
  for (let i = 0; i < LINES / 2; i++) {
    const [whom, put, when] = [pick(WHO.filter(p => p.typed && p.ids!.length === 1 && !['the second part', 'my email'].includes(p.typed))), pick(PUT), pick([pick(WHEN), pick(WAIT)])]
    const means: Answer = Object.assign({}, NOTHING, whom.means, put.means, when.means)
    // A name is read by code, and a time by Claude.
    const isName = pick([true, false])
    const line = isName ? `zebra ${when.typed} ${put.typed}` : `hide ${whom.typed} ${put.typed} for a bit`
    const answers: Answer[] = isName ? [{ ...means, sessions: ['zebra'] }] : [{ ...means, unclear: 'time' }, means]
    const { reading, asked } = await snooze(line, answers, [isName ? whom.typed : when.typed])
    if (asked.at(-1)!.key === 'times') {
      times++
      continue
    }
    const [is, should] = [JSON.stringify(inWords(reading)), JSON.stringify(meant(means, whom.ids!))]
    if (is !== should || asked.length !== 1 || answers.length) wrong.push(`${line} / ${isName ? whom.typed : when.typed} => ${is}, not ${should}`)
  }
  expect(show(wrong)).toEqual([0])
  expect(times).toBeLessThan(LINES / 2 / 20)
})

test('"everything", with or without some of them: only a yes sets it', async () => {
  const pick = dice(152)
  for (let i = 0; i < 200; i++) {
    const [when, without] = [pick(WHEN), pick(WHO.slice(2, 15))]
    const means: Answer = { ...NOTHING, ...when.means, ...without.means, is_all: true }
    const line = `${pick(['everything', 'all of it', 'the whole lot'])} but ${without.typed} ${when.typed}`
    const all = meant(means, REQUEST.sessions.map(s => s.id).filter(id => !without.ids!.includes(id)))
    const yes = await snooze(line, [means], [pick(['yes', 'Yes', 'ok', 'yes please', 'all of them', 'sure'])])
    expect([line, yes.asked.length, inWords(yes.reading)]).toEqual([line, 1, all])
    const no = await snooze(line, [means], [pick(['no', 'No.', 'none of them', 'cancel', 'never mind', 'nothing'])])
    expect([line, no.reading.kind]).toEqual([line, 'refusal'])
  }
})
