import type { EngineInterface, Register } from 'claude-code'

import { NoApp, archiveThisSession, isUntouchedRun, otherSessions, sections, thisSession } from './app'
import { PANEL, drawPanel, openPanel } from './panel'
import { NOTE_ONLY, type Reading, type Request, readRequest } from './request'
import { type Snooze, carryOut, clearSpentTasks, setSnooze, snoozeIn, whenOf, willDo } from './snooze'
import { sortSelf } from './sort'
import { block, code, words } from './text'

const NOTHING_SET = 'Nothing was snoozed.'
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

/** Reads what was typed, asking until nothing is unclear. Undefined when a question is dismissed. */
async function understand($: EngineInterface, text: string): Promise<Exclude<Reading, { kind: 'question' }> | undefined> {
  const self = await thisSession($)
  const request: Request = {
    text,
    now: 0,
    self,
    sessions: [self, ...(await otherSessions($))],
    sections: /move to/i.test(text) ? await sections($) : [],
    picks: {},
  }
  const looked = new Set<string>()
  for (;;) {
    // A question can wait a while, and `in 10 minutes` counts from its answer.
    request.now = await $.clock.now()
    const reading = readRequest(request)
    if (reading.kind === 'question') {
      const answer = await ask($, reading)
      if (answer === undefined) return undefined
      request.picks![reading.key] = answer
      continue
    }
    if (reading.kind !== 'ready') return reading
    // Only the app knows which sessions a schedule started, one at a time.
    const unseen = reading.actions.map(a => a.session).filter(s => !looked.has(s.id))
    const runs = new Set<string>()
    for (const { id } of unseen) {
      looked.add(id)
      if (await isUntouchedRun($, id)) runs.add(id)
    }
    if (!runs.size) return reading
    const marked = (s: Request['self']) => (runs.has(s.id) ? { ...s, scheduled: true } : s)
    request.sessions = request.sessions.map(marked)
    request.self = marked(request.self)
  }
}

async function snooze($: EngineInterface, text: string): Promise<string> {
  try {
    const reading = await understand($, text)
    if (!reading) return NOTHING_SET
    if (reading.kind === 'refusal') return `${NOTHING_SET} ${reading.text}`
    const leftOut = reading.stuck.map(({ session, why }) => {
      const still = reading.kind === 'ready' && reading.actions.some(a => a.session.id === session.id)
      return `- ${code(session.title)}: ${still ? 'not moved' : 'left out'}, because ${why}.`
    })
    if (reading.kind === 'nothing') return [NOTHING_SET, ...leftOut].join('\n')
    const { snooze: set, mayAsk } = await setSnooze($, reading.at, reading.actions)
    const note = set.tasks.find(t => t.note)?.note
    return [
      `Snoozed until ${whenOf(set.at)}:`,
      ...set.tasks.map(t => `- ${code(t.title)}: ${willDo(t, code)}`),
      ...leftOut,
      ...(note ? [`- Your note: ${code(note)}`] : []),
      '',
      'The app has to be open and the Mac awake then. If not, it happens as soon as they are.',
      ...(mayAsk ? ['It may also stop to ask you something first. To prevent that, change its mode under Scheduled in the app.'] : []),
    ].join('\n')
  } catch (error) {
    if (error instanceof NoApp) return `/snooze works in the Claude desktop app. ${NOTHING_SET}`
    return `${NOTHING_SET} The app said: ${code(words(error))}`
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
async function finishRun($: EngineInterface, id: string) {
  await $.clock.sleep(5000)
  await clearSpentTasks($, id).catch(() => undefined)
  await archiveThisSession($)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'snooze',
      description: 'Set sessions aside until a time you choose',
      argumentHint: '[sessions, or a note] <time>[: note, or move to <section>]',
      immediate: true,
    })
    await $.command.register({ name: 'snoozes', description: 'Show what is snoozed, and when it comes back', immediate: true })
    return next(e)
  })

  // The answer is for the person: no model reads it, now or later.
  on('command.run', { command: 'snooze' }, async ($, e) => ({ text: await snooze($, e.args), isTextDisplayOnly: true }))

  on('command.run', { command: 'snoozes' }, async $ => ({ text: await openPanel($), isTextDisplayOnly: true }))
  on('ui.render', { component: 'Pane', requestId: PANEL }, async ($, e) => drawPanel($, $.ui.resolve(e)))

  // Any turn counts: typed, a timer, another session's message, a finished background job.
  on('turn.start', ($, e, next) => {
    // The turn doesn't wait for this, and a refusal is nobody's problem.
    if (e.agentId === undefined) void sortSelf($).catch(() => undefined)
    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    const id = e.origin?.kind === 'scheduled-trigger' ? snoozeIn(e.text) : undefined
    if (!id) return next(e)
    let report: string | undefined
    try {
      const ended = await carryOut($, id)
      if (ended === 'missing') report = 'This snooze did not run: its record is gone.'
      else if (ended !== 'taken' && ended.state === 'failed') report = reportOn(ended)
    } catch (error) {
      report = `This snooze stopped part-way: ${words(error)}`
    }
    if (report) return next({ ...e, context: [...(e.context ?? []), block(report)] })
    // The app may close first: then the run just stays in the sidebar.
    void finishRun($, id).catch(() => undefined)
    return { drop: 'The snooze is done.' }
  })
}
