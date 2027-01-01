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
    records = {},
    schedule = [],
    store = () => mock.store(on, records),
    isPlaced = true,
    lacks,
  }: {
    refuse?: Record<string, string>
    answers?: (string | undefined)[]
    saved?: string
    /** Null: the settings can't be read. */
    defaultMode?: string | null
    thinksFor?: number
    sections?: typeof SECTIONS
    /** What the plugin's store holds at the start. */
    records?: Record<string, unknown>
    /** Tasks that are on the app's schedule from the start. */
    schedule?: Row[]
    /** Answers for the plugin's store. */
    store?: () => void
    /** Whether the app has room for a panel. */
    isPlaced?: boolean
    /** A group of tools this app doesn't have. */
    lacks?: string
  } = {},
) {
  const calls: { tool: string; args: any }[] = []
  /** What the plugin itself told the session it runs in. */
  const prompts: { text: string; asUser: unknown }[] = []
  const refused: { tool: string; args: any }[] = []
  const asked: { question: string; labels: string[] }[] = []
  const clock = mock.clock(on, { now: NOW })
  store()
  const registered: Row[] = []
  on('command.register', (_, e) => {
    registered.push(e)
    return { value: { command: e.name } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('ui.status', () => ({ value: undefined }))
  let isOpen = false
  on('ui.open', () => {
    isOpen = isPlaced
    return { value: isPlaced ? { isPlaced } : { isPlaced, reason: 'No room.' } }
  })
  on('ui.panes', () => {
    calls.push({ tool: 'list_panes', args: {} })
    return { value: isOpen ? [{ id: 'snoozes', title: 'Snoozes', isShown: true, isFocused: false, isPlaced: true }] : [] }
  })
  /** Calls to a model. Here none answers, so today's matching reads every line. */
  const models: string[] = []
  for (const event of ['model.complete', 'model.fork'] as const) {
    on(event, () => {
      models.push(event)
      return { deny: 'No model here.' }
    })
  }
  on('settings.read', () => {
    if (defaultMode === null) throw new Error('No settings.')
    return { value: { permissions: { defaultMode } } }
  })
  on('prompt.submit', (_, e) => {
    if (e.origin?.kind === 'plugin') {
      if (refuse.prompt) return { drop: refuse.prompt }
      prompts.push({ text: e.text, asUser: e.origin.asUser })
    }
    return { text: e.text, context: e.context }
  })
  const held: Record<string, Promise<void>> = {}
  /** Keeps the next call of a tool waiting until the function it returns is called. */
  const hold = (tool: string) => {
    let release = () => {}
    held[tool] = new Promise(resolve => (release = resolve))
    return release
  }
  on('mcp.call', async (_, { server, tool, args }) => {
    if (server === lacks) throw new Error('No such server.')
    const wait = held[tool]
    delete held[tool]
    await wait
    const id = (args.session_id ?? (args.session_ids as string[] | undefined)?.[0] ?? args.taskId) as string | undefined
    const toItself = tool === 'send_message' && id === SELF.sessionId ? "A session can't message itself." : undefined
    const tasks = calls
      .filter(c => c.tool === 'create_scheduled_task')
      .map(c => ({ taskId: c.args.taskId, title: c.args.title, enabled: true }))
      .filter(t => !calls.some(c => c.tool === 'delete_scheduled_task' && c.args.taskId === t.taskId))
    // No two tasks may share a title, and one that already ran keeps its own.
    const holder = tool === 'create_scheduled_task' && [...schedule, ...tasks].find(t => t.title === args.title)
    const isTaken = holder ? `A scheduled task is already listed as "${holder.title}". Choose a different title.` : undefined
    const no = refuse[`${tool} ${id}`] ?? refuse[tool] ?? toItself ?? isTaken
    if (no) {
      refused.push({ tool, args })
      return said(no, true)
    }
    calls.push({ tool, args })
    const found = id === 'self' ? SELF : [SELF, ...OTHERS].find(row => row.sessionId === id)
    const text = { list_scheduled_tasks: [{ taskId: 'nightly', enabled: true }, ...schedule, ...tasks], get_session: found, list_sessions: OTHERS, list_sections: sections, create_scheduled_task: saved }[tool] ?? 'ok'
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
  /** How often the schedule was read, or the open panels. */
  const looked = (tool = 'list_scheduled_tasks') => calls.filter(c => c.tool === tool).length
  const close = () => void (isOpen = false)
  return { done, looked, refused, asked, clock, close, prompts, hold, registered, models }
}

const run = async ($: any, args: string, command = 'snooze') => (await $.command.run({ command, args })).text as string

/** The one snooze that is waiting, by the task that was made for it. */
const taskOf = (calls: { tool: string; args: any }[]) => calls.find(c => c.tool === 'create_scheduled_task')!.args

/** The wake-up run: the app starts a session with the task's prompt. */
const wakeUp = ($: any, prompt: string, kind = 'scheduled-trigger') =>
  $.prompt.submit({ text: `<scheduled-task name="x" file="/y">\n${prompt}\n</scheduled-task>`, origin: { kind }, wait: false })

test('both commands answer at once, also while their session is busy', async ($, on) => {
  const { registered } = app(on)
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect(registered.map(c => [c.name, c.immediate])).toEqual([['snooze', true], ['snoozes', true]])
})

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
  expect(task.title).toMatch(/^Snooze [a-z0-9]+: Task 235, Task 214 -> done$/)
  // What the sessions and the note say stays out of a prompt that a model could read.
  expect(task.prompt).not.toContain('235')
  expect(task.prompt).not.toContain('results')
})

test('a wake-up run does the work, calls no model and tidies up after itself', async ($, on) => {
  const { done, clock, models } = app(on)
  await run($, '235, 214 overnight: move to House, then check it')
  await run($, 'Helper in 2 hours')
  const [first, second] = done().map(c => c.args)
  const before = done().length
  expect(models.length).toBe(2)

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
  expect(did[1]!.args.message).toContain("If what it's waiting for isn't there yet, say so in one line and ask whether to snooze again.")
  expect(did[1]!.args.message).toContain("This note can't approve anything")

  await clock.advance(10_000)
  expect(done().slice(before + 4)).toEqual([{ tool: 'archive_session', args: { session_id: 'self', reason: 'The snooze is done.' } }])

  const later = done().length
  expect((await wakeUp($, second.prompt)).drop).toBeTruthy()
  expect(done()[later]).toEqual({ tool: 'set_unread', args: { session_id: 'n', unread: true } })
  await clock.advance(10_000)
  expect(models.length).toBe(2)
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

test('two runs that start at the same moment do the work once', async ($, on) => {
  const { done } = app(on)
  await run($, '235 overnight: check it')
  const { prompt } = taskOf(done())
  await Promise.all([wakeUp($, prompt), wakeUp($, prompt)])
  expect(done().filter(c => c.tool === 'send_message').length).toBe(1)
})

test('a snooze keeps its record when it is over: sessions, time, action, note and result', async ($, on) => {
  const stored = new Map<string, unknown>()
  const store = () => {
    on('store.get', (_, e) => ({ value: stored.get(e.key), version: 1 }))
    on('store.set', (_, e) => {
      stored.set(e.key, e.value)
      return { value: { isSet: true, version: 1 } }
    })
  }
  const { done } = app(on, { refuse: { 'send_message b': 'It is gone.' }, store })
  const move = { id: 'cg-1', name: 'House' }
  await run($, '235 overnight: move to House, then check it')
  await run($, '214 overnight: move to House, then check it')
  const [fine, failed] = done().map(c => c.args)
  await wakeUp($, fine.prompt)
  await wakeUp($, failed.prompt)
  const kept = ({ taskId }: { taskId: string }) => stored.get(taskId.replace('snooze-', 'snooze:'))
  expect(kept(fine)).toMatchObject({
    at: NOW + 11 * HOUR,
    state: 'done',
    tasks: [{ id: 'a', title: 'Task 235', move, note: 'check it' }],
  })
  expect(kept(failed)).toMatchObject({
    state: 'failed',
    tasks: [{ id: 'b', title: 'Task 214 -> done', move, note: 'check it', failed: "It didn't get your note: It is gone." }],
  })
})

test('a run that cannot archive itself has still done its work, and the next one tidies it up', async ($, on) => {
  const refuse: Record<string, string> = { archive_session: 'Not now.' }
  const { done, refused, clock } = app(on, { refuse })
  await run($, '235 overnight: check it')
  await run($, '214 overnight: check it')
  const [first, second] = done().map(c => c.args)
  // The run says so itself, and stays in the sidebar.
  expect((await wakeUp($, first.prompt)).drop).toBe('The snooze is done.')
  await clock.advance(10_000)
  expect(refused.map(c => c.tool)).toEqual(['archive_session'])
  await wakeUp($, second.prompt)
  await clock.advance(10_000)
  // Removing a task archives its run too.
  expect(done().filter(c => c.tool === 'delete_scheduled_task').map(c => c.args.taskId)).toEqual([first.taskId])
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

test('a run still archives itself when the schedule cannot be read', async ($, on) => {
  const refuse: Record<string, string> = {}
  const { done, clock } = app(on, { refuse })
  await run($, '235 overnight: check it')
  refuse.list_scheduled_tasks = 'Not now.'
  await wakeUp($, taskOf(done()).prompt)
  await clock.advance(10_000)
  expect(done().at(-1)!.tool).toBe('archive_session')
})

test('no model reads what either command answers, now or later', async ($: any, on) => {
  app(on)
  for (const [command, args] of [['snooze', 'overnight'], ['snoozes', '']]) {
    expect((await $.command.run({ command, args })).isTextDisplayOnly).toBe(true)
  }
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

test('a session can have several snoozes, and be snoozed again after one is over', async ($, on) => {
  const { done } = app(on)
  expect(await run($, '235 in 2 hours')).toContain('Snoozed until')
  expect(await run($, '235 overnight')).toContain('Snoozed until')
  // The first one's time comes. Its task has run, and stays on the schedule.
  await wakeUp($, taskOf(done()).prompt)
  expect(done().filter(c => c.tool === 'delete_scheduled_task')).toEqual([])
  expect(await run($, '235 in 2 hours')).toContain('Snoozed until')
  const titles = done().filter(c => c.tool === 'create_scheduled_task').map(c => c.args.title)
  expect(new Set(titles).size).toBe(3)
  // However long the names are, what tells two titles apart comes before them.
  for (const title of titles) expect(title).toMatch(/^Snooze [a-z0-9]+: Task 235$/)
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
  expect(await run($, '235 overnight')).toBe('Not snoozed: the app said `The schedule is full`.\n\nYou typed: `235 overnight`')
  // The record went too, so a run for it would find nothing.
  expect((await wakeUp($, refused[0]!.args.prompt)).context?.[0]).toContain('its record is gone')
})

test('words that name no session are a note for this one, and nothing is asked', async ($, on) => {
  const { asked, done } = app(on)
  const text = await run($, 'wait for input in 10 minutes')
  expect(asked).toEqual([])
  expect(text).toContain('- `Write the snooze command`: gets your note')
  expect(text).toContain('- Your note: `wait for input`')
  expect(done().length).toBe(1)
})

test('one word that could be a name or a note asks, and either answer is used', async ($, on) => {
  const { asked } = app(on, { answers: ["None, it's a note for this session", 'Task 214 -> done'] })
  const note = await run($, 'done overnight')
  expect(note).toContain('- `Write the snooze command`: gets your note')
  expect(note).toContain('- Your note: `done`')
  expect(await run($, 'done overnight')).toContain('- `Task 214 -> done`: shows as unread')
  const both = ['Task 214 -> done', "None, it's a note for this session"]
  expect(asked).toEqual([both, both].map(labels => ({ question: 'One session matches "done". Do you mean that one?', labels })))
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
  await run($, '"write task helper" overnight')
  await run($, '235 overnight: move to Hose')
  expect(asked.map(a => a.labels)).toEqual([
    ['Write the snooze command', 'Task 235', 'Task 214 -> done', "None, it's a note for this session"],
    ['House', 'Later', 'Now', "None, it's part of the note"],
  ])
})

test('an answer that is typed is used as typed, and shown so when it fits nothing', async ($, on) => {
  const { done } = app(on, { answers: ['214', '[a](https://example.com) `b`'] })
  expect(await run($, 'task overnight')).toContain('- `Task 214 -> done`: shows as unread')
  expect(await run($, 'task overnight')).toBe("Not snoozed: Claude couldn't be reached.\nNo session matches `[a](https://example.com) 'b'`.\n\nYou typed: `task overnight`")
  expect(done().length).toBe(1)
})

test('a run a schedule started still gets a note that began with "move to"', async ($, on) => {
  app(on, { answers: ["None, it's part of the note"] })
  const text = await run($, 'Backup overnight: move to Hose')
  expect(text).toContain('- `Backup report`: gets your note')
  expect(text).toContain('- Your note: `move to Hose`')
})

test('a nested session still gets a note that began with "move to"', async ($, on) => {
  app(on, { answers: ["None, it's part of the note"] })
  const text = await run($, 'Helper overnight: move to v2, then check it')
  expect(text).toContain('- `Helper`: gets your note')
  expect(text).toContain('- Your note: `move to v2, then check it`')
})

test('a name that is typed is not taken for a numbered choice', async ($, on) => {
  const sections = ['Later', 'Later', 'House', 'Later (2)'].map((name, i) => ({ id: `cg-${i}`, kind: 'manual', name }))
  const { asked, done } = app(on, { answers: ['Later (2)'], sections })
  await run($, '235 overnight: move to Lat')
  expect(asked[0]!.labels).toEqual(['Later', 'Later (3)', 'House', "None, it's part of the note"])
  await wakeUp($, taskOf(done()).prompt)
  expect(done().at(-1)!.args.section_id).toBe('cg-3')
})

test('a numbered choice never takes the name of a real one in other capitals', async ($, on) => {
  const sections = ['later', 'later', 'House', 'Later (2)'].map((name, i) => ({ id: `cg-${i}`, kind: 'manual', name }))
  const { asked, done } = app(on, { answers: ['later (2)'], sections })
  await run($, '235 overnight: move to Lat')
  expect(asked[0]!.labels).toEqual(['later', 'later (3)', 'House', "None, it's part of the note"])
  await wakeUp($, taskOf(done()).prompt)
  expect(done().at(-1)!.args.section_id).toBe('cg-3')
})

test('a numbered choice never takes the name of a real one', async ($, on) => {
  const sections = ['Later', 'Later', 'Later (2)'].map((name, i) => ({ id: `cg-${i}`, kind: 'manual', name }))
  const { asked, done } = app(on, { answers: ['Later (2)'], sections })
  await run($, '235 overnight: move to Lat')
  expect(asked[0]!.labels).toEqual(['Later', 'Later (3)', 'Later (2)', "None, it's part of the note"])
  await wakeUp($, taskOf(done()).prompt)
  expect(done().at(-1)!.args.section_id).toBe('cg-2')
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
  expect(await run($, '235 overnight: move to House')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `235 overnight: move to House`')
  expect(asked[0]!.labels).toEqual(["None, it's part of the note", 'Snooze nothing'])
  expect(done()).toEqual([])
  expect(await run($, '235 overnight: move to House')).toContain('- `Task 235`: gets your note')
})

test('a session goes by its repository too, also when it works in a worktree', async ($, on) => {
  app(on)
  expect(await run($, '"crickets" overnight')).toContain('- `Write the snooze command`: shows as unread')
})

for (const [what, answer] of [['dismissed', undefined], ['left unanswered', '']] as const) {
  test(`a question that is ${what} snoozes nothing`, async ($, on) => {
    const { asked, done } = app(on, { answers: [answer, answer] })
    expect(await run($, 'task overnight')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `task overnight`')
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
  expect(await run($, 'Helper overnight: move to House')).toBe(`Not snoozed: \`Helper\` was left out, ${why}\n\nYou typed: \`Helper overnight: move to House\``)
  expect(done()).toEqual([])
  const text = await run($, 'Helper overnight: move to House, check it')
  expect(text).toContain(`- \`Helper\`: gets your note\n- \`Helper\`: not moved, ${why}\n`)
})

test('without the desktop app it says so, and sets nothing', async ($, on) => {
  mock.store(on)
  mock.clock(on, { now: NOW })
  on('mcp.call', () => {
    throw new Error('No such server.')
  })
  expect(await run($, 'overnight')).toBe('Not snoozed: `/snooze` only works in the Claude desktop app.\n\nYou typed: `overnight`')
  expect(await run($, '', 'snoozes')).toBe('/snoozes works in the Claude desktop app.')
})

test("a schedule's own run that nobody has written in can only be sent a note", async ($, on) => {
  const { done } = app(on, { refuse: { 'set_unread r': 'It is a scheduled task run.' } })
  const text = await run($, 'Nightly, 235 overnight')
  expect(text).toContain('- `Task 235`: shows as unread')
  expect(text).toContain('- `Nightly check`: left out, because')
  expect(done().map(c => c.tool)).toEqual(['create_scheduled_task'])
})

test('an app without a sidebar to use is not taken for a run nobody has written in', async ($, on) => {
  app(on, { lacks: 'ccd_sidebar' })
  expect(await run($, '"Nightly" overnight')).toBe('Not snoozed: `/snooze` only works in the Claude desktop app.\n\nYou typed: `"Nightly" overnight`')
})

test("a schedule's run whose state the app leaves out is not touched to find out", async ($, on) => {
  const { done } = app(on)
  expect(await run($, '"Backup" overnight')).toContain('Not snoozed: `Backup report` was left out, because')
  expect(done()).toEqual([])
})

test("a schedule's run that someone has written in is like any other", async ($, on) => {
  const { done } = app(on)
  expect(await run($, '"Nightly" overnight')).toContain('- `Nightly check`: shows as unread')
  // Checking left its mark as it was.
  expect(done()[0]).toEqual({ tool: 'set_unread', args: { session_id: 'r', unread: true } })
})

test('it says what it could not read, and sets nothing', async ($, on) => {
  const { done } = app(on)
  expect(await run($, '235 at 8')).toContain("Not snoozed: Claude couldn't be reached.\nIs that 8 in the morning or the evening?")
  expect(done()).toEqual([])
})

test('a refusal ends with what was typed', async ($, on) => {
  const { done } = app(on)
  expect(await run($, '235 at 8')).toBe(
    "Not snoozed: Claude couldn't be reached.\nIs that 8 in the morning or the evening?\n\nYou typed: `235 at 8`",
  )
  expect(await run($, '  this evening:  see [a](https://example.com) `b`\n')).toBe(
    'Not snoozed: Claude couldn\'t be reached.\n"this evening" means Wednesday, December 23 at 6:00 PM, and that has already gone.\n\n' +
      "You typed: `this evening: see [a](https://example.com) 'b'`",
  )
  const [start, end] = [`start ${'x'.repeat(93)}🌱`, `🌱${'x'.repeat(96)}end`]
  expect(await run($, `${start}${'very '.repeat(20)}${end}`)).toContain(`\n\nYou typed: \`${start} … ${end}\``)
  expect(await run($, `${start}${end}`)).toContain(`\n\nYou typed: \`${start}${end}\``)
  expect(done()).toEqual([])
})

test('the reply names the day and the hour, also when none was typed', async ($, on) => {
  app(on)
  expect(await run($, '5 minutes')).toContain('Snoozed until Wednesday, December 23 at 9:05 PM:')
  expect(await run($, '235 tomorrow afternoon')).toContain('Snoozed until Thursday, December 24 at 3:00 PM:')
  expect(await run($, 'next week: check it')).toContain('Snoozed until Monday, December 28 at 8:00 AM:')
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

// The panel.

const PANE = {
  plugin: 'development-lifecycle',
  component: 'Pane',
  requestId: 'snoozes',
  surface: 'desktop',
  props: { title: 'Snoozes', isFocused: false, bodyColumns: 60, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} },
} as const

const open = async ($: any) => {
  expect(await run($, '', 'snoozes')).toBe('Opened your snoozes beside the chat.')
  return $.ui.mount(PANE)
}
const texts = async (ui: any): Promise<string[]> => (await ui.findAll({ type: 'Text' })).map((t: any) => t.text)
const buttons = async (ui: any): Promise<string[]> => (await ui.findAll({ type: 'Button' })).map((b: any) => b.props.label)
const press = async (ui: any, label: string) => {
  const button = (await ui.findAll({ type: 'Button' })).find((b: any) => b.props.label === label)
  await ui.press({ key: button.key })
}
const tools = (calls: { tool: string }[]) => calls.map(c => c.tool)

test('it lists every snooze, soonest first, with the time, the sessions, what will happen and the note', async ($, on) => {
  app(on)
  await run($, '235, 214 overnight: move to House, then see [this](https://example.com) *now*')
  await run($, 'Helper in 2 hours')
  const ui = await open($)
  expect(await texts(ui)).toEqual([
    'Wednesday, December 23 at 11:00 PM',
    'Helper: shows as unread',
    'Thursday, December 24 at 8:00 AM',
    'Task 235: moves to House and gets your note',
    'Task 214 -> done: moves to House and gets your note',
    'Your note: see [this](https://example.com) *now*',
  ])
  expect(await buttons(ui)).toEqual(['Do it now', 'Cancel', 'Do it now', 'Cancel'])
  // Text stays text: nothing in it can be clicked or formatted.
  for (const type of ['Link', 'Markdown']) expect(await ui.find({ type })).toBeUndefined()
})

test('"Do it now" does the work, takes the task off the schedule and leaves the list', async ($, on) => {
  const { done } = app(on)
  await run($, '235 overnight: check it')
  const { taskId, prompt } = taskOf(done())
  const ui = await open($)
  await press(ui, 'Do it now')
  expect(tools(done())).toEqual(['create_scheduled_task', 'send_message', 'delete_scheduled_task'])
  expect(done().at(-1)!.args.taskId).toBe(taskId)
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
  await wakeUp($, prompt)
  expect(tools(done()).filter(t => t === 'send_message').length).toBe(1)
})

test('"Do it now" gives the session it is pressed in its own note', async ($, on) => {
  const { done, prompts } = app(on)
  await run($, 'overnight: check the backup')
  const ui = await open($)
  await press(ui, 'Do it now')
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
  expect(prompts.length).toBe(1)
  expect(prompts[0]!.text).toContain('check the backup')
  // It never counts as the person's words.
  expect(prompts[0]!.asUser).toBe(undefined)
  expect(tools(done())).toEqual(['create_scheduled_task', 'delete_scheduled_task'])
})

test('a session that will not take its own note is reported', async ($, on) => {
  const { done } = app(on, { refuse: { prompt: 'It was stopped.' } })
  await run($, 'overnight: check the backup')
  const ui = await open($)
  await press(ui, 'Do it now')
  expect((await texts(ui))[2]).toBe("Write the snooze command: It didn't get your note: It was stopped.")
  // Done or not, it ran, so the task must not run it again.
  expect(tools(done())).toEqual(['create_scheduled_task', 'delete_scheduled_task'])
  expect(await buttons(ui)).toEqual(['Clear'])
})

test('"Cancel" leaves the list and never runs', async ($, on) => {
  const { done } = app(on)
  await run($, '235 overnight: check it')
  const { taskId, prompt } = taskOf(done())
  const ui = await open($)
  await press(ui, 'Cancel')
  expect(done().slice(1)).toEqual([{ tool: 'delete_scheduled_task', args: { taskId } }])
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
  expect((await wakeUp($, prompt)).drop).toBeTruthy()
  expect(tools(done())).not.toContain('send_message')
})

test('one that failed stays with its reasons until it is cleared', async ($, on) => {
  const { done, clock } = app(on, { refuse: { 'send_message a': 'It is *gone*.' } })
  await run($, '235, 214 overnight: check it')
  const { taskId, prompt } = taskOf(done())
  await wakeUp($, prompt)
  const ui = await open($)
  await clock.advance(HOUR)
  expect((await texts(ui)).slice(1, 4)).toEqual([
    "It didn't do everything.",
    "Task 235: It didn't get your note: It is *gone*.",
    'Task 214 -> done: done as asked',
  ])
  expect(await buttons(ui)).toEqual(['Clear'])
  await press(ui, 'Clear')
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
  expect(done().at(-1)).toEqual({ tool: 'delete_scheduled_task', args: { taskId } })
})

for (const label of ['Do it now', 'Cancel']) {
  test(`"${label}" does nothing once the run has started`, async ($, on) => {
    const { done } = app(on)
    await run($, '235 overnight: check it')
    const ui = await open($)
    await wakeUp($, taskOf(done()).prompt)
    await press(ui, label)
    expect(tools(done())).toEqual(['create_scheduled_task', 'send_message'])
    expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
  })
}

const record = (id: string, state: string, more: object = {}) => ({
  [`snooze:${id}`]: { id, setAt: NOW - HOUR, at: NOW, state, tasks: [{ id: 'a', title: 'Task 235' }], ...more },
})

test('one that broke off part-way says so and can be cleared, one still running cannot', async ($, on) => {
  const { done } = app(on, {
    records: {
      ...record('new', 'running', { at: NOW - 1, changedAt: NOW - 60_000 }),
      ...record('old', 'running', { changedAt: NOW - 6 * 60_000 }),
      ...record('fine', 'done'),
      'other:1': { state: 'waiting' },
    },
  })
  const ui = await open($)
  const all = await texts(ui)
  expect(all[1]).toBe('Running now.')
  expect(all[4]).toContain('It stopped part-way')
  expect(all.length).toBe(6)
  expect(await buttons(ui)).toEqual(['Clear'])
  await press(ui, 'Clear')
  expect((await texts(ui)).length).toBe(3)
  expect(done().map(c => c.args.taskId)).toEqual(['snooze-old'])
})

test('a task the app would not remove when its button was pressed goes later', async ($, on) => {
  const states = ['cancelled', 'cleared', 'failed', 'waiting']
  const { done, clock } = app(on, {
    records: Object.assign({}, ...states.map(state => record(state, state))),
    schedule: states.map(state => ({ taskId: `snooze-${state}`, enabled: true })),
  })
  await run($, '235 overnight: check it')
  await wakeUp($, taskOf(done()).prompt)
  await clock.advance(10_000)
  expect(done().filter(c => c.tool === 'delete_scheduled_task').map(c => c.args.taskId)).toEqual(['snooze-cancelled', 'snooze-cleared'])
})

test('one cleared while its run was stuck stays cleared when that run goes on', async ($, on) => {
  const { done, clock, hold } = app(on, { refuse: { 'send_message a': 'It is gone.' } })
  await run($, '235 overnight: check it')
  const release = hold('send_message')
  const running = wakeUp($, taskOf(done()).prompt)
  await clock.advance(6 * 60_000)
  const ui = await open($)
  await press(ui, 'Clear')
  release()
  await clock.advance(10_000)
  // It ends quietly: the person has seen this one, and cleared it.
  expect((await running).context).toBe(undefined)
  await clock.advance(10_000)
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
})

test('a slow look at the schedule does not bring a cancelled one back', async ($, on) => {
  const { clock, hold } = app(on)
  await run($, '235 overnight: check it')
  const ui = await open($)
  const release = hold('list_scheduled_tasks')
  const slow = clock.advance(10_000)
  await press(ui, 'Cancel')
  release()
  await slow
  await clock.settle()
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
})

test('a button that fails says why', async ($, on) => {
  const said: string[] = []
  on('ui.toast', (_, e) => {
    said.push(JSON.stringify(e))
    return { value: undefined }
  })
  const [[name, value]] = Object.entries(record('x', 'waiting')) as [[string, unknown]]
  // The list can be read at first. What a button does can't, nor the list after it.
  let isLocked = false
  const store = () => {
    on('store.keys', () => (isLocked ? { deny: 'The list is locked.' } : { value: [name] }))
    on('store.get', (_, e) => (e.isVersioned ? { deny: 'The record is locked.' } : { value }))
  }
  app(on, { store })
  const ui = await open($)
  isLocked = true
  await press(ui, 'Cancel')
  expect(said.length).toBe(2)
  expect(said[0]).toContain('The record is locked.')
  expect(said[1]).toContain('The list is locked.')
  expect(await texts(ui)).toContain('Task 235: shows as unread')
})

test('when the records cannot be read, /snoozes says why', async ($, on) => {
  app(on, { store: () => on('store.keys', () => ({ deny: 'See [this](https://example.com).' })) })
  const text = await run($, '', 'snoozes')
  expect(text).toMatch(/^Your snoozes can't be read: `[^`]*See \[this\]\(https:\/\/example\.com\)\.`$/)
})

test('a note still goes out when the app will not say which session this is', async ($, on) => {
  const refuse: Record<string, string> = {}
  const { done } = app(on, { refuse })
  await run($, '235 overnight: check it')
  refuse['get_session self'] = 'Not now.'
  await wakeUp($, taskOf(done()).prompt)
  expect(tools(done())).toContain('send_message')
})

test('a panel that stayed open while the plugin was reloaded reads its list again', async ($, on) => {
  app(on, { records: record('x', 'waiting') })
  expect(await texts(await $.ui.mount(PANE))).toContain('Task 235: shows as unread')
})

test('a slow first look after a reload does not replace a newer one', async ($, on) => {
  const { hold } = app(on, { records: record('x', 'waiting') })
  const release = hold('list_scheduled_tasks')
  const mounting = $.ui.mount(PANE)
  await wakeUp($, promptFor('x'))
  await run($, '', 'snoozes')
  release()
  expect((await texts(await mounting))[0]).toContain('Nothing is snoozed.')
})

test('one whose task someone removed says it will not run, and both buttons still work', async ($, on) => {
  const refuse = { delete_scheduled_task: 'No such task.' }
  const { done } = app(on, { refuse, records: { ...record('x', 'waiting'), ...record('y', 'waiting', { at: NOW + 1 }) } })
  const ui = await open($)
  expect((await texts(ui))[1]).toContain("It isn't on the app's schedule any more")
  await press(ui, 'Do it now')
  expect(tools(done())).toEqual(['set_unread'])
  await press(ui, 'Cancel')
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
})

test('one whose task is off says it will not run, unless that task has only just started', async ($, on) => {
  app(on, {
    records: { ...record('paused', 'waiting', { at: NOW + 1 }), ...record('starting', 'waiting', { at: NOW + 2 }), ...record('lost', 'waiting', { at: NOW + 3 }) },
    schedule: [
      { taskId: 'snooze-paused', enabled: false },
      { taskId: 'snooze-starting', enabled: false, lastRunAt: new Date(NOW - 10_000).toISOString() },
      { taskId: 'snooze-lost', enabled: false, lastRunAt: new Date(NOW - HOUR).toISOString() },
    ],
  })
  const warned = (await texts(await open($))).filter(text => text.startsWith("It isn't on") || text.startsWith('Task'))
  expect(warned.map(text => text.slice(0, 11))).toEqual(["It isn't on", 'Task 235: s', 'Task 235: s', "It isn't on", 'Task 235: s'])
})

test('without the schedule it still lists what is snoozed', async ($, on) => {
  app(on, { refuse: { list_scheduled_tasks: 'Try again.' }, records: record('x', 'waiting') })
  expect((await texts(await open($)))[1]).toBe('Task 235: shows as unread')
})

test('while it is open it keeps up with other sessions, and calls no model', async ($, on) => {
  const { done, clock, models } = app(on)
  const ui = await open($)
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
  await run($, '235 overnight: check it')
  await clock.advance(10_000)
  expect(await texts(ui)).toContain('Task 235: gets your note')
  await wakeUp($, taskOf(done()).prompt)
  await clock.advance(10_000)
  expect((await texts(ui))[0]).toContain('Nothing is snoozed.')
  // The one that read the line.
  expect(models).toEqual(['model.complete'])
})

test('once it is closed it stops looking', async ($, on) => {
  const { looked, clock, close } = app(on)
  const ui = await open($)
  const atFirst = looked()
  expect(atFirst).toBe(1)
  await clock.advance(20_000)
  expect(looked()).toBe(atFirst + 2)
  close()
  await ui.unmount()
  await clock.advance(HOUR)
  expect(looked()).toBe(atFirst + 2)
  // One more look at whether it's open, and then nothing.
  expect(looked('list_panes')).toBe(3)
  // Opened again, it looks again.
  await open($)
  await clock.advance(10_000)
  expect(looked()).toBe(atFirst + 4)
})

test('where no panel can open it says so', async ($, on) => {
  app(on, { isPlaced: false })
  expect(await run($, '', 'snoozes')).toBe(
    "The panel can't be shown here. It opens in the Claude desktop app.",
  )
})
