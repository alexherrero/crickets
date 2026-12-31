// Whether what a snooze waits for has happened, for every answer GitHub and the app can give.
import { expect, test } from 'claude-code/testing'

import type { Activity } from './app'
import type { Pull } from './github'
import { hasFinished, isMerged, isReady } from './happened'

const SINCE = Date.UTC(2026, 11, 23, 9, 0)
const NOW = SINCE + 3_600_000
const READY: Pull = {
  number: 371, repo: 'octo/tools', url: 'https://github.com/octo/tools/pull/371', state: 'OPEN', isDraft: false, changedAt: SINCE,
  mergeable: 'MERGEABLE', mergeState: 'CLEAN', isApprovalMissing: false, areChangesRequested: false,
  checks: { total: 3, failed: 0, unfinished: 0, stopped: 0, isCut: false, isMixed: false }, head: 'c1', done: [], isCut: false, rewrites: [], commits: [{ id: 'c1' }],
}
const checks = (more: Partial<Pull['checks']>) => ({ checks: { ...READY.checks, ...more } })
const ready = (more: Partial<Pull>, isFixing: boolean | undefined = false) => {
  const { is, why, link } = isReady({ ...READY, ...more }, 'PR 371', NOW, isFixing)
  expect(link).toBe(READY.url)
  return `${is}: ${why}`
}
const cases = <T,>(name: string, decide: (given: T) => string, rows: [T, string][]) =>
  test(name, () => {
    for (const [given, want] of rows) expect(`${JSON.stringify(given)} -> ${decide(given)}`).toBe(`${JSON.stringify(given)} -> ${want}`)
  })

cases<Partial<Pull>>('ready to merge', ready, [
  [{}, 'happened: PR 371 is ready to merge.'],
  [{ mergeState: 'HAS_HOOKS' }, 'happened: PR 371 is ready to merge.'],
  [{ state: 'MERGED', mergeable: 'UNKNOWN', mergeState: 'UNKNOWN' }, 'happened: PR 371 was merged.'],
  [{ state: 'CLOSED' }, 'stuck: PR 371 was closed without merging.'],
  [{ mergeState: 'UNSTABLE', ...checks({ isMixed: true }) }, 'happened: PR 371 is ready to merge.'],
  [{ mergeState: 'UNSTABLE' }, "not yet: PR 371 has checks that didn't all pass."],
  [{ mergeState: 'UNSTABLE', ...checks({ total: 0 }) }, "not yet: PR 371 has checks that didn't all pass."],
  [{ isDraft: true, mergeState: 'DRAFT' }, 'not yet: PR 371 is still a draft.'],
  [{ isApprovalMissing: true, mergeState: 'BLOCKED' }, 'not yet: PR 371 still needs an approval.'],
  // GitHub may let you merge without it, and it's still missing.
  [{ isApprovalMissing: true }, 'not yet: PR 371 still needs an approval.'],
  [{ mergeState: 'BLOCKED' }, "not yet: GitHub doesn't allow merging PR 371 yet."],
  [{ mergeable: 'UNKNOWN' }, "not yet: GitHub hasn't worked out yet if PR 371 can be merged."],
  [{ mergeState: 'UNKNOWN' }, "not yet: GitHub hasn't worked out yet if PR 371 can be merged."],
  [{ mergeState: 'SOMETHING_NEW' }, "not yet: GitHub hasn't worked out yet if PR 371 can be merged."],
  [checks({ unfinished: 2 }), "not yet: PR 371 has 2 checks that haven't finished."],
  [checks({ stopped: 1 }), 'not yet: PR 371 has 1 check that was cancelled or needs someone.'],
  [checks({ stopped: 2 }), 'not yet: PR 371 has 2 checks that were cancelled or need someone.'],
  [{ mergeable: 'CONFLICTING' }, "stuck: PR 371 is stuck: there's a conflict with its base branch."],
  [{ mergeState: 'DIRTY' }, "stuck: PR 371 is stuck: there's a conflict with its base branch."],
  [{ mergeState: 'BEHIND' }, "stuck: PR 371 is stuck: it's behind its base branch."],
  // Nobody merges a draft, so that can wait until it's out of draft.
  [{ isDraft: true, mergeState: 'BEHIND' }, 'not yet: PR 371 is still a draft.'],
  [{ isDraft: true, mergeState: 'BEHIND', ...checks({ unfinished: 1 }) }, 'not yet: PR 371 is still a draft.'],
  [{ areChangesRequested: true }, 'stuck: PR 371 is stuck: a reviewer asked for changes.'],
  // What's stuck comes first, also in a draft and while other checks run.
  [{ isDraft: true, ...checks({ failed: 1, unfinished: 1 }) }, 'stuck: PR 371 is stuck: a check failed.'],
  [{ isDraft: true, mergeState: 'BEHIND', ...checks({ failed: 1 }) }, 'stuck: PR 371 is stuck: a check failed.'],
  [{ isDraft: true, mergeState: 'BEHIND', mergeable: 'CONFLICTING' }, "stuck: PR 371 is stuck: there's a conflict with its base branch."],
  [{ isDraft: true, mergeState: 'BEHIND', areChangesRequested: true }, 'stuck: PR 371 is stuck: a reviewer asked for changes.'],
  [{ isDraft: true, mergeState: 'BEHIND', state: 'CLOSED' }, 'stuck: PR 371 was closed without merging.'],
  [{ areChangesRequested: true, mergeState: 'BEHIND', mergeable: 'CONFLICTING', ...checks({ failed: 2 }) },
    "stuck: PR 371 is stuck: 2 checks failed, there's a conflict with its base branch, a reviewer asked for changes and it's behind its base branch."],
])

test('with Auto-fix on, a failed check or a conflict is not stuck, and the rest still is', () => {
  const failed = checks({ failed: 1 })
  expect(ready(failed, true)).toBe("not yet: PR 371 isn't ready: a check failed, and Auto-fix is on for it.")
  expect(ready({ mergeable: 'CONFLICTING' }, true)).toBe("not yet: PR 371 isn't ready: there's a conflict with its base branch, and Auto-fix is on for it.")
  expect(ready({ ...failed, areChangesRequested: true }, true)).toBe('stuck: PR 371 is stuck: a reviewer asked for changes.')
  expect(ready({ ...failed, mergeState: 'BEHIND' }, true)).toBe("stuck: PR 371 is stuck: it's behind its base branch.")
  expect(ready({ ...failed, mergeState: 'BEHIND', isDraft: true }, true)).toBe("not yet: PR 371 isn't ready: a check failed, and Auto-fix is on for it.")
  expect(ready({ mergeState: 'BEHIND', isDraft: true }, true)).toBe('not yet: PR 371 is still a draft.')
  expect(ready({}, true)).toBe('happened: PR 371 is ready to merge.')
})
test("when the app doesn't say if Auto-fix is on, a failed check or a conflict can't be told", () => {
  // Not `undefined` through `ready`, which would make it off.
  const decide = (more: Partial<Pull>) => isReady({ ...READY, ...more }, 'PR 371', NOW, undefined)
  expect(decide(checks({ failed: 1 }))).toEqual({ is: "can't tell", why: "PR 371 isn't ready: a check failed. The app doesn't say if Auto-fix is on for it.", link: READY.url })
  expect(decide({ mergeState: 'DIRTY' }).is).toBe("can't tell")
  expect(decide({ ...checks({ failed: 1 }), areChangesRequested: true }).why).toBe('PR 371 is stuck: a reviewer asked for changes.')
  expect(decide({ mergeState: 'BEHIND', isDraft: true })).toEqual({ is: 'not yet', why: 'PR 371 is still a draft.', link: READY.url })
  expect(decide({}).is).toBe('happened')
})

test('no answer but a whole one is ready', () => {
  // Every mix of what can be in the way: it's ready only when nothing is.
  const ways: Partial<Pull>[] = [
    { isDraft: true }, { mergeable: 'UNKNOWN' }, { mergeable: 'CONFLICTING' }, { mergeState: 'BLOCKED' }, { mergeState: 'BEHIND' }, { mergeState: 'UNKNOWN' }, { mergeState: 'DIRTY' },
    { isApprovalMissing: true }, { areChangesRequested: true }, checks({ failed: 1 }), checks({ unfinished: 1 }), checks({ stopped: 1 }), checks({ isCut: true }), checks({ total: 0 }),
  ]
  for (let mix = 0; mix < 2 ** ways.length; mix++) {
    const more = ways.filter((_, i) => mix & (1 << i))
    const pull = { ...READY, changedAt: NOW, ...Object.assign({}, ...more), checks: Object.assign({}, READY.checks, ...more.map(way => way.checks && Object.fromEntries(Object.entries(way.checks).filter(([key, value]) => value !== READY.checks[key as 'failed'])))) } as Pull
    for (const isFixing of [true, false, undefined])
      if ((isReady(pull, 'PR 371', NOW, isFixing).is === 'happened') !== (mix === 0)) throw new Error(`${JSON.stringify(more)} with Auto-fix ${isFixing}`)
  }
})

test('merged, or closed without merging', () => {
  const merged = (more: Partial<Pull>) => isMerged({ ...READY, ...more }, 'PR 371')
  expect(merged({ state: 'MERGED' })).toEqual({ is: 'happened', why: 'PR 371 was merged.', link: READY.url })
  expect(merged({ state: 'CLOSED' })).toEqual({ is: 'happened', why: 'PR 371 was closed without merging.', link: READY.url })
  for (const more of [{}, { areChangesRequested: true }, { mergeable: 'CONFLICTING' }, checks({ failed: 1 })]) expect(merged(more).is).toBe('not yet')
  expect(isMerged({ problem: 'No.' }, 'PR 371')).toEqual({ is: "can't tell", why: 'No.' })
})

test('a session that worked and stopped has finished, whatever its state', () => {
  const finished = (now: Partial<Activity>, wasWorking: boolean) => {
    const { is, why } = hasFinished({ activeAt: SINCE - 1, isInTurn: false, isArchived: false, ...now }, 'this session', { since: SINCE, wasWorking })
    return `${is}: ${why}`
  }
  const later = { activeAt: SINCE + 1 }
  for (const [state, want] of [
    ['unread', 'This session finished.'], ['failed', 'This session failed.'], ['needs_input', 'This session needs you.'], ['idle', 'This session stopped.'],
  ] as const) {
    expect(finished({ state }, true)).toBe(`happened: ${want}`)
    expect(finished({ state, ...later }, false)).toBe(`happened: ${want}`)
    // It wasn't working then, and hasn't since.
    expect(finished({ state }, false)).toBe("not yet: This session hasn't worked since.")
    expect(finished({ state, activeAt: NaN }, false)).toBe("not yet: This session hasn't worked since.")
  }
  for (const wasWorking of [true, false]) expect(finished({ state: 'working', ...later }, wasWorking)).toBe('not yet: This session is still working.')
  for (const now of [{}, { state: 'something new' }]) expect(finished({ ...now, ...later }, true)).toBe("can't tell: The app doesn't say what this session is doing.")
  expect(finished({ isArchived: true }, true)).toBe('happened: This session was archived.')
  expect(finished({ isArchived: true, ...later }, false)).toBe('happened: This session was archived.')
  expect(finished({ state: 'something new', isArchived: true }, true)).toBe('happened: This session was archived.')
  expect(finished({ isArchived: true }, false)).toBe("stuck: This session was archived, so it won't work again.")
  // What it says of its own turns comes before what the app counts as activity.
  const says = (workedAt: number, wasWorking = false) => hasFinished({ state: 'idle', isInTurn: false, isArchived: false, ...later }, 'this session', { since: SINCE, wasWorking }, workedAt).is
  expect([says(0), says(SINCE), says(SINCE + 1), says(0, true)]).toEqual(['not yet', 'not yet', 'happened', 'happened'])
  // With something it left running, it says so while it waits and when it's over.
  const LEFT = 'a command or helper it started is still running'
  expect(finished({ state: 'working', hasLeft: true }, true)).toBe(`not yet: This session stopped, but ${LEFT}.`)
  expect(finished({ state: 'idle', hasLeft: true }, true)).toBe(`happened: This session stopped over an hour ago, but ${LEFT}.`)
  expect(finished({ state: 'idle', hasLeft: true, ...later }, false)).toBe(`happened: This session stopped over an hour ago, but ${LEFT}.`)
  expect(finished({ state: 'idle', hasLeft: true }, false)).toBe("not yet: This session hasn't worked since.")
  expect(hasFinished({ problem: 'Gone.' }, 'NAS', { since: SINCE, wasWorking: true })).toEqual({ is: "can't tell", why: 'Gone.' })
})
