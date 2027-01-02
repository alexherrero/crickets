// `/snooze` and the four sidebar sections: Now, Soon, Later and Whenever.
import type { McpToolResult, On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

const NOW = new Date(2026, 11, 23, 21, 0).getTime() // a Wednesday, 9 in the evening
const FOUR = ['Now', 'Soon', 'Later', 'Whenever']
const id = (section: string) => `cg-${section}`

type Row = { sessionId: string; title: string; in?: string | null } & Record<string, unknown>
/** `in` is the section it's in. Left out, the app doesn't say. */
const SESSIONS: Row[] = [
  { sessionId: 'me', title: 'Write the plan', in: 'Now' },
  { sessionId: 'a', title: 'Task 235', in: null },
  { sessionId: 'b', title: 'Task 214', in: 'Later' },
  { sessionId: 'h', title: 'Paint the hall', in: 'House' },
  { sessionId: 'n', title: 'Helper', in: 'Now', nestedUnder: 'a' },
  { sessionId: 'n2', title: 'Old helper', in: null, nestedUnder: 'closed' },
  { sessionId: 'closed', title: 'Finished work', in: null, isArchived: true },
  { sessionId: 'c', title: 'Look in Soon', in: null },
  { sessionId: 'd', title: 'Postpone to Soon', in: null },
  { sessionId: 'p', title: 'Shopping list', in: 'Soon', pinned: true },
  { sessionId: 'r', title: 'Nightly check', in: null, scheduledTaskId: 'nightly' },
  { sessionId: 'u', title: 'Lost one' },
  { sessionId: 'run', title: 'Snooze run', in: null, scheduledTaskId: 'snooze-1' },
]

/** Stands in for the app: where each session is, and what the plugin did about it. */
function app(on: On, { names = ['House', ...FOUR], refuse = {} as Record<string, string> } = {}) {
  const rows = SESSIONS.map(row => ({ ...row }))
  /** Moves, notes, unread marks and scheduled tasks, in order. */
  const did: string[] = []
  const tasks: { taskId: string; title: string; prompt: string; fireAt: string }[] = []
  const models: string[] = []
  const clock = mock.clock(on, { now: NOW })
  mock.store(on)
  for (const event of ['model.complete', 'model.fork'] as const) {
    on(event, () => {
      models.push(event)
      return { deny: 'No model here.' }
    })
  }
  on('settings.read', () => ({ value: { permissions: { defaultMode: 'bypassPermissions' } } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.status', () => ({ value: undefined }))
  on('ui.panes', () => ({ value: [] }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('prompt.submit', (_, e) => {
    return { text: e.text, context: e.context }
  })
  /** The session the plugin runs in: yours, or the run that ends a snooze. */
  let self = 'me'
  const find = (which: unknown) => rows.find(row => row.sessionId === (which === 'self' ? self : which))!
  const shown = ({ in: at, ...row }: Row) => ({ cwd: '/code/agentm', state: 'idle', ...row, ...(at !== undefined && { group: at && { id: id(at), name: at } }) })
  on('mcp.call', async (_, { tool, args }) => {
    const said = (value: unknown, isError = false): { value: McpToolResult } => ({
      value: { content: [{ type: 'text', text: typeof value === 'string' ? value : JSON.stringify(value) }], isError },
    })
    const which = (args.session_id ?? (args.session_ids as string[] | undefined)?.[0]) as string | undefined
    const no = refuse[`${tool} ${which}`] || refuse[tool]
    if (no) return said(no, true)
    if (tool === 'get_session') return said(shown(find(which)))
    if (tool === 'list_sessions') return said(rows.filter(row => row.sessionId !== self && row.sessionId !== 'run' && !row.isArchived).map(shown))
    if (tool === 'list_sections') return said(names.map(name => ({ id: id(name), kind: 'manual', name })))
    if (tool === 'list_scheduled_tasks') return said(tasks.map(({ taskId }) => ({ taskId, enabled: true })))
    if (tool === 'create_scheduled_task') {
      if (tasks.some(t => t.title === args.title)) return said('Choose a different title.', true)
      tasks.push(args as (typeof tasks)[number])
      did.push('task')
      return said('Set.')
    }
    if (tool === 'move_sessions') {
      const row = find(which)
      const to = names.find(name => id(name) === args.section_id)!
      did.push(`move ${which} ${to}`)
      Object.assign(row, { in: to, pinned: false })
      return said('Moved 1 session(s) to the section.')
    }
    if (tool === 'set_unread') {
      if (find(which).scheduledTaskId) return said('It is a scheduled task run.', true)
      did.push(`unread ${which}`)
      return said('ok')
    }
    if (tool === 'send_message') did.push(`note ${which}`)
    return said('ok')
  })
  /** The section a session is in. */
  const where = (which: string) => find(which).in
  /** Someone drags a session. */
  const drag = (which: string, to?: string | null) => void (find(which).in = to)
  const pin = (which: string) => void (find(which).pinned = true)
  const moves = () => did.filter(d => d.startsWith('move '))
  /** The one snooze's time comes: the app starts a session with its prompt. */
  const comeBack = async ($: any) => {
    self = 'run'
    const answer = await $.prompt.submit({ text: tasks.at(-1)!.prompt, origin: { kind: 'scheduled-trigger' }, wait: false })
    self = 'me'
    return answer
  }
  return { did, moves, tasks, models, where, drag, pin, comeBack, clock }
}

const snooze = async ($: any, args: string) => (await $.command.run({ command: 'snooze', args })).text as string
/** What the reply says of a session. */
const lines = (text: string) => text.split('\n').filter(line => line.startsWith('- '))
const MONDAY_9 = new Date(2026, 11, 28, 9, 0).getTime()

for (const [typed, reply, back] of [
  ['235 until Monday 9am', 'shows as unread', 'unread a'],
  ['235 until Monday 9am: check it', 'gets your note', 'note a'],
] as const) {
  test(`"${typed}" goes to Soon straight away, and back to Now at its time`, async ($, on) => {
    const { did, tasks, where, comeBack, models } = app(on)
    const text = await snooze($, typed)
    expect(text).toContain('Snoozed until Monday, December 28 at 9:00 AM:')
    expect(lines(text)[0]).toBe(`- \`Task 235\`: went to \`Soon\`. Then it moves to \`Now\` and ${reply}.`)
    expect(new Date(tasks[0]!.fireAt).getTime()).toBe(MONDAY_9)
    expect(where('a')).toBe('Soon')
    expect((await comeBack($)).drop).toBeTruthy()
    // The move comes first, so a note finds the session in Now.
    expect(did).toEqual(['task', 'move a Soon', 'move a Now', back])
    // One reads the line. Coming back takes none.
    expect(models).toEqual(['model.complete'])
  })

  test(`"${typed}" makes no moves when 235 is in another section, now or then`, async ($, on) => {
    const { did, drag, comeBack } = app(on)
    drag('a', 'House')
    expect(lines(await snooze($, typed))[0]).toBe(`- \`Task 235\`: stays in \`House\`. Then it ${reply}.`)
    expect((await comeBack($)).drop).toBeTruthy()
    expect(did).toEqual(['task', back])
  })
}

test('with nothing named, the session you are in goes to Soon', async ($, on) => {
  const { where } = app(on)
  expect(lines(await snooze($, 'wait for the build in 2 hours'))[0]).toBe(
    '- `Write the plan`: went to `Soon`. Then it moves to `Now` and gets your note.',
  )
  expect(where('me')).toBe('Soon')
})

for (const section of ['Soon', 'Later', 'Whenever']) {
  for (const typed of [`in ${section}`, `in ${section.toLowerCase()}`]) {
    test(`"235 and paint ${typed} until 11pm" moves both there, also from another section`, async ($, on) => {
      const { did, where, comeBack } = app(on)
      const text = await snooze($, `235 and "Paint the hall" ${typed} until 11pm`)
      expect(lines(text)).toEqual([
        `- \`Task 235\`: went to \`${section}\`. Then it moves to \`Now\` and shows as unread.`,
        `- \`Paint the hall\`: went to \`${section}\`. Then it moves to \`Now\` and shows as unread.`,
      ])
      expect([where('a'), where('h')]).toEqual([section, section])
      await comeBack($)
      expect(did).toEqual(['task', `move a ${section}`, `move h ${section}`, 'move a Now', 'unread a', 'move h Now', 'unread h'])
    })
  }

  for (const typed of [`235 to ${section}`, `235 move to ${section.toUpperCase()}`]) {
    test(`"${typed}" only moves it, and says that no wake-up is set`, async ($, on) => {
      const { did } = app(on)
      expect(await snooze($, typed)).toBe(`Not snoozed: it was only moved, with no wake-up set.\n\`Task 235\` went to \`${section}\`.\n\nYou typed: \`${typed}\``)
      expect(did).toEqual([`move a ${section}`])
    })
  }
}

test('"to Soon" moves the session you are in, or one from another section, and asks which when it cannot tell', async ($, on) => {
  const { did, where } = app(on)
  on('tool.call', { tool: 'AskUserQuestion' }, () => ({ deny: 'dismissed' }))
  expect(await snooze($, 'to Whenever')).toContain('\n`Write the plan` went to `Whenever`.')
  expect(await snooze($, '"Paint the hall" to Soon')).toContain('\n`Paint the hall` went to `Soon`.')
  expect(await snooze($, 'task to Soon')).toBe('Not snoozed: nothing was chosen.\n\nYou typed: `task to Soon`')
  expect([where('me'), where('h')]).toEqual(['Whenever', 'Soon'])
  expect(did.length).toBe(2)
})

test('"in" with a capital names the section after a note, and in small letters it is part of the note', async ($, on) => {
  const { did, where } = app(on)
  const named = lines(await snooze($, 'wait for input in Whenever until 11pm'))
  expect(named).toEqual(['- `Write the plan`: went to `Whenever`. Then it moves to `Now` and gets your note.', '- Your note: `wait for input`'])
  const noted = lines(await snooze($, 'get back in whenever in 2 hours'))
  expect(noted).toEqual(['- `Write the plan`: went to `Soon`. Then it moves to `Now` and gets your note.', '- Your note: `get back in whenever`'])
  expect(where('me')).toBe('Soon')
  expect(did.filter(d => d === 'task').length).toBe(2)
})

test('small letters after words that could be a name or a note: it asks, and a note keeps them', async ($, on) => {
  const { where } = app(on)
  const asked: string[] = []
  on('tool.call', { tool: 'AskUserQuestion' }, (_, e) => {
    const { question, options } = e.questions[0]!
    asked.push(question)
    return { result: { questions: e.questions, answers: { [question]: options.at(-1)!.label } } }
  })
  const text = await snooze($, 'check in soon in 2 hours')
  expect(asked).toEqual(['One session matches "check". Do you mean that one?'])
  expect(lines(text).at(-1)).toBe('- Your note: `check in soon`')
  expect(where('me')).toBe('Soon')
})

test('a nested session stays under its parent, which is named, and still wakes', async ($, on) => {
  const { did, comeBack } = app(on)
  expect(lines(await snooze($, 'Helper, 214 until Monday 9am: check it')).slice(0, 2)).toEqual([
    '- `Helper`: stays under its parent `Task 235`. Then it gets your note.',
    '- `Task 214`: went to `Soon`. Then it moves to `Now` and gets your note.',
  ])
  await comeBack($)
  expect(did).toEqual(['task', 'move b Soon', 'note n', 'move b Now', 'note b'])
  expect(await snooze($, '"Helper" to Soon')).toBe('Not snoozed: nothing was moved, and no wake-up is set.\n`Helper` stays under its parent `Task 235`.\n\nYou typed: `"Helper" to Soon`')
})

test('a nested session that was asked to move still wakes, and the reply says why it stays', async ($, on) => {
  const { did, comeBack } = app(on)
  const text = await snooze($, 'Helper until Monday 9am: move to House')
  expect(lines(text)).toEqual([
    '- `Helper`: stays under its parent `Task 235`. Then it shows as unread.',
    "- `Helper`: not moved, because it's nested under another session, and the app won't move those.",
  ])
  await comeBack($)
  expect(did).toEqual(['task', 'unread n'])
})

test('a pinned session stays pinned, whatever was asked', async ($, on) => {
  const { did, moves, comeBack } = app(on)
  for (const typed of ['until Monday 9am', 'in Whenever until Monday 9am']) {
    expect(lines(await snooze($, `"Shopping list" ${typed}`))).toEqual([
      '- `Shopping list`: stays pinned, because the app unpins what it moves. Then it shows as unread.',
    ])
    await comeBack($)
  }
  expect(lines(await snooze($, '"Shopping list" until Monday 9am: move to House'))[1]).toBe(
    "- `Shopping list`: not moved, because it's pinned, and the app unpins what it moves.",
  )
  await comeBack($)
  expect(await snooze($, '"Shopping list" to Soon')).toContain('stays pinned')
  expect(moves()).toEqual([])
  expect(did.filter(d => d === 'unread p').length).toBe(3)
})

test('a scheduled run nobody has written in stays where it is', async ($, on) => {
  const { did, comeBack } = app(on)
  expect(lines(await snooze($, '"Nightly check" until Monday 9am: check it'))[0]).toBe(
    '- `Nightly check`: stays where it is, because a schedule started it. Then it gets your note.',
  )
  await comeBack($)
  expect(did).toEqual(['task', 'note r'])
  expect(await snooze($, '"Nightly check" to Soon')).toContain('stays where it is, because a schedule started it.')
})

for (const [typed, back] of [['move to House', []], ['move to House, then check it', ['note a']]] as const) {
  test(`"${typed}" at its time ends in House, not in Now`, async ($, on) => {
    const { did, where, comeBack } = app(on)
    const line = lines(await snooze($, `235 until Monday 9am: ${typed}`))[0]
    expect(line).toBe(`- \`Task 235\`: went to \`Soon\`. Then it moves to \`House\`${back.length ? ' and gets your note' : ''}.`)
    await comeBack($)
    expect(did).toEqual(['task', 'move a Soon', 'move a House', ...back])
    expect(where('a')).toBe('House')
  })
}

test('"move to Soon" with a note ends in Now, because the note starts the session, and the reply says so', async ($, on) => {
  const { did, where, comeBack, clock } = app(on)
  expect(lines(await snooze($, 'until Monday 9am: move to Soon, then check it'))[0]).toBe(
    '- `Write the plan`: went to `Soon`. Then it moves to `Soon` and gets your note, which starts it, so it ends in `Now`.',
  )
  await comeBack($)
  expect(did).toEqual(['task', 'move me Soon', 'move me Soon', 'note me'])
  await $.turn.start({ text: 'Your snooze is over.', turnId: 't1' })
  await clock.settle()
  expect(where('me')).toBe('Now')
})

for (const section of ['Later', 'Whenever']) {
  test(`"move to ${section}" with a note says that it ends in Now`, async ($, on) => {
    app(on)
    expect(lines(await snooze($, `235 in Soon until Monday 9am: move to ${section}, then check it`))[0]).toBe(
      `- \`Task 235\`: went to \`Soon\`. Then it moves to \`${section}\` and gets your note, which starts it, so it ends in \`Now\`.`,
    )
  })
}

test('"move to Soon" without a note ends in Soon', async ($, on) => {
  const { where, comeBack } = app(on)
  expect(lines(await snooze($, '235 in Later until Monday 9am: move to Soon'))[0]).toBe('- `Task 235`: went to `Later`. Then it moves to `Soon`.')
  await comeBack($)
  expect(where('a')).toBe('Soon')
})

test('where a session is at its time decides, not where it was', async ($, on) => {
  const { did, drag, where, comeBack } = app(on)
  await snooze($, '235 and "Paint the hall" until Monday 9am')
  // You dragged one out of Later, and the other into it.
  drag('a', 'House')
  drag('h', 'Whenever')
  await comeBack($)
  expect(did).toEqual(['task', 'move a Soon', 'unread a', 'move h Now', 'unread h'])
  expect(where('a')).toBe('House')
})

test('cancelling a snooze moves nothing', async ($, on) => {
  const { did, where } = app(on)
  await snooze($, '235 until Monday 9am')
  await $.command.run({ command: 'snoozes', args: '' })
  const ui = await ($ as any).ui.mount({
    plugin: 'development-lifecycle', component: 'Pane', requestId: 'snoozes', surface: 'desktop',
    props: { title: 'Snoozes', isFocused: false, bodyColumns: 60, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} },
  })
  const cancel = (await ui.findAll({ type: 'Button' })).find((b: any) => b.props.label === 'Cancel')
  await ui.press({ key: cancel.key })
  expect(did).toEqual(['task', 'move a Soon'])
  expect(where('a')).toBe('Soon')
})

test('a session already where it should go is not moved again', async ($, on) => {
  const { moves, drag } = app(on)
  drag('a', 'Soon')
  expect(lines(await snooze($, '235 overnight'))[0]).toContain('stays in `Soon`. Then it moves to `Now`')
  expect(moves()).toEqual([])
})

test('a session whose section the app does not say stays, unless you name one', async ($, on) => {
  const { moves } = app(on)
  expect(lines(await snooze($, '"Lost one" overnight'))[0]).toContain("stays where it is, because the app doesn't say which section it's in.")
  expect(moves()).toEqual([])
  await snooze($, '"Lost one" to Soon')
  expect(moves()).toEqual(['move u Soon'])
})

test('without a section called Soon the session stays, and still comes back to Now', async ($, on) => {
  const { did, comeBack } = app(on, { names: ['House', 'Now', 'Later'] })
  expect(lines(await snooze($, '235 until Monday 9am'))[0]).toBe(
    '- `Task 235`: stays where it is, because the sidebar has no section called `Soon`. Then it moves to `Now` and shows as unread.',
  )
  await comeBack($)
  expect(did).toEqual(['task', 'move a Now', 'unread a'])
})

test('a section you name that is not there is refused, and nothing is set or moved', async ($, on) => {
  const { did } = app(on, { names: ['House', 'Now', 'Later'] })
  for (const typed of ['235 in Whenever until 11pm', '235 to Whenever', 'wait for input in Whenever until 11pm']) {
    expect(await snooze($, typed)).toBe(`Not snoozed: Claude couldn't be reached.\nThe sidebar has no section called \`Whenever\`.\n\nYou typed: \`${typed}\``)
  }
  expect(did).toEqual([])
})

test('a move the app refuses is reported, and the snooze stands', async ($, on) => {
  const refuse: Record<string, string> = { 'move_sessions a': 'Not [now](https://example.com).' }
  const { did, comeBack } = app(on, { refuse })
  expect(lines(await snooze($, '235, 214 until Monday 9am')).slice(0, 2)).toEqual([
    "- `Task 235`: wasn't moved to `Soon`, because the app said `Not [now](https://example.com)`. Then it moves to `Now` and shows as unread.",
    '- `Task 214`: went to `Soon`. Then it moves to `Now` and shows as unread.',
  ])
  const { drop, context } = await comeBack($)
  expect(drop).toBe(undefined)
  expect(context[0]).toContain("- Task 235: It wasn't moved to Now: Not [now](https://example.com).\nDone as asked: Task 214")
  expect(did).toEqual(['task', 'move b Soon', 'unread a', 'move b Now', 'unread b'])
})

test('one from another section whose named move is refused is not said to end in Now', async ($, on) => {
  app(on, { refuse: { move_sessions: 'Not now.' } })
  expect(lines(await snooze($, '"Paint the hall" in Soon until 11pm'))[0]).toBe(
    "- `Paint the hall`: wasn't moved to `Soon`, because the app said `Not now`. Then it shows as unread.",
  )
})

test('when the task cannot be set, nothing moves', async ($, on) => {
  const { did } = app(on, { refuse: { create_scheduled_task: 'The schedule is full.' } })
  expect(await snooze($, '235 until Monday 9am')).toBe('Not snoozed: the app said `The schedule is full`.\n\nYou typed: `235 until Monday 9am`')
  expect(did).toEqual([])
})

test('when the sidebar cannot be read the snooze is set all the same, and the reply says nothing moved', async ($, on) => {
  const refuse: Record<string, string> = { list_sections: 'No window is open.' }
  const { did } = app(on, { refuse })
  const text = await snooze($, '235 until Monday 9am')
  expect(lines(text)).toEqual(['- `Task 235`: shows as unread', '- Nothing was moved, because the sidebar could not be read: `No window is open.`'])
  // These name a section, which needs the sidebar, so nothing is set.
  for (const typed of ['235 in soon until 11pm', '235 to Soon', '235 overnight: move to House', '235 overnight: move to Later', 'Helper overnight: move to Later']) {
    expect(await snooze($, typed)).toBe(`Not snoozed: the app said \`No window is open\`.\n\nYou typed: \`${typed}\``)
  }
  expect(did).toEqual(['task'])
  // These only read like it. They are notes.
  for (const typed of ['get back in soon in 2 hours', '235 until Monday 9am: check in Soon']) {
    expect(await snooze($, typed)).toContain('- Nothing was moved, because the sidebar could not be read')
  }
  expect(did).toEqual(['task', 'task', 'task'])
})

test('without a section called Now, nothing is filed', async ($, on) => {
  const { did, comeBack } = app(on, { names: ['House', 'Soon', 'Later', 'Whenever'] })
  expect(lines(await snooze($, '235 until Monday 9am: move to House'))).toEqual(['- `Task 235`: moves to `House`'])
  expect(lines(await snooze($, 'wait for input in Soon until 11pm'))).toEqual([
    '- `Write the plan`: gets your note',
    '- Your note: `wait for input in Soon`',
  ])
  expect(await snooze($, '235 to Soon')).toContain('Type when it should come back')
  expect(await snooze($, 'Helper overnight: move to House')).toContain('Not snoozed: `Helper` was left out')
  expect(lines(await snooze($, '214 until Monday 9am'))).toEqual(['- `Task 214`: shows as unread'])
  await comeBack($)
  expect(did).toEqual(['task', 'task', 'task', 'unread b'])
})

test('a snooze set before there was a section called Now moves nothing at its time', async ($, on) => {
  const names = ['House', 'Later']
  const { did, comeBack } = app(on, { names })
  await snooze($, '235 until Monday 9am')
  names.push('Now')
  await comeBack($)
  expect(did).toEqual(['task', 'unread a'])
})

test('"to" in small letters needs a session in front of it, or nothing', async ($, on) => {
  const { did, where } = app(on)
  const asked: string[] = []
  on('tool.call', { tool: 'AskUserQuestion' }, (_, e) => {
    asked.push(e.questions[0]!.question)
    return { deny: 'dismissed' }
  })
  // This names no session, so it is a note whose time was left out.
  expect(await snooze($, 'get back to later')).toContain('Type when it should come back')
  expect(asked).toEqual([])
  await snooze($, '#999 to later')
  expect(asked).toEqual(['No session matches "#999". Which one do you mean?'])
  expect(did).toEqual([])
  expect(await snooze($, 'to later')).toContain('`Write the plan` went to `Later`.')
  expect(where('me')).toBe('Later')
})

test('a word that belongs to the time does not end up in the note', async ($, on) => {
  app(on)
  expect(lines(await snooze($, 'wait for input in Soon on tomorrow')).at(-1)).toBe('- Your note: `wait for input`')
})

test('a scheduled run asked only to move is left out', async ($, on) => {
  const { did } = app(on)
  expect(await snooze($, '"Nightly check" until Monday 9am: move to House')).toBe(
    "Not snoozed: `Nightly check` was left out, because a schedule started it, and the app won't move those.\n\nYou typed: `\"Nightly check\" until Monday 9am: move to House`",
  )
  expect(did).toEqual([])
})

test('"move to Now" with a note is not explained twice', async ($, on) => {
  app(on)
  expect(lines(await snooze($, '235 until Monday 9am: move to Now, then check it'))[0]).toBe(
    '- `Task 235`: went to `Soon`. Then it moves to `Now` and gets your note.',
  )
})

test('a session someone moves while a question is open is read again', async ($, on) => {
  const { did, drag } = app(on)
  on('tool.call', { tool: 'AskUserQuestion' }, (_, e) => {
    drag('a', 'House')
    const { question, options } = e.questions[0]!
    return { result: { questions: e.questions, answers: { [question]: options[0]!.label } } }
  })
  expect(lines(await snooze($, 'task until Monday 9am'))[0]).toBe('- `Task 235`: stays in `House`. Then it shows as unread.')
  expect(did).toEqual(['task'])
})

test('a session the app cannot find any more, once the snooze is set, does not undo the snooze', async ($, on) => {
  let isSet = () => false
  const refuse = {
    get 'get_session a'() {
      return isSet() ? 'It is gone.' : ''
    },
  }
  const { did } = app(on, { refuse })
  isSet = () => did.includes('task')
  const text = await snooze($, '235 and 214 until Monday 9am')
  expect(text).toContain('Snoozed until Monday')
  expect(lines(text)[0]).toContain("- `Task 235`: wasn't moved, because the app said `It is gone`.")
  expect(lines(text)[1]).toContain('- `Task 214`: went to `Soon`.')
})

test('without a section called Now, a pinned session still moves at its time when you ask', async ($, on) => {
  const { did, comeBack } = app(on, { names: ['House'] })
  expect(lines(await snooze($, '"Shopping list" until Monday 9am: move to House'))).toEqual(['- `Shopping list`: moves to `House`'])
  await comeBack($)
  expect(did).toEqual(['task', 'move p House'])
})

test('a nested session whose parent is closed still has it named', async ($, on) => {
  app(on)
  expect(lines(await snooze($, '"Old helper" until Monday 9am'))[0]).toBe(
    '- `Old helper`: stays under its parent `Finished work`. Then it shows as unread.',
  )
})

test('a title that ends like a section is still a title', async ($, on) => {
  const { did } = app(on)
  expect(lines(await snooze($, 'look in soon until Monday 9am'))[0]).toBe('- `Look in Soon`: went to `Soon`. Then it moves to `Now` and shows as unread.')
  expect(await snooze($, 'postpone to soon')).toContain('Type when it should come back')
  expect(await snooze($, '214 and postpone to soon')).toContain('Type when it should come back')
  expect(did).toEqual(['task', 'move c Soon'])
  expect(lines(await snooze($, '214 and look in soon in Whenever until Monday 9am'))[1]).toContain('`Look in Soon`: went to `Whenever`')
  expect(lines(await snooze($, '214 and look in soon until Monday 9am'))[0]).toContain('`Task 214`: went to `Soon`')
})

test('at its time it waits until the app says where a session is', async ($, on) => {
  const { did, drag, comeBack, clock } = app(on)
  await snooze($, '235 until Monday 9am')
  drag('a', undefined)
  const back = comeBack($)
  await clock.advance(1000)
  drag('a', 'Later')
  await clock.advance(1000)
  await back
  expect(did).toEqual(['task', 'move a Soon', 'move a Now', 'unread a'])
})

test('it asks about an unclear word before it refuses a section that is not there', async ($, on) => {
  const { where } = app(on, { names: ['House', 'Now', 'Soon'] })
  const asked: string[] = []
  on('tool.call', { tool: 'AskUserQuestion' }, (_, e) => {
    const { question, options } = e.questions[0]!
    asked.push(question)
    return { result: { questions: e.questions, answers: { [question]: options.at(-1)!.label } } }
  })
  expect(lines(await snooze($, 'check in whenever in 2 hours')).at(-1)).toBe('- Your note: `check in whenever`')
  expect(asked).toEqual(['One session matches "check". Do you mean that one?'])
  expect(where('me')).toBe('Soon')
})

test('when the sidebar cannot be read, a scheduled run in the list does not stop the others', async ($, on) => {
  const { did } = app(on, { refuse: { list_sections: 'No window is open.' } })
  const text = await snooze($, '"Nightly check" and 235 until Monday 9am')
  expect(lines(text)).toEqual([
    '- `Task 235`: shows as unread',
    "- `Nightly check`: left out, because a schedule started it, and the app won't mark those unread.",
    '- Nothing was moved, because the sidebar could not be read: `No window is open.`',
  ])
  expect(did).toEqual(['task'])
})

test('a snooze set with a section called Now, which is gone at its time, moves nothing and does not wait', async ($, on) => {
  const names = ['Now', 'Soon']
  const { did, drag, comeBack } = app(on, { names })
  await snooze($, '235 until Monday 9am')
  names.shift()
  drag('a', undefined)
  expect((await comeBack($)).drop).toBeTruthy()
  expect(did).toEqual(['task', 'move a Soon', 'unread a'])
})

for (const [typed, back] of [
  ['until Monday 9am', ['unread a']],
  ['until Monday 9am: move to House, then check it', ['note a']],
] as const) {
  test(`one you pin before its time stays pinned: "${typed}"`, async ($, on) => {
    const { did, pin, comeBack } = app(on)
    await snooze($, `235 ${typed}`)
    pin('a')
    const { context } = await comeBack($)
    expect(did).toEqual(['task', 'move a Soon', ...back])
    if (typed.includes('move')) expect(context[0]).toContain("- Task 235: It wasn't moved to House: it's pinned, and the app unpins what it moves.")
  })
}

for (const [asked, then] of [
  ['move to House', "isn't moved to `House` either"],
  ['move to Soon, then check it', "isn't moved to `Soon` either, but gets your note"],
] as const) {
  test(`one you pin while a question is open is not promised a move: "${asked}"`, async ($, on) => {
    const { moves, pin, comeBack } = app(on)
    on('tool.call', { tool: 'AskUserQuestion' }, (_, e) => {
      pin('a')
      const { question, options } = e.questions[0]!
      return { result: { questions: e.questions, answers: { [question]: options[0]!.label } } }
    })
    expect(lines(await snooze($, `task until Monday 9am: ${asked}`))[0]).toBe(
      `- \`Task 235\`: stays pinned, because the app unpins what it moves. Then it ${then}.`,
    )
    await comeBack($)
    expect(moves()).toEqual([])
  })
}
