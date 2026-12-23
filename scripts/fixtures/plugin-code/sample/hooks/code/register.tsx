import type { Register } from 'claude-code'

import { greeting } from './greeting'

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'sample', description: 'Say hello' })
    return next(e)
  })

  on('command.run', { command: 'sample' }, (_, e) => ({ text: greeting(e.args) }))
}
