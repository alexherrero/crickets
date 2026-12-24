import { expect, test } from 'claude-code/testing'

test('/sample answers without a model', async $ => {
  const ran = await $.command.run({ command: 'sample', args: 'crickets' })
  expect(ran.text).toBe('Hello, crickets.')
})
