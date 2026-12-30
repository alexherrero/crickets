// What a snooze waits for, apart from a time: what its record keeps, the look
// that decides whether it's set at all, and how it stands after that. Sessions
// that check the same thing share one key in the plugin's store.
import type { EngineInterface } from 'claude-code'

import { isAutoFixOn, ownPull } from './app'
import { type Problem, type Pull, askGitHub } from './github'
import { type Outcome, hasFinished, hasNews, isMerged, isReady } from './happened'
import { doing } from './left'
import type { Session } from './request'
import { code } from './text'
import type { Until } from './until'

/** `since`: when it was first looked at. What's older doesn't count. */
export type Wait = { since: number } & (
  | { what: 'ready' | 'merged' | 'news'; number: number; repo: string; head: string }
  | { what: 'finishes'; id: string; title: string; wasWorking: boolean }
)

const GOALS = { ready: 'is ready to merge', merged: 'is merged', news: 'has news', finishes: 'finishes' }
const nameOf = (wait: Wait) => (wait.what === 'finishes' ? code(wait.title) : `PR ${wait.number}`)
/** What has to happen, as it's said after "until". */
export const goalOf = (wait: Wait) => `${nameOf(wait)}${wait.what === 'finishes' ? '' : ` in ${code(wait.repo)}`} ${GOALS[wait.what]}`

/** How it stands now. `pull`: GitHub's answer, for a pull request. `workedAt`: what a session says itself. */
export async function howItStands($: EngineInterface, wait: Wait, pull?: Pull | Problem, workedAt?: number): Promise<Outcome> {
  const name = nameOf(wait)
  if (wait.what === 'finishes') return hasFinished(await doing($, wait.id), name, wait, workedAt)
  if (wait.what === 'merged') return isMerged(pull!, name)
  if (wait.what === 'news') return hasNews(pull!, name, wait)
  const now = await $.clock.now()
  const outcome = isReady(pull!, name, now, undefined)
  // Asking about Auto-fix takes a call for each session with a pull request, so only where it matters.
  if ('problem' in pull! || outcome.is !== "can't tell") return outcome
  return isReady(pull!, name, now, await isAutoFixOn($, pull!))
}

/** Looks at what someone wants to wait for. `no`: why there's nothing to wait for, or no way to tell. `resting`: the session this is typed in, if it's in no turn. */
export async function firstLook($: EngineInterface, until: Until<Session>, resting?: string): Promise<{ wait: Wait; outcome: Outcome } | { no: string }> {
  const since = await $.clock.now()
  if (until.what === 'finishes') {
    const { id, title } = until.session
    const now = await doing($, id, id === resting)
    const wait: Wait = { what: until.what, id, title, wasWorking: 'state' in now && now.state === 'working', since }
    // The app may count the command that is being typed just now.
    const outcome = hasFinished(now, nameOf(wait), wait, id === resting ? 0 : undefined)
    return outcome.is === 'not yet' ? { wait, outcome } : { no: outcome.why }
  }
  const address = until.pr === 'own' ? await ownPull($) : until.pr
  if (!address) return { no: 'This session has no pull request on GitHub.' }
  const pull = await askGitHub($, address, since)
  if ('problem' in pull) return { no: pull.problem }
  const { number, repo, head } = pull
  const wait: Wait = { what: until.what, number, repo, head, since }
  const outcome = await howItStands($, wait, pull)
  if (outcome.is === 'not yet') return { wait, outcome }
  const isForReviewer = outcome.is === 'stuck' && pull.areChangesRequested
  return { no: outcome.why + (isForReviewer ? ` To wait for what people do next: ${code(`/snooze until ${repo}#${number} has news`)}` : '') }
}

/** How a thing stood for one snooze, and when that was looked at. */
export type Seen = Outcome & { at: number }
/** What the sessions that check one thing share. */
export type Watch = {
  /** When someone last set out to check it. */
  at: number
  /** The session that did. Left out until the first check. */
  by?: string
  /** Every snooze that waits for it, by id. Those that are over stay until all are. */
  saw: Record<string, Seen>
  /** When a session last started or ended a turn, as it says itself. 0: none since someone waits. Left out while it says nothing, as on an older version. */
  workedAt?: number
  /** Whether it is in a turn, as it says itself. Until that ends, the app's time counts: only that shows a second question. */
  isInTurn?: boolean
}

export const WATCH = 'watch:'
export const watchOf = (wait: Wait) => WATCH + (wait.what === 'finishes' ? wait.id : `${wait.repo}#${wait.number}`)

/** Changes what's shared without losing what another session writes. `change` returns nothing to leave it. */
export async function changeWatch($: EngineInterface, key: string, change: (watch?: Watch) => Watch | undefined) {
  for (;;) {
    const { value, version } = await $.store.get(key, { isVersioned: true })
    const changed = change(value as Watch | undefined)
    if (!changed || (await $.store.set(key, changed, { ifVersion: version })).isSet) return
  }
}

/** Has running sessions check it for this snooze too. One that others wait for already is still checked when it was going to be. */
export async function startWatching($: EngineInterface, id: string, wait: Wait, outcome: Outcome) {
  // If it was checked meanwhile, that didn't look for this one, and nothing newer is coming.
  await changeWatch($, watchOf(wait), (watch = { at: wait.since, saw: {} }) => ({ ...watch, saw: { ...watch.saw, [id]: { ...outcome, at: Math.max(wait.since, watch.at) } } }))
}
