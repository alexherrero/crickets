// What a session notes when its turn ends with something still running, from
// what Claude Code tells the plugin.
import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

const NOW = new Date(2026, 11, 23, 21, 0).getTime()
const WRAP_UP = 'mcp__ccd_turn__wrap_up'

type Row = Record<string, any>

/** Stands in for the app around one session. */
function app(on: On, row: Row = {}) {
  const self: Row = { sessionId: 'me', title: 'Write the plan', state: 'working', isRunning: true, ...row }
  const clock = mock.clock(on, { now: NOW })
  const store = new Map<string, unknown>()
  on('store.get', (_, e) => ({ value: store.get(e.key), ...(e.isVersioned && { version: 1 }) }) as never)
  on('store.set', (_, e) => (store.set(e.key, e.value), { value: { isSet: true, version: 1 } }) as never)
  on('store.delete', (_, e) => ({ value: { isDeleted: store.delete(e.key), version: 0 } }) as never)
  on('store.keys', () => ({ value: [...store.keys()] }))
  const heard: string[] = []
  /** What the app does before it answers. */
  const app = { answers: async () => {}, isGone: false, calls: 0 }
  on('mcp.call', async (_, { tool }) => {
    app.calls++
    await app.answers()
    if (app.isGone) throw new Error('No such server.')
    return { value: { content: [{ type: 'text', text: JSON.stringify(tool === 'get_session' ? self : []) }], isError: false } }
  })
  on('command.register', (_, e) => ({ value: { command: e.name } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('tool.call', () => ({ result: 'ok' }) as never)
  on('classic.Stop', () => {
    heard.push('stopped')
    return {}
  })
  return { clock, heard, app, store, left: () => store.get('left:me') }
}

const SHELL = { id: 'b1', type: 'shell', status: 'running', description: 'Runs the secret suite', command: 'npm run secret-suite' }
const HELPER = { id: 'h1', type: 'subagent', status: 'running', description: 'Reads the secret file', agent_type: 'Explore' }
const turn = ($: any, more: Row = {}) => $.turn.start({ text: 'Carry on.', turnId: 't', ...more })
const stop = ($: any, tasks?: Row[], more: Row = {}) => $.classic.Stop({ stop_hook_active: false, last_assistant_message: 'The secret suite runs.', background_tasks: tasks, ...more })
const over = ($: any, reason: string, more: Row = {}) => $.turn.complete({ answer: '', durationMs: 1, isAborted: reason === 'aborted', turnId: 't', reason, ...more })
const asks = ($: any, ask?: string, more: Row = {}) => $.tool.call({ tool: WRAP_UP, recap: 'It runs.', ...(ask && { ask }), ...more })

test('a turn ends with a command or a helper running: it notes since when, and nothing about it', async ($, on) => {
  const { clock, left, store } = app(on)
  for (const tasks of [[SHELL], [HELPER], [SHELL, HELPER]]) {
    await clock.advance(1000)
    await turn($)
    await stop($, tasks)
    expect(left()).toEqual({ since: clock.now(), isMarkOld: false })
  }
  expect([...store.keys()]).toEqual(['left:me'])
})

test('the note is there before the turn is over', async ($, on) => {
  const { app: it, heard, clock, left } = app(on)
  let answer = () => {}
  it.answers = () => new Promise(resolve => (answer = resolve))
  const stopped = stop($, [SHELL])
  await clock.settle()
  expect(heard).toEqual([])
  answer()
  await stopped
  expect([heard, left()]).toEqual([['stopped'], { since: NOW, isMarkOld: false }])
})

test('the app answers too late: the turn is over after 5 seconds, and nothing is noted any more', async ($, on) => {
  const { app: it, clock, heard, store } = app(on)
  let answer = () => {}
  it.answers = () => new Promise(resolve => (answer = resolve))
  const stopped = stop($, [SHELL])
  await clock.advance(4900)
  expect(heard).toEqual([])
  await clock.advance(100)
  await stopped
  expect(heard).toEqual(['stopped'])
  answer()
  await clock.settle()
  expect([...store.keys()]).toEqual([])
})

test('the app takes 3 seconds: the hour counts from when the turn stopped', async ($, on) => {
  const { app: it, clock, left } = app(on)
  let answer = () => {}
  it.answers = () => new Promise(resolve => (answer = resolve))
  const stopped = stop($, [SHELL])
  await clock.advance(3000)
  answer()
  await stopped
  expect(left()).toEqual({ since: NOW, isMarkOld: false })
})

test("a note that can't be read, or from a clock that was set back, is dropped like any other", async ($, on) => {
  const { clock, left, store } = app(on)
  for (const odd of [{}, true, 'x', { since: 'soon' }, { since: null }, { since: { toString: 1 } }, { since: NOW + 10_000 }]) {
    store.set('left:me', odd)
    await stop($, [])
    await clock.settle()
    expect([odd, left()]).toEqual([odd, undefined])
  }
})

test('the next turn ends with nothing running: the note goes, and the turn waits for nobody', async ($, on) => {
  const { app: it, clock, heard, left } = app(on)
  for (const tasks of [[], undefined]) {
    it.answers = async () => {}
    await stop($, [SHELL])
    let answer = () => {}
    it.answers = () => new Promise(resolve => (answer = resolve))
    await stop($, tasks)
    expect(heard.splice(0)).toEqual(['stopped', 'stopped'])
    await clock.settle()
    answer()
    await clock.settle()
    expect(left()).toBe(undefined)
  }
})

for (const reason of ['aborted', 'error', 'refusal', 'answer']) {
  test(`a turn that ends with "${reason}" ${reason === 'answer' ? 'keeps' : 'drops'} the note`, async ($, on) => {
    const { clock, left } = app(on)
    await stop($, [SHELL])
    await over($, reason)
    await clock.settle()
    expect(!!left()).toBe(reason === 'answer')
  })
}

test("a helper's own turns change nothing", async ($, on) => {
  const { clock, left } = app(on)
  await stop($, [SHELL], { agent_id: 'h1' })
  expect(left()).toBe(undefined)
  await stop($, [SHELL])
  await stop($, [], { agent_id: 'h1' })
  await over($, 'aborted', { agentId: 'h1' })
  await clock.settle()
  expect(left()).toEqual({ since: NOW, isMarkOld: false })
})

test('a session that starts again drops the note of its old process, but not one it has written since', async ($, on) => {
  const { app: it, clock, left } = app(on)
  const start = () => $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await stop($, [SHELL])
  await clock.advance(60_000)
  await start()
  await clock.settle()
  expect(left()).toBe(undefined)
  // The app isn't ready for it at first, and by its next try there's a new note.
  it.isGone = true
  await start()
  await clock.advance(1000)
  it.isGone = false
  await stop($, [SHELL])
  await clock.advance(5000)
  expect(left()).toEqual({ since: clock.now() - 5000, isMarkOld: false })
})

for (const [what, ends] of [
  ['a session starts again', $ => $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })],
  ['a turn ends with nothing running', $ => stop($, [])],
  ['a turn is interrupted', $ => over($, 'aborted')],
] as [string, ($: any) => Promise<unknown>][]) {
  test(`the app doesn't answer when ${what}: the old note goes a little later`, async ($, on) => {
    const { app: it, clock, left } = app(on)
    await stop($, [SHELL])
    it.isGone = true
    await ends($)
    await clock.advance(20_000)
    expect(!!left()).toBe(true)
    it.isGone = false
    await clock.advance(60_000)
    expect(left()).toBe(undefined)
  })
}

for (const [what, isOld, does] of [
  ['asked nothing', true, async () => {}],
  ['only summed up', true, $ => asks($)],
  ['asked something itself', false, $ => asks($, 'Merge it?')],
  ['asked, and then summed up again without a question', true, async $ => (await asks($, 'Merge it?'), await asks($))],
  ['has a helper that asked', true, $ => asks($, 'Merge it?', { agentId: 'h1' })],
  ['asked in the turn before', true, async $ => (await asks($, 'Merge it?'), await turn($))],
  ['asked, and then a helper started', false, async $ => (await asks($, 'Merge it?'), await turn($, { agentId: 'h1' }))],
] as [string, boolean, ($: any) => Promise<unknown>][]) {
  test(`its row shows a question before the turn is over, and this turn ${what}: that question is ${isOld ? 'old' : 'new'}`, async ($, on) => {
    const { left } = app(on, { state: 'needs_input' })
    await turn($)
    await does($)
    await stop($, [SHELL])
    expect(left()).toEqual({ since: NOW, isMarkOld: isOld })
  })
}

test("without the app's tools, as in a terminal, the turn ends all the same and nothing is noted", async ($, on) => {
  const { app: it, heard, clock, store } = app(on)
  it.isGone = true
  await stop($, [SHELL])
  await stop($, [])
  await over($, 'aborted')
  await clock.advance(100_000)
  expect([heard, [...store.keys()]]).toEqual([['stopped', 'stopped'], []])
  // It doesn't keep trying.
  const { calls } = it
  await clock.advance(600_000)
  expect(it.calls).toBe(calls)
})
