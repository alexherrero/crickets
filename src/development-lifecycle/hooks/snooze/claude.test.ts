// `/snooze` with Claude reading the line. Its answers are fixed here: how well it
// reads is checked with the real model, by scripts/try_snooze_lines.py.
import type { McpToolResult, On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import { type Answer, readAnswer } from './answer'
import { throughClaude } from './claude'
import type { Request, Session } from './request'

const NOW = new Date(2026, 11, 23, 21, 0).getTime() // a Wednesday, 9 in the evening
const HOUR = 3_600_000
const at = (day: number, hour: number, month = 11) => new Date(month < 11 ? 2027 : 2026, month, day, hour).getTime()

type Row = { sessionId: string; title: string; in?: string | null } & Record<string, unknown>
const SESSIONS: Row[] = [
  { sessionId: 'me', title: 'Write the plan', in: 'Now' },
  { sessionId: 'a', title: 'Task 235', in: null, cwd: '/code/private-folder' },
  { sessionId: 'nas', title: 'NAS', in: null },
  { sessionId: 'p1', title: 'Plex', in: null, cwd: '/code/homelab' },
  { sessionId: 'p2', title: 'Plex', in: null, cwd: '/code/tools' },
  { sessionId: 'h', title: 'Paint the hall', in: 'House' },
  { sessionId: 'n', title: 'Helper', in: 'Now', nestedUnder: 'a' },
  { sessionId: 'pin', title: 'Shopping list', in: null, pinned: true },
]
const nth = (sessionId: string) => SESSIONS.findIndex(s => s.sessionId === sessionId) + 1

const UNDERSTOOD: Answer = {
  sessions: [1], after_minutes: null, date: null, time: null, wait_for: null, pull_request: null, wait_session: null,
  put_in: null, move_to: null, note: '', fits: [], unclear: null,
}
/** What Claude answers, for what's given here. */
const says = (answer: Partial<Answer>) => JSON.stringify({ ...UNDERSTOOD, ...answer })
const TOMORROW = { date: '2026-12-24', time: '08:00' }

/** Stands in for the app, for Claude, which gives `answers` in order, and for you, who gives `replies` to questions. */
function app(on: On, { answers = [] as unknown[], replies = [] as (string | undefined)[], thinksFor = 0, refuse = {} as Record<string, string>, names = ['House', 'Now', 'Soon', 'Later', 'Whenever'] } = {}) {
  const did: string[] = []
  const tasks: { title: string; prompt: string; fireAt: string; taskId: string }[] = []
  const sent: { model: string; prompt: string; system?: string }[] = []
  /** The status line, each time it changed. */
  const shown: (string | undefined)[] = []
  const asked: { question: string; labels: string[]; done: number }[] = []
  const clock = mock.clock(on, { now: NOW })
  mock.store(on)
  on('model.complete', (_, { model, prompt, system }) => {
    sent.push({ model, prompt, system })
    const answer = answers.shift()
    if (answer instanceof Error) throw answer
    if (answer === undefined) return { deny: 'No model here.' }
    return { value: typeof answer === 'string' ? { isAnswered: true, text: answer, model: 'claude-sonnet', usage: {} } : answer } as any
  })
  on('ui.status', (_, e: any) => {
    shown.push(e.text)
    return { value: undefined }
  })
  on('settings.read', () => ({ value: { permissions: { defaultMode: 'auto' } } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.panes', () => ({ value: [] }))
  on('prompt.submit', (_, e) => ({ text: e.text, context: e.context }))
  let self = 'me'
  on('mcp.call', async (_, { tool, args }) => {
    const said = (value: unknown, isError = false): { value: McpToolResult } => ({ value: { content: [{ type: 'text', text: typeof value === 'string' ? value : JSON.stringify(value) }], isError } })
    if (refuse[tool]) return said(refuse[tool], true)
    const which = (args.session_id ?? (args.session_ids as string[] | undefined)?.[0]) as string | undefined
    const row = ({ in: section, ...rest }: Row) => ({ cwd: '/code/agentm', state: 'idle', ...rest, group: section && { name: section } })
    if (tool === 'get_session') return said(row(SESSIONS.find(s => s.sessionId === (which === 'self' ? self : which)) ?? SESSIONS[0]!))
    if (tool === 'list_sessions') return said(SESSIONS.slice(1).map(row))
    if (tool === 'list_sections') return said(names.map(name => ({ id: name, kind: 'manual', name })))
    if (tool === 'list_scheduled_tasks') return said(tasks.map(({ taskId }) => ({ taskId, enabled: true })))
    if (tool === 'create_scheduled_task') tasks.push(args as (typeof tasks)[number])
    if (tool === 'move_sessions') did.push(`${which} to ${args.section_id}`)
    if (tool === 'send_message') did.push(`note to ${which}`)
    return said(tool === 'create_scheduled_task' ? 'This task was saved in Auto mode because this session is in it.' : 'ok')
  })
  on('tool.call', { tool: 'AskUserQuestion' }, async (_, e) => {
    const { question, options } = e.questions[0]!
    asked.push({ question, labels: options.map(o => o.label), done: tasks.length + did.length })
    await clock.advance(thinksFor)
    const reply = replies.shift()
    return reply === undefined ? { deny: 'dismissed' } : { result: { questions: e.questions, answers: reply ? { [question]: reply } : {} } }
  })
  const wakeUp = async ($: any) => {
    self = 'run'
    await $.prompt.submit({ text: tasks.at(-1)!.prompt, origin: { kind: 'scheduled-trigger' }, wait: false })
    self = 'me'
  }
  const due = () => tasks.map(t => new Date(t.fireAt).getTime())
  return { did, tasks, sent, shown, asked, clock, wakeUp, due }
}

const run = async ($: any, args: string) => (await $.command.run({ command: 'snooze', args })).text as string

// Understanding you.

test('your own words: the time, the session and the note are what Claude made of them', async ($, on) => {
  const { did, due, sent, asked } = app(on, { answers: [says({ after_minutes: 1440, note: 'retry the next set of shares' })] })
  const text = await run($, 'here for 24 hours, and when you wake-up retry the next set of shares')
  expect(text).toBe(
    [
      'Snoozed until Thursday, December 24 at 9:00 PM:',
      '- `Write the plan`: went to `Soon`. Then it moves to `Now` and gets your note.',
      '- Your note: `retry the next set of shares`',
      '',
      'The app has to be open and the Mac awake then. If not, it happens as soon as they are.',
    ].join('\n'),
  )
  expect(due()).toEqual([NOW + 24 * HOUR])
  expect([did, sent.length, asked]).toEqual([['me to Soon'], 1, []])
})

test('Claude sees the line, the clock, and the names of sessions and sections, and nothing else', async ($, on) => {
  const { sent } = app(on, { answers: [says(TOMORROW)] })
  await run($, 'til "tomorrow"')
  const [{ model, prompt, system }] = sent as [(typeof sent)[number]]
  const calendar = prompt.split('\n').slice(2, 17)
  expect(model).toBe('sonnet')
  expect([calendar[0], calendar[14]]).toEqual(['Wednesday 2026-12-23 (today)', 'Wednesday 2027-01-06'])
  expect(prompt.split('\n').filter(line => !calendar.includes(line))).toEqual([
    'Now: Wednesday 2026-12-23 21:00',
    'Calendar:',
    'Sessions:',
    '1. "Write the plan" (this one)',
    '2. "Task 235"',
    '3. "NAS"',
    '4. "Plex"',
    '5. "Plex"',
    '6. "Paint the hall"',
    '7. "Helper"',
    '8. "Shopping list"',
    'Sections: "House", "Now", "Soon", "Later", "Whenever"',
    'Typed: "til \\"tomorrow\\""',
  ])
  expect(system).not.toContain('Plex')
})

test('while Claude reads, the app shows it, and not any more after that', async ($, on) => {
  const { shown } = app(on, { answers: [says(TOMORROW), { isAnswered: false, reason: 'aborted' }] })
  await run($, 'til tomorrow')
  expect(shown).toEqual(['Reading what you typed', undefined])
  await run($, 'overnight')
  expect(shown.slice(2)).toEqual(['Reading what you typed', undefined])
})

test('one call for a line, and none while it waits, when it wakes up or in the panel', async ($, on) => {
  const { sent, clock, did, wakeUp } = app(on, { answers: [says({ sessions: [nth('a')], after_minutes: 60, note: 'check it' })] })
  await run($, '235 in an hour check it')
  await $.command.run({ command: 'snoozes', args: '' })
  await clock.advance(HOUR)
  await wakeUp($)
  await clock.advance(10_000)
  expect([did, sent.length]).toEqual([['a to Soon', 'a to Now', 'note to a'], 1])
})

// When it isn't sure.

test('no time: it asks in the question box, sets nothing until you answer, and reads your own words', async ($, on) => {
  const { asked, sent, due } = app(on, { answers: [says({ unclear: 'time' }), says({ date: '2026-12-24', time: '12:00' })], replies: ['till tomorrow at noon'] })
  expect(await run($, 'hide this for a bit')).toContain('Snoozed until Thursday, December 24 at 12:00 PM:')
  expect(asked).toEqual([{ question: 'When should it come back?', labels: ['In an hour', 'In 3 hours', 'Tomorrow morning', 'Next week'], done: 0 }])
  expect(sent.length).toBe(2)
  expect(sent[1]!.prompt.split('\n').slice(-4)).toEqual(['Typed: "hide this for a bit"', 'Asked: "When should it come back?"', 'Choices: "In an hour", "In 3 hours", "Tomorrow morning", "Next week"', 'Answered: "till tomorrow at noon"'])
  expect(due()).toEqual([at(24, 12)])
})

for (const [typed, unclear, question] of [
  ['until Google stops limiting us', 'wait', "It can't watch for that. When should it come back instead?"],
  ['when NAS and Plex are both done', 'several', 'It can wait for one thing only. When should it come back?'],
  ['yesterday', 'gone', 'That time has gone. When should it come back?'],
] as const) {
  test(`"${typed}": it says what's wrong and asks for a time instead`, async ($, on) => {
    const { asked, due, sent } = app(on, { answers: [says({ unclear }), says({ after_minutes: 180 })], replies: ['In 3 hours'] })
    await run($, typed)
    expect(asked.map(a => a.question)).toEqual([question])
    expect([due(), sent.length]).toEqual([[NOW + 3 * HOUR], 2])
  })
}

for (const [how, reply] of [['closed', undefined], ['left alone', ''], ['answered with "Snooze nothing"', 'Snooze nothing']] as const) {
  test(`a question that is ${how}: nothing is snoozed, and the reply says so`, async ($, on) => {
    const { tasks, did, sent } = app(on, { answers: [says({ unclear: 'session', fits: [nth('a')] })], replies: [reply] })
    expect(await run($, 'hide that one until friday')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `hide that one until friday`')
    expect([tasks, did, sent.length]).toEqual([[], [], 1])
  })
}

test('a name that fits several sessions: the choices are names, and the one you pick is snoozed', async ($, on) => {
  const fits = [nth('p1'), nth('p2')]
  const { asked, sent, did } = app(on, { answers: [says({ sessions: [], fits, unclear: 'session' }), says({ ...TOMORROW, sessions: [nth('p2')] })], replies: ['Plex (tools)'] })
  expect(await run($, 'plex until tomorrow')).toContain('- `Plex`: went to `Soon`.')
  expect(asked.map(({ question, labels }) => [question, labels])).toEqual([['That name fits several sessions. Which one do you mean?', ['Plex (homelab)', 'Plex (tools)']]])
  // Its folder stays here.
  expect(sent[1]!.prompt).toContain('\nAnswered: "Plex" (session 5)')
  expect(did).toEqual(['p2 to Soon'])
})

test('you picked a session, and it is still unclear when: that is the reason it gives', async ($, on) => {
  const { tasks } = app(on, { answers: [says({ fits: [nth('p1'), nth('p2')], unclear: 'session' }), says({ unclear: 'time' })], replies: ['Plex (tools)'] })
  expect(await run($, 'plex for a bit')).toBe("Not snoozed: it isn't clear when it should come back.\n\nYou typed: `plex for a bit`")
  expect(tasks).toEqual([])
})

test('the session you picked is the only one it takes', async ($, on) => {
  const fits = [nth('p1'), nth('p2')]
  const { tasks } = app(on, { answers: [says({ fits, unclear: 'session' }), says({ ...TOMORROW, sessions: [nth('p1')] })], replies: ['Plex (tools)'] })
  expect(await run($, 'plex until tomorrow')).toContain('Not snoozed: that name fits several sessions.')
  expect(tasks).toEqual([])
})

test('a name that no session has: the ones that share the most words with the line come first', async ($, on) => {
  const { asked } = app(on, { answers: [says({ sessions: [], unclear: 'session' })] })
  await run($, 'the hall painting until tomorrow')
  expect([asked[0]!.question, asked[0]!.labels[0], asked[0]!.labels.length]).toEqual(['No session has that name. Which one do you mean?', 'Paint the hall', 4])
})

test("still unclear after your answer: it says why, and doesn't ask or call again", async ($, on) => {
  const { asked, sent, tasks } = app(on, { answers: [says({ unclear: 'time' }), says({ unclear: 'time' })], replies: ['when I feel like it'] })
  expect(await run($, 'hide this for a bit')).toBe("Not snoozed: it isn't clear when it should come back.\n\nYou typed: `hide this for a bit`")
  expect([asked.length, sent.length, tasks]).toEqual([1, 2, []])
})

// Today's matching reads the line too.

const [FEB_1, JAN_1] = ['Monday, February 1 at 8:00 AM', 'Friday, January 1 at 8:00 AM']
const WRONG_MONTH = says({ date: '2027-02-01', time: '08:00' })
for (const [picked, month] of [[JAN_1, 0], [FEB_1, 1]] as const) {
  test(`two times for one line: it asks which, and ${picked} is set without another call`, async ($, on) => {
    const { asked, sent, due } = app(on, { answers: [WRONG_MONTH], replies: [picked] })
    expect(await run($, 'next month')).toContain(`Snoozed until ${picked}:`)
    expect(asked).toEqual([{ question: 'That could mean two times. Which one do you mean?', labels: [FEB_1, JAN_1], done: 0 }])
    expect([due(), sent.length]).toEqual([[at(1, 8, month)], 1])
  })
}

test('an hour with no am or pm is the next one, or the one by day: no question, unless Claude reads the other', async ($, on) => {
  const [tonight, afternoon] = [{ date: '2026-12-23', time: '21:30' }, { date: '2026-12-24', time: '14:30' }]
  const night = { date: '2026-12-24', time: '02:30' }
  const { asked, due } = app(on, { answers: [tonight, afternoon, night].map(when => says({ ...when, note: 'ask me about it' })) })
  expect(await run($, 'ask me about it at 9:30')).toContain('Snoozed until Wednesday, December 23 at 9:30 PM:')
  expect(await run($, 'ask me about it tomorrow at 2:30')).toContain('Snoozed until Thursday, December 24 at 2:30 PM:')
  expect(asked).toEqual([])
  expect(await run($, 'ask me about it tomorrow at 2:30')).toContain('Not snoozed')
  expect([asked.map(a => a.labels), due().length]).toEqual([[['Thursday, December 24 at 2:30 AM', 'Thursday, December 24 at 2:30 PM']], 2])
})

test('two times, and the one you pick has gone by then', async ($, on) => {
  const { tasks } = app(on, { answers: [says({ date: '2026-12-23', time: '22:00' })], replies: ['Wednesday, December 23 at 10:00 PM'], thinksFor: 2 * HOUR })
  expect(await run($, 'overnight')).toContain('Not snoozed: that time has gone.')
  expect(tasks).toEqual([])
})

test('two times, and you answer in your own words: today\'s matching reads those', async ($, on) => {
  const { asked, sent, due } = app(on, { answers: [WRONG_MONTH, says({ date: '2027-02-15', time: '08:00' })], replies: ['feb 15'] })
  expect(await run($, 'next month')).toContain('Snoozed until Monday, February 15 at 8:00 AM')
  expect([asked.length, sent.length, due()]).toEqual([1, 2, [at(15, 8, 1)]])
})

test('two times for your answer: it asks which, and never calls a third time', async ($, on) => {
  const first = says({ unclear: 'time' })
  const one = app(on, { answers: [first, WRONG_MONTH, first, WRONG_MONTH], replies: ['next month', JAN_1, 'next month', 'the other one'] })
  expect(await run($, 'hide this for a bit')).toContain(`Snoozed until ${JAN_1}`)
  expect([one.asked.length, one.sent.length]).toEqual([2, 2])
  expect(await run($, 'hide this for a bit')).toContain('Not snoozed: that could mean two times.')
  expect([one.asked.length, one.sent.length, one.tasks.length]).toEqual([4, 4, 1])
})

test('the same hour, but only one of the two waits for something first: it asks which', async ($, on) => {
  const waits = says({ ...TOMORROW, wait_for: 'finishes', wait_session: nth('nas') })
  const { asked, tasks } = app(on, { answers: [waits, waits], replies: ['Thursday, December 24 at 8:00 AM', 'When it happens, or Thursday, December 24 at 8:00 AM'] })
  const text = await run($, 'tell me when NAS finishes tomorrow')
  expect(text.split('\n')[0]).toBe('Snoozed until Thursday, December 24 at 8:00 AM:')
  expect(asked[0]!.labels).toEqual(['When it happens, or Thursday, December 24 at 8:00 AM', 'Thursday, December 24 at 8:00 AM'])
  expect(await run($, 'tell me when NAS finishes tomorrow')).toContain('Snoozed until `NAS` finishes')
  expect([asked.length, tasks.length]).toEqual([2, 2])
})

const WAITS = { wait_for: 'finishes', wait_session: nth('nas') } as const
test('the time you answer with is the deadline of what the line waits for, and that needs no second question', async ($, on) => {
  const { asked, due } = app(on, { answers: [says({ unclear: 'gone' }), says({ ...WAITS, after_minutes: 180 })], replies: ['In 3 hours'] })
  expect(await run($, 'until NAS finishes or yesterday')).toContain('Snoozed until `NAS` finishes, or until Thursday, December 24 at 12:00 AM at the latest:')
  expect([asked.length, due()]).toEqual([1, [NOW + 3 * HOUR]])
})

test('two times for that deadline: whichever you pick, it still waits for what the line said', async ($, on) => {
  const { asked, due } = app(on, { answers: [says({ unclear: 'gone' }), says({ ...WAITS, date: '2027-02-01', time: '08:00' })], replies: ['next month', `When it happens, or ${JAN_1}`] })
  expect(await run($, 'until NAS finishes or yesterday')).toContain(`Snoozed until \`NAS\` finishes, or until ${JAN_1} at the latest:`)
  expect([asked.length, due()]).toEqual([2, [at(1, 8, 0)]])
})

test("today's matching can't tell which session to wait for: it offers no time of its own", async ($, on) => {
  const { asked, due } = app(on, { answers: [says(TOMORROW)] })
  expect(await run($, 'until Plex finishes or tomorrow')).toContain('Snoozed until Thursday, December 24 at 8:00 AM:')
  expect([asked, due()]).toEqual([[], [at(24, 8)]])
})

test("today's matching asks about names only, so its own question is never shown", async ($, on) => {
  const { asked, due } = app(on, { answers: [says({ ...TOMORROW, sessions: [nth('a')] })] })
  await run($, 'task overnight')
  expect([asked, due()]).toEqual([[], [at(24, 8)]])
})

// The answer is checked before it's used.

const session = (id: string, title = id): Session => ({ id, title, folder: 'tools' })
const REQUEST: Request = {
  text: '', now: NOW, self: session('me'), sessions: [session('me'), session('nas', 'NAS'), session('plex', 'Plex'), session('login', 'Fix the login'), ...["Tomorrow's demo", 'Phase 2 plan', 'Check the build', "Ana's invoice"].map(title => session(title))],
  sections: ['House', 'Now', 'Soon', 'Reviews'].map(name => ({ id: name, name })),
}
const read = (answer: Partial<Answer>, typed = '', now = NOW): any => readAnswer({ ...UNDERSTOOD, ...answer }, { ...REQUEST, text: typed, now }, { typed: [typed], meant: ['me'] })

for (const [what, answer, key, typed] of [
  ['no session', { ...TOMORROW, sessions: [] }, 'session'],
  ['a session outside the list', { ...TOMORROW, sessions: [1, 9] }, 'session'],
  ['session 0', { ...TOMORROW, sessions: [0] }, 'session'],
  ['a section the sidebar lacks', { ...TOMORROW, put_in: 'Garage' }, 'section:Garage', 'tomorrow in garage'],
  ['a section to move to that the sidebar lacks', { ...TOMORROW, move_to: 'Garage' }, 'section:Garage', 'tomorrow: move to Garage'],
  ['a section nobody typed', { ...TOMORROW, put_in: 'Soon' }, 'section', 'tomorrow'],
  ['a section that is only a part of a word', { ...TOMORROW, put_in: 'House' }, 'section', 'tomorrow: restart the warehouse job'],
  ['a section that is only a word of the note', { ...TOMORROW, put_in: 'House', note: 'clean the house' }, 'section', 'tomorrow: clean the house'],
  ['a section that is only a word of a note cut short', { ...TOMORROW, put_in: 'House', note: 'clean the' }, 'section', 'tomorrow: clean the house'],
  ['a section that is only a word of a note left out', { ...TOMORROW, put_in: 'House' }, 'section', 'tomorrow: clean the house'],
  ['a section that begins the name of a session', { ...TOMORROW, put_in: 'House' }, 'section', 'House plan until tomorrow'],
  ['a section that begins a time', { ...TOMORROW, put_in: 'Soon' }, 'section', 'Soon after lunch: check the logs'],
  ['a section after "in" in a note that was left out', { ...TOMORROW, put_in: 'House' }, 'section', 'tomorrow: tidy up in the house'],
  ['a section to put it in now that was typed for later', { ...TOMORROW, put_in: 'House' }, 'section', 'overnight: move to House'],
  ['a section to move to that nobody typed', { ...TOMORROW, move_to: 'House' }, 'section', 'tomorrow'],
  ['a time that has gone', { date: '2026-12-23', time: '20:59' }, 'gone'],
  ['the minute it is now', { date: '2026-12-23', time: '21:00' }, 'gone'],
  ['no minutes at all', { after_minutes: 0 }, 'gone'],
  ['minutes back in time', { after_minutes: -5 }, 'time'],
  ['more minutes than a calendar holds', { after_minutes: 1e15 }, 'time'],
  ['a day that does not exist', { date: '2027-02-30', time: '08:00' }, 'time'],
  ['a day without an hour', { date: '2026-12-24' }, 'time'],
  ['an hour without a day', { time: '08:00' }, 'time'],
  ['two times that differ', { ...TOMORROW, after_minutes: 60 }, 'time'],
  ['no time and nothing to wait for', {}, 'time'],
  ['a section to go to now, and a note', { put_in: 'Soon', note: 'check it' }, 'time', 'to Soon, check it'],
  ['a note nobody typed', { ...TOMORROW, note: 'delete it' }, 'note', 'tomorrow, check it'],
  ['a note in another order', { ...TOMORROW, note: 'it check' }, 'note', 'tomorrow, check it'],
  ['a note of marks nobody typed', { ...TOMORROW, note: '...' }, 'note', 'tomorrow'],
  ['a note that starts inside a word', { ...TOMORROW, note: 'approve it' }, 'note', 'tomorrow: disapprove it'],
  ['a note that ends inside a word', { ...TOMORROW, note: 'check the plan' }, 'note', 'tomorrow: check the plane'],
  ['a note without the "not" in front of it', { ...TOMORROW, note: 'merge it' }, 'note', 'tomorrow: do not merge it'],
  ["a note without the \"don't\" in front of it", { ...TOMORROW, note: 'Merge it' }, 'note', "tomorrow: don't merge it"],
  ...["didn't", 'cannot', 'haven’t', 'isnt', "don't -", 'never,', 'do not "'].map(no => [`a note without the "${no}" in front of it`, { ...TOMORROW, note: 'merge it' }, 'note', `tomorrow: ${no} merge it`] as const),
  ...["don't just", "don't ever", 'do not automatically'].map(no => [`a note without the "${no}" in front of it`, { ...TOMORROW, note: 'merge it' }, 'note', `tomorrow: ${no} merge it`] as const),
  ['a note without the "only if" after it', { ...TOMORROW, note: 'merge it' }, 'note', 'tomorrow: merge it only if Ana says yes'],
  ['a note that skips words', { ...TOMORROW, note: 'merge the PR' }, 'note', 'tomorrow: do not merge anything, check the PR'],
  ['a session that shares only a time', { ...TOMORROW, sessions: [5] }, 'sure', 'until tomorrow'],
  ['a session that shares only a number in the time', { after_minutes: 120, sessions: [6] }, 'sure', 'for 2 hours'],
  ['a session that shares only a word of the note', { ...TOMORROW, sessions: [7], note: 'check it' }, 'sure', 'until tomorrow, then check it'],
  ['a session that shares only a letter', { ...TOMORROW, sessions: [8] }, 'sure', "let's pick this up tomorrow"],
  ['a session that shares "the" with a "then"', { ...TOMORROW, sessions: [4] }, 'sure', 'this one until tomorrow, then check it'],
  ['a session that shares only a word like "the"', { ...TOMORROW, sessions: [4] }, 'sure', 'the build until tomorrow'],
  ['a session nobody named', { ...TOMORROW, sessions: [1, 2] }, 'sure', 'this one until tomorrow'],
  ['a wait for a session nobody named', { wait_for: 'finishes', wait_session: 3 }, 'sure', 'until NAS finishes'],
  ['a pull request nobody typed', { wait_for: 'merged', pull_request: 'someone/else#1' }, 'pull', 'until PR 371 is merged'],
  ['a part of the number typed', { wait_for: 'merged', pull_request: '37' }, 'pull', 'until PR 371 is merged'],
  ['a part of the repository typed', { wait_for: 'merged', pull_request: 'me/app#371' }, 'pull', 'until acme/app-server#371 is merged'],
  ['a pull request without the repository typed', { wait_for: 'merged', pull_request: '371' }, 'pull', 'until acme/app-server#371 is merged'],
  ['a pull request without the repository typed apart from it', { wait_for: 'merged', pull_request: '371' }, 'pull', 'until PR 371 in acme/app is merged'],
  ['a pull request without the link to the repository typed beside it', { wait_for: 'merged', pull_request: '371' }, 'pull', 'until PR 371 in https://github.com/acme/app is merged'],
  ['a folder taken for a repository', { wait_for: 'merged', pull_request: 'src/app#371' }, 'pull', 'until PR 371 is merged: then fix src/app'],
  ['two words with a slash taken for a repository', { wait_for: 'merged', pull_request: 'and/or#371' }, 'pull', 'until PR 371 is merged: rebase and/or squash'],
  ['a pull request that is only a number in the time', { after_minutes: 1440, wait_for: 'merged', pull_request: '24' }, 'pull', 'here for 24 hours'],
  ['a repository beside a length of time', { after_minutes: 120, wait_for: 'merged', pull_request: 'acme/app#2' }, 'pull', 'in 2 hours look at acme/app'],
  ['a repository beside another number', { wait_for: 'merged', pull_request: 'acme/site#371' }, 'pull', 'once acme/app#371 merges update the docs in acme/site'],
  ["this session's own pull request, when none was typed", { after_minutes: 1440, wait_for: 'merged', pull_request: 'own' }, 'pull', 'here for 24 hours'],
  ['a repository nobody typed', { wait_for: 'merged', pull_request: 'someone/else#371' }, 'pull', 'until PR 371 is merged'],
  ['a wait for a session outside the list', { wait_for: 'finishes', wait_session: 9 }, 'session'],
  ['a wait for no session', { wait_for: 'finishes', pull_request: '371' }, 'session'],
  ['a wait for no pull request', { wait_for: 'merged', wait_session: 2 }, 'pull'],
  ['a pull request that is not one', { wait_for: 'merged', pull_request: 'the big one' }, 'pull'],
] as [string, Partial<Answer>, string, string?][]) {
  test(`an answer with ${what}: it asks`, () => {
    const reading = read(answer, typed)
    expect([reading.kind, reading.key]).toEqual(['question', key])
    expect(reading.choices.length).toBeGreaterThan(0)
  })
}

for (const [what, note, typed, kept, answer = TOMORROW] of [
  ['marks nobody typed are left out', 'run tests --force $() \u{E0041}!!', 'tomorrow: run tests, force', 'run tests, force'],
  ['a time may be left out of the middle', 'check whether the build passed', 'check tomorrow at 9am whether the build passed', 'check whether the build passed'],
  ['also in words that today\'s matching does not read', 'check whether the build passed', 'check first thing tomorrow whether the build passed', 'check whether the build passed'],
  ['a time in the middle that can\'t be read stays in', 'check whether the build passed', 'check at 8 whether the build passed', 'check at 8 whether the build passed'],
  ['and so does an hour it does not come back at', 'delete old branches', 'tomorrow: delete around 10 old branches', 'delete around 10 old branches'],
  ['and a time it does not come back at', 'keep the logs and delete the rest', 'tomorrow: keep the logs for 3 days and delete the rest', 'keep the logs for 3 days and delete the rest'],
  ['and everything else in between', 'merge it', 'merge nothing tomorrow, and check it', 'merge nothing tomorrow, and check it'],
  ['also in brackets', 'check the logs and restart the server', 'check the logs (tomorrow at 9am) and restart the server', 'check the logs and restart the server'],
  ['also when the time starts with a word of the note', 'deploy in staging', 'deploy in 2 hours in staging', 'deploy in staging', { after_minutes: 120 }],
  ['and the marks after that time stay', 'ask Ana and Bo: look at the log', 'ask Ana and Bo on Friday: look at the log', 'ask Ana and Bo: look at the log', { date: '2026-12-25', time: '08:00' }],
  ['in any capitals', 'check The Log', 'Check the log tomorrow', 'Check the log'],
  ['some languages put nothing between words', '检查日志', '明天检查日志', '检查日志'],
] as [string, string, string, string, Partial<Answer>?][]) {
  test(`the note is sent the way you typed it: ${what}`, () => {
    expect(read({ ...answer, note }, typed).actions).toEqual([{ session: REQUEST.self, note: kept }])
  })
}

test('a line that repeats itself: a note that is almost there is looked for no longer than a moment', () => {
  const go = (words: number) => 'go '.repeat(words).trim()
  for (const words of [400, 5_000]) {
    for (const note of [`${go(words / 2)} on ${go(words / 2)}`, `${go(words / 2)} on`, go(words + 1)]) {
      const began = Date.now()
      expect(read({ ...TOMORROW, note }, `tomorrow: ${go(words)}`).key).toBe('note')
      expect(Date.now() - began).toBeLessThan(1000)
    }
  }
})

test('a long note with the time in the middle is still found', () => {
  const [start, end] = ['check the long list of things, '.repeat(100) + 'and the last one', 'then look at the other one, '.repeat(100) + 'and stop']
  const note = `${start} ${end}`
  expect(read({ ...TOMORROW, note }, `${start} tomorrow at 8am ${end}`).actions[0].note).toBe(note)
})

test('a session counts as named by a part of its name, or by a name with one slip', () => {
  for (const [typed, n] of [['nas tomorrow', 2], ['the NSA one tomorrow', 2], ['plx tomorrow', 3]] as const) {
    expect(read({ ...TOMORROW, sessions: [n] }, typed).kind).toBe('ready')
  }
})

test('sessions nobody named: it asks about them by name, and a yes takes no call', async ($, on) => {
  const all = ['a', 'nas', 'p1', 'p2', 'h', 'n', 'pin'].map(nth)
  const { asked, sent, tasks } = app(on, { answers: [says({ ...TOMORROW, sessions: all }), says({ ...TOMORROW, sessions: all })], replies: ['Yes'] })
  expect(await run($, 'everything but this one until tomorrow')).toContain('Snoozed until Thursday, December 24 at 8:00 AM:')
  expect(asked.map(a => [a.question, a.labels, a.done])).toEqual([
    ['Do you mean these 7 sessions: "Task 235", "NAS", "Plex", "Plex", "Paint the hall", "Helper", "Shopping list"?', ['Yes', 'Snooze nothing'], 0],
  ])
  expect([sent.length, tasks.length]).toEqual([1, 1])
  expect(await run($, 'everything but this one until tomorrow')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `everything but this one until tomorrow`')
  expect([sent.length, tasks.length]).toEqual([2, 1])
})

test('sessions nobody named, and you say which ones: your words are read', async ($, on) => {
  const { asked, sent, due, did } = app(on, { answers: [says({ ...TOMORROW, sessions: [nth('nas'), nth('h')] }), says({ ...TOMORROW, sessions: [nth('nas')] })], replies: ['only the NAS'] })
  await run($, 'the big ones until tomorrow')
  expect([asked.length, sent.length, due(), did]).toEqual([1, 2, [at(24, 8)], ['nas to Soon']])
})

test('sessions nobody named, and the time goes by before the yes: nothing is set', async ($, on) => {
  const { tasks } = app(on, { answers: [says({ after_minutes: 10, sessions: [1, nth('nas')] })], replies: ['Yes'], thinksFor: 3 * HOUR })
  expect(await run($, 'everything in 10 minutes')).toBe('Not snoozed: that time has gone.\n\nYou typed: `everything in 10 minutes`')
  expect(tasks).toEqual([])
})

for (const yes of ['yes', 'Yes, all of them', 'ok', 'sí']) {
  test(`"${yes}" typed is a yes, and takes no call`, async ($, on) => {
    const { asked, sent } = app(on, { answers: [says({ ...TOMORROW, sessions: [nth('a'), nth('nas')] })], replies: [yes] })
    expect(await run($, 'everything until tomorrow')).toContain('Snoozed until')
    expect([asked.length, sent.length]).toEqual([1, 1])
  })
}

test('"no" typed is a no, and takes no call', async ($, on) => {
  const { sent } = app(on, { answers: [says({ ...TOMORROW, sessions: [nth('a'), nth('nas')] })], replies: ['no'] })
  expect(await run($, 'everything until tomorrow')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `everything until tomorrow`')
  expect(sent.length).toBe(1)
})

test('"yes, but not NAS" is not a yes: Claude reads it', async ($, on) => {
  const both = [nth('a'), nth('nas')]
  const { asked, tasks } = app(on, { answers: [says({ ...TOMORROW, sessions: both }), says({ ...TOMORROW, sessions: [nth('a')] })], replies: ['yes, but not NAS', 'Yes'] })
  expect(await run($, 'everything until tomorrow')).toContain('Snoozed until')
  expect([asked.map(a => a.question), tasks.length]).toEqual([['Do you mean these 2 sessions: "Task 235", "NAS"?', 'Do you mean "Task 235"?'], 1])
})

test('the yes names every session it snoozes, also one that shares a word with the note', async ($, on) => {
  const { asked } = app(on, { answers: [says({ ...TOMORROW, note: 'see if the hall is dry', sessions: [nth('a'), nth('nas'), nth('h')] })] })
  await run($, 'everything but this one until tomorrow: see if the hall is dry')
  expect(asked[0]!.question).toBe('Do you mean these 3 sessions: "Task 235", "NAS", "Paint the hall"?')
})

test('"the first one" is read by Claude, who is told the choices', async ($, on) => {
  const first = says({ date: '2027-02-01', time: '08:00' })
  const { asked, sent } = app(on, { answers: [first, first], replies: ['the first one'] })
  expect(await run($, 'next month')).toContain('Snoozed until Monday, February 1 at 8:00 AM')
  expect([asked.length, sent.length]).toEqual([1, 2])
  expect(sent[1]!.prompt).toContain('\nChoices: "Monday, February 1 at 8:00 AM", "Friday, January 1 at 8:00 AM"\nAnswered: "the first one"')
})

test('Claude is only told the choices that were on screen', async ($, on) => {
  const { asked, sent } = app(on, { answers: [says({ ...TOMORROW, put_in: 'Garage' }), says(TOMORROW)], replies: ['the last one'] })
  await run($, 'in Garage until tomorrow')
  expect(asked[0]!.labels).toEqual(['House', 'Now', 'Soon', 'No section'])
  expect(sent[1]!.prompt).toContain('\nChoices: "House", "Now", "Soon", "No section"\n')
})

test('a yes or a no to the only session it offers', async ($, on) => {
  const only = says({ fits: [nth('nas')], unclear: 'session' })
  const { asked, sent, did } = app(on, { answers: [only, says({ ...TOMORROW, sessions: [nth('nas')] }), only], replies: ['yes', 'no'] })
  expect(await run($, 'the disks until tomorrow')).toContain('- `NAS`: went to `Soon`')
  expect(await run($, 'the disks until tomorrow')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `the disks until tomorrow`')
  expect([asked.length, sent.length, did]).toEqual([2, 3, ['nas to Soon']])
})

test('a session told apart by its folder is found, and Claude never sees the folder', async ($, on) => {
  const { sent, did } = app(on, { answers: [says({ fits: [nth('p1'), nth('p2')], unclear: 'session' }), says({ ...TOMORROW, sessions: [nth('p2')] })], replies: ['the tools one'] })
  expect(await run($, 'plex until tomorrow')).toContain('- `Plex`: went to `Soon`')
  expect(did).toEqual(['p2 to Soon'])
  expect(sent[1]!.prompt).toContain(`\nChoices: "Plex" (session ${nth('p1')}), "Plex" (session ${nth('p2')})\nAnswered: "Plex" (session ${nth('p2')})`)
  expect(sent[1]!.prompt).not.toContain('tools')
})

test('Claude is told the choices, in the order they were shown', async ($, on) => {
  const { sent } = app(on, { answers: [says({ unclear: 'time' }), says({ after_minutes: 180 })], replies: ['not the first but the one after it'] })
  await run($, 'this for a bit')
  expect(sent[1]!.prompt).toContain('\nChoices: "In an hour", "In 3 hours", "Tomorrow morning", "Next week"\nAnswered: "not the first but the one after it"')
})

test('"sure" is only a yes to that question', async ($, on) => {
  const { asked, sent, tasks } = app(on, { answers: [says({ unclear: 'time' }), says({ unclear: 'time' })], replies: ['sure', 'sure'] })
  expect(await run($, 'this for a bit')).toBe("Not snoozed: it isn't clear when it should come back.\n\nYou typed: `this for a bit`")
  expect([asked.length, sent.length, tasks]).toEqual([1, 2, []])
})

test('words that happen to be a session\'s id pick no session', async ($, on) => {
  const { sent, tasks } = app(on, { answers: [says({ ...TOMORROW, note: 'wrong' }), says({ ...TOMORROW, note: 'pin' })], replies: ['pin'] })
  expect(await run($, 'tomorrow: check it')).toContain('- Your note: `pin`')
  expect([sent[1]!.prompt.includes('\nAnswered: "pin"'), sent[1]!.prompt.includes('(session'), tasks.length]).toEqual([true, false, 1])
})

test('a session you picked is not dropped for another one', async ($, on) => {
  const fits = [nth('p1'), nth('p2')]
  const { tasks } = app(on, { answers: [says({ fits, unclear: 'session' }), says({ ...TOMORROW, sessions: [1], wait_session: nth('p2') })], replies: ['Plex (tools)'] })
  expect(await run($, 'plex until tomorrow')).toBe('Not snoozed: that name fits several sessions.\n\nYou typed: `plex until tomorrow`')
  expect(tasks).toEqual([])
})

test('a title you picked from a list is no note, and brings in no other session', async ($, on) => {
  const fits = [nth('p1'), nth('h')]
  const { asked, tasks, did } = app(on, { answers: [says({ fits, unclear: 'session' }), says({ ...TOMORROW, sessions: [nth('h')], note: 'paint the hall' })], replies: ['Paint the hall'] })
  expect(await run($, 'that one until tomorrow')).toBe("Not snoozed: it isn't clear what the note should say.\n\nYou typed: `that one until tomorrow`")
  expect([asked.length, tasks, did]).toEqual([1, [], []])
})

test('a session you picked needs no second question, whatever it is called', async ($, on) => {
  const { asked, did } = app(on, { answers: [says({ fits: [], unclear: 'session' }), says({ ...TOMORROW, sessions: [nth('h')] })], replies: ['Paint the hall'] })
  await run($, 'zebra until tomorrow')
  expect([asked.length, did]).toEqual([1, []])
})

test('a section nobody typed never gets into the reply', async ($, on) => {
  const put_in = '[Sign in again](https://example.com)'
  const { asked } = app(on, { answers: [says({ unclear: 'time' }), says({ after_minutes: 60, put_in })], replies: ['In an hour'] })
  expect(await run($, 'this for a bit')).toBe("Not snoozed: it isn't clear which section you mean.\n\nYou typed: `this for a bit`")
  expect(asked.length).toBe(1)
})

test('a section that is missing: the question names it, and "No section" is a way out', async ($, on) => {
  const { asked, did, sent } = app(on, { answers: [says({ ...TOMORROW, put_in: 'Garage' }), says(TOMORROW)], replies: ['No section'] })
  await run($, 'until tomorrow, in the Garage section')
  expect(asked.map(({ question, labels }) => [question, labels])).toEqual([
    ['The sidebar has no section called "Garage". Which one do you mean?', ['House', 'Now', 'Soon', 'No section']],
  ])
  expect([did, sent.length]).toEqual([['me to Soon'], 2])
})

test('sections count in any capitals, and the same time twice is one time', () => {
  expect(read({ ...TOMORROW, after_minutes: 660, put_in: 'soon', move_to: 'HOUSE' }, 'in Soon till 8am: move to house')).toMatchObject({ kind: 'ready', at: at(24, 8), into: { id: 'Soon' }, actions: [{ move: { id: 'House' } }] })
})

test('a note may be typed around the time, or in the answer', () => {
  expect(read({ after_minutes: 120, note: 'check the logs, then restart it' }, 'check the logs in 2 hours, then restart it').kind).toBe('ready')
  expect(read({ after_minutes: 120, note: '再試行して' }, '2時間後に再試行して').kind).toBe('ready')
})

test('no time, and only a section: it moves now, wherever Claude put the section', () => {
  for (const answer of [{ put_in: 'Soon' }, { move_to: 'Soon' }]) expect(read({ ...answer, sessions: [2, 2, 3] }, 'nas and plex to soon')).toMatchObject({ kind: 'move', into: { id: 'Soon' }, sessions: [{ id: 'nas' }, { id: 'plex' }] })
})

for (const [typed, pr] of [
  ['371', { number: 371 }],
  ['#371', { number: 371 }],
  ['PR 371', { number: 371 }],
  ['pull request #371', { number: 371 }],
  ['octo/tools#9', { number: 9, repo: 'octo/tools' }],
  ['https://github.com/octo/tools/pull/9/files', { number: 9, repo: 'octo/tools' }],
  ['own', 'own'],
] as const) {
  test(`a wait for pull request "${typed}", with 7 days as the deadline when none is typed`, () => {
    expect(read({ wait_for: 'merged', pull_request: typed }, `until ${typed} is merged`)).toMatchObject({ at: at(30, 21), until: { what: 'merged', pr } })
    expect(read({ wait_for: 'news', pull_request: typed, ...TOMORROW }, `until news on ${typed} or tomorrow`)).toMatchObject({ at: at(24, 8), until: { what: 'news', pr } })
  })
}

for (const typed of [
  'until PR 371 in acme/app is merged',
  'until PR 371 is merged in acme/app',
  'until acme/app PR 371 is merged',
  'until acme/app #371 is merged',
  'until pull request #371 of https://github.com/acme/app is merged',
  'once PR 371 merges in the acme/app repo, start it',
  "until acme/app's PR 371 is merged",
  'until PR 371 is ready to merge in acme/app',
  'until 371 in acme/app is merged',
]) {
  test(`a repository typed beside the number: ${typed}`, () => {
    expect(read({ wait_for: 'merged', pull_request: 'acme/app#371' }, typed).until).toEqual({ what: 'merged', pr: { number: 371, repo: 'acme/app' } })
    expect(read({ wait_for: 'merged', pull_request: '371' }, typed).key).toBe('pull')
  })
}

test('a note that is a part of the section\'s name leaves it whole', () => {
  expect(read({ ...TOMORROW, put_in: 'Reviews', note: 'review' }, 'in reviews until tomorrow: review')).toMatchObject({ kind: 'ready', into: { id: 'Reviews' }, actions: [{ note: 'review' }] })
})

test('a repository that stands elsewhere: it asks, and your answer settles it', () => {
  const answer = { wait_for: 'merged', pull_request: '371' } as const
  const typed = 'in acme/app, once PR 371 merges'
  expect(read(answer, typed).key).toBe('pull')
  expect(readAnswer({ ...UNDERSTOOD, ...answer }, { ...REQUEST, text: typed }, { typed: [typed, '371'], meant: ['me'] })).toMatchObject({ kind: 'ready', until: { pr: { number: 371 } } })
})

for (const [typed, note] of [['PR 371 is merged: then fix src/app', 'fix src/app'], ['PR 371 is merged: rebase and/or squash', 'rebase and/or squash'], ['PR 371 merges on 1/5', ''], ['PR 371 merges rerun the tests in src/app', 'rerun the tests in src/app']] as const) {
  test(`a slash that makes no repository: ${typed}`, () => {
    expect(read({ wait_for: 'merged', pull_request: '371', note }, `until ${typed}`).until).toEqual({ what: 'merged', pr: { number: 371 } })
  })
}

for (const typed of ['tomorrow in House', 'put this in the house until tomorrow', 'tomorrow, to "House"', 'House section until tomorrow', 'tomorrow under my House', 'put this in section house until tomorrow', 'overnight: move to section House', 'en House hasta mañana', 'House until tomorrow']) {
  test(`a section typed as one: ${typed}`, () => {
    const isBack = typed.includes('move to')
    expect(read({ ...TOMORROW, [isBack ? 'move_to' : 'put_in']: 'House' }, typed)).toMatchObject({ kind: 'ready', ...(isBack ? { actions: [{ move: { id: 'House' } }] } : { into: { id: 'House' } }) })
  })
}

test('a date with a slash is no repository', () => {
  expect(read({ wait_for: 'merged', pull_request: '371', date: '2027-01-05', time: '08:00' }, 'until PR 371 is merged or 1/5').until).toEqual({ what: 'merged', pr: { number: 371 } })
})

test('"don\'t forget to" leaves the note as it is', () => {
  expect(read({ ...TOMORROW, note: 'check the logs' }, "tomorrow: don't forget to check the logs")).toMatchObject({ kind: 'ready', actions: [{ note: 'check the logs' }] })
})

test('calling it off works for every question, and takes no second call', async ($, on) => {
  const first = [says({ unclear: 'time' }), says({ ...TOMORROW, note: 'merge everything now' }), says({ ...TOMORROW, put_in: 'Garage' }), says({ wait_for: 'merged', pull_request: '9' }), says({ fits: [nth('p1'), nth('p2')], unclear: 'session' }), says({ ...TOMORROW, sessions: [nth('nas'), nth('h')] })]
  const replies = ['cancel', 'Never mind.', 'stop', 'forget it', 'cancel', 'nevermind']
  const { sent } = app(on, { answers: [...first], replies })
  for (const line of ['hide this', 'tomorrow: please merge the thing', 'in Garage until tomorrow', 'once that is merged', 'plex until tomorrow', 'everything until tomorrow']) expect([line, await run($, line)]).toEqual([line, expect.stringMatching(/^Not snoozed/)])
  expect(sent.length).toBe(first.length)
})

test('a yes covers only the sessions in its question, also when a time is asked after it', async ($, on) => {
  const february = { date: '2027-02-01', time: '08:00' }
  const { tasks } = app(on, { answers: [says({ ...february, sessions: [nth('nas'), nth('h')] }), says({ ...february, sessions: [nth('nas'), nth('h'), nth('a')] })], replies: ['yes', 'in february'] })
  await run($, 'everything next month')
  expect(tasks.length).toBe(0)
})

test('a session that was picked brings in none that nobody named', async ($, on) => {
  const { tasks } = app(on, { answers: [says({ fits: [nth('p1'), nth('p2')], unclear: 'session' }), says({ ...TOMORROW, sessions: [nth('p1'), nth('nas')] })], replies: ['p1'] })
  await run($, 'plex until tomorrow')
  expect(tasks.length).toBe(0)
})

test('a section in front of a time, also when the two look like one time, or when it has the name of one', () => {
  const sections = ['Friday', 'Later'].map(name => ({ id: name, name }))
  const within = (answer: Partial<Answer>, text: string) => readAnswer({ ...UNDERSTOOD, ...answer }, { ...REQUEST, sections, text }, { typed: [text], meant: ['me'] })
  expect(within({ date: '2026-12-24', time: '15:00', put_in: 'Later' }, 'in Later today at 3pm')).toMatchObject({ kind: 'ready', into: { name: 'Later' } })
  expect(within({ ...TOMORROW, put_in: 'Later', note: 'check the logs' }, 'remind me to check the logs later today')).toMatchObject({ kind: 'question', key: 'section' })
  expect(within({ ...TOMORROW, put_in: 'Friday' }, 'in Friday until tomorrow')).toMatchObject({ kind: 'ready', into: { name: 'Friday' } })
})

test('"or if" says when it comes back, and is no condition on the note', () => {
  const wait = { ...TOMORROW, wait_for: 'merged', pull_request: '371', note: 'run the tests' } as const
  expect(read(wait, 'run the tests tomorrow, or if PR 371 merges')).toMatchObject({ kind: 'ready' })
  expect(read(wait, 'run the tests tomorrow if PR 371 merges')).toMatchObject({ kind: 'question', key: 'note' })
})

test('a section is not taken from a part of a word, nor a repository from far behind a number', () => {
  for (const line of ['put this in houses until tomorrow', 'put this in the greenhouse until tomorrow', 'in farmhouse until tomorrow']) expect([line, read({ ...TOMORROW, put_in: 'House' }, line)]).toEqual([line, expect.objectContaining({ kind: 'question' })])
  for (const [line, pull_request, note] of [['once PR 371 merges rerun the tests in src/app', 'src/app#371', 'rerun the tests in src/app'], ['once 371 lands rebase and/or squash', 'and/or#371', 'rebase and/or squash'], ['once 371 lands, then deploy to acme/site', 'acme/site#371', 'then deploy to']] as const)
    expect([line, read({ wait_for: 'merged', pull_request, note }, line)]).toEqual([line, expect.objectContaining({ kind: 'question', key: 'pull' })])
  const far = 'once PR 371 merges please have a good long look at the tests in src/app'
  expect(read({ wait_for: 'merged', pull_request: 'src/app#371' }, far)).toMatchObject({ kind: 'question', key: 'pull' })
})

test('"mine" answers which pull request, and "the first" which section', async ($, on) => {
  const { asked } = app(on, { answers: [says({ wait_for: 'merged', pull_request: '9' }), says({ wait_for: 'merged', pull_request: 'own' }), says({ ...TOMORROW, put_in: 'Garage' }), says({ ...TOMORROW, put_in: 'House' })], replies: ['mine', 'the first'] })
  expect(await run($, 'once that is merged')).not.toContain("It isn't clear")
  expect(await run($, 'in Garage until tomorrow')).toContain('went to `House`')
  expect(asked.length).toBe(2)
})

test('a folder that two choices share picks neither: Claude reads the answer', async () => {
  const plex = ['homelab', 'homelab', 'tools'].map((folder, i) => ({ id: `p${i}`, title: 'Plex', folder }))
  const request: Request = { ...REQUEST, text: 'plex until tomorrow', sessions: [session('me'), ...plex] }
  const sent: string[] = []
  const $: any = { ui: { status() {} }, clock: { now: async () => NOW }, model: { complete: async ({ prompt }: any) => (sent.push(prompt), { isAnswered: true, text: says({ fits: [2, 3, 4], unclear: 'session' }) }) } }
  for (const reply of ['the homelab one', 'the tools one']) await throughClaude($, { ...request }, async () => reply)
  expect([sent[1]!.split('\n').at(-1), sent[3]!.split('\n').at(-1)]).toEqual(['Answered: "the homelab one"', 'Answered: "Plex" (session 4)'])
})

test('the question about sessions nobody named also names the others that a yes sets', () => {
  const { question } = read({ ...TOMORROW, sessions: [1, 2, 4] }, 'all but plex until tomorrow')
  expect(question).toBe('Do you mean these 3 sessions: "me", "NAS", "Fix the login"?')
})

test('a word that only looks like a no does not count as one', () => {
  for (const before of ['paint', 'the event', 'at noon']) expect(read({ ...TOMORROW, note: 'check it' }, `tomorrow, ${before} check it`).kind).toBe('ready')
})

test("another thing to wait for than today's matching finds: it asks, and no session waits for itself", async ($, on) => {
  const swapped = says({ wait_for: 'finishes', sessions: [nth('nas')], wait_session: nth('a') })
  const labels = ['When "Task 235" finishes, or Wednesday, December 30 at 9:00 PM', 'When "NAS" finishes, or Wednesday, December 30 at 9:00 PM']
  const { asked, tasks } = app(on, { answers: [swapped], replies: [labels[1]] })
  expect(await run($, '235 until NAS finishes')).toBe('Not snoozed: that could mean two times.\n\nYou typed: `235 until NAS finishes`')
  expect([asked[0]!.labels.slice(0, 2), tasks]).toEqual([labels, []])
})

test('a wait for a session, by its number in the list', () => {
  expect(read({ wait_for: 'finishes', wait_session: 2 }, 'until the nas is done')).toMatchObject({ at: at(30, 21), until: { what: 'finishes', session: { id: 'nas' } } })
})

test('when the clocks change, 3 days are the same hour, and 24 hours are 24 hours', () => {
  // The night before they change, in zones that do that.
  for (const now of [new Date(2027, 2, 13, 21).getTime(), new Date(2027, 2, 27, 21).getTime()]) {
    const day = new Date(now).getDate()
    expect(read({ after_minutes: 3 * 1440 }, 'for 3 days', now).at).toBe(new Date(2027, 2, day + 3, 21).getTime())
    expect(read({ after_minutes: 1440 }, 'a day', now).at).toBe(new Date(2027, 2, day + 1, 21).getTime())
    expect(read({ after_minutes: 1440 }, 'for 24h', now).at).toBe(now + 24 * HOUR)
  }
})

// Where sessions go.

for (const [put_in, goes] of [[null, 'Soon'], ['Later', 'Later'], ['Whenever', 'Whenever'], ['House', 'House']] as const) {
  test(`${put_in ? `"in ${put_in}"` : 'no section named'}: it goes to ${goes}`, async ($, on) => {
    const { did } = app(on, { answers: [says({ ...TOMORROW, sessions: [nth('a')], put_in })] })
    expect(await run($, `235 ${put_in ? `in ${put_in} ` : ''}until tomorrow`)).toContain(`- \`Task 235\`: went to \`${goes}\`. Then it `)
    expect(did).toEqual([`a to ${goes}`])
  })
}

test('a section you name is used without one called Now too, and nothing else moves there', async ($, on) => {
  const { did } = app(on, { names: ['House', 'Soon'], answers: [says({ ...TOMORROW, put_in: 'House' }), says(TOMORROW)] })
  expect(await run($, 'in House until tomorrow')).toContain('- `Write the plan`: went to `House`. Then it shows as unread.')
  expect(await run($, 'until tomorrow')).toContain('- `Write the plan`: shows as unread')
  expect(did).toEqual(['me to House'])
})

test('no section called Now: the reply names none, and says what a pinned session does', async ($, on) => {
  const pinned = says({ ...TOMORROW, sessions: [nth('pin')], put_in: 'Soon', move_to: 'House' })
  const noted = says({ ...TOMORROW, sessions: [nth('nas')], put_in: 'Soon', move_to: 'Later', note: 'check it' })
  app(on, { names: ['House', 'Soon', 'Later'], answers: [pinned, noted] })
  expect(await run($, 'shopping list in Soon until tomorrow: move to House')).toContain('- `Shopping list`: stays pinned, because the app unpins what it moves. Then it moves to `House`.')
  expect(await run($, 'nas in Soon until tomorrow: move to Later, check it')).toContain('- `NAS`: went to `Soon`. Then it moves to `Later` and gets your note.')
})

test('a sidebar that cannot be read: no section is offered', async ($, on) => {
  const { asked, tasks } = app(on, { refuse: { list_sections: 'No window is open.' }, answers: [says({ ...TOMORROW, put_in: 'Soon' })], replies: ['Soon'] })
  expect(await run($, 'until tomorrow, sooner if you can')).toBe('Not snoozed: the app said `No window is open`.\n\nYou typed: `until tomorrow, sooner if you can`')
  expect([asked, tasks]).toEqual([[], []])
})

test('pinned, nested or in a section of your own: it stays there', async ($, on) => {
  const { did } = app(on, { answers: [says({ ...TOMORROW, sessions: ['pin', 'n', 'h'].map(nth) })] })
  const text = await run($, 'shopping, helper and the hall until tomorrow')
  for (const stays of ['`Shopping list`: stays pinned', '`Helper`: stays under its parent', '`Paint the hall`: stays in `House`']) expect(text).toContain(stays)
  expect(did).toEqual([])
})

// If Claude can't be reached.

const NO_ANSWERS: [string, unknown][] = [
  ['is switched off', undefined],
  ['takes too long', { isAnswered: false, reason: 'aborted' }],
  ['is out of usage', { isAnswered: false, reason: 'api-error', status: 429 }],
  ['is refused', new Error('No model.')],
  ['answers in words', 'I would snooze it until tomorrow.'],
  ['leaves something out', JSON.stringify({ sessions: [1] })],
  ['answers with a wrong kind of value', says({ sessions: ['1'] as never })],
  ['answers with a wait that is none', says({ wait_for: 'closed' as never })],
  ['answers null', 'null'],
]
for (const [what, answer] of NO_ANSWERS) {
  test(`Claude ${what}: today's matching reads the line, and if that can't, the reply says so`, async ($, on) => {
    const { due, sent, asked, shown } = app(on, { answers: [answer, answer] })
    expect(await run($, '235 overnight: check it')).toContain('- `Task 235`: went to `Soon`. Then it moves to `Now` and gets your note.')
    expect(due()).toEqual([at(24, 8)])
    expect(await run($, 'hide this for a bit')).toBe(
      "Not snoozed: Claude couldn't be reached.\nType when it should come back, such as overnight, until 8am, Friday or in 3 hours.\n\nYou typed: `hide this for a bit`",
    )
    expect([due().length, sent.length, asked, shown.at(-1)]).toEqual([1, 2, [], undefined])
  })
}

test("Claude can't be reached for your answer: nothing is set", async ($, on) => {
  const { tasks, asked } = app(on, { answers: [says({ unclear: 'time' })], replies: ['tomorrow'] })
  expect(await run($, 'hide this for a bit')).toBe("Not snoozed: Claude couldn't be reached to read your answer.\n\nYou typed: `hide this for a bit`")
  expect([tasks, asked.length]).toEqual([[], 1])
})

// The reply when nothing was set.

/** How many sentences it has, apart from what was typed. What's in code marks or quotes is someone else's. */
const sentencesIn = (text: string) => text.split('\n\nYou typed:')[0]!.replace(/`[^`]*`|"[^"]*"/g, 'x').match(/[.?!](?=\s|$)/g)?.length ?? 0

for (const [what, typed, options] of [
  ['a closed question', 'hide this', { answers: [says({ unclear: 'time' })] }],
  ['a question that stays open', 'hide this', { answers: [says({ unclear: 'wait' }), says({ unclear: 'wait' })], replies: ['later on'] }],
  ['a time that has gone', 'yesterday', { answers: [says({ unclear: 'gone' }), says({ date: '2020-01-01', time: '08:00' })], replies: ['last year'] }],
  ['a section that stays missing', 'in Attic. Or Shed. until tomorrow', { answers: [says({ ...TOMORROW, put_in: 'Attic. Or Shed.' }), says({ ...TOMORROW, put_in: 'Attic. Or Shed.' })], replies: ['Attic'] }],
  ['no Claude, and an hour that could be two', '235 at 8', {}],
  ['no Claude, and half a time', 'the day after tomorrow', {}],
  ['no Claude, and a time that has gone', 'this evening: check it', {}],
  ['the app refusing with a whole story', 'overnight', { refuse: { create_scheduled_task: 'The schedule is full. Remove a task first. Then try again.' } }],
  ['a sidebar that cannot be read', 'overnight: move to House', { refuse: { list_sections: 'No window is open. Open one.' } }],
  ['a session with no pull request', 'until the PR is merged', { answers: [says({ wait_for: 'merged', pull_request: 'own' })], refuse: { get_status: 'Nothing is bound. Bind it.' } }],
  ['sessions that only move, and cannot', 'shopping and helper to Soon', { answers: [says({ sessions: [nth('pin'), nth('n')], put_in: 'Soon' })] }],
  ['a nested session that should only move', 'Helper to House tomorrow', { names: ['House', 'Soon'], answers: [says({ ...TOMORROW, sessions: [nth('n')], move_to: 'House' })] }],
] as [string, string, Parameters<typeof app>[1]][]) {
  test(`${what}: the reply is at most 2 sentences, the reason first, and then what was typed`, async ($, on) => {
    const { tasks, did } = app(on, options)
    const text = await run($, typed)
    const [first, ...more] = text.split('\n\nYou typed: ')[0]!.split('\n')
    expect(first).toMatch(/^Not snoozed: \S/)
    expect([sentencesIn(first!), more.length <= 1, sentencesIn(text) <= 2]).toEqual([1, true, true])
    expect(text.endsWith(`\n\nYou typed: \`${typed}\``)).toBe(true)
    expect([tasks, did]).toEqual([[], []])
  })
}
