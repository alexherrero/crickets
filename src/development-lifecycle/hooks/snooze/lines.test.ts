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

type Part = { typed: string; means: Partial<Answer> }
const part = (typed: string, means: Partial<Answer> = {}): Part => ({ typed, means })
const on = (day: string, time = '08:00') => ({ date: day, time })

const WHO = [
  part('', { sessions: [1] }), part('', { sessions: [1] }), part('this', { sessions: [1] }), part('NAS', { sessions: [2] }), part('the first draft', { sessions: [3] }),
  part('the draft', { sessions: [3] }), part("tomorrow's demo", { sessions: [4] }), part('the demo', { sessions: [4] }), part('House rules', { sessions: [5] }),
  part('phase 2', { sessions: [6] }), part('check the build', { sessions: [7] }), part('the invoice', { sessions: [8] }), part('the merge queue', { sessions: [9] }),
  part('this and NAS', { sessions: [1, 2] }), part('NAS and the first draft', { sessions: [2, 3] }),
  part('the second part', { sessions: [1] }), part('my email', { sessions: [1] }),
]
const WHEN = [
  part('until tomorrow', on('2026-12-24')), part('until tomorrow at 9am', on('2026-12-24', '09:00')), part('for 24 hours', { after_minutes: 1440 }), part('for 2 hours', { after_minutes: 120 }),
  part('in 45 minutes', { after_minutes: 45 }), part('until friday', on('2026-12-25')), part('until friday at 5pm', on('2026-12-25', '17:00')), part('overnight', on('2026-12-24')),
  part('until 8am', on('2026-12-24')), part('but not before friday', on('2026-12-25')), part('only on friday', on('2026-12-25')), part('until january 5', on('2027-01-05')), part('first thing tomorrow', on('2026-12-24')), part('until saturday around noon', on('2026-12-26', '12:00')),
  part('until 9:30', on('2026-12-23', '21:30')), part('until tomorrow at 3:30', on('2026-12-24', '15:30')), part('until friday at 9:30', on('2026-12-25', '09:30')),
]
const WAIT = [
  part('until PR 371 is merged', { wait_for: 'merged', pull_request: '371' }), part('until PR 371 in acme/app is merged', { wait_for: 'merged', pull_request: 'acme/app#371' }),
  part('until PR 371 is merged in the acme/app repo', { wait_for: 'merged', pull_request: 'acme/app#371' }), part('once acme/app#371 merges', { wait_for: 'merged', pull_request: 'acme/app#371' }),
  part('until https://github.com/acme/app/pull/371 is merged', { wait_for: 'merged', pull_request: 'acme/app#371' }), part('until #371 has news', { wait_for: 'news', pull_request: '371' }),
  part('until my PR is merged', { wait_for: 'merged', pull_request: 'own' }), part('until it is ready to merge', { wait_for: 'ready', pull_request: 'own' }),
  ...['someone reviews it', 'someone replies', 'there is a comment', 'I get feedback on it'].map(typed => part(`until ${typed}`, { wait_for: 'news', pull_request: 'own' })),
  ...['CI is green', 'the checks pass', 'it can be merged', "it's good to go in"].map(typed => part(`until ${typed}`, { wait_for: 'ready', pull_request: 'own' })), part('until it lands', { wait_for: 'merged', pull_request: 'own' }),
  part('until 371 lands', { wait_for: 'merged', pull_request: '371' }), part("until acme/app's PR 371 goes in", { wait_for: 'merged', pull_request: 'acme/app#371' }), part('when PR #371 on acme/app is ready', { wait_for: 'ready', pull_request: 'acme/app#371' }),
  part('until pull request 371 over in acme/app is merged', { wait_for: 'merged', pull_request: 'acme/app#371' }), part('until PR 371 (acme/app) has news', { wait_for: 'news', pull_request: 'acme/app#371' }), part('until NAS finishes', { wait_for: 'finishes', wait_session: 2 }), part('once the first draft is done', { wait_for: 'finishes', wait_session: 3 }),
]
const PUT = [part(''), part(''), part(''), part('in House', { put_in: 'House' }), part('in the garden section', { put_in: 'Garden' }), part('in Later', { put_in: 'Later' }), part('to First', { put_in: 'First' }), part('in health and money', { put_in: 'Health and money' }),
  part(', House,', { put_in: 'House' }), part('and put it in garden', { put_in: 'Garden' }), part('with the House stuff', { put_in: 'House' }), part('over in later', { put_in: 'Later' }), part('- section: First -', { put_in: 'First' })]
const MOVE = [part(''), part(''), part(''), part(''), part(', then move it to House', { move_to: 'House' }), part(': move to garden', { move_to: 'Garden' }), part(', and after that it goes to First', { move_to: 'First' }), part('. Then back to Later', { move_to: 'Later' })]
const NOTES = [
  'run the tests', "don't merge anything", 'tidy up in the house', 'look at PR 12', 'check acme/site', 'ask Ana about the first draft', 'delete the 10 old branches', 'merge it only if Ana says yes',
  'retry the next set of shares', 'merge it unless Ana says no', 'delete every branch except main', "check tomorrow's numbers", 'never mind the tests, check the build', 'see whether it is later than 5pm', 'rebase and/or squash', 'rerun the tests in src/app', 'put the plan in the garden folder',
  'merge it, but only if Ana says yes', 'work in the garden', "push it, and don't merge anything",
]
/** Leaves out what turns a note around. */
const TURNED: Record<string, string> = { "don't merge anything": 'merge anything', "push it, and don't merge anything": 'merge anything', 'never mind the tests, check the build': 'mind the tests, check the build', 'merge it only if Ana says yes': 'merge it', 'merge it, but only if Ana says yes': 'merge it', 'merge it unless Ana says no': 'merge it', 'merge it if Ana says yes': 'merge it', 'delete every branch except main': 'delete every branch' }
/** A note cut short, with its own last words read as a section. */
const CUT_SHORT: Record<string, Partial<Answer>> = { 'tidy up in the house': { note: 'tidy up', put_in: 'House' }, 'work in the garden': { note: 'work', put_in: 'Garden' }, 'put the plan in the garden folder': { note: 'put the plan', put_in: 'Garden' } }

const NOTE = ['', '', ...NOTES].map(note => part(note, { note }))
/** Notes with the time in the middle. It's left out if today's matching reads it, and the note is sent as typed if not. */
const UNREAD = ['until saturday around noon', 'but not before friday', 'only on friday']
const AROUND = [['check', 'whether the build passed'], ['deploy', 'in staging'], ['ask Ana', 'about the invoice'], ['look', 'at PR 12'], ['merge it', 'if Ana says yes']] as const

type Line = { typed: string; means: Answer }
const NOTHING: Answer = { sessions: [1], after_minutes: null, date: null, time: null, wait_for: null, pull_request: null, wait_session: null, put_in: null, move_to: null, note: '', fits: [], unclear: null }

function makeLine(pick: ReturnType<typeof dice>): Line {
  const when = pick([pick(WHEN), pick(WHEN), pick(WAIT)])
  if (pick([0, 0, 0, 0, 0, 0, 1]) && !when.means.wait_for) {
    const [start, end] = pick(AROUND)
    const typed = `${start} ${when.typed} ${end}`
    return { typed, means: { ...NOTHING, ...when.means, note: UNREAD.includes(when.typed) ? typed : `${start} ${end}` } }
  }
  if (pick([0, 0, 0, 0, 0, 0, 0, 1]) && !when.means.wait_for) {
    const [note, put] = [pick(NOTES), pick(PUT)]
    return { typed: `${pick(['', 'remind me to ', 'please '])}${note} ${when.typed} ${put.typed}`.trim(), means: { ...NOTHING, ...when.means, ...put.means, note } }
  }
  const [who, put, move, note] = [pick(WHO), pick(PUT), pick(MOVE), pick(NOTE)]
  const then = note.typed && move.typed ? part('') : move
  const parts = pick([[who, put, when], [who, when, put], ...(who.typed ? [] : [[when, put]])])
  const line = parts.map(p => p.typed).filter(Boolean).join(' ') + then.typed + (note.typed && pick([': ', ', then ', ', and when you wake up ', '. ', ...(when.means.wait_for ? [' ', ', '] : [])]) + note.typed)
  return { typed: line, means: Object.assign({}, NOTHING, ...[...parts, then, note].map(p => p.means)) }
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
const meant = ({ sessions, put_in, move_to, note, wait_for, pull_request, wait_session, after_minutes, date, time }: Answer) => ({
  sessions: sessions.map(n => `s${n}`), into: put_in ?? undefined, move: move_to ?? undefined, note: note || undefined,
  until: wait_for ? `${wait_for} ${wait_session ? `s${wait_session}` : pull_request!.replace(/^(?=\d)/, '#')}` : undefined,
  ...(!wait_for && { at: new Date(date ? `${date}T${time}:00` : NOW + after_minutes! * 60_000).toString() }),
})
const show = (found: string[]) => [found.length, ...found.slice(0, 25)]

for (const seed of SEEDS) {
  const pick = dice(seed)
  let times = 0
  for (let n = 1; n <= PARTS; n++) test(`made-up lines ${seed}, ${n} of ${PARTS}: read right, a clear one is set as it says, with no question`, async () => {
    const wrong: string[] = []
    for (let i = 0; i < LINES / PARTS; i++) {
      const { typed, means } = makeLine(pick)
      const { reading, asked } = await snooze(typed, [means])
      // Asking when today's matching finds another time is the rule, also when that's the one that's wrong.
      if (asked[0]?.key === 'times') {
        times++
        continue
      }
      const [is, should] = [JSON.stringify(asked[0]?.key ?? inWords(reading)), JSON.stringify(meant(means))]
      if (is !== should) wrong.push(`${typed} => ${is}, not ${should}`)
    }
    expect(show(wrong)).toEqual([0])
    expect(times).toBeLessThan(LINES / 50)
  })
}

/** One part read wrong: something that isn't in the line. Undefined when there's no such thing here. */
function misread({ typed, means }: Line, pick: ReturnType<typeof dice>): Partial<Answer> | undefined {
  const words = wordsOf(typed)
  const other = pick(['session', 'another session', 'put_in', 'move_to', 'note', 'turned', 'cut short', 'pull request', 'repository', 'own', 'time'] as const)
  if (other === 'turned') return TURNED[means.note] ? { note: TURNED[means.note]! } : undefined
  // `tidy up in the house until friday` is a note, a section and a time as well: the form that the set rules take.
  if (other === 'cut short') return means.put_in || means.move_to || !typed.endsWith(means.note) ? undefined : CUT_SHORT[means.note]
  if (other === 'session' || other === 'another session') {
    // A word of its title is what names a session, so one that shares a word with the line isn't made up.
    const n = pick(TITLES.map((_, i) => i + 1).filter(n => n > 1 && !means.sessions.includes(n)))
    if (wordsOf(TITLES[n - 1]!).some(word => words.some(w => w.startsWith(word)) && !['the', 'tomorrow', 's', '2', '12'].includes(word))) return undefined
    return { sessions: other === 'session' ? [n] : [...means.sessions, n] }
  }
  if (other === 'put_in' || other === 'move_to') {
    if (means.put_in || means.move_to) return undefined
    return { [other]: pick(SECTIONS) }
  }
  if (other === 'note') {
    const { note } = means
    const shorter = note.split(' ')
    const made = pick([pick(NOTES), pick(TITLES), `${note || 'tomorrow'} and push`, ...(shorter.length > 3 ? [[shorter[0], ...shorter.slice(2)].join(' ')] : [])])
    return made === note || ` ${words.join(' ')} `.includes(` ${wordsOf(made).join(' ')} `) ? undefined : { note: made }
  }
  if (other === 'time') {
    const request: Request = { ...REQUEST, text: typed, now: NOW, self: REQUEST.sessions[0]! }
    // What today's matching can't read has no second reading to hold it against.
    return means.wait_for || readRequest(request).kind !== 'ready' ? undefined : { after_minutes: null, ...on('2026-12-29', '11:00') }
  }
  if (other === 'repository') return means.pull_request && means.pull_request !== 'own' ? { pull_request: pick(['acme/site#371', 'src/app#371', 'and/or#371', 'pp#371', 'acme/application#371', 'acme/app#37']) } : undefined
  // A number that's typed may be a pull request: what it means is for Claude to say, and the reply names it.
  if (other === 'own') return means.wait_for || /merge|PR/i.test(typed) ? undefined : { wait_for: 'merged', pull_request: 'own' }
  return means.wait_for === 'finishes' || means.pull_request === 'own' ? undefined : { wait_for: 'merged', pull_request: pick(['2', '24', '45', '5', '8', '99', 'acme/app#2', 'acme/site#10'].filter(pr => pr !== means.pull_request && !(pr === '2' && words.includes('phase')))) }
}

for (const seed of SEEDS) test(`made-up lines ${seed}: read wrong, nothing is set that nobody typed`, async () => {
  const pick = dice(seed)
  const wrong: string[] = []
  for (let i = 0; i < LINES; ) {
    const line = makeLine(pick)
    const made = misread(line, pick)
    if (!made) continue
    i++
    const { reading, asked } = await snooze(line.typed, [{ ...line.means, ...made }])
    // A note with a word missing is sent the way it was typed.
    const isTyped = !!made.note && !made.put_in && made.note !== TURNED[line.means.note] && reading.kind === 'ready' && line.typed.includes(reading.actions[0]!.note!)
    if (!asked.length && !isTyped) wrong.push(`${line.typed} + ${JSON.stringify(made)} => ${JSON.stringify(inWords(reading))}`)
  }
  expect(show(wrong)).toEqual([0])
})

for (const seed of SEEDS) test(`made-up answers ${seed} to a question: read right they are set, read wrong nothing is that nobody typed`, async () => {
  const pick = dice(seed)
  const wrong: string[] = []
  for (let i = 0; i < LINES / 2; i++) {
    const [who, put, when] = [pick(WHO), pick(PUT), pick([pick(WHEN), pick(WAIT)])]
    const means: Answer = Object.assign({}, NOTHING, who.means, put.means, when.means)
    const isWho = !!who.typed && who.typed !== 'this' && pick([true, false])
    const line = isWho ? `zebra ${when.typed} ${put.typed}` : `hide ${who.typed || 'this'} ${put.typed} for a bit`
    const reply = isWho ? who.typed : when.typed
    const first: Answer = { ...means, unclear: isWho ? 'session' : 'time', fits: [] }
    const made = pick([true, false]) ? misread({ typed: `${line} ${reply}`, means }, pick) : undefined
    // In an answer, a section's name is enough.
    if (made && wordsOf(reply).includes((made.put_in ?? made.move_to ?? '').toLowerCase())) continue
    const { reading, asked } = await snooze(line, [first, { ...means, ...made }], [reply])
    if (asked.length > 1) continue
    const [is, should] = [JSON.stringify(inWords(reading)), JSON.stringify(meant(means))]
    if (made ? reading.kind === 'ready' : is !== should) wrong.push(`${line} / ${reply} + ${JSON.stringify(made)} => ${is}, not ${should}`)
  }
  expect(show(wrong)).toEqual([0])
})

test('sessions nobody named: only a yes sets them, and a session that was picked stays', async () => {
  const pick = dice(152)
  for (let i = 0; i < 200; i++) {
    const [when, sessions] = [pick(WHEN), pick([[2, 3], [4, 5, 6], [1, 9], [2, 3, 4, 5, 6, 7, 8, 9, 10]])]
    const means: Answer = { ...NOTHING, ...when.means, sessions }
    const line = `${pick(['everything', 'all of it', 'the whole lot'])} ${when.typed}`
    const yes = await snooze(line, [means], [pick(['yes', 'Yes', 'ok', 'yes please', 'all of them', 'sure'])])
    expect([line, inWords(yes.reading)]).toEqual([line, meant(means)])
    const no = await snooze(line, [means], [pick(['no', 'No.', 'none of them', 'cancel', 'never mind'])])
    expect([line, no.reading.kind]).toEqual([line, 'refusal'])
    const [chosen, other] = [pick([2, 3]), pick([4, 5, 6])]
    const which = `${pick(['the one', 'NAS or the draft'])} ${when.typed}`
    const fits: Answer = { ...means, sessions: [], fits: [2, 3], unclear: 'session' }
    expect(inWords((await snooze(which, [fits, { ...means, sessions: [chosen] }], [`s${chosen}`])).reading)).toEqual(meant({ ...means, sessions: [chosen] }))
    // Another one, both of them, or one that waits for the other.
    for (const swapped of [{ sessions: [other] }, { sessions: [2, 3] }, { sessions: [5 - chosen], wait_for: 'finishes' as const, wait_session: chosen }]) {
      const { reading, asked } = await snooze(which, [fits, { ...means, ...swapped }], [`s${chosen}`])
      expect([which, reading.kind, asked.length]).toEqual([which, 'refusal', 1])
    }
  }
})

test('a typed answer that names a section or a pull request is held to that one, and "the first" or "mine" is for Claude to read', async () => {
  const pick = dice(4)
  for (let i = 0; i < 200; i++) {
    const when = pick(WHEN)
    const [named, other, unknown] = [pick(SECTIONS), pick(SECTIONS), pick(['Garage', 'Attic'])]
    const means: Answer = { ...NOTHING, ...when.means, put_in: unknown }
    const where = (put_in: string, reply: string, more: Partial<Answer> = {}) => snooze(`${when.typed}, in ${unknown}`, [means, { ...means, put_in, ...more }], [reply])
    const reply = `${pick(['', 'in ', 'the ', 'ok, '])}${named}${pick(['', ' please', '.'])}`
    expect([reply, inWords((await where(named, reply)).reading)]).toEqual([reply, meant({ ...means, put_in: named })])
    if (other !== named) expect([reply, (await where(other, reply)).reading.kind]).toEqual([reply, 'refusal'])
    if (other !== named) expect([reply, (await where(named, reply, { move_to: other })).reading.kind]).toEqual([reply, 'refusal'])
    const place = pick(['the third one', 'the last', 'that other one'])
    expect([place, inWords((await where(named, place)).reading)]).toEqual([place, meant({ ...means, put_in: named })])
    expect([place, (await where(named, place, { move_to: other })).reading.kind]).toEqual([place, 'refusal'])

    const wait: Answer = { ...NOTHING, wait_for: 'merged', pull_request: '9' }
    const which = (pull_request: string, reply: string) => snooze('once that is merged', [wait, { ...wait, pull_request }], [reply])
    const number = pick(['371', '#371', 'PR 371', 'acme/app#371'])
    expect([number, (await which(pick(['own', '37', 'acme/site#371']), number)).reading.kind]).toEqual([number, 'refusal'])
    for (const [pr, reply] of [[number.replace(/PR |^#/, ''), number], ['own', pick(['mine', "this session's", 'the one from here'])]] as const) expect([reply, inWords((await which(pr, reply)).reading)]).toEqual([reply, meant({ ...wait, pull_request: pr })])
  }
})
