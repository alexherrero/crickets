// Decides whether what a snooze waits for has happened. Plain functions: what
// GitHub and the app say comes in, and a reason in plain words comes out.
// In doubt it hasn't happened: "not yet", or "can't tell" with nothing to go by.
import type { Activity } from './app'
import type { Did, Problem, Pull, What } from './github'

export type Outcome = {
  /** "stuck": it won't happen without you. "can't tell": there was no answer to go by. */
  is: 'not yet' | 'happened' | 'stuck' | "can't tell"
  /** A whole sentence. It holds no words that other people wrote on GitHub, apart from account names. */
  why: string
  link?: string
}

const MINUTE = 60_000

const list = (parts: string[]) => (parts.length < 2 ? parts.join('') : `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}`)
const counted = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`
const capital = (text: string) => text[0]!.toUpperCase() + text.slice(1)

/** Whether it can be merged. `isFixing`: Auto-fix is on for it, or undefined when the app can't say. `pr`: how to call it. */
export function isReady(pull: Pull | Problem, pr: string, now: number, isFixing: boolean | undefined): Outcome {
  if ('problem' in pull) return { is: "can't tell", why: pull.problem }
  const link = pull.url
  const say = (is: Outcome['is'], why: string): Outcome => ({ is, why, link })
  if (pull.state === 'MERGED') return say('happened', `${pr} was merged.`)
  if (pull.state === 'CLOSED') return say('stuck', `${pr} was closed without merging.`)

  const { checks } = pull
  const forAutoFix = [
    ...(checks.failed ? [checks.failed === 1 ? 'a check failed' : `${checks.failed} checks failed`] : []),
    ...(pull.mergeable === 'CONFLICTING' || pull.mergeState === 'DIRTY' ? ["there's a conflict with its base branch"] : []),
  ]
  const forYou = [
    ...(pull.areChangesRequested ? ['a reviewer asked for changes'] : []),
    // Nobody merges a draft, so being behind can wait until it's out of draft.
    ...(pull.mergeState === 'BEHIND' && !pull.isDraft ? ["it's behind its base branch"] : []),
  ]
  if (forYou.length || (forAutoFix.length && isFixing === false))
    return say('stuck', `${pr} is stuck: ${list([...(isFixing === false ? forAutoFix : []), ...forYou])}.`)
  if (forAutoFix.length)
    return isFixing
      ? say('not yet', `${pr} isn't ready: ${list(forAutoFix)}, and Auto-fix is on for it.`)
      : say("can't tell", `${pr} isn't ready: ${list(forAutoFix)}. The app doesn't say if Auto-fix is on for it.`)

  if (pull.isDraft) return say('not yet', `${pr} is still a draft.`)
  if (checks.unfinished) return say('not yet', `${pr} has ${counted(checks.unfinished, "check that hasn't", "checks that haven't")} finished.`)
  if (checks.stopped) return say('not yet', `${pr} has ${counted(checks.stopped, 'check that was cancelled or needs someone', 'checks that were cancelled or need someone')}.`)
  if (checks.isCut) return say('not yet', `${pr} has too many checks to tell if they all passed.`)
  // GitHub says `UNSTABLE` for a replaced run too. With no such run, it knows of something that isn't seen here.
  if (pull.mergeState === 'UNSTABLE' && !checks.isMixed) return say('not yet', `${pr} has checks that didn't all pass.`)
  if (pull.isApprovalMissing) return say('not yet', `${pr} still needs an approval.`)
  if (pull.mergeState === 'BLOCKED') return say('not yet', `GitHub doesn't allow merging ${pr} yet.`)
  if (pull.mergeable !== 'MERGEABLE' || !['CLEAN', 'HAS_HOOKS', 'UNSTABLE'].includes(pull.mergeState))
    return say('not yet', `GitHub hasn't worked out yet if ${pr} can be merged.`)
  // Right after a push, GitHub calls it ready until the first check starts.
  if (!checks.total && now - pull.changedAt < 2 * MINUTE) return say('not yet', `${pr} has only just changed, and its checks may not have started.`)
  return say('happened', `${pr} is ready to merge.`)
}

/** Whether it's merged, or closed for good. */
export function isMerged(pull: Pull | Problem, pr: string): Outcome {
  if ('problem' in pull) return { is: "can't tell", why: pull.problem }
  const link = pull.url
  if (pull.state === 'MERGED') return { is: 'happened', why: `${pr} was merged.`, link }
  if (pull.state === 'CLOSED') return { is: 'happened', why: `${pr} was closed without merging.`, link }
  return { is: 'not yet', why: `${pr} isn't merged yet.`, link }
}

/** Whether someone else commented, reviewed or pushed after `since`, when `head` was its last commit. */
export function hasNews(pull: Pull | Problem, pr: string, { since, head }: { since: number; head: string }): Outcome {
  if ('problem' in pull) return { is: "can't tell", why: pull.problem }
  // Older things are in there too.
  const done = pull.done.filter(did => did.at > since)
  // A rewrite brings along commits that aren't new.
  const { to: base } = pull.rewrites.filter(rewrite => rewrite.at > since).at(-1) ?? { to: head }
  const from = pull.commits.findIndex(commit => commit.id === base)
  const isLong = !!base && from < 0 && pull.commits.length >= 100
  // If the last commit from before isn't there, a short list can't say which are new.
  const pushed = from < 0 && !isLong ? [] : pull.commits.slice(from + 1).filter(commit => commit.who)

  const people = new Map<string, Map<What | 'commit', number>>()
  const add = ({ who = 'someone', what, count }: Pick<Did, 'who' | 'count'> & { what: What | 'commit' }) => {
    const theirs = people.get(who) ?? new Map()
    people.set(who, theirs.set(what, (theirs.get(what) ?? 0) + count))
  }
  done.forEach(add)
  for (const { who } of pushed) add({ who, what: 'commit', count: 1 })
  if (!people.size) return { is: 'not yet', why: `${pr} has no news yet.`, link: pull.url }

  const MANY: Partial<Record<What | 'commit', string>> = { push: 'pushes', 'request for changes': 'requests for changes' }
  const lines = [...people].map(([who, theirs]) => `${list([...theirs].map(([what, count]) => counted(count, what, MANY[what])))} from ${who}`)
  const others = lines.length - 3
  const all = others > 0 ? [...lines.slice(0, 3), `more from ${counted(others, 'other')}`] : lines
  return {
    is: 'happened',
    why: `${pr} has news: ${pull.isCut || isLong ? 'at least ' : ''}${all.join('; ')}.`,
    link: done[0]?.url ?? pull.url,
  }
}

const LEFT = 'a command or helper it started is still running'

/** Whether a session has worked and stopped again. `wasWorking`: it was working at `since`. `name`: how to call it. `workedAt`: when it did last, if it says so itself. The app counts a typed command as activity too. */
export function hasFinished(now: Activity | Problem, name: string, { since, wasWorking }: { since: number; wasWorking: boolean }, workedAt?: number): Outcome {
  if ('problem' in now) return { is: "can't tell", why: now.problem }
  const said = capital(name)
  if (now.state === 'working') return { is: 'not yet', why: `${said} ${now.hasLeft ? `stopped, but ${LEFT}` : 'is still working'}.` }
  const ENDS: Record<string, string> = { unread: 'finished', failed: 'failed', needs_input: 'needs you', idle: 'stopped' }
  const end = now.hasLeft ? `stopped over an hour ago, but ${LEFT}` : (ENDS[now.state ?? ''] ?? (now.isArchived ? 'was archived' : undefined))
  if (!end) return { is: "can't tell", why: `The app doesn't say what ${name} is doing.` }
  if (wasWorking || (workedAt ?? now.activeAt) > since) return { is: 'happened', why: `${said} ${end}.` }
  return now.isArchived ? { is: 'stuck', why: `${said} was archived, so it won't work again.` } : { is: 'not yet', why: `${said} hasn't worked since.` }
}
