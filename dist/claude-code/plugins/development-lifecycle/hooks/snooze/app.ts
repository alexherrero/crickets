// Calls the Claude desktop app's own tools. No model is involved, and the app
// asks for no permission: a plugin's call is its own grant. Each function here is
// a plain declaration, because Claude Code follows `$` into nothing else.
import type { EngineInterface } from 'claude-code'

import type { Address, Problem, Pull } from './github'
import type { Section, Session } from './request'
import { words } from './text'

/** The app's tools aren't here: a terminal, or another program. */
export class NoApp extends Error {}

/** Calls one of the app's tools. Throws the app's own words when it refuses. */
export async function call($: EngineInterface, server: string, tool: string, args: Record<string, unknown> = {}): Promise<string> {
  let answer
  try {
    answer = await $.mcp.call(server, tool, args)
  } catch (error) {
    throw new NoApp(String((error as Error)?.message ?? error))
  }
  const text = answer.content.map(block => (block.type === 'text' ? block.text : '')).join('').trim()
  if (answer.isError) throw new Error(text || `The app refused ${tool}.`)
  return text
}

type Row = {
  sessionId: string
  title?: string
  cwd?: string
  state?: string
  /** It's in the middle of a turn. */
  isRunning?: boolean
  /** The app has its process. Only in a list. */
  live?: boolean
  nestedUnder?: string
  sideChat?: boolean
  /** Left out while the app doesn't know yet. */
  group?: { name: string } | null
  pinned?: boolean
  scheduledTaskId?: string
  lastActivityAt?: string
  isArchived?: boolean
  /** Of its newest open pull request, else its newest. */
  prNumber?: number
  prState?: string
}

const ENTITIES: Record<string, string> = { '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'", '&amp;': '&' }
/** Titles arrive escaped for a web page. */
const unescaped = (text: string) => text.replace(/&(?:lt|gt|quot|#39|amp);/g, entity => ENTITIES[entity]!)

const asSession = (row: Row): Session => ({
  id: row.sessionId,
  title: unescaped(row.title || 'Untitled session'),
  // A worktree sits inside its repository, which is the name people know.
  folder: (row.cwd ?? '').replace(/\/\.claude\/worktrees\/.*$/, '').split(/[\\/]/).pop() ?? '',
  ...((row.nestedUnder || row.sideChat) && { nested: true }),
  ...(row.nestedUnder && { parent: row.nestedUnder }),
  ...(row.group !== undefined && { section: row.group && unescaped(row.group.name) }),
  ...(row.pinned && { pinned: true }),
})

async function session($: EngineInterface, id: string): Promise<Row> {
  return JSON.parse(await call($, 'ccd_session_mgmt', 'get_session', { session_id: id }))
}

export async function sessionBy($: EngineInterface, id: string): Promise<Session> {
  return asSession(await session($, id))
}

export async function thisSession($: EngineInterface): Promise<Session> {
  return sessionBy($, 'self')
}

async function list($: EngineInterface): Promise<Row[]> {
  return JSON.parse(await call($, 'ccd_session_mgmt', 'list_sessions', { limit: 1000 }))
}

/** The open sessions other than this one, most recent first. */
export async function otherSessions($: EngineInterface): Promise<Session[]> {
  return (await list($)).map(asSession)
}

/** This session's id, and whether its row says that it needs you. */
export async function ownMark($: EngineInterface): Promise<{ id: string; needsYou: boolean }> {
  const { sessionId: id, state } = await session($, 'self')
  return { id, needsYou: state === 'needs_input' }
}

/** Whether the app still runs a session. In doubt it does. A list leaves out the session that asks for it. */
export async function isOpen($: EngineInterface, id: string): Promise<boolean> {
  const rows = await list($).catch((): Row[] => [])
  return rows.find(r => r.sessionId === id)?.live !== false
}

/** The mark on a session's row, left out when the app can't say, and when it last did something. `hasLeft`: something it started still runs. */
export type Activity = { state?: string; activeAt: number; isInTurn: boolean; isArchived: boolean; hasLeft?: boolean }

/** How long a session at work goes without a sign of it, at most. In a long command, the app sees one every minute. */
const QUIET_MS = 90_000

/** What a session is doing now. `isResting`: it's in no turn, and at work in the app only for a command that was typed there. */
export async function activity($: EngineInterface, id: string, isResting = false): Promise<Activity | Problem> {
  try {
    const { state, lastActivityAt, isArchived, ...row } = await session($, id)
    const isRunning = !!row.isRunning && !isResting
    const activeAt = Date.parse(lastActivityAt ?? '')
    // A question at the end of a turn keeps its mark until someone writes, even when a finished background job has
    // the session at work again. While a question is open in the middle of a turn, there's no sign of work.
    const isAtWork = state === 'needs_input' && isRunning && (await $.clock.now()) - activeAt < QUIET_MS
    return { state: isAtWork ? 'working' : isResting && state === 'working' ? 'idle' : state, activeAt, isInTurn: isRunning, isArchived: !!isArchived }
  } catch (error) {
    return { problem: `The app can't say what that session is doing: ${words(error)}` }
  }
}

type PullRow = { number: number; url: string; repo: string; host?: string }
type PullStatus = { bound: boolean; pr?: PullRow; monitor?: { auto_fix?: boolean }; otherBoundPrs?: (PullRow & { auto_fix?: boolean })[] }

async function pullStatus($: EngineInterface, id: string): Promise<PullStatus> {
  return JSON.parse(await call($, 'ccd_pr', 'get_status', { session_id: id }))
}

/** The pull request of the session this runs in, if it has one on GitHub. */
export async function ownPull($: EngineInterface): Promise<Address | undefined> {
  const { bound, pr } = await pullStatus($, 'self')
  return bound && pr && (pr.host ?? 'github.com') === 'github.com' ? { number: pr.number, repo: pr.repo } : undefined
}

/**
 * Whether Auto-fix is on for an open pull request, in any open session. Undefined
 * when the app can't say.
 */
export async function isAutoFixOn($: EngineInterface, pull: Pick<Pull, 'url'>): Promise<boolean | undefined> {
  const isIt = (row?: PullRow) => row?.url.toLowerCase() === pull.url.toLowerCase()
  try {
    const rows: Row[] = JSON.parse(await call($, 'ccd_session_mgmt', 'list_sessions', { limit: 1000 }))
    // A row names one of its pull requests, and an open one if it has any.
    const asked = rows.filter(row => row.prNumber && !['MERGED', 'CLOSED'].includes(row.prState ?? '')).map(row => row.sessionId)
    const all = await Promise.all(['self', ...asked].map(id => pullStatus($, id).catch(() => undefined)))
    const isOn = all.some(one => one && ((isIt(one.pr) && one.monitor?.auto_fix) || one.otherBoundPrs?.some(row => isIt(row) && row.auto_fix)))
    return isOn || (all.includes(undefined) ? undefined : false)
  } catch {
    return undefined
  }
}

/** The sections of the sidebar that someone made. The built-in ones have no name. */
export async function sections($: EngineInterface): Promise<Section[]> {
  const rows: { id: string; kind: string; name: string }[] = JSON.parse(await call($, 'ccd_sidebar', 'list_sections'))
  return rows.filter(row => row.kind === 'manual').map(row => ({ id: row.id, name: unescaped(row.name) }))
}

/**
 * Whether the app holds this session as a schedule's own run, which it won't
 * move or mark until someone writes in it. Only the app knows, so this sets the
 * unread mark to what it already is: that changes nothing, and is refused
 * exactly when the real thing would be.
 */
export async function isUntouchedRun($: EngineInterface, id: string): Promise<boolean> {
  const row = await session($, id)
  if (!row.scheduledTaskId) return false
  if (!row.state) return true
  try {
    await markUnread($, id, row.state === 'unread')
    return false
  } catch (error) {
    if (error instanceof NoApp) throw error
    return true
  }
}

export async function markUnread($: EngineInterface, id: string, unread = true) {
  await call($, 'ccd_sidebar', 'set_unread', { session_id: id, unread })
}

export async function moveTo($: EngineInterface, id: string, section: Section) {
  await call($, 'ccd_sidebar', 'move_sessions', { session_ids: [id], section_id: section.id })
}

export async function sendNote($: EngineInterface, id: string, message: string) {
  const own = await thisSession($).catch(() => undefined)
  if (id !== own?.id) return void (await call($, 'ccd_session_mgmt', 'send_message', { session_id: id, message }))
  // The app won't send a session a message from itself, so the plugin tells it. Not as the person: a note approves nothing.
  const { drop } = await $.prompt.submit({ text: message, wait: false })
  if (drop) throw new Error(drop)
}

export async function archiveThisSession($: EngineInterface) {
  await call($, 'ccd_session_mgmt', 'archive_session', { session_id: 'self', reason: 'The snooze is done.' })
}

// The modes in which a run carries on by itself, as the app names them and as settings do.
const ASKS_NOTHING = { app: /saved in (?:Auto|Bypass permissions) mode/i, settings: ['auto', 'bypassPermissions'] }

/** Sets a one-time task. Its run may stop to ask for something: `mayAsk`. */
export async function schedule(
  $: EngineInterface,
  task: { taskId: string; title: string; prompt: string; fireAt: string },
): Promise<{ mayAsk: boolean }> {
  const said = await call($, 'scheduled-tasks', 'create_scheduled_task', {
    ...task,
    description: 'Wakes sessions set aside with /snooze.',
  })
  if (ASKS_NOTHING.app.test(said)) return { mayAsk: false }
  if (!/mode was not saved/i.test(said)) return { mayAsk: true }
  // The app saved no mode, so the run starts in the one from settings. The task
  // is set by now, so settings that can't be read only mean that it may ask.
  const settings = (await $.settings.read().catch(() => undefined)) as { permissions?: { defaultMode?: string } } | undefined
  return { mayAsk: !ASKS_NOTHING.settings.includes(settings?.permissions?.defaultMode ?? '') }
}

/** The tasks on the app's schedule. A one-time task stays there after it ran, switched off. */
export async function scheduledTasks($: EngineInterface): Promise<{ taskId: string; enabled: boolean; lastRunAt?: string }[]> {
  return JSON.parse(await call($, 'scheduled-tasks', 'list_scheduled_tasks'))
}

export async function unschedule($: EngineInterface, taskId: string) {
  await call($, 'scheduled-tasks', 'delete_scheduled_task', { taskId })
}
