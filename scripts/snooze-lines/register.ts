// Reads lines the way `/snooze` does, with the real model. Only
// scripts/try_snooze_lines.py runs this: it's in no plugin that ships, and it
// finds the command's own code in `snooze/`, beside it in a scratch folder.
import type { EngineInterface, Register } from 'claude-code'

import { type Question, THIS_TIME } from './snooze/answer'
import { throughClaude } from './snooze/claude'
import { LONGEST_WAIT, type Reading, type Request, type Session } from './snooze/request'
import { readWhen } from './snooze/when'

/** `answers`: what someone says to the question, a choice's label or other words. */
type Line = { typed: string; clock: string; sessions: string[]; sections: string[]; answers?: string[] }
type ModelCall = Parameters<EngineInterface['model']['complete']>[0]
type Job = { atOnce: number; lines: Line[] }

const two = (n: number) => String(n).padStart(2, '0')
function clockOf(at: number) {
  const d = new Date(at)
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}`
}
const numberOf = (session: Session) => Number(session.id)

/** What a reading would set, in the words of `lines.json`. Undefined: nothing. */
function setBy(reading: Reading, now: number) {
  if (reading.kind === 'move') return { at: null, sessions: reading.sessions.map(numberOf), put_in: reading.into.name }
  if (reading.kind !== 'ready') return undefined
  const { at, actions, into, until } = reading
  const deadline = readWhen(LONGEST_WAIT, now) as { at: number }
  const pr = until && until.what !== 'finishes' ? until.pr : undefined
  return {
    at: until && at === deadline.at ? null : clockOf(at),
    sessions: actions.map(a => numberOf(a.session)),
    note: actions[0]!.note ?? '',
    wait_for: until?.what ?? null,
    pull_request: pr === undefined || pr === 'own' ? (pr ?? null) : `${pr.repo ? `${pr.repo}#` : ''}${pr.number}`,
    wait_session: until?.what === 'finishes' ? numberOf(until.session) : null,
    put_in: into?.name ?? null,
    move_to: actions[0]!.move?.name ?? null,
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'snooze-lines', description: 'Read the lines in a job file with the real model' })
    return next(e)
  })

  on('command.run', { command: 'snooze-lines' }, async ($, e) => {
    const folder = e.args.trim()
    const { atOnce, lines }: Job = JSON.parse(String(await $.fs.read(`${folder}/job.json`)))
    const left = lines.map((line, i) => ({ line, i }))
    const results: Record<string, unknown>[] = []
    const work = async () => {
      for (let next = left.shift(); next; next = left.shift()) {
        const { typed, clock, sessions, sections, answers = [] } = next.line
        const [year, month, day, hour, minute] = clock.split(/\D/).map(Number) as [number, number, number, number, number]
        const now = new Date(year, month - 1, day, hour, minute).getTime()
        const known = sessions.map((title, n): Session => ({ id: String(n + 1), title, folder: '' }))
        const request: Request = { text: typed, now, self: known[0]!, sessions: known, sections: sections.map(name => ({ id: name, name })) }
        const asked: string[] = []
        const said = [...answers]
        const began = await $.clock.now()
        let ms: number | undefined
        const ask = async (question: Question) => {
          ms ??= (await $.clock.now()) - began
          asked.push(question.key)
          if (question.key === 'times') return THIS_TIME
          const answer = said.shift()
          return question.choices.find(c => c.label === answer)?.id ?? answer
        }
        // The line's own clock, and the real model.
        const its = { clock: { now: async () => now }, ui: { status: () => {} }, model: { complete: (call: ModelCall) => $.model.complete(call) } }
        const read = await throughClaude(its as unknown as EngineInterface, request, ask)
        ms ??= (await $.clock.now()) - began
        const reading = read?.(request)
        results.push({ line: next.i, ms, asked, isRead: !!read, set: reading && setBy(reading, now), no: reading?.kind === 'refusal' ? reading.text : undefined })
      }
    }
    await Promise.all(Array.from({ length: atOnce }, work))
    await $.fs.write(`${folder}/answers.json`, JSON.stringify(results))
    return { text: `${results.length} lines read` }
  })
}
