// Asks the real model to read each line, with the call `/snooze` makes. Only
// scripts/try_snooze_lines.py runs this: it's in no plugin that ships.
import type { Register } from 'claude-code'

import { INSTRUCTIONS, type Line, SCHEMA, requestFor } from './reader'

type Job = { models: string[]; atOnce: number; lines: (Omit<Line, 'now'> & { clock: string })[] }

/** Longer than any answer worth waiting for. */
const LIMIT_MS = 20_000
/** Room for the answer, beside a note as long as the line. */
const MOST_TOKENS = 1000

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'snooze-lines', description: 'Read the lines in a job file with the real model' })
    return next(e)
  })

  on('command.run', { command: 'snooze-lines' }, async ($, e) => {
    const folder = e.args.trim()
    const { models, atOnce, lines }: Job = JSON.parse(String(await $.fs.read(`${folder}/job.json`)))
    const calls = models.flatMap(model => lines.map((line, i) => ({ model, line, i })))
    const answers: Record<string, unknown>[] = []
    const work = async () => {
      for (let call = calls.shift(); call; call = calls.shift()) {
        const { model, line, i } = call
        const [year, month, day, hour, minute] = line.clock.split(/\D/).map(Number) as [number, number, number, number, number]
        const prompt = requestFor({ ...line, now: new Date(year, month - 1, day, hour, minute) })
        const began = await $.clock.now()
        const reply = await $.model.complete({ model, system: INSTRUCTIONS, prompt, schema: SCHEMA, maxTokens: MOST_TOKENS + line.typed.length, timeoutMs: LIMIT_MS })
        const ms = (await $.clock.now()) - began
        answers.push({
          model, line: i, ms, usage: reply.usage,
          ...(reply.isAnswered ? { text: reply.text, answeredBy: reply.model } : { failed: [reply.reason, 'status' in reply && reply.status].filter(Boolean).join(' ') }),
        })
      }
    }
    await Promise.all(Array.from({ length: atOnce }, work))
    await $.fs.write(`${folder}/answers.json`, JSON.stringify(answers))
    return { text: `${answers.length} answers` }
  })
}
