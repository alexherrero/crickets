import type { EngineInterface, Register } from 'claude-code'

import { NoApp, archiveThisSession, isUntouchedRun, otherSessions, sections, thisSession } from './app'
import { type Checker, keepChecking, noteTurn, runOut } from './check'
import { NOT_CHOSEN, throughClaude } from './claude'
import { forgetLeft, noteLeft } from './left'
import { PANEL, drawPanel, openPanel } from './panel'
import { NOTE_ONLY, type Reading, type Request, type Session, type Settled, STAND_IN, namesSection, readRequest, sectionCalled } from './request'
import { type Snooze, type Task, cancel, clearSpentTasks, setSnooze, snoozeIn, willDo } from './snooze'
import { type Placed, goesTo, isSorted, setAside, sortSelf } from './sort'
import { block, code, sentences, words } from './text'
import { firstLook, goalOf, startWatching } from './wait'
import { whenOf } from './when'

/** How much of a refused line is repeated, in letters. */
const MOST_TYPED = 200
/** The app's question dialog holds this many choices, and adds "Other" itself. */
const MOST_CHOICES = 4
/** Offered beside a choice that would be the only one: the dialog takes two or more. */
const STOP = { id: undefined, label: 'Snooze nothing' }

/** What the app gives as the answer when a question is closed or left alone. */
const NO_ANSWER = /^\[(?:User |No preference)|^The user did not answer/

/** Asks a reading's question. Undefined when nobody answers it. */
async function ask($: EngineInterface, { question, choices }: Extract<Reading, { kind: 'question' }>): Promise<string | undefined> {
  // The way out of a section question comes last, and always shows.
  const wayOut = choices.filter(c => c.id === NOTE_ONLY)
  const shown: { id?: string; label: string }[] = [...choices.filter(c => c.id !== NOTE_ONLY).slice(0, MOST_CHOICES - wayOut.length), ...wayOut]
  if (shown.length < 2) shown.push(STOP)
  // A repeated name gets a number that makes it nobody else's.
  // In any capitals, since that is how a typed answer is read.
  const used = new Set(choices.map(c => c.label.toLowerCase()))
  const labels = shown.map(({ label }, i) => {
    if (shown.findIndex(c => c.label === label) === i) return label
    let n = 2
    while (used.has(`${label} (${n})`.toLowerCase())) n++
    used.add(`${label} (${n})`.toLowerCase())
    return `${label} (${n})`
  })
  try {
    const answer = await $.ui.ask(question, { header: 'Snooze', options: labels })
    const picked = shown[labels.indexOf(answer)]
    if (picked) return picked.id
    return NO_ANSWER.test(answer) ? undefined : answer.trim() || undefined
  } catch {
    return undefined
  }
}

type Understood = {
  reading: Settled
  request: Request
  /** Why the sidebar can't be read. */
  unread?: string
  /** Claude couldn't be reached, so today's matching read it. */
  isMatched: boolean
}

/** Has Claude read what was typed, or else today's matching, which asks until nothing is unclear. */
async function understand($: EngineInterface, text: string): Promise<Understood> {
  const self = await thisSession($)
  let unread: string | undefined
  const read = await sections($).catch(error => {
    if (error instanceof NoApp) throw error
    unread = words(error)
    return STAND_IN
  })
  const request: Request = {
    text,
    now: 0,
    self,
    sessions: [self, ...(await otherSessions($))],
    sections: read,
    picks: {},
  }
  // A snooze that names no section doesn't need the sidebar.
  const needsNone = (reading: Reading) => {
    if (unread !== undefined && namesSection(reading)) throw new Error(unread)
  }
  const byClaude = await throughClaude($, request, async question => {
    needsNone(question)
    return ask($, question)
  })
  const looked = new Set<string>()
  for (;;) {
    // A question can wait a while, and `in 10 minutes` counts from its answer.
    if (!byClaude) request.now = await $.clock.now()
    const reading = (byClaude ?? readRequest)(request)
    needsNone(reading)
    if (reading.kind === 'question') {
      const answer = await ask($, reading)
      if (answer === undefined) return { reading: { kind: 'refusal', text: NOT_CHOSEN }, request, isMatched: false }
      request.picks![reading.key] = answer
      continue
    }
    const understood = { reading, request, unread, isMatched: !byClaude }
    if (reading.kind !== 'ready' && reading.kind !== 'move') return understood
    // Only the app knows which sessions a schedule started, one at a time.
    const chosen = reading.kind === 'move' ? reading.sessions : reading.actions.map(a => a.session)
    const unseen = chosen.filter(s => !looked.has(s.id))
    const runs = new Set<string>()
    for (const { id } of unseen) {
      looked.add(id)
      if (await isUntouchedRun($, id)) runs.add(id)
    }
    if (!runs.size) return understood
    const marked = (s: Session) => (runs.has(s.id) ? { ...s, scheduled: true } : s)
    request.sessions = request.sessions.map(marked)
    request.self = marked(request.self)
  }
}

/** What happens to a session at its time, once it is where `placed` says. */
function thenDoes(task: Task, { session }: Placed, { sections }: Request): string {
  const { move, note } = task
  const now = sectionCalled('Now', sections)
  // It was pinned, or put under another, while a question was open. Without a section called Now, a pinned one does move then.
  if (move && ((session.pinned && now) || session.nested)) return `isn't moved to ${code(move.name)} either${note ? ', but gets your note' : ''}`
  if (move && note && now && isSorted(move.name) && move.name !== now.name) {
    return `${willDo(task, code)}, which starts it, so it ends in \`Now\``
  }
  const toNow = !move && !session.scheduled && goesTo(session, sections)
  return `${toNow ? 'moves to `Now` and ' : ''}${willDo(task, code)}`
}

/** The end of a refusal: what was typed. The session's own record of the line is blank. A long one keeps both its ends. */
function typedAs(text: string) {
  const typed = [...text.trim()]
  if (typed.length > MOST_TYPED) typed.splice(MOST_TYPED / 2, typed.length - MOST_TYPED, ' … ')
  return typed.length ? `\n\nYou typed: ${code(typed.join(''))}` : ''
}

/** The reply when nothing was set: why, in one sentence, at most one more under it, and what was typed. */
function notSnoozed(typed: string, why: string) {
  const [first = '', second] = sentences(why)
  // Names keep their capital.
  const reason = first.replace(/^(?!Claude\b)[A-Z](?=[a-z']*\s)/, letter => letter.toLowerCase())
  return `Not snoozed: ${reason}${second ? `\n${second}` : ''}${typedAs(typed)}`
}

async function snooze($: EngineInterface, text: string, self: Checker): Promise<string> {
  try {
    const { reading, request, unread, isMatched } = await understand($, text)
    const { into } = reading.kind === 'nothing' || reading.kind === 'refusal' ? {} : reading
    const place = (session: Session) => setAside($, session, request.sections, into)
    if (reading.kind === 'move') {
      const placed: Placed[] = []
      for (const session of reading.sessions) placed.push(await place(session))
      const what = placed.some(p => p.moved) ? 'It was only moved, with no wake-up set.' : 'Nothing was moved, and no wake-up is set.'
      return notSnoozed(text, `${what} ${placed.map(p => `${code(p.session.title)} ${p.said.replace(/\.$/, '')}`).join('; ')}.`)
    }
    if (reading.kind === 'refusal') return notSnoozed(text, `${isMatched ? "Claude couldn't be reached. " : ''}${reading.text}`)
    if (reading.kind === 'nothing') return notSnoozed(text, `${reading.stuck.map(({ session, why }) => `${code(session.title)} was left out, because ${why}`).join('; ')}.`)
    const leftOut = reading.stuck.map(({ session, why }) => {
      const still = reading.actions.some(a => a.session.id === session.id)
      return `- ${code(session.title)}: ${still ? 'not moved' : 'left out'}, because ${why}.`
    })
    const first = reading.until && (await firstLook($, reading.until, self.isInTurn ? undefined : request.self.id))
    if (first && 'no' in first) return notSnoozed(text, first.no)
    const files = unread === undefined && !!sectionCalled('Now', request.sections)
    const { snooze: set, mayAsk } = await setSnooze($, reading.at, reading.actions, files, first?.wait)
    const lines: string[] = []
    for (const [i, task] of set.tasks.entries()) {
      const placed = files || into ? await place(reading.actions[i]!.session) : undefined
      lines.push(`- ${code(task.title)}: ${placed ? `${placed.said} Then it ${thenDoes(task, placed, request)}.` : willDo(task, code)}`)
    }
    if (first) {
      // Only now: nobody may bring a session back before it was moved away.
      await startWatching($, set.id, first.wait, first.outcome).catch(async error => {
        await cancel($, set.id)
        throw error
      })
    }
    const note = set.tasks.find(t => t.note)?.note
    const wait = set.until
    return [
      wait ? `Snoozed until ${goalOf(wait)}, or until ${whenOf(set.at)} at the latest:` : `Snoozed until ${whenOf(set.at)}:`,
      ...lines,
      ...(wait?.what === 'finishes' && !wait.wasWorking ? [`- ${code(wait.title)} isn't working right now, so this waits for the next time it works and stops.`] : []),
      ...leftOut,
      ...(unread !== undefined ? [`- Nothing was moved, because the sidebar could not be read: ${code(unread)}`] : []),
      ...(note ? [`- Your note: ${code(note)}`] : []),
      '',
      wait
        ? `A running session checks this every ${wait.what === 'finishes' ? 'minute' : '2 minutes'}. The app has to be open, the Mac awake and a session running. If not, it happens as soon as they are.`
        : 'The app has to be open and the Mac awake then. If not, it happens as soon as they are.',
      ...(mayAsk ? [`${wait ? 'At the deadline, it' : 'It'} may also stop to ask you something first. To prevent that, change its mode under Scheduled in the app.`] : []),
    ].join('\n')
  } catch (error) {
    if (error instanceof NoApp) return notSnoozed(text, '`/snooze` only works in the Claude desktop app.')
    const [said = ''] = sentences(words(error))
    return notSnoozed(text, `The app said ${code(said.replace(/\.$/, ''))}.`)
  }
}

const reportOn = (snooze: Snooze) => {
  const failed = snooze.tasks.filter(t => t.failed)
  const fine = snooze.tasks.filter(t => !t.failed)
  return [
    `The snooze due ${whenOf(snooze.at)} didn't do everything:`,
    ...failed.map(t => `- ${t.title}: ${t.failed}`),
    ...(fine.length ? [`Done as asked: ${fine.map(t => t.title).join(', ')}`] : []),
  ].join('\n')
}

/** Ends a run that did its work, once its prompt has settled. */
async function finishRun($: EngineInterface, id: string, self: Checker) {
  await self.busy
  await $.clock.sleep(5000)
  await clearSpentTasks($, id).catch(() => undefined)
  await archiveThisSession($)
}

export const register: Register = on => {
  const self: Checker = { restsUntil: 0, busy: Promise.resolve(), isInTurn: false, workedAt: 0 }
  /** Whether this turn has put a question to you, in the box the app shows under it. */
  let hasAsked = false
  on('session.start', async ($, e, next) => {
    // After the app was closed, this is the first chance anyone gets.
    keepChecking($, self)
    // What it left running went with its old process.
    forgetLeft($, await $.clock.now())
    await $.command.register({
      name: 'snooze',
      description: 'Set sessions aside until a time, or until something happens',
      argumentHint: '<in your own words: how long, or until what, and what to do then>',
      immediate: true,
    })
    await $.command.register({ name: 'snoozes', description: 'Show what is snoozed, and when it comes back', immediate: true })
    return next(e)
  })

  // The answer is for the person: no model reads it, now or later.
  on('command.run', { command: 'snooze' }, async ($, e) => ({ text: await snooze($, e.args, self), isTextDisplayOnly: true }))

  on('command.run', { command: 'snoozes' }, async $ => ({ text: await openPanel($), isTextDisplayOnly: true }))
  on('ui.render', { component: 'Pane', requestId: PANEL }, async ($, e) => drawPanel($, $.ui.resolve(e)))

  // Any turn counts: typed, a timer, another session's message, a finished background job.
  on('turn.start', async ($, e, next) => {
    // The turn doesn't wait for this, and a refusal is nobody's problem.
    if (e.agentId === undefined) {
      hasAsked = false
      noteTurn($, self, true, await $.clock.now())
      void sortSelf($).catch(() => undefined)
    }
    return next(e)
  })

  on('tool.call', { tool: 'mcp__ccd_turn__wrap_up' }, ($, e, next) => {
    if (e.agentId === undefined) hasAsked = !!e.ask
    return next(e)
  })
  on('classic.Stop', async ($, e, next) => {
    if (e.agent_id !== undefined) return next(e)
    if (e.background_tasks?.length) await noteLeft($, hasAsked)
    else forgetLeft($, await $.clock.now())
    return next(e)
  })
  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) {
      const now = await $.clock.now()
      noteTurn($, self, false, now)
      // One that was interrupted or failed isn't told what still runs.
      if (e.reason !== 'answer') forgetLeft($, now)
    }
    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    const id = e.origin?.kind === 'scheduled-trigger' ? snoozeIn(e.text) : undefined
    if (!id) return next(e)
    let report: string | undefined
    try {
      const ended = await runOut($, id, self)
      if (ended === 'missing') report = 'This snooze did not run: its record is gone.'
      else if (ended !== 'taken' && ended.state === 'failed') report = reportOn(ended)
    } catch (error) {
      report = `This snooze stopped part-way: ${words(error)}`
    }
    if (report) return next({ ...e, context: [...(e.context ?? []), block(report)] })
    // The app may close first: then the run just stays in the sidebar.
    void finishRun($, id, self).catch(() => undefined)
    return { drop: 'The snooze is done.' }
  })
}
