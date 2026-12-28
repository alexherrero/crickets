// What `/snooze` can wait for, as it is typed.
import type { McpToolResult } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import { type Reading, type Request, type Session, readRequest } from './request'

const NOW = new Date(2026, 11, 23, 9, 0).getTime() // a Wednesday, 9:00
const session = (id: string, title: string, more: Partial<Session> = {}): Session => ({ id, title, folder: 'work', ...more })
const SELF = session('self', 'Write the snooze command')
const SESSIONS = [
  SELF,
  session('nas', 'NAS'),
  session('a', 'Task 235: the nightly import'),
  session('b', 'Task 214 review'),
  session('i', 'Sales v1'),
  session('j', 'Sales v2'),
  session('k', 'Move this weekly job'),
  session('n', 'Child of another', { nested: true }),
]
/** Titles that hold the words `/snooze` looks for. */
const TITLED = [
  'Wait until NAS finishes', 'Check that PR 12 is merged', 'PR 371 is merged', 'finishes', 'This or that', 'until it finishes',
  'Is it merged or Friday', 'PR 371 has news', 'fix: it finishes', 'merged',
].map((title, i) => session(`t${i}`, title))
const SECTIONS = ['Now', 'Soon', 'Later', 'Whenever', 'House'].map(name => ({ id: `s-${name}`, name }))

const read = (text: string, more: Partial<Request> = {}) =>
  readRequest({ text, now: NOW, self: SELF, sessions: SESSIONS, sections: SECTIONS, ...more })

/** One line for a reading: `30 09:00 merged octo/tools#9 nas>House"note" in Soon`. */
const told = (r: Reading) => {
  if (r.kind === 'refusal') return `refused: ${r.text}`
  if (r.kind === 'question') return `asks ${r.key} of ${r.choices.map(c => c.id).join(' ')}`
  if (r.kind !== 'ready') return r.kind
  const at = new Date(r.at)
  const pad = (n: number) => String(n).padStart(2, '0')
  const { until } = r
  const thing = until && (until.what === 'finishes' ? until.session.id : until.pr === 'own' ? 'own' : `${until.pr.repo ?? ''}#${until.pr.number}`)
  return [
    `${at.getDate()} ${pad(at.getHours())}:${pad(at.getMinutes())}`,
    ...(until ? [until.what, thing] : []),
    ...r.actions.map(a => `${a.session.id}${a.move ? `>${a.move.name}` : ''}${a.note ? `"${a.note}"` : ''}`),
    ...(r.into ? [`in ${r.into.name}`] : []),
  ].join(' ')
}
const cases = (name: string, rows: [string, string][], more: Partial<Request> = {}) =>
  test(name, () => {
    for (const [typed, want] of rows) expect(`${typed} -> ${told(read(typed, more))}`).toBe(`${typed} -> ${want}`)
  })
const listsTheFour = (text: string) =>
  ['PR 371 is ready to merge', 'PR 371 is merged', 'PR 371 has news', 'NAS finishes'].every(thing => text.includes(`\`until ${thing}\``))
/** Checks that a line sets nothing and gets the list of what can be waited for. */
const refusedWithTheFour = (typed: string) => {
  const r = read(typed)
  expect(`${typed} -> ${r.kind === 'refusal' && listsTheFour(r.text)}`).toBe(`${typed} -> true`)
}

test('the four, with every deadline, session, section and note', () => {
  const things = [
    ['PR 371 is ready to merge', 'ready #371'],
    ['PR 371 is merged', 'merged #371'],
    ['PR 371 has news', 'news #371'],
    ['NAS finishes', 'finishes nas'],
    ['octo/tools#9 is merged', 'merged octo/tools#9'],
    ['the PR is ready to merge', 'ready own'],
    ['https://github.com/octo/tools/pull/9 has news', 'news octo/tools#9'],
  ]
  const deadlines = [
    ['', '30 09:00'], // 7 days
    [' or Friday', '25 08:00'], [', or Friday 5pm', '25 17:00'], [' or in 3 hours', '23 12:00'], [' or tomorrow at 9:30', '24 09:30'],
    [' or until 8pm', '23 20:00'], [' or overnight', '24 08:00'], ['  OR on Friday', '25 08:00'], [' or on tomorrow', '24 08:00'],
  ]
  const fronts: [string, string[], string, string][] = [
    // In front, the sessions, the section, and a note if it is one.
    ['', ['self'], '', ''],
    ['235 ', ['a'], '', ''],
    ['235, NAS and 214 ', ['a', 'nas', 'b'], '', ''],
    ['"Sales v1" ', ['i'], '', ''],
    ['this session, ', ['self'], '', ''],
    ['235 in Soon ', ['a'], ' in Soon', ''],
    ['in Whenever, ', ['self'], ' in Whenever', ''],
    ['wait for input ', ['self'], '', 'wait for input'],
    ['Friday deploy ', ['self'], '', 'Friday deploy'],
    ['the install in Soon ', ['self'], ' in Soon', 'the install'],
  ]
  const afters = [['', ''], [': start the install', 'start the install'], [':  run it tomorrow', 'run it tomorrow'], [': the import: tomorrow', 'the import: tomorrow'], [': see 9:15 log: all of it', 'see 9:15 log: all of it']]
  // The things take turns, so each still meets every deadline, front and note.
  let turn = 0
  for (const [deadline, at] of deadlines)
    for (const [front, who, into, noteInFront] of fronts)
      for (const [after, noteAfter] of afters) {
        // With a note after it, words in front have to be sessions.
        if (noteInFront && noteAfter) continue
        const [thing, want] = things[turn++ % things.length]!
        const note = noteInFront || noteAfter
        const typed = `${front}until ${thing}${deadline}${after}`
        expect(`${typed} -> ${told(read(typed))}`).toBe(`${typed} -> ${at} ${want} ${who.map(id => id + (note && `"${note}"`)).join(' ')}${into}`)
      }
})

cases('which pull request', [
  ['until pr 371 is merged', '30 09:00 merged #371 self'],
  ['till PR #371 is  merged', '30 09:00 merged #371 self'],
  ['until PR#371 has news', '30 09:00 news #371 self'],
  ['until The PR has news', '30 09:00 news own self'],
  ['until PR octo-org/my.tools_2#9 is merged', '30 09:00 merged octo-org/my.tools_2#9 self'],
  ['until github.com/octo/tools/pull/9 is merged', '30 09:00 merged octo/tools#9 self'],
  ['until https://github.com/octo/tools/pull/9/files?w=1#diff-2 is merged: look', '30 09:00 merged octo/tools#9 self"look"'],
  ['until http://www.github.com/octo/tools/pull/9/ is merged', '30 09:00 merged octo/tools#9 self'],
])
test('anything else is no pull request', () => {
  for (const pr of [
    'PR', 'PR 0', 'PR 371a', 'PR 12345678901', '#371', '371', 'PRs 371', 'my PR', 'PR 371 and PR 372', 'octo/tools', 'octo/tools 9', '-octo/tools#9',
    'octo/tools/more#9', 'octo/..#9', 'octo/.#9', 'https://github.com/octo/../pull/9', 'octo/to ols#9', 'https://example.com/octo/tools/pull/9', 'https://github.com.example.com/octo/tools/pull/9',
    'https://github.com/octo/tools/issues/9', 'https://github.com/octo/tools/pull/x', 'https://github.com/octo/pull/9', '$(whoami)/tools#9', 'NAS',
  ])
    for (const says of ['is ready to merge', 'is merged', 'has news']) for (const more of ['', ' or Friday', ': check it']) refusedWithTheFour(`until ${pr} ${says}${more}`)
})

test('words that fit none of the four are refused with the list', () => {
  const near = [
    'the build is green', 'PR 371 is ready', 'PR 371 is approved', 'PR 371 passes', 'PR 371 merges', 'PR 371 merged', 'PR 371 is closed', 'PR 371 is not merged',
    'PR 371 has any news', 'PR 371 has news from octocat', 'PR 371 is ready to merge it', 'NAS is done', 'NAS finished', 'NAS finishes the import', 'NAS and 235 finish', "I'm back",
  ]
  for (const words of near)
    for (const front of ['', '235 ', '235 in Soon '])
      for (const after of ['', ': check it', ': run it tomorrow', ': the import: tomorrow', ': run it in 2 hours'])
        refusedWithTheFour(`${front}until ${words}${after}`)
  for (const words of near)
    for (const front of ['', '235 ', '235, ', '"Sales v1" ', 'NAS and 214 ', '235 in Soon '])
      for (const time of ['Friday', 'in 2 hours', 'tomorrow at 9:30'])
        for (const after of ['', ': check it', ': check it in 2 hours']) refusedWithTheFour(`${front}until ${words} or ${time}${after}`)
  for (const typed of ['PR 371 is merged', 'when PR 371 is merged', 'NAS finishes', 'until finishes', 'until', 'waituntil PR 371 is merged']) refusedWithTheFour(typed)
})

test('an everyday note with a time stays a note and a time', () => {
  const notes = [
    'check if PR 371 is merged', 'see whether PR 371 is ready to merge', 'ask if PR 371 has news', 'tell me when NAS finishes', 'wait until PR 371 is merged',
    'hold off until NAS finishes', "don't start until the PR is merged", 'until PR 371 is merged', 'until NAS finishes', 'wait until octo/tools#9 has news',
    'look at PR 371 or PR 372', 'wait until PR 371 is merged: check it', 'wait until PR 371 is merged or closed',
  ]
  const times = [
    ['in 2 hours', '23 11:00'], ['overnight', '24 08:00'], ['tomorrow', '24 08:00'], ['until 8pm', '23 20:00'], ['on Friday', '25 08:00'],
    ['Friday 5pm', '25 17:00'], ['tomorrow at 9:30', '24 09:30'], ['for 3 days', '26 09:00'],
  ]
  for (const note of notes)
    for (const [time, at] of times) {
      expect(`${note} ${time} -> ${told(read(`${note} ${time}`))}`).toBe(`${note} ${time} -> ${at} self"${note}"`)
      for (const more of ['', ' or Friday', ': really'])
        expect(`${time}: ${note}${more} -> ${told(read(`${time}: ${note}${more}`))}`).toBe(`${time}: ${note}${more} -> ${at} self"${note}${more}"`)
      expect(told(read(`235 ${time}: ${note}`))).toBe(`${at} a"${note}"`)
    }
  // Words in front that name a session among others are part of the note too.
  for (const front of ['remember: 235 and NAS', 'ask Ana and NAS', 'the plan in Soon'])
    for (const thing of ['PR 371 is merged', 'NAS finishes', 'the build is green']) {
      const note = `${front} until ${thing}: tell them`
      expect(`${note} on Friday -> ${told(read(`${note} on Friday`))}`).toBe(`${note} on Friday -> 25 08:00 self"${note}"`)
    }
  // After a colon, a time by itself is no note either.
  for (const thing of ['PR 371 is merged', 'NAS finishes', 'the build is green']) expect(told(read(`until ${thing}: tomorrow`))).toBe(`24 08:00 self"until ${thing}"`)
})

cases('the session to wait for', [
  ['until nas finishes', '30 09:00 finishes nas self'],
  ['until 235 finishes', '30 09:00 finishes a self'],
  ['until task 214 finishes or Friday', '25 08:00 finishes b self'],
  ['until "nightly import" finishes: go', '30 09:00 finishes a self"go"'],
  ['235 until this session finishes', '30 09:00 finishes self a'],
  ['until Child of another finishes', '30 09:00 finishes n self'],
  // Part of a title may be chance, and several may fit.
  ['until nightly import finishes', 'asks finishes:nightly import of a'],
  ['until this weekly finishes', 'asks finishes:this weekly of k'],
  ['until Sales finishes', 'asks finishes:Sales of i j'],
  ['until "Sales" finishes', 'asks finishes:"Sales" of i j'],
  ['until 1 finishes', 'refused: No session matches `1`. ' + (read('') as { text: string }).text],
])
test('a name that fits no session is refused', () => {
  for (const name of ['the build', 'it', 'me', 'this', 'the session', 'NAS or 235', '253', 'NAS and 235'])
    for (const front of ['', '235 ', 'wait ']) {
      const r = read(`${front}until ${name} finishes`)
      expect(r.kind === 'refusal' && r.text.startsWith(`No session matches \`${name}\`.`) && listsTheFour(r.text)).toBe(true)
    }
})
test('answers about the session to wait for and about the words in front stay apart', () => {
  const sales = 'Sales until Sales finishes: go'
  expect(told(read(sales))).toBe('asks session:Sales of i j')
  expect(told(read(sales, { picks: { 'session:Sales': 'i' } }))).toBe('asks finishes:Sales of i j')
  expect(told(read(sales, { picks: { 'session:Sales': 'i', 'finishes:Sales': 'j' } }))).toBe('30 09:00 finishes j i"go"')
  // Typed instead of picked, and an answer that fits nothing.
  expect(told(read('until Sales finishes', { picks: { 'finishes:Sales': 'nightly' } }))).toBe('30 09:00 finishes a self')
  expect(told(read('until Sales finishes', { picks: { 'finishes:Sales': 'zebra' } }))).toContain('refused: No session matches `zebra`.')
  expect(told(read('review until PR 371 is merged', { picks: { 'session:review': 'note-only' } }))).toBe('30 09:00 merged #371 self"review"')
})

test('a title may hold the words of the four', () => {
  const sessions = [...SESSIONS, ...TITLED]
  const seen = (typed: string) => told(read(typed, { sessions }))
  for (const { id, title } of TITLED) {
    expect(`${title}: ${seen(`until ${title} finishes`)}`).toBe(`${title}: 30 09:00 finishes ${id} self`)
    expect(`${title}: ${seen(`until "${title}" finishes or Friday: go`)}`).toBe(`${title}: 25 08:00 finishes ${id} self"go"`)
    expect(`${title}: ${seen(`"${title}" until PR 371 is merged`)}`).toBe(`${title}: 30 09:00 merged #371 ${id}`)
    expect(`${title}: ${seen(`"${title}" overnight: check it`)}`).toBe(`${title}: 24 08:00 ${id}"check it"`)
    expect(`${title}: ${seen(`${title} overnight`)}`).toBe(`${title}: 24 08:00 ${id}`)
    // One that is `until <thing>` itself can't be told from two things.
    if (!title.startsWith('until')) expect(`${title}: ${seen(`${title} until PR 371 is merged or Friday`)}`).toBe(`${title}: 25 08:00 merged #371 ${id}`)
    // The four still mean what they say.
    expect(seen('until PR 371 is merged')).toBe('30 09:00 merged #371 self')
    expect(seen('until PR 371 has news or Friday')).toBe('25 08:00 news #371 self')
  }
  // A title may start with another one, and hold words that are none of the four.
  const both = [...SESSIONS, session('u', 'NAS until something breaks')]
  for (const note of ['NAS until something breaks: check it', 'NAS until something breaks: see log: all of it'])
    expect(told(read(`${note} tomorrow`, { sessions: both }))).toBe(`24 08:00 self"${note}"`)
  // The title alone names a session, and no time.
  expect(seen('Wait until NAS finishes')).toContain('refused: Type when it should come back')
  expect(seen('235 and Wait until NAS finishes')).toContain('refused: Type when it should come back')
})

cases('a deadline that will not do', [
  ['until PR 371 is merged or today at 8am', 'refused: "today at 8am" has already gone. Type a time that is still ahead.'],
  ['until NAS finishes or 8', 'refused: Is that 8 in the morning or the evening? Type it as 8am or 8pm.'],
  ['until NAS finishes or until 8: go', 'refused: Is that 8 in the morning or the evening? Type it as 8am or 8pm.'],
])
test('a deadline that is no time is named', () => {
  for (const [typed, by] of [
    ['until PR 371 is merged or next time', 'next time'], ['until PR 371 is merged or next time: run it tomorrow', 'next time'],
    ['235 until PR 371 is merged or closed', 'closed'], ['until NAS finishes or Tuesday or Wednesday', 'Tuesday or Wednesday'], ['until PR 371 is merged or NAS is done', 'NAS is done'],
  ] as const) {
    refusedWithTheFour(typed)
    expect(told(read(typed))).toContain(`refused: \`${by}\` isn't a time it can read.`)
  }
})

cases('words in front that can be no note', [
  ...[
    ['Friday', ''], ['tomorrow at 9:30,', ''], ['call them at 5pm', ''], ['Friday or', ''], ['until 8pm or', ''], ['until PR 372 is merged and', 'until PR 372 is merged'],
    ['until PR 372 is merged or', ''], ['until the build is green,', 'until the build is green'], ['wait until NAS finishes', ''],
  ].map(([words, said]): [string, string] => [
    `${words} until PR 371 is merged`,
    `refused: It can wait for one thing, so \`${said || words!.replace(/,$/, '')}\` can't be in front of \`until PR 371 is merged\`. A deadline goes after it, such as \`or Friday\`. ` +
      `If it's a note, put it after a colon: \`/snooze until PR 371 is merged: ${said || words!.replace(/,$/, '')}\``,
  ]),
  ['Friday until PR 371 is merged or Dec 30: go', "refused: It can wait for one thing, so `Friday` can't be in front of `until PR 371 is merged or Dec 30`. A deadline goes after it, such as `or Friday`."],
  ['NAS to Later until PR 371 is merged', 'refused: To put it there until then, type `in`: `/snooze NAS in Later until PR 371 is merged`'],
  ['NAS to Later until PR 371 is merged: check it', 'refused: To put it there until then, type `in`: `/snooze NAS in Later until PR 371 is merged: check it`'],
  ['move to Soon until PR 371 is merged or Friday', 'refused: To put it there until then, type `in`: `/snooze in Soon until PR 371 is merged or Friday`'],
  // In small letters after a note, it's part of the note.
  ['get back to later until PR 371 is merged', '30 09:00 merged #371 self"get back to later"'],
  ['move to House until PR 371 is merged', '30 09:00 merged #371 self>House'],
])
cases('without the four sections, `to Later` is a note as it is with a time', [
  ['NAS to Later until PR 371 is merged', '30 09:00 merged #371 self"NAS to Later"'],
], { sections: SECTIONS.slice(-1) })

test('a long line is read quickly', () => {
  const started = Date.now()
  for (const long of ['until PR 371 is merged: '.repeat(1500), 'wait until it finishes '.repeat(1500), `until ${' '.repeat(4000)}finishes`, 'x or '.repeat(8000), 'until '.repeat(6000)]) {
    read(long)
    read(`${long}finishes`)
    read(`${long} until PR 371 is merged or Friday`)
  }
  expect(Date.now() - started).toBeLessThan(2000)
})

test('until something watches for it, nothing is set', async ($, on) => {
  const said = (value: unknown): { value: McpToolResult } => ({ value: { content: [{ type: 'text', text: JSON.stringify(value) }], isError: false } })
  const called: string[] = []
  mock.clock(on, { now: NOW })
  on('store.get', () => ({ value: undefined, version: 0 }))
  on('store.set', (_, { key }) => {
    called.push(`store ${key}`)
    return { value: { isSet: true, version: 1 } }
  })
  on('mcp.call', (_, { tool }) => {
    called.push(tool)
    return said(tool === 'get_session' ? { sessionId: 'self', title: SELF.title } : [])
  })
  const { text } = await $.command.run({ command: 'snooze', args: 'until PR 371 is merged' } as Parameters<typeof $.command.run>[0])
  expect(text).toBe("Nothing was snoozed. It can't wait for that yet.")
  expect(called.filter(what => !/^(?:get|list)_/.test(what))).toEqual([])
})

test('an everyday time as a deadline', () => {
  const deadlines: [string, string][] = [
    ['this afternoon', '23 15:00'], ['tomorrow afternoon', '24 15:00'], ['this evening', '23 18:00'], ['tomorrow evening', '24 18:00'],
    ['tonight', '23 20:00'], ['tomorrow night', '24 20:00'], ['end of day', '23 17:00'], ['after lunch', '23 13:00'],
    ['midnight', '24 00:00'], ['later today', '23 12:00'], ['5 minutes', '23 09:05'], ['an hour', '23 10:00'],
    ['after 5 minutes', '23 09:05'], ['5 minutes from now', '23 09:05'], ['in five minutes', '23 09:05'], ['in a few minutes', '23 09:03'],
    ['in half an hour', '23 09:30'], ['in 1.5 hours', '23 10:30'], ['in 1 hour and 30 minutes', '23 10:30'], ['in a couple of hours', '23 11:00'],
    ['in a week', '30 09:00'], ['in 2 weeks', '06 09:00'], ['next week', '28 08:00'], ['next Monday', '28 08:00'],
    ['next Wednesday', '30 08:00'], ['next Sunday', '03 08:00'], ['this weekend', '26 08:00'], ['the weekend', '26 08:00'],
    ['next month', '01 08:00'], ['January 5th', '05 08:00'], ['1/5', '05 08:00'], ['the 5th', '05 08:00'],
    ['tonight at 9pm', '23 21:00'], ['next Friday at 9am', '01 09:00'],
  ]
  for (const [deadline, at] of deadlines)
    for (const [typed, want] of [
      [`until PR 371 is merged or ${deadline}`, 'merged #371 self'],
      [`235 until NAS finishes or ${deadline}: check it tomorrow`, 'finishes nas a"check it tomorrow"'],
      [`wait for input until the PR has news, or ${deadline}`, 'news own self"wait for input"'],
    ] as const)
      expect(`${typed} -> ${told(read(typed))}`).toBe(`${typed} -> ${Number(at.slice(0, 2))}${at.slice(2)} ${want}`)
})
cases('an everyday time around a thing to wait for', [
  ['until PR 371 is merged or after lunch at 8am', 'refused: "after lunch at 8am" means Wednesday, December 23 at 8:00 AM, and that has already gone. Type a time that is still ahead.'],
  ['until PR 371 is merged: tonight', '23 20:00 self"until PR 371 is merged"'],
  ['until tonight: check until PR 371 is merged', '23 20:00 self"check until PR 371 is merged"'],
  ['tonight: until PR 371 is merged or on tomorrow', '23 20:00 self"until PR 371 is merged or on tomorrow"'],
  ['235 in Later tonight: run it tomorrow', '23 20:00 a"run it tomorrow" in Later'],
  ['review in soon tonight: run it tomorrow', '23 20:00 b"run it tomorrow" in Soon'],
  ['tonight until PR 371 is merged', "refused: It can wait for one thing, so `tonight` can't be in front of `until PR 371 is merged`. A deadline goes after it, such as `or Friday`. If it's a note, put it after a colon: `/snooze until PR 371 is merged: tonight`"],
])
cases('the section Later in front of a time that starts with "today" or "tonight"', [
  ['235 in Later today at 3pm', '23 15:00 a in Later'],
  ['235 in Later tonight', '23 20:00 a in Later'],
  ['235 in Later today', 'refused: "today" has already gone. Type a time that is still ahead.'],
  ['wait for input in Later today', 'refused: "today" has already gone. Type a time that is still ahead.'],
  ['235 in later, today', 'refused: "today" has already gone. Type a time that is still ahead.'],
  ['235 and NAS in later today', 'refused: "today" has already gone. Type a time that is still ahead.'],
  ['235 in later today at 3pm', '23 15:00 a in Later'],
  ['check in later today', '23 12:00 self"check in"'],
])
