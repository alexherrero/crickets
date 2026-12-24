import type { EngineInterface, Register } from 'claude-code'

import { NoApp, archiveThisSession, isUntouchedRun, otherSessions, sections, thisSession } from './app'
import { NOTE_ONLY, type Reading, type Request, readRequest } from './request'
import { type Snooze, type Task, carryOut, clearSpentTasks, setSnooze, snoozeIn, whenOf } from './snooze'
import { block, code } from './text'

const NOTHING_SET = 'Nothing was snoozed.'
/** The app's question dialog holds this many choices, and adds "Other" itself. */
const MOST_CHOICES = 4
/** Offered beside a choice that would be the only one: the dialog takes two or more. */
const STOP = 'Snooze nothing'

const words = (error: unknown) => String((error as Error)?.message ?? error)

/** What the app gives as the answer when a question is closed or left alone. */
const NO_ANSWER = /^\[(?:User |No preference)|^The user did not answer/

/** Asks a reading's question. Undefined when nobody answers it. */
async function ask($: EngineInterface, { question, choices }: Extract<Reading, { kind: 'question' }>): Promise<string | undefined> {
  // The way out of a section question comes last, and always shows.
  const wayOut = choices.filter(c => c.id === NOTE_ONLY)
  const shown = [...choices.filter(c => c.id !== NOTE_ONLY).slice(0, MOST_CHOICES - wayOut.length), ...wayOut]
  const labels: string[] = []
  for (const { label } of shown) {
    let own = label
    for (let n = 2; labels.includes(own); n++) own = `${label} (${n})`
    labels.push(own)
  }
  try {
    const answer = await $.ui.ask(question, { header: 'Snooze', options: labels.length > 1 ? labels : [...labels, STOP] })
    const picked = shown[labels.indexOf(answer)]
    if (picked) return picked.id
    return answer === STOP || NO_ANSWER.test(answer) ? undefined : answer.trim() || undefined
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

const willDo = ({ move, note }: Pick<Task, 'move' | 'note'>) =>
  [move && `moves to ${code(move.name)}`, note && 'gets your note'].filter(Boolean).join(' and ') || 'shows as unread'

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
      ...set.tasks.map(t => `- ${code(t.title)}: ${willDo(t)}`),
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
      argumentHint: '[sessions] <time>[: note, or move to <section>]',
      immediate: true,
    })
    return next(e)
  })

  // The answer is for the person: no model reads it, now or later.
  on('command.run', { command: 'snooze' }, async ($, e) => ({ text: await snooze($, e.args), isTextDisplayOnly: true }))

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
