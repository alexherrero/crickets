// The panel that `/snoozes` opens. It draws what the last refresh read, so
// drawing costs nothing. No model is ever involved.
import type { Elements, EngineInterface, RenderElement } from 'claude-code'

import { NoApp } from './app'
import type { Outcome } from './happened'
import { type Listed, cancel, clear, doNow, listSnoozes, willDo } from './snooze'
import { code, words } from './text'
import { goalOf } from './wait'
import { whenOf } from './when'

export const PANEL = 'snoozes'
const REFRESH_MS = 10_000
const RED = '#e5383b'

const SAYS: Partial<Record<Listed['now'], string>> = {
  'off the schedule': "It isn't on the app's schedule any more, so it won't run by itself.",
  running: 'Running now.',
  failed: "It didn't do everything.",
  'broke off': 'It stopped part-way, so some of this may not have happened.',
}

const ENDED: Record<Outcome['is'], string> = {
  happened: 'It happened',
  stuck: 'It got stuck',
  'not yet': 'It ran out of time',
  "can't tell": 'It ran out of time',
}

/** The panel draws text as it is, so the marks that keep it that way in the chat would show. */
const unmarked = (text: string) => text.replaceAll('`', '')

let rows: Listed[] | undefined
let timer: { cancel: () => void } | undefined
let refreshes = 0

/** Reads the list again. A slow look never replaces what a newer one found. */
async function look($: EngineInterface) {
  const mine = ++refreshes
  const read = await listSnoozes($)
  if (mine === refreshes) rows = read
}

async function refresh($: EngineInterface) {
  await look($)
  $.ui.invalidate('ui.render')
}

/** Opens the panel, and answers with what to say in the chat. */
export async function openPanel($: EngineInterface): Promise<string> {
  try {
    await refresh($)
  } catch (error) {
    if (error instanceof NoApp) return '/snoozes works in the Claude desktop app.'
    return `Your snoozes can't be read: ${code(words(error))}`
  }
  const opened = await $.ui.open({ id: PANEL, title: 'Snoozes' })
  return opened.isPlaced ? 'Opened your snoozes beside the chat.' : "The panel can't be shown here. It opens in the Claude desktop app."
}

/** Keeps an open panel up to date, and stops once it is closed. */
async function tick($: EngineInterface) {
  if ((await $.ui.panes()).some(pane => pane.id === PANEL)) return refresh($)
  timer?.cancel()
  timer = undefined
}

export async function drawPanel($: EngineInterface, { Box, Text, Button }: Pick<Elements['desktop'], 'Box' | 'Text' | 'Button'>): Promise<RenderElement> {
  // Also after the plugin was reloaded under an open panel.
  if (!rows) await look($)
  const listed = rows ?? []
  timer ??= $.clock.every(REFRESH_MS, () => void tick($).catch(() => undefined))

  const say = (error: unknown) => $.ui.toast(words(error))
  const button = (label: string, id: string, work: () => Promise<void>) => (
    <Button
      key={`${label} ${id}`}
      label={label}
      onPress={async () => {
        await work().catch(say)
        await refresh($).catch(say)
      }}
    />
  )
  return (
    <Box flexDirection="column" gap={1} padding={1}>
      {listed.length === 0 && <Text dimColor>Nothing is snoozed. Type /snooze and a time to set a session aside.</Text>}
      {listed.map(({ snooze: { id, at, tasks, until, came, changedAt = 0 }, now, seen }) => {
        const note = tasks.find(t => t.note)?.note
        const mayRun = now === 'waiting' || now === 'off the schedule'
        const mayClear = now === 'failed' || now === 'broke off'
        const isOver = now === 'failed' || now === 'came back'
        const says = until && now === 'off the schedule' ? "Its deadline isn't on the app's schedule any more, so only a check can bring it back." : SAYS[now]
        return (
          <Box key={id} flexDirection="column" gap={1} padding={1} borderStyle="round">
            <Text bold>{until ? `Until ${unmarked(goalOf(until))}` : whenOf(at)}</Text>
            {says && <Text color={now === 'running' ? undefined : RED}>{says}</Text>}
            {until && mayRun && (
              <Box flexDirection="column">
                <Text>{`Deadline: ${whenOf(at)}`}</Text>
                <Text color={seen?.is === "can't tell" ? RED : undefined}>{seen ? `Last check, ${whenOf(seen.at)}: ${unmarked(seen.why)}` : 'Not checked yet.'}</Text>
              </Box>
            )}
            {came && <Text>{`${now === 'came back' ? `Came back on ${whenOf(changedAt)}. ` : ''}${ENDED[came.is]}: ${unmarked(came.why)}`}</Text>}
            <Box flexDirection="column">
              {tasks.map(task => (
                <Text key={task.id}>{`${task.title}: ${task.failed ?? (isOver ? 'done as asked' : willDo(task))}`}</Text>
              ))}
            </Box>
            {note && <Text dimColor>{`Your note: ${note}`}</Text>}
            {(mayRun || mayClear) && (
              <Box gap={1}>
                {mayRun && button('Do it now', id, () => doNow($, id))}
                {mayRun && button('Cancel', id, () => cancel($, id))}
                {mayClear && button('Clear', id, () => clear($, id))}
              </Box>
            )}
          </Box>
        )
      })}
    </Box>
  )
}
