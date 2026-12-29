import { expect, test } from 'claude-code/testing'

import { type Reading, type Request, type Session, readRequest } from './request'

const NOW = new Date(2026, 11, 23, 9, 0).getTime() // a Wednesday, 9:00
const session = (id: string, title: string, folder = 'work', more: Partial<Session> = {}): Session => ({ id, title, folder, ...more })
const SELF = session('self', 'Write the snooze command')
const SESSIONS = [
  SELF,
  session('a', 'Task 235: the nightly import'),
  session('b', 'Task 214 review'),
  session('c', 'Task 2350 cleanup'),
  session('d', 'auth'),
  session('e', 'billing'),
  session('f', 'auth billing integration'),
  session('g', 'fix: login page'),
  session('h', 'Sales and marketing v1'),
  session('i', 'Sales and marketing v2'),
  session('j', 'Garden plans', 'greenhouse'),
  session('k', 'Weekly notes', 'desk'),
  session('l', 'Weekly notes', 'shelf'),
  session('n', 'Child of another', 'work', { nested: true }),
  session('r', 'Nightly report', 'work', { scheduled: true }),
]
const SECTIONS = ['House', 'Later', 'Later this week', 'Health and money'].map(name => ({ id: `s-${name}`, name }))

const read = (text: string, more: Partial<Request> = {}) =>
  readRequest({ text, now: NOW, self: SELF, sessions: SESSIONS, sections: SECTIONS, ...more })

/** One line for a reading: `24 08:00 a>House"note"`, with `!id` for one left out. */
const told = (r: Reading) => {
  if (r.kind === 'refusal') return `refused: ${r.text}`
  if (r.kind === 'question') return `asks ${r.key} of ${r.choices.map(c => c.id).join(' ')}`
  const parts = r.kind === 'ready' ? r.actions.map(a => `${a.session.id}${a.move ? `>${a.move.name}` : ''}${a.note ? `"${a.note}"` : ''}`) : []
  const at = r.kind === 'ready' ? new Date(r.at) : undefined
  const when = at ? [`${at.getDate()} ${String(at.getHours()).padStart(2, '0')}:${String(at.getMinutes()).padStart(2, '0')}`] : ['nothing']
  return [...when, ...parts, ...r.stuck.map(s => `!${s.session.id}`)].join(' ')
}
const cases = (name: string, rows: [string, string][]) =>
  test(name, () => {
    for (const [typed, want] of rows) expect(`${typed} -> ${told(read(typed))}`).toBe(`${typed} -> ${want}`)
  })

cases('the sessions', [
  ['overnight', '24 08:00 self'],
  ['235 and 214 until 8am: check the overnight run', '24 08:00 a"check the overnight run" b"check the overnight run"'],
  ['235, 214, and billing overnight', '24 08:00 a b e'],
  ['235, 235 overnight', '24 08:00 a'],
  [', overnight', '24 08:00 self'],
  ['235,overnight', '24 08:00 a'],
  ['"" overnight', '24 08:00 self'],
  ['Auth overnight', '24 08:00 d'],
  ['auth, billing overnight', '24 08:00 d e'],
  ['auth and billing overnight', '24 08:00 d e'],
  ['auth and and billing overnight', '24 08:00 d e'],
  ['auth billing integration overnight', '24 08:00 f'],
  ['"auth billing" overnight', '24 08:00 f'],
  ['sales and marketing v1 overnight', '24 08:00 h'],
  ['"sales and marketing v1" and 214 overnight', '24 08:00 h b'],
  ['"nightly import" overnight', '24 08:00 a'],
  ['235 and nightly report overnight: check it', '24 08:00 a"check it" r"check it"'],
  ['greenhouse overnight:  check it', '24 08:00 j"check it"'],
  ['235 and greenhouse overnight', '24 08:00 a j'],
  ['"Garden plans" and billing overnight', '24 08:00 j e'],
  ['billing and "Garden plans" overnight', '24 08:00 e j'],
  ['“Garden plans” overnight', '24 08:00 j'],
])
cases('words that name no session are a note for this one', [
  ['wait for input until 8am', '24 08:00 self"wait for input"'],
  ['wait for input, until 8am', '24 08:00 self"wait for input"'],
  ['wait for input in 10 minutes', '23 09:10 self"wait for input"'],
  ['water the garden shed, and wait overnight', '24 08:00 self"water the garden shed, and wait"'],
  ['look again: is it done overnight', '24 08:00 self"look again: is it done"'],
  ['move to House Friday', '25 08:00 self>House'],
  ['wait for input, and move to House Friday', '25 08:00 self>House"wait for input"'],
  ['move to Hose Friday', 'asks section:Hose of s-House s-Later s-Later this week s-Health and money note-only'],
])
cases('half a time is refused, never set or kept as a note', [
  ...[
    'the day after | tomorrow', 'until 9 | in the morning', 'tomorrow at 6 | in the morning', '25 December | 8am',
    'a week from | Friday', 'Friday or | Monday', 'by | 8am', 'until about | 8am',
    'check it tomorrow morning | at 9:30', 'until 9 | tomorrow', 'Dec 25, 2026 | at 8am',
    'every | Friday', 'Friday, | Monday', 'in 3 days | at 9am',
    'in 2 weeks | on Friday', '235 in 2 days | at 9am', '8.30am | tomorrow', "3 o'clock | tomorrow", 'midday | Friday', 'Fri. | 8am', 'Weds | 8am',
    'Dec. 25 | 8am', 'until the 25 | at 8am', 'on 26 | at 8am', 'end of day | tomorrow', 'EOD | Friday', 'every day | at 9am', 'first thing | tomorrow',
    'early | tomorrow', 'in a couple of days | at 9am', 'end of the week | at 9am', 'in 2 hours or | in 3 hours',
  ].map((typed): [string, string] => {
    const [words, time] = typed.split(' | ') as [string, string]
    const said = words.replace(/,$/, '')
    return [
      `${words} ${time}`,
      `refused: Is \`${said}\` part of the time? Type a time such as Friday 8am, Dec 25 8am or in 3 hours. If it's a note, put it after the time: \`/snooze ${time}: ${said}\``,
    ]
  }),
])
cases('a day in everyday words is a whole time, with or without an hour after it', [
  ['until Jan 2nd at 9am', '2 09:00 self'],
  ['until 12/31 at 9am', '31 09:00 self'],
  ['next Friday', '1 08:00 self'],
  ['235 next Friday', '1 08:00 a'],
  ['next Friday: check it', '1 08:00 self"check it"'],
  ['tonight at 9pm', '23 21:00 self'],
  ['check it tonight at 9pm', '23 21:00 self"check it"'],
  ['the 25th at 8am', '25 08:00 self'],
  ['this weekend at 9am', '26 09:00 self'],
  ['next week at 9am', '28 09:00 self'],
  ['later today at 3pm', '23 15:00 self'],
  ['check it tomorrow evening at 6:30', '24 18:30 self"check it"'],
  ['tomorrow afternoon at 9:30', 'refused: Is `tomorrow afternoon` part of the time? Type a time such as Friday 8am, Dec 25 8am or in 3 hours. If it\'s a note, put it after the time: `/snooze at 9:30: tomorrow afternoon`'],
])

test('no usual way to say a time is set as half of itself', () => {
  const first = [
    'the day after', 'the week of', 'two days after', 'a week from', 'not before', 'sometime', 'end of', 'the start of', 'just after', 'right before', 'by',
    'the following', 'the first', 'later on', 'maybe', 'no later than', 'any time after', 'closer to', 'as of', 'starting', 'early', 'late', 'after lunch',
    'after work', 'lunchtime', 'dinner time', '10 days', 'ten days', 'a fortnight', 'in 3 days', 'in three days', 'next week', 'in a week', 'three', 'until three', '3.30',
    '3 days from now', 'a week from now', 'in 3d', 'tmrw', 'Friday 9',
    '9h', 'EOD', 'COB', 'midnight', 'the evening of', 'tonight or', 'Monday through', 'weekdays', 'daily', 'every other', 'Christmas', "New Year's",
  ]
  // These are days in everyday words with an hour after them.
  const isWhole = /^(?:(?:next week|in a week) (?:at 9:30|noon|in the morning)|after lunch noon)$/
  for (const words of first)
    for (const time of ['tomorrow', 'Friday', 'on Friday', 'at 9:30', 'until 8am', 'noon', 'in the morning', 'overnight', 'Dec 26'])
      expect(`${words} ${time} -> ${read(`${words} ${time}`).kind}`).toBe(`${words} ${time} -> ${isWhole.test(`${words} ${time}`) ? 'ready' : 'refusal'}`)
})
test('a bare short number may be an hour, so it asks', () => {
  const sessions = [SELF, session('v', 'Set up v2.3.0')]
  expect(told(read('3 tomorrow', { sessions }))).toBe('asks session:3 of v note-only')
  expect(told(read('#3 tomorrow', { sessions }))).toBe('24 08:00 v')
})

test('an everyday note is kept whole, whatever the time', () => {
  const notes = [
    'wait for input', 'remind me', 'look at this', "see what's next", 'check in', "see what's going on", 'check the night run', 'wait for step 9',
    'do the second one', 'finish step two', 'wait for task 214 to finish', 'check the "build" log', 'plan the week', 'ask about the 2 failures', 'fix it, then test it', 'wait for PR 253',
  ]
  const times: [string, string][] = [
    ['overnight', '24 08:00'], ['until 8am', '24 08:00'], ['in 10 minutes', '23 09:10'], ['for 2 hours', '23 11:00'], ['tomorrow', '24 08:00'],
    ['tomorrow at 9:30', '24 09:30'], ['on Friday', '25 08:00'], ['in the morning', '24 08:00'], ['until Friday 5pm', '25 17:00'],
  ]
  // A time given as `in 2 hours` is whole, so a note before it can end in a day.
  for (const note of ['call them at 5pm', 'prepare the demo for Friday', 'check the run from last night', 'write the plan for tomorrow', 'see what happened then'])
    expect(told(read(`${note} in 3 hours`))).toBe(`23 12:00 self"${note}"`)
  for (const note of notes) for (const [time, at] of times) expect(`${note} ${time} -> ${told(read(`${note} ${time}`))}`).toBe(`${note} ${time} -> ${at} self"${note}"`)
})
cases('joining words and marks left over are not a note', [
  ['and overnight', '24 08:00 self'],
  ['check it: overnight', '24 08:00 self"check it"'],
  ['check it, and overnight', '24 08:00 self"check it"'],
  ['check it now and then overnight', '24 08:00 self"check it now and then"'],
  ['235 on tomorrow at 9:30', '24 09:30 a'],
  ['on tomorrow: check it', '24 08:00 self"check it"'],
])
test('words that read like sessions ask, even when none fits as typed', () => {
  for (const typed of ['235 & 214', '235 214', '#235 #214', '235; 214', '235 or 214', '235/214', '235 please', 'the auth session', '#9 please', '235: check it', 'Task 235: check it'])
    expect(told(read(`${typed} in 2 hours`))).toContain(`asks session:${typed} of `)
  // A number no session has is just part of a note.
  expect(told(read('20 tests failed in 2 hours'))).toBe('23 11:00 self"20 tests failed"')
})
cases('this session can be named', [
  ['this  session overnight', '24 08:00 self'],
  ['this conversation overnight', '24 08:00 self'],
  ['this session in 3 hours', '23 12:00 self'],
  ['this overnight: check it', '24 08:00 self"check it"'],
  ['me in 3 hours', '23 12:00 self'],
  ['The current session overnight: check it', '24 08:00 self"check it"'],
  ['here and 235 overnight', '24 08:00 self a'],
])
cases('a name that fits several asks, and sets nothing', [
  ['task overnight', 'asks session:task of a b c note-only'],
  ['Sales and marketing overnight', 'asks session:Sales and marketing of h i note-only'],
  ['"Sales and marketing" overnight', 'asks session:Sales and marketing of h i note-only'],
  ['weekly notes overnight', 'asks session:weekly notes of k l note-only'],
  ['weekly notes overnight: check it', 'asks session:weekly notes of k l'],
])
cases('part of a title may be a note, so it asks', [
  ['nightly import overnight', 'asks session:nightly import of a note-only'],
  ['login page in 2 hours', 'asks session:login page of g note-only'],
  ['review overnight', 'asks session:review of b note-only'],
  ['greenhouse overnight', 'asks session:greenhouse of j note-only'],
  ['review and cleanup overnight', 'asks session:review of b note-only'],
  ['review overnight: check it', '24 08:00 b"check it"'],
])
cases('a name that was clearly given asks when it fits none', [
  // Beside one that fits, before a note, in quotes, or a number.
  ['235 and garden shed overnight', 'asks session:garden shed of j self a b c d e f g h i k l n r note-only'],
  ['garden shed overnight: check it', 'asks session:garden shed of j self a b c d e f g h i k l n r'],
  ['"garden shed" overnight', 'asks session:garden shed of j self a b c d e f g h i k l n r note-only'],
  ['task 253 overnight', 'asks session:task 253 of a b c self d e f g h i j k l n r note-only'],
  ['task  253 overnight', 'asks session:task  253 of a b c self d e f g h i j k l n r note-only'],
  ['#253 overnight', 'asks session:#253 of self a b c d e f g h i j k l n r note-only'],
])
cases('where the action starts', [
  ['at 8:30pm: check it', '23 20:30 self"check it"'],
  ['until 20:30', '23 20:30 self'],
  ['235 20:30: see 9:15 log: all of it', '23 20:30 a"see 9:15 log: all of it"'],
  ['fix: login page tomorrow 8am: look again', '24 08:00 g"look again"'],
  ['"fix: login page" overnight', '24 08:00 g'],
  ['235 overnight:', '24 08:00 a'],
  ['235 overnight: ask about 8am: is it right', '24 08:00 a"ask about 8am: is it right"'],
])
cases('a move, a note, or both', [
  ['235 until Monday 9am: move to House', '28 09:00 a>House'],
  ['235 overnight: Move to house', '24 08:00 a>House'],
  ['235 overnight: move to Later this week', '24 08:00 a>Later this week'],
  ['235 overnight: move to Health and money and check it', '24 08:00 a>Health and money"check it"'],
  ['235 overnight: move to Later, and check it', '24 08:00 a>Later"check it"'],
  ['235 overnight: move to Later; then check it, and tell me', '24 08:00 a>Later"check it, and tell me"'],
  ['235 overnight: move to Later and android builds', '24 08:00 a>Later"android builds"'],
  ['235 overnight: check it, and move to House', '24 08:00 a>House"check it"'],
  ['235 overnight: check it and then move to House', '24 08:00 a>House"check it"'],
  ['235 overnight: check it, move to\tHouse', '24 08:00 a>House"check it"'],
  ['235 overnight   : check it,and   move to House', '24 08:00 a>House"check it"'],
  ['235 overnight: check it, and move to House\ntomorrow', '24 08:00 a"check it, and move to House\ntomorrow"'],
  ['235 overnight: check it\nmove to House', '24 08:00 a>House"check it"'],
  ['235 overnight: move to Later, and/or check it', '24 08:00 a>Later"and/or check it"'],
  ['235 overnight: move to , check it', '24 08:00 a"move to , check it"'],
  ['235 overnight: find what made it move to House', '24 08:00 a"find what made it move to House"'],
])
cases('a joining word that is part of a longer one stays in the note', [
  ['235 overnight: check if-then, move to House', '24 08:00 a>House"check if-then"'],
  ['235 overnight: check either/or/and, move to House', '24 08:00 a>House"check either/or/and"'],
])
cases('a section that is not there asks, and sets nothing', [
  ['235 overnight: move to Hose', 'asks section:Hose of s-House s-Later s-Later this week s-Health and money note-only'],
  ['235 overnight: move to Hose then check it', 'asks section:Hose of s-House s-Later s-Later this week s-Health and money note-only'],
  ['235 overnight: check it, and move to Hose', 'asks section:Hose of s-House s-Later s-Later this week s-Health and money note-only'],
])
cases('a session the app will not move or mark', [
  ['child, 235 overnight: move to House', '24 08:00 a>House !n'],
  ['child, 235 overnight: move to House, check it', '24 08:00 n"check it" a>House"check it" !n'],
  ['child overnight: move to House', 'nothing !n'],
  // It asks even so: `move to Hose` may be the start of a note.
  ['child overnight: move to Hose', 'asks section:Hose of s-House s-Later s-Later this week s-Health and money note-only'],
  ['child of another overnight', '24 08:00 n'],
  ['nightly report overnight', 'nothing !r'],
  ['report overnight: move to House', 'nothing !r'],
  ['report overnight: move to House, check it', '24 08:00 r"check it" !r'],
  ['report overnight: check it', '24 08:00 r"check it"'],
])

test('what is left out says why', () => {
  const why = (text: string) => {
    const r = read(text)
    return 'stuck' in r ? r.stuck.map(s => s.why) : []
  }
  expect(why('child overnight: move to House')).toEqual(["it's nested under another session, and the app won't move those"])
  expect(why('report overnight: move to House')).toEqual(["a schedule started it, and the app won't move those"])
  expect(why('nightly report overnight')).toEqual(["a schedule started it, and the app won't mark those unread"])
})

test('an answer is used when it is read again', () => {
  const told2 = (text: string, picks: Record<string, string>) => told(read(text, { picks }))
  expect(told2('task and 214 overnight', { 'session:task': 'c' })).toBe('24 08:00 c b')
  // Typed words instead of a choice, and typed words that still fit several.
  expect(told2('task overnight', { 'session:task': '2350' })).toBe('24 08:00 c')
  expect(told2('task overnight', { 'session:task': 'notes' })).toBe('asks session:task of k l note-only')
  expect(told2('task overnight', { 'session:task': '' })).toBe('asks session:task of a b c note-only')
  expect(told2('task overnight', { 'session:task': 'this session' })).toBe('24 08:00 self')
  expect(told2('review and cleanup overnight', { 'session:review': 'b' })).toBe('24 08:00 b c')
  expect(told2('review and cleanup overnight', { 'session:review': 'note-only' })).toBe('24 08:00 self"review and cleanup"')
  expect(told2('move to Hose Friday', { 'section:Hose': 'note-only' })).toBe('25 08:00 self"move to Hose"')
  // It's called a note, so nothing moves.
  expect(told2('235, move to House Friday', { 'session:move to House': 'note-only' })).toBe('25 08:00 self"235, move to House"')
  expect(told2('235 and garden shed overnight', { 'session:garden shed': 'note-only' })).toBe('24 08:00 self"235 and garden shed"')
  const hose = '235 overnight: move to Hose then check it'
  expect(told2(hose, { 'section:Hose': 's-House' })).toBe('24 08:00 a>House"check it"')
  expect(told2(hose, { 'section:Hose': 'later' })).toBe('24 08:00 a>Later"check it"')
  expect(told2(hose, { 'section:Hose': 'note-only' })).toBe('24 08:00 a"move to Hose then check it"')
})

test('an answer that fits nothing is refused, not asked about again', () => {
  expect(told(read('task overnight', { picks: { 'session:task': 'zebra' } }))).toBe('refused: No session matches `zebra`.')
  expect(told(read('overnight: move to Hose', { picks: { 'section:Hose': 'Hsose' } }))).toBe(
    'refused: The sidebar has no section called `Hsose`.',
  )
})

test('a session named twice is snoozed once', () => {
  // The app hands over this session apart from the list, as an equal copy.
  expect(told(read('here and "Write the snooze command" overnight: check it', { self: { ...SELF } }))).toBe('24 08:00 self"check it"')
})

test('a question says what was typed and tells two alike apart', () => {
  const several = read('weekly notes overnight')
  const none = read('zebra overnight: check it')
  const one = read('greenhouse overnight')
  expect(one.kind === 'question' && one.question).toBe('One session matches "greenhouse". Do you mean that one?')
  const section = read('overnight: move to Hose')
  if (several.kind !== 'question' || none.kind !== 'question' || section.kind !== 'question') throw new Error('expected questions')
  expect(several.question).toBe('2 sessions match "weekly notes". Which one do you mean?')
  expect(several.choices.map(c => c.label)).toEqual(['Weekly notes (desk)', 'Weekly notes (shelf)', "None, it's a note for this session"])
  const empty = read('overnight: move to House', { sections: [] })
  expect(empty.kind === 'question' && empty.question).toBe('The sidebar has no section called "House". Which one do you mean?')
  expect(none.question).toBe('No session matches "zebra". Which one do you mean?')
  expect(section.question).toBe(
    'The sidebar has no section called "Hose". It has House, Later, Later this week, Health and money. Which one do you mean?',
  )
})

test('a refusal says what to type', () => {
  expect(told(read('today at 8am'))).toBe('refused: "today at 8am" has already gone. Type a time that is still ahead.')
  expect(told(read('235 today 8am: check it tomorrow'))).toContain('"today 8am" has already gone')
  expect(told(read('235 until 8: check it tomorrow'))).toBe(
    'refused: Is that 8 in the morning or the evening? Type it as 8am or 8pm.',
  )
  expect(told(read('235 till 8'))).toContain('8am or 8pm')
  expect(told(read('235 at 8'))).toContain('8am or 8pm')
  expect(told(read('235,until 08: check it'))).toContain('8am or 8pm')
  for (const typed of ['', '235', '235: check it', 'until 45']) expect(told(read(typed))).toContain('For example: /snooze')
})

test('a long note is read quickly', () => {
  const started = Date.now()
  expect(read(`235: ${'one: two three '.repeat(2000)}`).kind).toBe('refusal')
  expect(read(`235 overnight: ${'one, and two    then '.repeat(2000)}${' '.repeat(2000)}end`).kind).toBe('ready')
  expect(read(`235 overnight: x ${'and '.repeat(20000)}end`).kind).toBe('ready')
  expect(read(`235 overnight: move to House${' '.repeat(2000)}end`).kind).toBe('question')
  expect(read(`${'one, and two    then '.repeat(500)}${' '.repeat(2000)}end overnight`).kind).toBe('ready')
  expect(Date.now() - started).toBeLessThan(2000)
})
/** Everyday times, and when they are from `NOW`. */
const EVERYDAY: [string, string][] = [
  ['this afternoon', '23 15:00'], ['tomorrow afternoon', '24 15:00'], ['this evening', '23 18:00'], ['tomorrow evening', '24 18:00'],
  ['tonight', '23 20:00'], ['tomorrow night', '24 20:00'], ['end of day', '23 17:00'], ['after lunch', '23 13:00'],
  ['midnight', '24 00:00'], ['later today', '23 12:00'], ['5 minutes', '23 09:05'], ['an hour', '23 10:00'],
  ['after 5 minutes', '23 09:05'], ['5 minutes from now', '23 09:05'], ['in five minutes', '23 09:05'], ['in a few minutes', '23 09:03'],
  ['in half an hour', '23 09:30'], ['in 1.5 hours', '23 10:30'], ['in 1 hour and 30 minutes', '23 10:30'], ['in a couple of hours', '23 11:00'],
  ['in a week', '30 09:00'], ['in 2 weeks', '06 09:00'], ['next week', '28 08:00'], ['next Monday', '28 08:00'],
  ['next Wednesday', '30 08:00'], ['next Sunday', '03 08:00'], ['this weekend', '26 08:00'], ['the weekend', '26 08:00'],
  ['next month', '01 08:00'], ['January 5th', '05 08:00'], ['1/5', '05 08:00'], ['the 5th', '05 08:00'],
  ['tonight at 9pm', '23 21:00'], ['next Friday at 9am', '01 09:00'], ['on the 5th at noon', '05 12:00'], ['until tonight', '23 20:00'],
]
test('an everyday time by itself, with sessions, and with a note on either side', () => {
  for (const [time, at] of EVERYDAY)
    for (const [typed, want] of [
      [time, 'self'],
      [`235 ${time}`, 'a'],
      [`"Garden plans", 214 and 235 ${time}`, 'j b a'],
      [`${time}: check it`, 'self"check it"'],
      [`235 ${time}: check it tomorrow`, 'a"check it tomorrow"'],
      // The time in front of the colon wins, as in `overnight: run it tomorrow`.
      [`${time}: run it tomorrow`, 'self"run it tomorrow"'],
      [`until ${time.replace(/^(?:on|until) /, '')}: get ready for Friday 5pm`, 'self"get ready for Friday 5pm"'],
      [`garden, 214 ${time}: run it in 2 hours`, 'j"run it in 2 hours" b"run it in 2 hours"'],
      [`wait for input ${time}`, 'self"wait for input"'],
      [`check the "build" log, ${time}`, 'self"check the "build" log"'],
    ] as const)
      expect(`${typed} -> ${told(read(typed))}`).toBe(`${typed} -> ${Number(at.slice(0, 2))}${at.slice(2)} ${want}`)
})
cases('words that belong to an everyday time or to the note', [
  ...([['tonight', '23 20:00'], ['this evening', '23 18:00'], ['later today', '23 12:00'], ['after lunch', '23 13:00'], ['end of day', '23 17:00'], ['next week', '28 08:00'],
    ['5 minutes', '23 09:05'], ['an hour', '23 10:00'], ['midnight', '24 00:00']] as const).map(
    ([time, at]): [string, string] => [`see what's going on ${time}`, `${at} self"see what's going on"`],
  ),
  ['look at this next week', '28 08:00 self"look at this"'],
  ['run it once tonight', '23 20:00 self"run it once"'],
  ['run it once end of day', '23 17:00 self"run it once"'],
  ['run it once next week', '28 08:00 self"run it once"'],
  ['run it once after 5 minutes', '23 09:05 self"run it once"'],
  ['run it once in 2 weeks', '6 09:00 self"run it once"'],
  ['fix issue 42 in 2 weeks', '6 09:00 self"fix issue 42"'],
  ['fix issue 42 after 5 minutes', '23 09:05 self"fix issue 42"'],
  ['fix issue 42 an hour', '23 10:00 self"fix issue 42"'],
  ['fix issue 42 5 minutes', '23 09:05 self"fix issue 42"'],
  ['fix issue 42, 5 minutes', '23 09:05 self"fix issue 42"'],
  ['235,5 minutes', '23 09:05 a'],
  ['wait,5 minutes', '23 09:05 self"wait"'],
  ['watch the flypast tonight', '23 20:00 self"watch the flypast"'],
  // Set by v10.5.0, so read the same.
  ['past the morning', '24 08:00 self"past"'],
  ['past tomorrow at 9am', '24 09:00 self"past"'],
  ['do this in a week', '30 09:00 self"do this"'],
  ['do this an hour', '23 10:00 self"do this"'],
  ['call them on Friday in half an hour', '23 09:30 self"call them on Friday"'],
  ['check in later today', '23 12:00 self"check in"'],
  // As in v10.5.0: a comma or more spaces around the `in` change nothing.
  ['about until, in 10 minutes', '23 09:10 self"about"'],
  ['only at , in 10 minutes', '23 09:10 self"only"'],
  ['twice in, 10 minutes', '23 09:10 self"twice"'],
  ['going on , in 10 minutes', '23 09:10 self"going"'],
  ['just until  in 10 minutes', '23 09:10 self"just"'],
  ['early in  the morning', 'refused: Is `early` part of the time? Type a time such as Friday 8am, Dec 25 8am or in 3 hours. If it\'s a note, put it after the time: `/snooze in the morning: early`'],
])
cases('half an everyday time is refused too', [
  ...[
    'the day after | tonight', 'a week from | next Friday', 'Friday or | tonight', 'after | the weekend', 'early | next week', 'mid | next week', 'end | next month',
    'later | tonight', 'Friday | in 2 weeks', 'about | an hour', 'over | an hour', 'over | 5 minutes from now', 'twice | an hour', 'every | 5 minutes', 'the next | 2 hours', 'in 1, | 5 hours', 'wait 1, | 5 hours', 'in 2 | 3 hours',
    'past | the weekend', 'past | next week', 'past | this evening', 'past | tonight', 'past | tomorrow night', 'past | end of day', 'past | the 5th at noon', 'past | after lunch', 'past | later today', 'past | until the weekend',
    '2 – | 3 hours', 'an hour or | 2 hours', 'in about | five minutes', 'half past | midnight', 'tomorrow | midnight', 'next week or | in half an hour',
  ].map((typed): [string, string] => {
    const [words, time] = typed.split(' | ') as [string, string]
    const said = words.replace(/,$/, '')
    return [
      `${words} ${time}`.replace('1, 5', '1,5'),
      `refused: Is \`${said}\` part of the time? Type a time such as Friday 8am, Dec 25 8am or in 3 hours. If it's a note, put it after the time: \`/snooze ${time}: ${said}\``,
    ]
  }),
])
cases('an everyday time that has gone, with the hour it tried', [
  ['after lunch at 8am', 'refused: "after lunch at 8am" means Wednesday, December 23 at 8:00 AM, and that has already gone. Type a time that is still ahead.'],
  ['235 the 23rd: check it', 'refused: "the 23rd" means Wednesday, December 23 at 8:00 AM, and that has already gone. Type a time that is still ahead.'],
])
test('later today is not tomorrow', () => {
  expect(told(read('later today', { now: new Date(2026, 11, 23, 22).getTime() }))).toBe(
    `refused: "later today" means Thursday, December 24 at 1:00 AM, and that isn't today any more. Type a time that is still ahead.`,
  )
})
cases('a line that already had a time keeps it, with any everyday time in its note', [
  ['check what broke tonight: look at the log Friday', '25 08:00 self"check what broke tonight: look at the log"'],
  // With no colon, nothing is in front of one.
  ['next , week, in the morning', '24 08:00 self"next , week"'],
  ['the next week: plan it tomorrow', '24 08:00 self"the next week: plan it"'],
  ['ask them and garden tonight: look at the log Friday', '25 08:00 self"ask them and garden tonight: look at the log"'],
  ['review the next hour in 2 hours', '23 11:00 self"review the next hour"'],
  ["write tonight's plan until 8pm", `23 20:00 self"write tonight's plan"`],
  ['ask what broke after 5 minutes: look at the log Friday', '25 08:00 self"ask what broke after 5 minutes: look at the log"'],
  ['plan next week for the team tomorrow', '24 08:00 self"plan next week for the team"'],
  ['give it an hour to finish until 8pm', '23 20:00 self"give it an hour to finish"'],
])
cases('an everyday time in front of a colon wins over a time in the note', [
  ['tonight: get ready for Friday', '23 20:00 self"get ready for Friday"'],
  ['fix: login page tonight: run it tomorrow', '23 20:00 g"run it tomorrow"'],
  ['this session, tonight : run it tomorrow', '23 20:00 self"run it tomorrow"'],
  ['notes tonight: run it tomorrow', 'asks session:notes of k l'],
  ['after lunch at 8am: run it tomorrow', 'refused: "after lunch at 8am" means Wednesday, December 23 at 8:00 AM, and that has already gone. Type a time that is still ahead.'],
  ['tonight:', '23 20:00 self'],
])
test("a time inside a session's title is part of the title", () => {
  const sessions = [SELF, ...['Tonight: deploy', 'Release tonight', 'After lunch', 'Release', 'Plan Friday', 'Check the build', 'What broke'].map((title, i) => session(`t${i}`, title))]
  for (const [typed, want] of [
    ['Tonight: deploy tomorrow', '24 08:00 t0'],
    ['Release and tonight: deploy tomorrow', '24 08:00 t3 t0'],
    ['Release, tonight: deploy tomorrow', '24 08:00 t3 t0'],
    ['Release tonight: run it tomorrow', '24 08:00 self"Release tonight: run it"'],
    ['Release tonight : run it tomorrow', '24 08:00 self"Release tonight : run it"'],
    ['After lunch: run it tomorrow', '24 08:00 self"After lunch: run it"'],
    ['Plan Friday this evening: run it tomorrow', '23 18:00 t4"run it tomorrow"'],
    ['Tonight: run it tomorrow', '23 20:00 self"run it tomorrow"'],
    ['Release this evening: run it tomorrow', '23 18:00 t3"run it tomorrow"'],
    // Words from two titles are neither session.
    ['check what broke tonight: look at the log Friday', '25 08:00 self"check what broke tonight: look at the log"'],
    ['tonight: run Tonight: deploy tomorrow', '23 20:00 self"run Tonight: deploy tomorrow"'],
  ] as const)
    expect(`${typed} -> ${told(read(typed, { sessions }))}`).toBe(`${typed} -> ${want}`)
})
// The two may be one time, so it's refused, as in v10.5.0. The reply says how to type it.
cases('an everyday time right in front of another is not taken for a note', [
  [
    'plan the next week tomorrow',
    "refused: Is `plan the next week` part of the time? Type a time such as Friday 8am, Dec 25 8am or in 3 hours. If it's a note, put it after the time: `/snooze tomorrow: plan the next week`",
  ],
  [
    'give it an hour until 8pm',
    "refused: Is `give it an hour` part of the time? Type a time such as Friday 8am, Dec 25 8am or in 3 hours. If it's a note, put it after the time: `/snooze until 8pm: give it an hour`",
  ],
  ['tomorrow: plan the next week', '24 08:00 self"plan the next week"'],
])
