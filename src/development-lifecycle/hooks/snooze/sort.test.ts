import type { McpToolResult, On, PromptOrigin } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import type { Section, Session } from './request'
import { goesTo } from './sort'

const NAMES = ['House', 'Now', 'Soon', 'Later', 'Whenever']
const id = (name: string) => `cg-${name}`

type Row = Record<string, unknown>
const group = (name: string | null) => ({ group: name && { id: id(name), name } })

/** Stands in for the app, with one session in it: the one this runs in. */
function app(on: On, { row = {}, names = NAMES, refuse = [] as string[], broken = false } = {}) {
  const self: Row = { sessionId: 'self-id', title: 'Fix the import', cwd: '/code/agentm', ...group(null), ...row }
  const moves: Row[] = []
  const tried: string[] = []
  const models: string[] = []
  mock.store(on)
  const clock = mock.clock(on)
  for (const event of ['model.complete', 'model.fork'] as const) {
    on(event, () => {
      models.push(event)
      return { deny: 'No model here.' }
    })
  }
  // The app moves a schedule's own run only once someone has written in it.
  let isUntouched = !!row.scheduledTaskId
  on('prompt.submit', (_, e) => {
    if (e.origin?.kind !== 'scheduled-trigger') isUntouched = false
    return { text: e.text }
  })
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  const held: Record<string, Promise<void>> = {}
  /** Keeps the next call of a tool waiting until the function it returns is called. */
  const hold = (tool: string) => {
    let release = () => {}
    held[tool] = new Promise(resolve => (release = resolve))
    return release
  }
  on('mcp.call', async (_, { tool, args }) => {
    tried.push(tool)
    const wait = held[tool]
    delete held[tool]
    await wait
    if (broken) throw new Error('No such server.')
    const said = (value: unknown, isError = false): { value: McpToolResult } => ({
      value: { content: [{ type: 'text', text: isError ? String(value) : JSON.stringify(value) }], isError },
    })
    if (refuse.includes(tool) || (tool === 'move_sessions' && isUntouched)) return said('Not now.', true)
    if (tool === 'get_session') return said(self)
    if (tool === 'list_sections') {
      return said([{ id: 'pinned', kind: 'pinned', name: '' }, ...names.map(name => ({ id: id(name), kind: 'manual', name }))])
    }
    if (tool !== 'move_sessions') throw new Error(`Nothing should call ${tool}.`)
    moves.push(args)
    const to = names.find(name => id(name) === args.section_id)!
    Object.assign(self, group(to))
    return said('Moved.')
  })
  return { self, moves, tried, models, clock, hold }
}

/** Each way a session starts work, as Claude Code names where the prompt came from. */
const WAYS: Record<string, PromptOrigin> = {
  'you write in it': { kind: 'composer' },
  'you write in it from your phone': { kind: 'bridge' },
  'the app sends what you typed': { kind: 'sdk' },
  'a timer wakes it': { kind: 'scheduled-trigger' },
  'another session messages it': { kind: 'peer' },
  'another session uses SendMessage': { kind: 'peer-send-message' },
  'a background job reports back': { kind: 'task-notification' },
}

let turns = 0
const turn = ($: any, more: Row = {}) => $.turn.start({ text: 'Carry on.', turnId: `t${++turns}`, ...more })

/** A prompt comes in and its turn starts, as Claude Code does it. */
async function start($: any, origin: PromptOrigin) {
  const { drop } = await $.prompt.submit({ text: 'Carry on.', origin, wait: false })
  expect(drop).toBe(undefined)
  await turn($)
}

const TO_NOW = { session_ids: ['self'], section_id: id('Now') }

for (const [way, origin] of Object.entries(WAYS)) {
  for (const from of ['Soon', 'Later', 'Whenever', null]) {
    test(`${way}: from ${from ?? 'no section'} it goes to Now, at once and with no model`, async ($, on) => {
      const { moves, models, clock } = app(on, { row: group(from) })
      await start($, origin)
      // Settling lets work that is under way finish. No time passes on the clock.
      await clock.settle()
      expect(moves).toEqual([TO_NOW])
      expect(models).toEqual([])
    })
  }

  test(`${way}: in any other section it stays there`, async ($, on) => {
    const { moves, clock } = app(on, { row: group('House') })
    await start($, origin)
    await clock.settle()
    expect(moves).toEqual([])
  })
}

const LEFT: [string, Parameters<typeof app>[1]][] = [
  ['already in Now', { row: group('Now') }],
  ['nested under another', { row: { ...group('Later'), nestedUnder: 'other' } }],
  ['a side chat', { row: { sideChat: true } }],
  ['pinned', { row: { ...group('Later'), pinned: true } }],
]
for (const [what, setup] of LEFT) {
  test(`a session ${what} is left alone`, async ($, on) => {
    const { moves, clock, tried } = app(on, setup)
    await turn($)
    await clock.settle()
    expect(tried).toContain('get_session')
    expect(moves).toEqual([])
  })
}

test('without a section called Now it is left alone, and not even looked up', async ($, on) => {
  const { moves, clock, tried } = app(on, { row: group('Later'), names: ['House', 'Soon', 'Later', 'Nowhere'] })
  await turn($)
  await clock.settle()
  expect(tried).toEqual(['list_sections'])
  expect(moves).toEqual([])
})

for (const [where, to] of [['no section', [TO_NOW]], ['House', []]] as const) {
  test(`when the app takes 4 seconds to say it is in ${where}, that still counts`, async ($, on) => {
    const { self, moves, clock } = app(on, { row: { group: undefined } })
    await turn($)
    await clock.advance(3900)
    expect(moves).toEqual([])
    Object.assign(self, group(where === 'House' ? where : null))
    await clock.advance(100)
    expect(moves).toEqual([...to])
  })
}

test('a look left over from an earlier turn does not bring back a session you moved out', async ($, on) => {
  const { self, moves, clock } = app(on, { row: { group: undefined } })
  await turn($)
  await clock.advance(200)
  Object.assign(self, group(null))
  await turn($)
  await clock.settle()
  expect(moves).toEqual([TO_NOW])
  Object.assign(self, group('Later'))
  await clock.advance(10_000)
  expect(moves).toEqual([TO_NOW])
})

test('nor does one whose answer from the app comes late', async ($, on) => {
  const { self, moves, clock, hold } = app(on, { row: group('Later') })
  const release = hold('get_session')
  await turn($)
  await clock.settle()
  await turn($)
  await clock.settle()
  expect(moves).toEqual([TO_NOW])
  Object.assign(self, group('Later'))
  release()
  await clock.settle()
  expect(moves).toEqual([TO_NOW])
})

test('when the app never says where it is, it is left alone and no longer asked about', async ($, on) => {
  const { self, moves, tried, clock } = app(on, { row: { group: undefined } })
  await turn($)
  await clock.advance(6000)
  Object.assign(self, group('Later'))
  await clock.advance(3_600_000)
  expect(moves).toEqual([])
  expect(tried.filter(tool => tool === 'get_session').length).toBe(5)
})

test("a subagent's turn moves nothing, and asks the app nothing", async ($, on) => {
  const { tried, clock } = app(on, { row: group('Later') })
  await turn($, { agentId: 'agent-1' })
  await clock.settle()
  expect(tried).toEqual([])
})

test('a session moved out of Now while it works stays out until it next starts work', async ($, on) => {
  const { self, moves, clock } = app(on)
  await turn($)
  await clock.settle()
  expect(moves).toEqual([TO_NOW])
  Object.assign(self, group('Later'))
  // The turn goes on, a message joins it, and hours pass.
  await $.prompt.submit({ text: 'One more thing.', origin: { kind: 'peer' }, turnId: `t${turns}`, wait: false } as any)
  await clock.advance(3 * 3_600_000)
  expect(moves.length).toBe(1)
  await turn($)
  await clock.settle()
  expect(moves).toEqual([TO_NOW, TO_NOW])
})

test('a scheduled report stays outside the sections until you write in it', async ($, on) => {
  const { moves, tried, clock } = app(on, { row: { scheduledTaskId: 'nightly' } })
  await start($, { kind: 'scheduled-trigger' })
  await clock.settle()
  expect(tried).toContain('move_sessions')
  expect(moves).toEqual([])
  await start($, { kind: 'composer' })
  await clock.settle()
  expect(moves).toEqual([TO_NOW])
})

for (const tool of ['get_session', 'list_sections', 'move_sessions']) {
  test(`when the app refuses ${tool}, the turn starts all the same`, async ($, on) => {
    const { tried, moves, clock } = app(on, { row: group('Later'), refuse: [tool] })
    expect((await turn($)).turnId).toBe(`t${turns}`)
    await clock.settle()
    expect(tried).toContain(tool)
    expect(moves).toEqual([])
  })
}

test("without the app's tools, as in a terminal, the turn starts all the same", async ($, on) => {
  const { tried, clock } = app(on, { broken: true })
  expect((await turn($)).turnId).toBe(`t${turns}`)
  await clock.settle()
  expect(tried.length).toBeGreaterThan(0)
})

test('a turn does not wait for an app that is slow to answer', async ($, on) => {
  const { moves, clock, hold } = app(on, { row: group('Later') })
  const release = hold('get_session')
  expect((await turn($)).turnId).toBe(`t${turns}`)
  expect(moves).toEqual([])
  release()
  await clock.settle()
  expect(moves).toEqual([TO_NOW])
})

const session: Session = { id: 'a', title: 'A', folder: '' }

test('a session whose section is not known goes nowhere, and one in none goes to Now', () => {
  const sections: Section[] = [{ id: 'n', name: 'Now' }]
  expect(goesTo(session, sections)).toBe(undefined)
  expect(goesTo({ ...session, section: null }, sections)).toEqual(sections[0])
})

test('names count in any capitals', () => {
  const sections: Section[] = [{ id: 'n', name: 'now ' }]
  expect(goesTo({ ...session, section: 'LATER' }, sections)).toEqual(sections[0])
  expect(goesTo({ ...session, section: 'NOW' }, sections)).toBe(undefined)
  expect(goesTo({ ...session, section: 'Later this week' }, sections)).toBe(undefined)
})
