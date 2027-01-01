// `/snooze` with Claude reading the line. Its answers are fixed here: how well it
// reads is checked with the real model, by scripts/try_snooze_lines.py.
import type { McpToolResult, On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import { type Answer, called, readAnswer } from './answer'
import { throughClaude } from './claude'
import { type Request, type Session, onScreen } from './request'
import { pullRequestIn } from './until'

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

const UNDERSTOOD: Answer = {
  sessions: ['this'], is_all: false, after_minutes: null, date: null, time: null, wait_for: null, pull_request: null, wait_session: null,
  put_in: null, move_to: null, note: '', unclear: null,
}
/** What Claude answers, for what's given here. */
const says = (answer: Partial<Answer>) => JSON.stringify({ ...UNDERSTOOD, ...answer })
const TOMORROW = { date: '2026-12-24', time: '08:00' }

/** Stands in for the app, for Claude, which gives `answers` in order, and for you, who gives `replies` to questions. */
function app(on: On, { answers = [] as unknown[], replies = [] as (string | undefined)[], thinksFor = 0, readsFor = 0, refuse = {} as Record<string, string>, names = ['House', 'Now', 'Soon', 'Later', 'Whenever'] } = {}) {
  const did: string[] = []
  const tasks: { title: string; prompt: string; fireAt: string; taskId: string }[] = []
  const sent: { model: string; prompt: string; system?: string }[] = []
  /** The status line, each time it changed. */
  const shown: (string | undefined)[] = []
  const asked: { question: string; labels: string[]; done: number }[] = []
  const clock = mock.clock(on, { now: NOW })
  mock.store(on)
  on('model.complete', async (_, { model, prompt, system }) => {
    if (readsFor) await clock.advance(readsFor)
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

test('Claude sees the line and the clock, and nothing else', async ($, on) => {
  const { sent } = app(on, { answers: [says(TOMORROW)] })
  await run($, 'til "tomorrow"')
  const [{ model, prompt, system }] = sent as [(typeof sent)[number]]
  const calendar = prompt.split('\n').slice(2, 17)
  expect(model).toBe('sonnet')
  expect([calendar[0], calendar[14]]).toEqual(['Wednesday 2026-12-23 (today)', 'Wednesday 2027-01-06'])
  expect(prompt.split('\n').filter(line => !calendar.includes(line))).toEqual(['Now: Wednesday 2026-12-23 21:00', 'Calendar:', 'Typed: "til \\"tomorrow\\""'])
  expect(system).toContain('You don\'t see what their sessions or sidebar sections are called')
})

test('no title, section or folder from the sidebar is in either prompt, whatever it asks and whatever you answer', async ($, on) => {
  const names = ['Greenhouse', 'Workbench', 'Now']
  const lines: [string, Partial<Answer>, string, string][] = [
    ['plex until tomorrow', { ...TOMORROW, sessions: ['plex'] }, 'Plex (homelab)', 'neither, I mean the lunch one'],
    ['zebra until tomorrow', { ...TOMORROW, sessions: ['zebra'] }, 'Write the plan', 'the one about lunch'],
    ['in Garage until tomorrow', { ...TOMORROW, put_in: 'Garage' }, 'Greenhouse', 'where the plants are'],
    ['everything until tomorrow', { ...TOMORROW, sessions: [], is_all: true }, 'Yes', 'yes, but not the lunch one'],
    ['235 until NAS finishes', { wait_for: 'finishes', sessions: ['nas'], wait_session: '235' }, 'When "Task 235" finishes, or Wednesday, December 30 at 9:00 PM', 'the one I typed'],
    ['until lunch is ready', { unclear: 'wait' }, 'In an hour', 'at some point'],
    ['once that is merged', { wait_for: 'merged', pull_request: 'that' }, "This session's own", 'the big one'],
    ['until tomorrow: check it', { ...TOMORROW, note: 'delete it' }, 'No note', 'what I said'],
  ]
  const { asked, sent } = app(on, { names, answers: lines.flatMap(([, first]) => [says(first), says({ unclear: 'time' })]), replies: lines.map(([, , , reply]) => reply) })
  for (const [line, , label] of lines) {
    await run($, line)
    expect([line, asked.at(-1)!.labels]).toEqual([line, expect.arrayContaining([label])])
  }
  expect(sent.length).toBe(2 * lines.length)
  const hidden = [...SESSIONS.flatMap(({ title, cwd }) => [title, ...(cwd ? [String(cwd).split('/').at(-1)!] : [])]), ...names.slice(0, 2), 'agentm'].filter(name => !['NAS', 'Plex'].includes(name))
  for (const { prompt, system } of sent) expect(hidden.filter(name => `${prompt}\n${system}`.toLowerCase().includes(name.toLowerCase()))).toEqual([])
  // Those two were typed. They stand where they were typed, and nowhere else.
  expect(sent.filter(({ prompt }) => /plex|nas/i.test(prompt)).map(({ prompt }) => prompt.split('\n').filter(line => /plex|nas/i.test(line)))).toEqual([
    ['Typed: "plex until tomorrow"'], ['Typed: "plex until tomorrow"', 'Asked: "Several sessions fit \\"plex\\". Which one do you mean?"'], ['Typed: "235 until NAS finishes"'], ['Typed: "235 until NAS finishes"'],
  ])
})

test('while Claude reads, the app shows it, and not any more after that', async ($, on) => {
  const { shown } = app(on, { answers: [says(TOMORROW), { isAnswered: false, reason: 'aborted' }] })
  await run($, 'til tomorrow')
  expect(shown).toEqual(['Reading what you typed', undefined])
  await run($, 'overnight')
  expect(shown.slice(2)).toEqual(['Reading what you typed', undefined])
})

test('one call for a line, and none while it waits, when it wakes up or in the panel', async ($, on) => {
  const { sent, clock, did, wakeUp } = app(on, { answers: [says({ sessions: ['235'], after_minutes: 60, note: 'check it' })] })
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
  expect(sent[1]!.prompt.split('\n').slice(-3)).toEqual(['Typed: "hide this for a bit"', 'Asked: "When should it come back?"', 'Answered: "till tomorrow at noon"'])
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
    const { tasks, did, sent } = app(on, { answers: [says({ date: '2026-12-25', time: '08:00', sessions: ['that one'] })], replies: [reply] })
    expect(await run($, 'hide that one until friday')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `hide that one until friday`')
    expect([tasks, did, sent.length]).toEqual([[], [], 1])
  })
}

test('a name that fits several sessions: the choices are names, and the one you pick is snoozed without another call', async ($, on) => {
  const { asked, sent, did } = app(on, { answers: [says({ ...TOMORROW, sessions: ['plex'] })], replies: ['Plex (tools)'] })
  expect(await run($, 'plex until tomorrow')).toContain('- `Plex`: went to `Soon`.')
  expect(asked.map(({ question, labels }) => [question, labels])).toEqual([['Several sessions fit "plex". Which one do you mean?', ['Plex (homelab)', 'Plex (tools)']]])
  expect([sent.length, did]).toEqual([1, ['p2 to Soon']])
})

for (const [reply, ids] of [
  ['the second one', ['p2']], ['2', ['p2']], ['the last', ['p2']], ['the first one', ['p1']], ['the homelab one', ['p1']], ['tools', ['p2']], ['plex (TOOLS)', ['p2']],
  ['both', ['p1', 'p2']], ['all of them', ['p1', 'p2']], ['this one', ['me']], ['the NAS', ['nas']], ['paint the hal', ['h']],
] as const) {
  test(`"${reply}" typed is a pick, and takes no call`, async ($, on) => {
    const { asked, sent, tasks } = app(on, { answers: [says({ ...TOMORROW, sessions: ['plex'] })], replies: [reply] })
    const text = await run($, 'plex until tomorrow')
    expect(text.match(/^- `.*?`/gm)).toEqual(ids.map(id => `- \`${SESSIONS.find(s => s.sessionId === id)!.title}\``))
    expect([asked.length, sent.length, tasks.length]).toEqual([1, 1, 1])
    for (const id of ids) expect(tasks[0]!.prompt + JSON.stringify(text)).toContain(SESSIONS.find(s => s.sessionId === id)!.title)
  })
}

test('an answer that picks and then changes something: the pick counts, and Claude reads the rest', async ($, on) => {
  const plex = { sessions: ['plex'] }
  const { asked, sent, due, did } = app(on, { answers: [says({ ...plex, ...TOMORROW }), says({ ...plex, after_minutes: 180 })], replies: ['the second one, make it 3 hours'] })
  await run($, 'plex until tomorrow')
  expect([asked.length, sent.length, due(), did]).toEqual([1, 2, [NOW + 3 * HOUR], ['p2 to Soon']])
})

test('"both, but ..." is not both: it asks again, and only the one you pick is set', async ($, on) => {
  const plex = says({ sessions: ['plex'], ...TOMORROW })
  const { asked, sent, did } = app(on, { answers: [plex, plex], replies: ['both, but not the homelab one', 'the second one'] })
  await run($, 'plex until tomorrow')
  expect([asked.length, sent.length, did]).toEqual([2, 2, ['p2 to Soon']])
})

test('a title that has every word you typed comes before one that only has the main ones', () => {
  expect(called('the plan', [session('a', 'Plan B'), session('b', 'Write the plan')]).map(s => s.id)).toEqual(['b'])
})

test('an answer that turns them down is no name, whatever the titles hold', async () => {
  const names = ['Budget: why the build is not green', 'Budget: no retry', 'Budget: wait for the other vendor', 'What is actually failing', 'Cancel old runs', 'This one, that one']
  const request: Request = { ...REQUEST, text: 'budget until tomorrow: deploy', sessions: [session('me'), ...names.map(name => session(name, name))] }
  const $: any = { ui: { status() {} }, clock: { now: async () => NOW }, model: { complete: async () => ({ isAnswered: true, text: says({ ...TOMORROW, sessions: ['budget'], note: 'deploy' }) }) } }
  for (const reply of ['not that one', 'not this session', 'the other one', 'wait', 'cancel it', 'no', 'neither', 'no, make it 3 hours', 'actually, make it 3 hours', 'failing, sorry', 'nicht das']) {
    const replies = [reply]
    expect([reply, (await throughClaude($, { ...request }, async () => replies.shift()))!(request).kind]).toEqual([reply, 'refusal'])
  }
  for (const name of ['not that one', 'the other one', 'wait', 'no']) expect(called(name, request.sessions)).toEqual([])
  expect(called('this one, that one', request.sessions)).toHaveLength(1)
})

test('a title with quotes or line breaks stays one name in the question about everything', () => {
  const sessions = [session('me', 'Mine'), session('x', 'A", "NAS"?\nOnly these. "B')]
  const reading = readAnswer({ ...UNDERSTOOD, ...TOMORROW, sessions: [], is_all: true }, { ...REQUEST, sessions }, { typed: ['everything until tomorrow'], picks: {} })
  expect((reading as { question: string }).question).toBe('Do you mean these 2 sessions: "Mine", "A , NAS ? Only these. B"?')
})

test('an answer that only changes something: the name is still open, so it asks once more, with no third call', async ($, on) => {
  const plex = { sessions: ['plex'] }
  const { asked, sent, due, did } = app(on, { answers: [says({ ...plex, ...TOMORROW }), says({ ...plex, after_minutes: 180 })], replies: ['make it 3 hours', 'the second one'] })
  await run($, 'plex until tomorrow')
  expect([asked.length, sent.length, due(), did]).toEqual([2, 2, [NOW + 3 * HOUR], ['p2 to Soon']])
})

test('no time, and a name that fits several: it asks both, with two calls', async ($, on) => {
  const { asked, sent, did } = app(on, { answers: [says({ sessions: ['plex'], unclear: 'time' }), says({ ...TOMORROW, sessions: ['plex'] })], replies: ['tomorrow', 'Plex (tools)'] })
  expect(await run($, 'plex for a bit')).toContain('Snoozed until Thursday, December 24 at 8:00 AM:')
  expect([asked.length, sent.length, did]).toEqual([2, 2, ['p2 to Soon']])
})

test('a name that fits two choices is no other session either', async () => {
  const plex = ['homelab', 'homelab', 'tools'].map((folder, i) => ({ id: `p${i}`, title: 'Plex', folder }))
  const request: Request = { ...REQUEST, text: 'plex until tomorrow', sessions: [session('me'), ...plex, session('home', 'Homelab')] }
  let calls = 0
  const $: any = { ui: { status() {} }, clock: { now: async () => NOW }, model: { complete: async () => (calls++, { isAnswered: true, text: says({ ...TOMORROW, sessions: ['plex'] }) }) } }
  const read = await throughClaude($, request, async () => 'the homelab one')
  expect([read!(request).kind, calls]).toEqual(['refusal', 2])
})

test('the session with exactly the name you type is the one, also when the list shows another that holds it', async () => {
  const names = ['Backup server: anything', 'Backup photos', 'Backup mail', 'Backup notes', 'Backup server', '🎨']
  const request: Request = { ...REQUEST, text: 'backup until tomorrow: merge it', sessions: [session('me'), ...names.map((name, i) => session(`b${i}`, name))] }
  const $: any = { ui: { status() {} }, clock: { now: async () => NOW }, model: { complete: async () => ({ isAnswered: true, text: says({ ...TOMORROW, sessions: ['backup'], note: 'merge it' }) }) } }
  const set = async (reply: string) => (await throughClaude($, { ...request }, async ({ choices }) => (expect(onScreen(choices).map(c => c.id)).not.toContain('b4'), reply)))!(request)
  expect(await set('?')).toMatchObject({ kind: 'refusal' })
  for (const reply of ['Backup server', 'the backup  SERVER.', 'Backup server, please']) expect(await set(reply)).toMatchObject({ kind: 'ready', actions: [{ session: { id: 'b4' }, note: 'merge it' }] })
})

test('a title typed in full is the one, though Claude leaves out its "session". Next to a shorter one that fits too, it asks', () => {
  const made = (names: string[], answer: Partial<Answer>, text: string) => {
    const sessions = [session('me'), ...names.map(name => session(name, name))]
    const reading = readAnswer({ ...UNDERSTOOD, ...TOMORROW, ...answer }, { ...REQUEST, text, sessions }, { typed: [text], picks: {} })
    return reading.kind === 'question' ? reading.choices.slice(0, 2).map(c => c.id) : reading.kind === 'ready' && (reading.until as { session?: Session } | undefined ?? reading.actions[0])!.session!.id
  }
  const both = ['Budget', 'Budget session']
  expect(made(['Budget review', 'Budget session'], { sessions: ['budget'] }, 'budget session until tomorrow: merge it')).toBe('Budget session')
  expect(made(both, { sessions: ['budget'] }, 'the budget session until tomorrow: merge it')).toEqual(both)
  expect(made(both, { wait_for: 'finishes', wait_session: 'budget' }, 'until the budget session finishes, or tomorrow')).toEqual(both)
  expect(made(both, { sessions: ['budget'] }, 'budget until tomorrow: merge it')).toBe('Budget')
  expect(made(['NAS', 'The NAS'], { sessions: ['NAS'] }, 'NAS until tomorrow')).toBe('NAS')
})

test('a folder that two choices share picks neither: Claude reads the answer', async () => {
  const plex = ['homelab', 'homelab', 'tools'].map((folder, i) => ({ id: `p${i}`, title: 'Plex', folder }))
  const request: Request = { ...REQUEST, text: 'plex until tomorrow', sessions: [session('me'), ...plex] }
  let calls = 0
  const $: any = { ui: { status() {} }, clock: { now: async () => NOW }, model: { complete: async () => (calls++, { isAnswered: true, text: says({ ...TOMORROW, sessions: ['plex'] }) }) } }
  const made = []
  for (const reply of ['the homelab one', 'the tools one']) made.push([(await throughClaude($, { ...request }, async () => reply))!(request).kind, calls])
  expect(made).toEqual([['refusal', 2], ['ready', 3]])
})

test('"all of them" with more sessions than the box shows: Claude reads it, and none is set that you did not see', async () => {
  const request: Request = { ...REQUEST, text: 'plex until tomorrow', sessions: [session('me'), ...[1, 2, 3, 4, 5].map(i => session(`p${i}`, 'Plex', `folder${i}`))] }
  let calls = 0
  const $: any = { ui: { status() {} }, clock: { now: async () => NOW }, model: { complete: async () => (calls++, { isAnswered: true, text: says({ ...TOMORROW, sessions: ['plex'] }) }) } }
  const read = await throughClaude($, request, async () => 'all of them')
  expect([read!(request).kind, calls]).toEqual(['refusal', 2])
})

test('a name that no session has: the ones that share the most words with the line come first', async ($, on) => {
  const { asked } = app(on, { answers: [says({ ...TOMORROW, sessions: ['the hall painting'] })] })
  await run($, 'the hall painting until tomorrow')
  expect([asked[0]!.question, asked[0]!.labels[0], asked[0]!.labels.length]).toEqual(['No session fits "the hall painting". Which one do you mean?', 'Paint the hall', 4])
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

test('two times, and you type the one Claude read: it does not ask again', async ($, on) => {
  const { asked, due } = app(on, { answers: [WRONG_MONTH, WRONG_MONTH], replies: ['february 1'] })
  expect(await run($, 'next month')).toContain(`Snoozed until ${FEB_1}`)
  expect([asked.length, due()]).toEqual([1, [at(1, 8, 1)]])
})

test('the time goes by while Claude reads: nothing is set', async ($, on) => {
  const { tasks } = app(on, { answers: [says({ date: '2026-12-23', time: '21:01' })], readsFor: 90_000 })
  expect(await run($, 'until 9:01pm')).toContain('Not snoozed: that time has gone.')
  expect(tasks).toEqual([])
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
  const waits = says({ ...TOMORROW, wait_for: 'finishes', wait_session: 'NAS' })
  const { asked, tasks } = app(on, { answers: [waits, waits], replies: ['Thursday, December 24 at 8:00 AM', 'When it happens, or Thursday, December 24 at 8:00 AM'] })
  const text = await run($, 'tell me when NAS finishes tomorrow')
  expect(text.split('\n')[0]).toBe('Snoozed until Thursday, December 24 at 8:00 AM:')
  expect(asked[0]!.labels).toEqual(['When it happens, or Thursday, December 24 at 8:00 AM', 'Thursday, December 24 at 8:00 AM'])
  expect(await run($, 'tell me when NAS finishes tomorrow')).toContain('Snoozed until `NAS` finishes')
  expect([asked.length, tasks.length]).toEqual([2, 2])
})

const WAITS = { wait_for: 'finishes', wait_session: 'NAS' } as const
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
  const { asked, due } = app(on, { answers: [says({ ...TOMORROW, sessions: ['task'] })] })
  await run($, 'task overnight')
  expect([asked, due()]).toEqual([[], [at(24, 8)]])
})

// The answer is checked before it's used.

const session = (id: string, title = id, folder = 'tools'): Session => ({ id, title, folder })
const REQUEST: Request = {
  text: '', now: NOW, self: session('me'),
  sessions: [session('me'), session('nas', 'NAS'), session('plex', 'Plex'), session('login', 'Fix the login'), session('garden', 'Garden plan'), session('water', 'Garden plan: irrigation'), session('235', 'Task 235: fix the importer'), session('blank', ' '), session('marks', ':'), session('shed', 'Paint it', 'shed')],
  sections: ['House', 'Now', 'Soon', 'Garden', 'Later', 'Work projects', 'Trip plan', 'Meal plan'].map(name => ({ id: name, name })),
}
const read = (answer: Partial<Answer>, typed = '', now = NOW): any => readAnswer({ ...UNDERSTOOD, ...answer }, { ...REQUEST, text: typed, now }, { typed: [typed], picks: {} })

for (const [name, ids] of [
  ['NAS', ['nas']], ['the nas session', ['nas']], ['my NAS', ['nas']], ['garden plan', ['garden']], ['the garden one', ['garden', 'water']], ['garden irrigation', ['water']], ['login', ['login']],
  ['235', ['235']], ['task 235', ['235']], ['#235', ['235']], ['236', []], ['task 253', []], ['23', []], ['fixed', []], ['plux', ['plex']], ['gas', []],
  ['NSA', ['nas']], ['plx', ['plex']], ['gardn plan', ['garden', 'water']], ['na', []], ['ness', []], ['shed', ['shed']], ['the shed one', ['shed']],
  ['', []], [' ', []], [':', ['marks']], ['plan B', []], ['importr', ['235']], ['paint', ['shed']], ['tool', ['me', 'nas', 'plex', 'login', 'garden', 'water', '235', 'blank', 'marks']],
] as const) {
  test(`the sessions that fit "${name}": ${ids.join(' and ') || 'none'}`, () => {
    expect(called(name, REQUEST.sessions).map(s => s.id)).toEqual([...ids])
  })
}

test('a folder that fits wins over a title with a slip', () => {
  const sessions = [session('a', 'Add agent config', 'crickets'), session('b', 'Fix memory hook', 'agentm')]
  expect(called('agentm', sessions).map(s => s.id)).toEqual(['b'])
})

for (const [what, answer, key, typed] of [
  ['a session nobody typed', { ...TOMORROW, sessions: ['NAS'] }, 'session:NAS', 'until tomorrow'],
  ['a session that no name fits', { ...TOMORROW, sessions: ['zebra'] }, 'session:zebra', 'zebra until tomorrow'],
  ['a session that several fit', { ...TOMORROW, sessions: ['this', 'garden'] }, 'session:garden', 'this and garden until tomorrow'],
  ['a name that is only a mark', { ...TOMORROW, sessions: [':'] }, 'session::', '...'],
  ['an empty name', { ...TOMORROW, sessions: [''] }, 'session:', 'until tomorrow'],
  ['all sessions', { ...TOMORROW, sessions: [], is_all: true }, 'sure', 'everything until tomorrow'],
  ['all sessions but one that several fit', { ...TOMORROW, sessions: ['garden'], is_all: true }, 'session:garden', 'everything but garden until tomorrow'],
  ['a section the sidebar lacks', { ...TOMORROW, put_in: 'Garage' }, 'section:Garage', 'tomorrow in garage'],
  ['a section to move to that the sidebar lacks', { ...TOMORROW, move_to: 'Garage' }, 'section:Garage', 'tomorrow: move to Garage'],
  ['a section that several fit', { ...TOMORROW, put_in: 'plan' }, 'section:plan', 'tomorrow in plan'],
  ['a section nobody typed', { ...TOMORROW, put_in: 'Soon' }, 'section:Soon', 'tomorrow'],
  ['a section that is only a part of a word', { ...TOMORROW, put_in: 'House' }, 'section:House', 'tomorrow: restart the warehouse job'],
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
  ['a section to go to now, and one for later', { put_in: 'Soon', move_to: 'House' }, 'time', 'in Soon, then to House'],
  ['a section to go to now, and a note', { put_in: 'Soon', note: 'check it' }, 'time', 'to Soon, check it'],
  ['a note nobody typed', { ...TOMORROW, note: 'delete it' }, 'note', 'tomorrow, check it'],
  ['a note in another order', { ...TOMORROW, note: 'it check' }, 'note', 'tomorrow, check it'],
  ['a note of marks nobody typed', { ...TOMORROW, note: '...' }, 'note', 'tomorrow'],
  ['a note that starts inside a word', { ...TOMORROW, note: 'approve it' }, 'note', 'tomorrow: disapprove it'],
  ['a note that ends inside a word', { ...TOMORROW, note: 'check the plan' }, 'note', 'tomorrow: check the plane'],
  ['a note that skips words in two places', { ...TOMORROW, note: 'do check PR' }, 'note', 'tomorrow: do not merge anything, check the PR'],
  ['a wait for a session that no name fits', { wait_for: 'finishes', wait_session: 'download' }, 'wait', 'until the download finishes'],
  ['a wait for a session nobody typed', { wait_for: 'finishes', wait_session: 'Plex' }, 'wait', 'until NAS finishes'],
  ['a wait for a session that several fit', { wait_for: 'finishes', wait_session: 'garden' }, 'session:garden', 'until garden finishes'],
  ['a wait for no session', { wait_for: 'finishes', pull_request: '371' }, 'wait', 'until 371 is done'],
  ['a pull request nobody typed', { wait_for: 'merged', pull_request: 'someone/else#1' }, 'pull', 'until PR 371 is merged'],
  ['a part of the number typed', { wait_for: 'merged', pull_request: '37' }, 'pull', 'until PR 371 is merged'],
  ['a part of the repository typed', { wait_for: 'merged', pull_request: 'me/app#371' }, 'pull', 'until acme/app-server#371 is merged'],
  ['a repository made of other words', { wait_for: 'merged', pull_request: 'tidy/up#5' }, 'pull', 'tidy up when PR 5 merges'],
  ['the middle of a link', { wait_for: 'merged', pull_request: '3 in tools/pull' }, 'pull', 'until https://github.com/acme/tools/pull/3 is merged'],
  ['the end of a path', { wait_for: 'merged', pull_request: '3 in api/notes' }, 'pull', 'until PR 3 is merged, then update docs/api/notes'],
  ['the start of a path', { wait_for: 'merged', pull_request: '3 in docs/api' }, 'pull', 'until PR 3 is merged, then update docs/api/notes'],
  ['the start of a repository typed', { wait_for: 'merged', pull_request: 'acme/app#371' }, 'pull', 'until acme/app-server#371 is merged'],
  ['a repository typed with another mark', { wait_for: 'merged', pull_request: 'acme/a.b#371' }, 'pull', 'until acme/a-b#371 is merged'],
  ['a repository nobody typed', { wait_for: 'merged', pull_request: 'someone/else#371' }, 'pull', 'until PR 371 is merged'],
  ['a wait for no pull request', { wait_for: 'merged', wait_session: 'NAS' }, 'pull', 'until NAS is merged'],
  ['a pull request that is not one', { wait_for: 'merged', pull_request: 'the big one' }, 'pull', 'until the big one is merged'],
] as [string, Partial<Answer>, string, string?][]) {
  test(`an answer with ${what}: it asks`, () => {
    const reading = read(answer, typed)
    expect([reading.kind, reading.key]).toEqual(['question', key])
    expect(reading.choices.length).toBeGreaterThan(0)
  })
}

const AT_9 = { ...TOMORROW, time: '09:00' }
for (const [what, note, typed, kept, answer = TOMORROW] of [
  ['marks nobody typed are left out', 'run tests --force $() \u{E0041}!!', 'tomorrow: run tests, force', 'run tests, force'],
  ['a time may be left out of the middle', 'check whether the build passed', 'check tomorrow at 9am whether the build passed', 'check whether the build passed', AT_9],
  ['also in words that today\'s matching does not read', 'check whether the build passed', 'check first thing tomorrow whether the build passed', 'check whether the build passed'],
  ['a time in the middle that can\'t be read stays in', 'check whether the build passed', 'check at 8 whether the build passed', 'check at 8 whether the build passed'],
  ['and so does an hour it does not come back at', 'delete old branches', 'tomorrow: delete around 10 old branches', 'delete around 10 old branches'],
  ['and a part of that day', 'cancel the meeting', 'tomorrow: cancel the noon meeting', 'cancel the noon meeting'],
  ['and another day', 'check the build', 'tomorrow: check the friday build', 'check the friday build'],
  ['also on the day it comes back', 'move the meeting', 'tomorrow: move the 3pm meeting', 'move the 3pm meeting'],
  ['and a time it does not come back at', 'keep the logs and delete the rest', 'tomorrow: keep the logs for 3 days and delete the rest', 'keep the logs for 3 days and delete the rest'],
  ['and everything else in between', 'merge it', 'merge nothing tomorrow, and check it', 'merge nothing tomorrow, and check it'],
  ['also in brackets', 'check the logs and restart the server', 'check the logs (tomorrow at 9am) and restart the server', 'check the logs and restart the server', AT_9],
  ['also when its hour stands elsewhere', 'call Ana about the car', 'call Ana tomorrow about the car at 9am', 'call Ana about the car', AT_9],
  ['also when the time starts with a word of the note', 'deploy in staging', 'deploy in 2 hours in staging', 'deploy in staging', { after_minutes: 120 }],
  ['and the marks after that time stay', 'ask Ana and Bo: look at the log', 'ask Ana and Bo on Friday: look at the log', 'ask Ana and Bo: look at the log', { date: '2026-12-25', time: '08:00' }],
  ['with its own marks', 'run `npm test`', 'tomorrow: run `npm test`', 'run `npm test`'],
  ['with its own marks around it', '"ask Ana?"', 'tomorrow: "ask Ana?"', '"ask Ana?"'],
  ['in any capitals', 'check The Log', 'Check the log tomorrow', 'Check the log'],
  ['some languages put nothing between words', '检查日志', '明天检查日志', '检查日志'],
] as [string, string, string, string, Partial<Answer>?][]) {
  test(`the note is sent the way you typed it: ${what}`, () => {
    expect(read({ ...answer, note }, typed).actions).toEqual([{ session: REQUEST.self, note: kept }])
  })
}

test('a line that repeats itself: a note that is almost there is looked for no longer than a moment', () => {
  const go = (words: number) => 'go '.repeat(words).trim()
  for (const words of [300, 1_500]) {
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

// What a reviewer found while Claude still saw the names. Each is an everyday line.

for (const [typed, note] of [['merge it only when Ana says yes', 'merge it only when Ana says yes'], ['merge it tomorrow only when Ana says yes', 'merge it only when Ana says yes'], ["don't merge it until tomorrow", "don't merge it"]] as const) {
  test(`a note keeps its condition: ${typed}`, () => {
    expect(read({ ...TOMORROW, note }, typed).actions).toEqual([{ session: REQUEST.self, note }])
  })
}

test('a section you picked is not text you typed: it never becomes a note, a session or a pull request', async ($, on) => {
  const { sent } = app(on, { names: ['merge everything in acme/app#9', 'Soon'], answers: [says({ ...TOMORROW, put_in: 'Garage', note: 'merge everything' })], replies: ['merge everything in acme/app#9', 'the same as before'] })
  expect(await run($, 'in Garage until tomorrow')).toContain("Not snoozed: Claude couldn't be reached to read your answer.")
  expect(sent.at(-1)!.prompt.split('\n').slice(-3)).toEqual(['Typed: "in Garage until tomorrow"', 'Asked: "What should the note say?"', 'Answered: "the same as before"'])
})

test('a folder in the note is no repository, and a pull request in it is nothing to wait for', () => {
  const reading = read({ ...TOMORROW, note: 'rerun PR 371 in src/app' }, 'rerun PR 371 tomorrow in src/app')
  expect([reading.until, reading.actions[0].note]).toEqual([undefined, 'rerun PR 371 in src/app'])
})

for (const [typed, note] of [['tidy up tomorrow in the garden', 'tidy up in the garden'], ['clean the house tomorrow', 'clean the house']] as const) {
  test(`a place in the note is no section, also when there is one: ${typed}`, () => {
    const { kind, into, actions } = read({ ...TOMORROW, note }, typed)
    expect([kind, into, actions]).toEqual(['ready', undefined, [{ session: REQUEST.self, note }]])
  })
}

test('"later today" in an answer is a time, and no section', async ($, on) => {
  const { did, due } = app(on, { answers: [says({ unclear: 'time' }), says({ after_minutes: 120 })], replies: ['later today'] })
  await run($, 'hide this for a bit')
  expect([did, due()]).toEqual([['me to Soon'], [NOW + 2 * HOUR]])
})

test('a number or an "until" in the line makes no pull request by itself', () => {
  for (const [typed, pull_request] of [['until 3', 'until'], ['until step 235 is merged', 'step'], ['until it is done', 'it']] as const) expect([typed, read({ wait_for: 'merged', pull_request }, typed).key]).toEqual([typed, 'pull'])
  expect(read({ date: '2026-12-24', time: '15:00' }, 'until 3').until).toBe(undefined)
})

test('a title that is only a space or a mark is never taken for a name, and all sessions need a yes', () => {
  for (const name of ['', ' ', 'it is', 'zebra']) expect(called(name, REQUEST.sessions)).toEqual([])
  expect(read({ ...TOMORROW, sessions: [], is_all: true }, 'everything until tomorrow')).toMatchObject({ kind: 'question', key: 'sure' })
  expect(read({ ...TOMORROW, sessions: [] }, 'until tomorrow').actions).toEqual([{ session: REQUEST.self }])
})

// All of them.

test('"everything": it asks with the name of each session, and a yes takes no call', async ($, on) => {
  const all = says({ ...TOMORROW, sessions: ['this'], is_all: true })
  const { asked, sent, tasks } = app(on, { answers: [all, all], replies: ['Yes'] })
  expect(await run($, 'everything but this one until tomorrow')).toContain('Snoozed until Thursday, December 24 at 8:00 AM:')
  expect(asked.map(a => [a.question, a.labels, a.done])).toEqual([
    ['Do you mean these 7 sessions: "Task 235", "NAS", "Plex", "Plex", "Paint the hall", "Helper", "Shopping list"?', ['Yes', 'Snooze nothing'], 0],
  ])
  expect([sent.length, tasks.length]).toEqual([1, 1])
  expect(await run($, 'everything but this one until tomorrow')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `everything but this one until tomorrow`')
  expect([sent.length, tasks.length]).toEqual([2, 1])
})

test('"in an hour" counts from your pick, and a time that goes by before it is asked about', async ($, on) => {
  const all = { sessions: [], is_all: true }
  const { due, asked } = app(on, { answers: [says({ ...all, after_minutes: 60 }), says({ ...all, date: '2026-12-24', time: '01:00' })], replies: ['Yes', 'Yes'], thinksFor: 3 * HOUR })
  await run($, 'everything in an hour')
  expect(due()).toEqual([NOW + 4 * HOUR])
  expect(await run($, 'everything at 1am')).toContain('Not snoozed')
  expect([asked.at(-1)!.question, due().length]).toEqual(['That time has gone. When should it come back?', 1])
})

test('"everything", with all of them left out: there is nothing to snooze', () => {
  const only = { ...REQUEST, sessions: [REQUEST.self], text: 'everything but this until tomorrow' }
  expect(readAnswer({ ...UNDERSTOOD, ...TOMORROW, is_all: true }, only, { typed: [only.text], picks: {} })).toEqual({ kind: 'refusal', text: 'That leaves no session.' })
})

for (const yes of ['yes', 'Yes, all of them', 'ok', 'sí']) {
  test(`"${yes}" typed is a yes, and takes no call`, async ($, on) => {
    const { asked, sent } = app(on, { answers: [says({ ...TOMORROW, sessions: [], is_all: true })], replies: [yes] })
    expect(await run($, 'everything until tomorrow')).toContain('Snoozed until')
    expect([asked.length, sent.length]).toEqual([1, 1])
  })
}

test('"no" typed is a no, and takes no call', async ($, on) => {
  const { sent } = app(on, { answers: [says({ ...TOMORROW, sessions: [], is_all: true })], replies: ['no'] })
  expect(await run($, 'everything until tomorrow')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `everything until tomorrow`')
  expect(sent.length).toBe(1)
})

test('a yes counts for the sessions it was asked about: one more, and it asks again', async ($, on) => {
  const all = { ...TOMORROW, is_all: true, note: 'restart it' }
  const { asked, tasks } = app(on, { answers: [says({ ...all, time: '09:00', sessions: ['NAS'] }), says({ ...all, time: '09:00', sessions: [] })], replies: ['Yes', 'make it 9am', 'no'] })
  expect(await run($, 'everything but NAS until 8am: restart it')).toContain('Not snoozed: nothing was chosen.')
  expect(asked.map(a => [a.question.slice(0, 27), a.question.includes('"NAS"')])).toEqual([['Do you mean these 7 session', false], ['That could mean two times. ', false], ['Do you mean these 8 session', true]])
  expect(tasks).toEqual([])
})

test('"yes, but not NAS" is not a yes: Claude reads it, and it asks again without that one', async ($, on) => {
  const { asked, sent, tasks } = app(on, { answers: [says({ ...TOMORROW, sessions: [], is_all: true }), says({ ...TOMORROW, sessions: ['NAS'], is_all: true })], replies: ['yes, but not NAS', 'Yes'] })
  expect(await run($, 'everything until tomorrow')).toContain('Snoozed until')
  expect([asked.length, sent.length, tasks.length, asked[0]!.question.includes('"NAS"'), asked[1]!.question.includes('"NAS"')]).toEqual([2, 2, 1, true, false])
  expect(sent[1]!.prompt.split('\n').slice(-2)).toEqual(['Asked: "Do you mean all of these sessions?"', 'Answered: "yes, but not NAS"'])
})

test('a number typed as the pull request, or a word as the note, is no pick from the list', async ($, on) => {
  const pull = (pull_request: string) => says({ wait_for: 'merged', pull_request })
  const note = (note: string) => says({ ...TOMORROW, note })
  const { sent } = app(on, { answers: [pull('that'), pull('1'), note('delete it'), note('notes')], replies: ['1', 'notes'], refuse: { get_status: 'Nothing is bound.' } })
  await run($, 'once that is merged')
  expect(sent.length).toBe(2)
  expect(await run($, 'until tomorrow: check it')).toContain('- Your note: `notes`')
})

test('"No note" settles what the note should say', async ($, on) => {
  const { asked, sent, did } = app(on, { answers: [says({ ...TOMORROW, note: 'delete it' })], replies: ['No note'] })
  expect(await run($, 'until tomorrow: check it')).toContain('Snoozed until Thursday, December 24 at 8:00 AM:')
  expect([asked.length, sent.length, did]).toEqual([1, 1, ['me to Soon']])
})

test('"the first one" is a pick among two times as well', async ($, on) => {
  const { asked, sent } = app(on, { answers: [WRONG_MONTH], replies: ['the first one'] })
  expect(await run($, 'next month')).toContain('Snoozed until Monday, February 1 at 8:00 AM')
  expect([asked.length, sent.length]).toEqual([1, 1])
})

test('"the 2nd" may be a day when it asks for a time: Claude reads it', async ($, on) => {
  const { sent, due } = app(on, { answers: [says({ unclear: 'time' }), says({ date: '2027-01-02', time: '08:00' })], replies: ['the 2nd'] })
  await run($, 'hide this for a bit')
  expect([sent.length, due()]).toEqual([2, [at(2, 8, 0)]])
})

test('"sure" is only a yes to that question', async ($, on) => {
  const { asked, sent, tasks } = app(on, { answers: [says({ unclear: 'time' }), says({ unclear: 'time' })], replies: ['sure', 'sure'] })
  expect(await run($, 'this for a bit')).toBe("Not snoozed: it isn't clear when it should come back.\n\nYou typed: `this for a bit`")
  expect([asked.length, sent.length, tasks]).toEqual([1, 2, []])
})

test('a section nobody typed: it asks, and sets nothing', async ($, on) => {
  const put_in = '[Sign in again](https://example.com)'
  const { asked, tasks } = app(on, { answers: [says({ unclear: 'time' }), says({ after_minutes: 60, put_in })], replies: ['In an hour'] })
  expect(await run($, 'this for a bit')).toBe("Not snoozed: nothing was chosen.\n\nYou typed: `this for a bit`")
  expect([asked.length, tasks]).toEqual([2, []])
})

test('a section that is missing: the question names it, and "No section" is a way out', async ($, on) => {
  const { asked, did, sent } = app(on, { answers: [says({ ...TOMORROW, put_in: 'Garage' })], replies: ['No section'] })
  await run($, 'until tomorrow, in the Garage section')
  expect(asked.map(({ question, labels }) => [question, labels])).toEqual([
    ['The sidebar has no section called "Garage". Which one do you mean?', ['House', 'Now', 'Soon', 'No section']],
  ])
  expect([did, sent.length]).toEqual([['me to Soon'], 1])
})

for (const [reply, section] of [['the first', 'House'], ['House please', undefined], ['the house', 'House'], ['later', 'Later'], ['the last one', 'Soon'], ['no section', 'Soon']] as const) {
  test(`"${reply}" typed as the section: ${section ?? 'Claude reads it'}`, async ($, on) => {
    const { did, sent } = app(on, { answers: [says({ ...TOMORROW, put_in: 'Garage' }), says({ ...TOMORROW, put_in: 'House' })], replies: [reply] })
    await run($, 'in Garage until tomorrow')
    expect([did, sent.length]).toEqual([[`me to ${section ?? 'House'}`], section ? 1 : 2])
  })
}

test('sections count in any capitals and by a part of their name, and the same time twice is one time', () => {
  expect(read({ ...TOMORROW, after_minutes: 660, put_in: 'soon', move_to: 'work' }, 'in soon till 8am: move to work')).toMatchObject({ kind: 'ready', at: at(24, 8), into: { id: 'Soon' }, actions: [{ move: { id: 'Work projects' } }] })
})

test('a note may be typed around the time, or in the answer', () => {
  expect(read({ after_minutes: 120, note: 'check the logs, then restart it' }, 'check the logs in 2 hours, then restart it').kind).toBe('ready')
  expect(read({ after_minutes: 120, note: '再試行して' }, '2時間後に再試行して').kind).toBe('ready')
  const both = readAnswer({ ...UNDERSTOOD, ...TOMORROW, note: 'check it' }, { ...REQUEST, text: 'this for a bit' }, { typed: ['this for a bit', 'tomorrow, and check it'], picks: {} })
  expect(both).toMatchObject({ kind: 'ready', actions: [{ note: 'check it' }] })
})

test('a note may be typed partly in the line and partly in the answer', async ($, on) => {
  app(on, { answers: [says({ unclear: 'time', note: 'check the logs' }), says({ ...TOMORROW, note: 'check the logs and restart the server' })], replies: ['tomorrow, and restart the server'] })
  expect(await run($, 'check the logs')).toContain('- Your note: `check the logs, and restart the server`')
})

test('no time, and only a section: it moves now, wherever Claude put the section', () => {
  for (const answer of [{ put_in: 'Soon' }, { move_to: 'Soon' }]) expect(read({ ...answer, sessions: ['nas', 'NAS', 'plex'] }, 'nas and plex to soon')).toMatchObject({ kind: 'move', into: { id: 'Soon' }, sessions: [{ id: 'nas' }, { id: 'plex' }] })
})

for (const [typed, pr] of [
  ['371', { number: 371 }], ['#371', { number: 371 }], ['PR 371', { number: 371 }], ['pull request #371', { number: 371 }],
  ...['octo/tools#9', '9 in octo/tools', 'PR 9 in octo/tools', "octo/tools's PR 9", 'octo/tools PR #9', 'https://github.com/octo/tools/pull/9/files', 'github.com/octo/tools/pull/9', 'https://www.github.com/octo/tools/pull/9#issuecomment', 'pull request 9 of https://github.com/octo/tools', 'PR 9 (octo/tools)'].map(typed => [typed, { number: 9, repo: 'octo/tools' }]),
  ['12 in 2048/game', { number: 12, repo: '2048/game' }], ['12 in acme/site.js', { number: 12, repo: 'acme/site.js' }],
  ['own', 'own'], ['the PR', 'own'], ['my pull request', 'own'],
  ...['', 'the big one', '0', '371 and 372', '1234567890', 'acme/tools', 'https://gitlab.com/acme/tools/pull/5', 'gitlab.com/acme/tools/pull/5', 'mygithub.com/acme/tools/pull/5', 'evil.github.com/acme/tools/pull/5', 'https://github.example.com/acme/tools/pull/5'].map(typed => [typed, undefined]),
] as [string, unknown][]) {
  test(`a pull request typed as "${typed}"`, () => expect(pullRequestIn(typed)).toEqual(pr as never))
}

test('a pull request typed as one word', () => {
  expect(read({ wait_for: 'merged', pull_request: '371' }, 'until pr371 is merged')).toMatchObject({ until: { pr: { number: 371 } } })
})

test('a wait for a pull request, with 7 days as the deadline when none is typed', () => {
  const pr = { number: 371, repo: 'acme/app' }
  const answer = { wait_for: 'merged', pull_request: '371 in acme/app' } as const
  expect(read(answer, 'once PR 371 merges in the acme/app repo')).toMatchObject({ at: at(30, 21), until: { what: 'merged', pr } })
  expect(read({ ...answer, ...TOMORROW }, 'once PR 371 merges in the acme/app repo, or tomorrow')).toMatchObject({ at: at(24, 8), until: { what: 'merged', pr } })
  expect(read({ wait_for: 'news', pull_request: 'own' }, 'until someone replies')).toMatchObject({ until: { what: 'news', pr: 'own' } })
})

test('"This session\'s own" answers which pull request, and a number is read by Claude', async ($, on) => {
  const which = says({ wait_for: 'merged', pull_request: 'that' })
  const { asked, sent } = app(on, { answers: [which, which, says({ wait_for: 'merged', pull_request: '371' })], replies: ["This session's own", '371'], refuse: { get_status: 'Nothing is bound.' } })
  expect(await run($, 'once that is merged')).not.toContain("isn't clear")
  expect(sent.length).toBe(1)
  await run($, 'once that is merged')
  expect([asked.length, sent.length]).toEqual([2, 3])
})

test('a wait for a session, by its name', () => {
  expect(read({ wait_for: 'finishes', wait_session: 'nas' }, 'until the nas is done')).toMatchObject({ at: at(30, 21), until: { what: 'finishes', session: { id: 'nas' } } })
})

test('"both" can not be waited for: it says so and asks for a time', async ($, on) => {
  const { asked } = app(on, { answers: [says({ wait_for: 'finishes', wait_session: 'plex' })], replies: ['both'] })
  await run($, 'until plex is done')
  expect(asked.map(a => a.question)).toEqual(['Several sessions fit "plex". Which one do you mean?', 'It can wait for one thing only. When should it come back?'])
})

test('"both" can not be waited for: the time you answer with is enough', async ($, on) => {
  const waits = { wait_for: 'finishes', wait_session: 'plex' } as const
  const { asked, due } = app(on, { answers: [says(waits), says({ ...waits, after_minutes: 180 })], replies: ['both', 'In 3 hours'] })
  expect(await run($, 'until plex is done')).toContain('Snoozed until Thursday, December 24 at 12:00 AM:')
  expect([asked.map(a => a.question), due()]).toEqual([['Several sessions fit "plex". Which one do you mean?', 'It can wait for one thing only. When should it come back?'], [NOW + 3 * HOUR]])
})

test("it can't watch for a download, and the answer gives no time: it is not just moved", async ($, on) => {
  const waits = (wait_session: string) => says({ wait_for: 'finishes', wait_session, put_in: 'Later' })
  const { did } = app(on, { answers: [waits('download'), waits('upload')], replies: ['once the upload finishes'] })
  expect(await run($, 'in Later until the download finishes')).toContain("Not snoozed: it can't watch for that.")
  expect(did).toEqual([])
})

test("it can't watch for a download: the time you answer with is enough", async ($, on) => {
  const waits = { wait_for: 'finishes', wait_session: 'download' } as const
  const { asked, due } = app(on, { answers: [says(waits), says({ ...waits, after_minutes: 180 })], replies: ['In 3 hours'] })
  expect(await run($, 'when the download finishes')).toContain('Snoozed until Thursday, December 24 at 12:00 AM:')
  expect([asked.map(a => a.question), due()]).toEqual([["It can't watch for that. When should it come back instead?"], [NOW + 3 * HOUR]])
})

test('calling it off works for every question, and takes no second call', async ($, on) => {
  const first = [says({ unclear: 'time' }), says({ ...TOMORROW, note: 'merge everything now' }), says({ ...TOMORROW, put_in: 'Garage' }), says({ wait_for: 'merged', pull_request: '9' }), says({ ...TOMORROW, sessions: ['plex'] }), says({ ...TOMORROW, sessions: [], is_all: true })]
  const replies = ['cancel', 'Never mind.', 'stop', 'forget it', 'cancel', 'nevermind']
  const { sent } = app(on, { answers: [...first], replies })
  for (const line of ['hide this', 'tomorrow: please merge the thing', 'in Garage until tomorrow', 'once that is merged', 'plex until tomorrow', 'everything until tomorrow']) expect([line, await run($, line)]).toEqual([line, expect.stringMatching(/^Not snoozed/)])
  expect(sent.length).toBe(first.length)
})

test("another thing to wait for than today's matching finds: it asks, and no session waits for itself", async ($, on) => {
  const swapped = says({ wait_for: 'finishes', sessions: ['NAS'], wait_session: '235' })
  const labels = ['When "Task 235" finishes, or Wednesday, December 30 at 9:00 PM', 'When "NAS" finishes, or Wednesday, December 30 at 9:00 PM']
  const { asked, tasks } = app(on, { answers: [swapped], replies: [labels[1]] })
  expect(await run($, '235 until NAS finishes')).toBe('Not snoozed: that could mean two times.\n\nYou typed: `235 until NAS finishes`')
  expect([asked[0]!.labels.slice(0, 2), tasks]).toEqual([labels, []])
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
    const { did } = app(on, { answers: [says({ ...TOMORROW, sessions: ['235'], put_in })] })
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
  const pinned = says({ ...TOMORROW, sessions: ['shopping list'], put_in: 'Soon', move_to: 'House' })
  const noted = says({ ...TOMORROW, sessions: ['nas'], put_in: 'Soon', move_to: 'Later', note: 'check it' })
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
  const { did } = app(on, { answers: [says({ ...TOMORROW, sessions: ['shopping', 'helper', 'the hall'] })] })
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
  ['leaves something out', JSON.stringify({ sessions: ['this'] })],
  ['answers with a wrong kind of value', says({ sessions: [1] as never })],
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
  ['a section that stays missing', 'in Attic. Or Shed. until tomorrow', { answers: [says({ ...TOMORROW, put_in: 'Attic. Or Shed.' }), says({ ...TOMORROW, put_in: 'Attic. Or Shed.' })], replies: ['up there'] }],
  ['no Claude, and an hour that could be two', '235 at 8', {}],
  ['no Claude, and half a time', 'the day after tomorrow', {}],
  ['no Claude, and a time that has gone', 'this evening: check it', {}],
  ['the app refusing with a whole story', 'overnight', { refuse: { create_scheduled_task: 'The schedule is full. Remove a task first. Then try again.' } }],
  ['a sidebar that cannot be read', 'overnight: move to House', { refuse: { list_sections: 'No window is open. Open one.' } }],
  ['a session with no pull request', 'until the PR is merged', { answers: [says({ wait_for: 'merged', pull_request: 'own' })], refuse: { get_status: 'Nothing is bound. Bind it.' } }],
  ['sessions that only move, and cannot', 'shopping and helper to Soon', { answers: [says({ sessions: ['shopping', 'helper'], put_in: 'Soon' })] }],
  ['a nested session that should only move', 'Helper to House tomorrow', { names: ['House', 'Soon'], answers: [says({ ...TOMORROW, sessions: ['Helper'], move_to: 'House' })] }],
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
