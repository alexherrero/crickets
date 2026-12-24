import type { McpToolResult, On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import { promptFor } from './snooze'

const NOW = new Date(2026, 11, 23, 21, 0).getTime()
const HOUR = 3_600_000

type Row = Record<string, unknown>
const SELF = { sessionId: 'self-id', title: 'Write the snooze command', cwd: '/code/crickets/.claude/worktrees/x' }
const OTHERS: Row[] = [
  { sessionId: 'a', title: 'Task 235', cwd: '/code/agentm' },
  { sessionId: 'b', title: 'Task 214 -&gt; done', cwd: '/code/agentm', state: 'idle' },
  { sessionId: 'n', title: 'Helper', cwd: '/code/agentm', nestedUnder: 'a' },
  { sessionId: 'r', title: 'Nightly check', cwd: '/code/sherwood', state: 'unread', scheduledTaskId: 'nightly' },
  // The app leaves the state out when it can't say.
  { sessionId: 's', title: 'Backup report', cwd: '/code/homelab', scheduledTaskId: 'backup' },
]
const SECTIONS = [
  { id: 'cg-1', kind: 'manual', name: 'House' },
  { id: 'recent', kind: 'builtin', name: 'Recent' },
]

const said = (text: string, isError = false): { value: McpToolResult } => ({ value: { content: [{ type: 'text', text }], isError } })

/** Stands in for the app. `refuse` names a tool, or a tool and a session, that says no. */
function app(
  on: On,
  {
    refuse = {},
    answers = [],
    saved = 'This task was saved in Bypass permissions mode because this session is in it.',
    defaultMode = 'default',
    thinksFor = 0,
    sections = SECTIONS,
  }: {
    refuse?: Record<string, string>
    answers?: (string | undefined)[]
    saved?: string
    /** Null: the settings can't be read. */
    defaultMode?: string | null
    thinksFor?: number
    sections?: typeof SECTIONS
  } = {},
) {
  const calls: { tool: string; args: any }[] = []
  const refused: { tool: string; args: any }[] = []
  const asked: { question: string; labels: string[] }[] = []
  const clock = mock.clock(on, { now: NOW })
  mock.store(on)
  on('command.register', () => ({ value: { command: 'snooze' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('settings.read', () => {
    if (defaultMode === null) throw new Error('No settings.')
    return { value: { permissions: { defaultMode } } }
  })
  on('prompt.submit', (_, e) => ({ text: e.text, context: e.context }))
  on('mcp.call', (_, { tool, args }) => {
    const id = (args.session_id ?? (args.session_ids as string[] | undefined)?.[0] ?? args.taskId) as string | undefined
    const no = refuse[`${tool} ${id}`] ?? refuse[tool]
    if (no) {
      refused.push({ tool, args })
      return said(no, true)
    }
    calls.push({ tool, args })
    const found = id === 'self' ? SELF : [SELF, ...OTHERS].find(row => row.sessionId === id)
    const tasks = calls.filter(c => c.tool === 'create_scheduled_task').map(c => ({ taskId: c.args.taskId }))
    const text = { list_scheduled_tasks: [{ taskId: 'nightly' }, ...tasks], get_session: found, list_sessions: OTHERS, list_sections: sections, create_scheduled_task: saved }[tool] ?? 'ok'
    return said(JSON.stringify(text))
  })
  // The app's question dialog. An answer left undefined is a dismissed one, and
  // an empty one is a dialog that closed because nobody was there.
  on('tool.call', { tool: 'AskUserQuestion' }, async (_, e) => {
    const { question, options } = e.questions[0]!
    asked.push({ question, labels: options.map(o => o.label) })
    await clock.advance(thinksFor)
    const answer = answers.shift()
    if (answer === undefined) return { deny: 'dismissed' }
    if (!answer) return { result: { questions: e.questions, answers: {}, afkTimeoutMs: 60_000 } }
    return { result: { questions: e.questions, answers: { [question]: answer } } }
  })
  /** What was done, leaving out what was only looked up. */
  const done = () => calls.filter(c => !/^(get|list)_/.test(c.tool))
  return { done, refused, asked, clock }
}

const run = async ($: any, args: string) => (await $.command.run({ command: 'snooze', args })).text as string

/** The one snooze that is waiting, by the task that was made for it. */
const taskOf = (calls: { tool: string; args: any }[]) => calls.find(c => c.tool === 'create_scheduled_task')!.args

/** The wake-up run: the app starts a session with the task's prompt. */
const wakeUp = ($: any, prompt: string, kind = 'scheduled-trigger') =>
  $.prompt.submit({ text: `<scheduled-task name="x" file="/y">\n${prompt}\n</scheduled-task>`, origin: { kind }, wait: false })

test('one task is set for all the sessions, and the reply says what will happen', async ($, on) => {
  const { done } = app(on)
  const text = await run($, '235, 214 until 8am: move to House, then check the *results*')
  expect(text).toBe(
    [
      'Snoozed until Thursday, December 24 at 8:00 AM:',
      '- `Task 235`: moves to `House` and gets your note',
      '- `Task 214 -> done`: moves to `House` and gets your note',
      '- Your note: `check the *results*`',
      '',
      'The app has to be open and the Mac awake then. If not, it happens as soon as they are.',
    ].join('\n'),
  )
  expect(done().map(c => c.tool)).toEqual(['create_scheduled_task'])
  const task = taskOf(done())
  expect(new Date(task.fireAt).getTime()).toBe(NOW + 11 * HOUR)
  expect(task.title).toBe('Snooze: Task 235, Task 214 -> done')
  // What the sessions and the note say stays out of a prompt that a model could read.
  expect(task.prompt).not.toContain('235')
  expect(task.prompt).not.toContain('results')
})

test('a wake-up run does the work, calls no model and tidies up after itself', async ($, on) => {
  const { done, clock } = app(on)
  await run($, '235, 214 overnight: move to House, then check it')
  await run($, 'Helper in 2 hours')
  const [first, second] = done().map(c => c.args)
  const before = done().length

  expect((await wakeUp($, first.prompt)).drop).toBeTruthy()
  const did = done().slice(before)
  expect(did.map(c => [c.tool, c.args.session_id ?? c.args.session_ids[0]])).toEqual([
    ['move_sessions', 'a'],
    ['send_message', 'a'],
    ['move_sessions', 'b'],
    ['send_message', 'b'],
  ])
  expect(did[0]!.args.section_id).toBe('cg-1')
  expect(did[1]!.args.message).toContain('set on Wednesday, December 23 at 9:00 PM')
  expect(did[1]!.args.message).toContain('\n\ncheck it\n\n')

  await clock.advance(10_000)
  expect(done().slice(before + 4)).toEqual([{ tool: 'archive_session', args: { session_id: 'self', reason: 'The snooze is done.' } }])

  const later = done().length
  expect((await wakeUp($, second.prompt)).drop).toBeTruthy()
  expect(done()[later]).toEqual({ tool: 'set_unread', args: { session_id: 'n', unread: true } })
  await clock.advance(10_000)
  // The app won't let a run remove its own task, so it removes the one before it.
  expect(done().filter(c => c.tool === 'delete_scheduled_task').map(c => c.args.taskId)).toEqual([first.taskId])
})

test('a second run of the same snooze does nothing more', async ($, on) => {
  const { done } = app(on)
  await run($, '235 overnight: check it')
  const { prompt } = taskOf(done())
  await wakeUp($, prompt)
  await wakeUp($, prompt)
  expect(done().filter(c => c.tool === 'send_message').length).toBe(1)
})

test('what fails is reported, and the rest still happens', async ($, on) => {
  const { done, clock } = app(on, {
    refuse: { 'move_sessions a': 'No section `House`.', 'send_message b': 'That session is [gone](https://example.com).' },
  })
  await run($, '235, 214 overnight: move to House, then check it')
  const before = done().length
  const { drop, context } = await wakeUp($, taskOf(done()).prompt)
  expect(drop).toBe(undefined)
  expect(context).toEqual([
    [
      '```',
      "The snooze due Thursday, December 24 at 8:00 AM didn't do everything:",
      "- Task 235: It wasn't moved to House: No section 'House'.",
      "- Task 214 -> done: It didn't get your note: That session is [gone](https://example.com).",
      '```',
    ].join('\n'),
  ])
  await clock.advance(60_000)
  // The run stays open, and its task stays too: removing it would archive the run.
  expect(done().slice(before).map(c => [c.tool, c.args.session_id ?? c.args.session_ids[0]])).toEqual([
    ['send_message', 'a'],
    ['move_sessions', 'b'],
  ])
})

test('a session that could not be marked unread is reported beside one that was', async ($, on) => {
  const { done } = app(on, { refuse: { 'set_unread a': 'It is gone.' } })
  await run($, '235, 214 overnight')
  const { context } = await wakeUp($, taskOf(done()).prompt)
  expect(context?.[0]).toContain("- Task 235: It wasn't marked unread: It is gone.\nDone as asked: Task 214 -> done\n")
})

test('old tasks are cleared one by one, but never the one of a snooze that failed', async ($, on) => {
  const refuse: Record<string, string> = { 'send_message b': 'It is gone.' }
  const { done, clock } = app(on, { refuse })
  const ran: string[] = []
  for (const text of ['235 overnight: one', '214 overnight: two', '235 overnight: three', '235 overnight: four']) {
    await run($, text)
    const task = done().filter(c => c.tool === 'create_scheduled_task').at(-1)!.args
    ran.push(task.taskId)
    if (ran.length === 1) refuse[`delete_scheduled_task ${task.taskId}`] = 'It is already gone.'
    await wakeUp($, task.prompt)
    await clock.advance(10_000)
  }
  // The first can't be removed, the second failed and the last is the run's own.
  expect(done().filter(c => c.tool === 'delete_scheduled_task').map(c => c.args.taskId)).toEqual([ran[2]])
})

test('a run whose snooze is gone says so', async ($, on) => {
  const { done } = app(on)
  const { drop, context } = await wakeUp($, promptFor('gone-1'))
  expect(drop).toBe(undefined)
  expect(context?.[0]).toContain('its record is gone')
  expect(done()).toEqual([])
})

test('a run that breaks off says so', async ($, on) => {
  on('prompt.submit', (_, e) => ({ text: e.text, context: e.context }))
  on('store.get', () => ({ deny: 'The records are locked.' }))
  const { drop, context } = await wakeUp($, promptFor('some-1'))
  expect(drop).toBe(undefined)
  expect(context?.[0]).toContain('This snooze stopped part-way: ')
})

test('a prompt that only looks like a wake-up run is left alone', async ($, on) => {
  const { done } = app(on)
  await run($, '235 overnight: check it')
  const before = done().length
  const { drop, context } = await wakeUp($, taskOf(done()).prompt, 'composer')
  expect(drop).toBe(undefined)
  expect(context).toBe(undefined)
  expect((await wakeUp($, 'Check the nightly run')).drop).toBe(undefined)
  expect(done().length).toBe(before)
})

test('when the app will not set the task, nothing is snoozed and it says why', async ($, on) => {
  const { refused } = app(on, { refuse: { create_scheduled_task: 'The schedule is full.' } })
  expect(await run($, '235 overnight')).toBe('Nothing was snoozed. The app said: `The schedule is full.`')
  // The record went too, so a run for it would find nothing.
  expect((await wakeUp($, refused[0]!.args.prompt)).context?.[0]).toContain('its record is gone')
})

test('it asks until nothing is unclear', async ($, on) => {
  const { asked, done } = app(on, { answers: ['Task 235', 'House'] })
  const text = await run($, 'task overnight: move to Hose')
  expect(asked.map(a => a.labels)).toEqual([
    ['Task 235', 'Task 214 -> done'],
    ['House', "None, it's part of the note"],
  ])
  expect(text).toContain('- `Task 235`: moves to `House`')
  expect(done().length).toBe(1)
})

test('a long list of sessions keeps the best matches, and one of sections keeps "none"', async ($, on) => {
  const sections = ['House', 'Later', 'Now', 'Soon'].map((name, i) => ({ id: `cg-${i}`, kind: 'manual', name }))
  const { asked } = app(on, { answers: [undefined, undefined], sections })
  await run($, 'write task helper overnight')
  await run($, '235 overnight: move to Hose')
  expect(asked.map(a => a.labels)).toEqual([
    ['Write the snooze command', 'Task 235', 'Task 214 -> done', 'Helper'],
    ['House', 'Later', 'Now', "None, it's part of the note"],
  ])
})

test('an answer that is typed is used as typed, and shown so when it fits nothing', async ($, on) => {
  const { done } = app(on, { answers: ['214', '[a](https://example.com) `b`'] })
  expect(await run($, 'task overnight')).toContain('- `Task 214 -> done`: shows as unread')
  expect(await run($, 'task overnight')).toBe("Nothing was snoozed. No session matches `[a](https://example.com) 'b'`.")
  expect(done().length).toBe(1)
})

test('choices that share a name can still be told apart', async ($, on) => {
  const sections = ['Later', 'Later (3)', 'Later'].map((name, i) => ({ id: `cg-${i}`, kind: 'manual', name }))
  const { asked, done } = app(on, { answers: ['Later (2)'], sections })
  await run($, '235 overnight: move to Lat')
  expect(asked[0]!.labels).toEqual(['Later', 'Later (3)', 'Later (2)', "None, it's part of the note"])
  await wakeUp($, taskOf(done()).prompt)
  expect(done().at(-1)!.args.section_id).toBe('cg-2')
})

test('one choice comes with a way to stop', async ($, on) => {
  const { asked, done } = app(on, { answers: ['Snooze nothing', "None, it's part of the note"], sections: [] })
  expect(await run($, '235 overnight: move to House')).toBe('Nothing was snoozed.')
  expect(asked[0]!.labels).toEqual(["None, it's part of the note", 'Snooze nothing'])
  expect(done()).toEqual([])
  expect(await run($, '235 overnight: move to House')).toContain('- `Task 235`: gets your note')
})

test('a session goes by its repository too, also when it works in a worktree', async ($, on) => {
  app(on)
  expect(await run($, 'crickets overnight')).toContain('- `Write the snooze command`: shows as unread')
})

for (const [what, answer] of [['dismissed', undefined], ['left unanswered', '']] as const) {
  test(`a question that is ${what} snoozes nothing`, async ($, on) => {
    const { asked, done } = app(on, { answers: [answer, answer] })
    expect(await run($, 'task overnight')).toBe('Nothing was snoozed.')
    expect(asked.length).toBe(1)
    expect(done()).toEqual([])
  })
}

test('"in 10 minutes" counts from the answer to a question', async ($, on) => {
  const { done } = app(on, { answers: ['Task 235'], thinksFor: HOUR })
  await run($, 'task in 10 minutes')
  expect(new Date(taskOf(done()).fireAt).getTime()).toBe(NOW + HOUR + 600_000)
})

test('a nested session is not moved, but still gets its note', async ($, on) => {
  const { done } = app(on)
  const why = "because it's nested under another session, and the app won't move those."
  expect(await run($, 'Helper overnight: move to House')).toBe(`Nothing was snoozed.\n- \`Helper\`: left out, ${why}`)
  expect(done()).toEqual([])
  const text = await run($, 'Helper overnight: move to House, check it')
  expect(text).toContain(`- \`Helper\`: gets your note\n- \`Helper\`: not moved, ${why}\n`)
})

test('without the desktop app it says so, and sets nothing', async ($, on) => {
  mock.store(on)
  on('mcp.call', () => {
    throw new Error('No such server.')
  })
  expect(await run($, 'overnight')).toBe('/snooze works in the Claude desktop app. Nothing was snoozed.')
})

test("a schedule's own run that nobody has written in can only be sent a note", async ($, on) => {
  const { done } = app(on, { refuse: { 'set_unread r': 'It is a scheduled task run.' } })
  const text = await run($, 'Nightly, 235 overnight')
  expect(text).toContain('- `Task 235`: shows as unread')
  expect(text).toContain('- `Nightly check`: left out, because')
  expect(done().map(c => c.tool)).toEqual(['create_scheduled_task'])
})

test("a schedule's run whose state the app leaves out is not touched to find out", async ($, on) => {
  const { done } = app(on)
  expect(await run($, 'Backup overnight')).toContain('- `Backup report`: left out, because')
  expect(done()).toEqual([])
})

test("a schedule's run that someone has written in is like any other", async ($, on) => {
  const { done } = app(on)
  expect(await run($, 'Nightly overnight')).toContain('- `Nightly check`: shows as unread')
  // Checking left its mark as it was.
  expect(done()[0]).toEqual({ tool: 'set_unread', args: { session_id: 'r', unread: true } })
})

test('it says what it could not read, and sets nothing', async ($, on) => {
  const { done } = app(on)
  expect(await run($, '235 at 8')).toContain('Nothing was snoozed. Is that 8 in the morning or the evening?')
  expect(done()).toEqual([])
})

const NOT_SAVED = "This session's permission mode was not saved with this task: its runs start in the default mode."
for (const [saved, defaultMode, warns] of [
  ['This task was saved in Auto mode because this session is in it.', 'default', false],
  [NOT_SAVED, 'bypassPermissions', false],
  [NOT_SAVED, 'default', true],
  [NOT_SAVED, null, true],
  ["This task was saved in Manual mode, not in this session's mode.", 'bypassPermissions', true],
] as const) {
  test(`"${saved}" with ${defaultMode} in settings: ${warns ? 'warns' : 'does not warn'}`, async ($, on) => {
    app(on, { saved, defaultMode })
    expect((await run($, 'overnight')).includes('may also stop to ask you')).toBe(warns)
  })
}
