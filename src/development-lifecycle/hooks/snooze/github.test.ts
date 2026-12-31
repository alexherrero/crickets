// What is asked of GitHub and the app, and how their answers are read. Both are stand-ins.
import type { EngineInterface, ProcessRunInit, ProcessRunResult } from 'claude-code'
import { expect, test } from 'claude-code/testing'

import { activity, isAutoFixOn, ownPull } from './app'
import { askGitHub } from './github'
import { hasNews, isReady } from './happened'

const SINCE = Date.UTC(2026, 11, 23, 9, 0)
const NOW = SINCE + 3_600_000
/** `minutes` after the snooze was set. */
const at = (minutes: number) => new Date(SINCE + minutes * 60_000).toISOString()
const URL = 'https://github.com/octo/tools/pull/371'

type Row = Record<string, any>
const user = (login: string) => ({ __typename: 'User', login })
const bot = (login: string) => ({ __typename: 'Bot', login })
const comment = (minutes: number, author: Row | null) => ({ __typename: 'IssueComment', createdAt: at(minutes), url: `${URL}#issuecomment-${minutes}`, author })
const review = (minutes: number, author: Row | null, state = 'COMMENTED', comments = 0) => ({
  __typename: 'PullRequestReview', submittedAt: at(minutes), state, url: `${URL}#pullrequestreview-${minutes}`, author, comments: { totalCount: comments },
})
const rewrite = (minutes: number, actor: Row, oid?: string) => ({ __typename: 'HeadRefForcePushedEvent', createdAt: at(minutes), actor, afterCommit: oid ? { oid } : null })
const commit = (oid: string, login?: string) => ({ commit: { oid, authors: { nodes: [{ user: login ? { login } : null }] } } })
/** A run of a workflow, and one of its checks. */
const suite = (databaseId: number, status = 'COMPLETED', more: Row = {}) => ({
  databaseId, status, conclusion: status === 'COMPLETED' ? 'SUCCESS' : null, workflowRun: { event: 'pull_request', workflow: { databaseId: 1 } }, ...more,
})
const check = (name: string, conclusion: string | null, inSuite = 1, status = conclusion ? 'COMPLETED' : 'IN_PROGRESS') => ({
  __typename: 'CheckRun', name, status, conclusion, checkSuite: { databaseId: inSuite },
})
const status = (state: string) => ({ __typename: 'StatusContext', state })

/** GitHub's answer for a pull request that is ready, apart from what's given. */
function answer({ suites = [suite(1)], hasMoreSuites = false, checks = [check('build', 'SUCCESS')], rollup = 'SUCCESS', isCut = false, commits = [commit('c1')], items = [], hasMore = false, hasMoreReviews = false, ...more }: Row = {}) {
  const pullRequest = {
    state: 'OPEN', isDraft: false, updatedAt: at(0), mergeable: 'MERGEABLE', mergeStateStatus: 'CLEAN', reviewDecision: null, headRefOid: 'c1',
    headRef: { associatedPullRequests: { totalCount: 1 } },
    latestOpinionatedReviews: { nodes: [] },
    head: { nodes: [{ commit: { oid: 'c1', checkSuites: { pageInfo: { hasPreviousPage: hasMoreSuites }, nodes: suites }, statusCheckRollup: checks.length ? { state: rollup, contexts: { pageInfo: { hasNextPage: isCut }, nodes: checks } } : null } }] },
    commits: { nodes: commits },
    timelineItems: { pageInfo: { hasPreviousPage: hasMore }, nodes: items.filter((item: Row) => !item.state) },
    reviews: { pageInfo: { hasPreviousPage: hasMoreReviews }, nodes: items.filter((item: Row) => item.state) },
    ...more,
  }
  return { data: { viewer: { login: 'Me-Myself' }, repository: { nameWithOwner: 'octo/tools', pullRequest } } }
}

/** An engine whose only command is a stand-in for `gh`. `argvs` and `hosts`: how it was run. */
function gh(result: Partial<ProcessRunResult> | Error) {
  const argvs: (readonly string[])[] = []
  const hosts: (string | undefined)[] = []
  const run = async (argv: readonly string[], init?: ProcessRunInit) => {
    argvs.push(argv)
    hosts.push(init?.env?.GH_HOST)
    if (result instanceof Error) throw result
    return { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false, ...result }
  }
  return { $: { process: { run } } as unknown as EngineInterface, argvs, hosts }
}
const says = (more: Row = {}) => gh({ stdout: JSON.stringify(answer(more)) })
const PR = { number: 371, repo: 'octo/tools' }

test('one request, as a list of arguments, that asks for no text and no token', async () => {
  const { $, argvs } = says()
  const pull = await askGitHub($, PR, SINCE)
  expect('problem' in pull ? pull.problem : [pull.number, pull.repo, pull.url, pull.head]).toEqual([371, 'octo/tools', URL, 'c1'])
  expect(argvs.length).toBe(1)
  const argv = argvs[0]!
  const query = argv.at(-1)!
  // `-F` would read a file for `@name`, and turn an owner called `123` into a number.
  expect(argv).toEqual(['gh', 'api', 'graphql', '-f', 'owner=octo', '-f', 'name=tools', '-F', 'number=371', '-f', `since=${at(0)}`, '-f', query])
  expect(query.startsWith('query=query(')).toBe(true)
  expect(/\b(?:mutation|body\w*|title|message\w*|bio|email|token)\b/i.test(query)).toBe(false)
})

test('without a repository, `gh` fills in the one of this session, if it is on github.com', async () => {
  const { $, argvs, hosts } = says()
  const pull = await askGitHub($, { number: 371 }, SINCE)
  expect('repo' in pull && pull.repo).toBe('octo/tools')
  const argv = argvs[0]!
  for (const value of ['owner={owner}', 'name={repo}']) expect(argv[argv.indexOf(value) - 1]).toBe('-F')
  expect(hosts).toEqual(['github.com'])
})

test('the way to name one from elsewhere has the number you typed', async () => {
  const { $ } = gh({ exitCode: 1, stderr: 'no git remotes found' })
  expect(await askGitHub($, { number: 42 }, SINCE)).toEqual({ problem: "This session's folder isn't in a repository on GitHub. Use the pull request's link, or `owner/repo#42`." })
})

test('what is no pull request is never asked about', async () => {
  const { $, argvs } = says()
  const repos = ['', 'octo', 'octo/', '/tools', 'octo/..', 'octo/.', 'octo/a b', 'octo/tools/more', '@file/tools', '-octo/tools', '$(whoami)/tools', 'octo/tools\n', '{owner}/{repo}']
  for (const pr of [...repos.map(repo => ({ number: 1, repo })), ...[0, -1, 1.5, NaN, 1e9].map(number => ({ number, repo: 'octo/tools' }))])
    expect(await askGitHub($, pr, SINCE)).toEqual({ problem: "That isn't a pull request on GitHub." })
  expect(argvs).toEqual([])
})

const NOT_FOUND = (path: string[]) => JSON.stringify({ data: { repository: path.length > 1 ? { pullRequest: null } : null }, errors: [{ type: 'NOT_FOUND', path, message: 'Could not resolve' }] })
for (const [name, result, want, repo = 'octo/tools'] of [
  ['the command is missing', new Error('spawn gh ENOENT'), "The `gh` command didn't start. It has to be installed on this Mac."],
  ['it takes too long', new Error('The command timed out after 20000 ms'), 'GitHub took too long to answer.'],
  ['signed out', { exitCode: 1, stderr: "gh: API rate limit exceeded for 192.0.2.1. (But here's the good news: Authenticated requests get a higher rate limit.) (HTTP 403)" }, "You're signed out of GitHub. Run `gh auth login` in a terminal."],
  ['a sign-in that no longer works', { exitCode: 1, stdout: '{"message":"Bad credentials","status":"401"}', stderr: 'gh: Bad credentials (HTTP 401)' }, "You're signed out of GitHub. Run `gh auth login` in a terminal."],
  ['no such pull request', { exitCode: 1, stdout: NOT_FOUND(['repository', 'pullRequest']), stderr: 'gh: Could not resolve' }, "There's no PR 371 in `octo/tools`."],
  ['no such pull request here', { exitCode: 1, stdout: NOT_FOUND(['repository', 'pullRequest']) }, "There's no PR 371 in this session's repository.", ''],
  ['no such repository', { exitCode: 1, stdout: NOT_FOUND(['repository']) }, "GitHub can't find `octo/tools`, or doesn't let this account see it."],
  ['no such repository here', { exitCode: 1, stdout: NOT_FOUND(['repository']) }, "GitHub can't find this session's repository, or doesn't let this account see it.", ''],
  ['no repository here', { exitCode: 1, stderr: 'fatal: not a git repository (or any of the parent directories): .git' }, "This session's folder isn't in a repository on GitHub. Use the pull request's link, or `owner/repo#371`.", ''],
  ['a folder from another host', { exitCode: 1, stderr: 'none of the git remotes configured for this repository correspond to the GH_HOST environment variable.' }, "This session's folder isn't in a repository on GitHub. Use the pull request's link, or `owner/repo#371`.", ''],
  ['too many questions', { exitCode: 1, stderr: 'gh: API rate limit exceeded for user ID 1. (HTTP 403)' }, 'GitHub has had too many questions from this account for now.'],
  ['too many questions, said another way', { exitCode: 1, stdout: '{"errors":[{"type":"RATE_LIMITED"}]}' }, 'GitHub has had too many questions from this account for now.'],
  ['not allowed', { exitCode: 1, stdout: '{"data":{"repository":null},"errors":[{"type":"FORBIDDEN","path":["repository"]}]}' }, "GitHub doesn't let this account see that."],
  ['not allowed, said another way', { stdout: '{"data":{"repository":null},"errors":[{"type":"FORBIDDEN","path":["repository"]}]}' }, "GitHub doesn't let this account see that."],
  ['trouble on their side', { exitCode: 1, stdout: '{"data":null,"errors":[{"message":"Something went wrong"}]}' }, "GitHub can't be reached right now."],
  ['no network', { exitCode: 1, stderr: 'Post "https://api.github.com/graphql": dial tcp: lookup api.github.com: no such host' }, "GitHub can't be reached right now."],
  ['words that are no answer', { stdout: '<html>' }, "GitHub's answer couldn't be read."],
  ['nothing at all', { stdout: '' }, "GitHub's answer couldn't be read."],
  ['an answer with a part missing', { stdout: '{"data":{"viewer":{"login":"me"},"repository":{"nameWithOwner":"octo/tools","pullRequest":{"state":"OPEN"}}}}' }, "GitHub's answer couldn't be read."],
] as [string, Partial<ProcessRunResult> | Error, string, string?][])
  test(`it says why GitHub couldn't be read: ${name}`, async () => {
    const pull = await askGitHub(gh(result).$, { number: 371, ...(repo && { repo }) }, SINCE)
    expect(pull).toEqual({ problem: want })
    expect([isReady(pull, 'PR 371', NOW, false), hasNews(pull, 'PR 371', { since: SINCE, head: 'c1' })]).toEqual([{ is: "can't tell", why: want }, { is: "can't tell", why: want }])
  })

/** What `gh` answers, read and decided on. */
const ready = async (more: Row) => {
  const { is, why } = isReady(await askGitHub(says(more).$, PR, SINCE), 'PR 371', NOW, false)
  return `${is}: ${why}`
}
const other = { workflowRun: { event: 'push', workflow: { databaseId: 1 } } }
const app = { workflowRun: null }
for (const [name, more, want] of [
  ['every check passed', {}, 'happened: PR 371 is ready to merge.'],
  ['merged', { state: 'MERGED', mergeable: 'UNKNOWN', mergeStateStatus: 'UNKNOWN' }, 'happened: PR 371 was merged.'],
  ['closed', { state: 'CLOSED' }, 'stuck: PR 371 was closed without merging.'],
  ['a draft', { isDraft: true }, 'not yet: PR 371 is still a draft.'],
  ['a conflict', { mergeable: 'CONFLICTING' }, "stuck: PR 371 is stuck: there's a conflict with its base branch."],
  ['a conflict, said another way', { mergeStateStatus: 'DIRTY' }, "stuck: PR 371 is stuck: there's a conflict with its base branch."],
  ['behind its base', { mergeStateStatus: 'BEHIND' }, "stuck: PR 371 is stuck: it's behind its base branch."],
  ['a draft behind its base', { isDraft: true, mergeStateStatus: 'BEHIND' }, 'not yet: PR 371 is still a draft.'],
  ['not worked out yet', { mergeable: 'UNKNOWN' }, "not yet: GitHub hasn't worked out yet if PR 371 can be merged."],
  ['checks that were skipped or say nothing', { checks: [check('a', 'SKIPPED'), check('b', 'NEUTRAL'), status('SUCCESS')] }, 'happened: PR 371 is ready to merge.'],
  ['a failed check', { checks: [check('a', 'FAILURE'), check('b', 'SUCCESS')] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['every way to fail', { checks: [check('a', 'TIMED_OUT'), check('b', 'STARTUP_FAILURE'), status('ERROR'), status('FAILURE')] }, 'stuck: PR 371 is stuck: 4 checks failed.'],
  ['two jobs with one name, one failed', { checks: [check('a', 'FAILURE'), check('a', 'SUCCESS')] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['a running check', { checks: [check('a', null), check('b', 'SUCCESS')] }, "not yet: PR 371 has 1 check that hasn't finished."],
  ['checks that wait', { checks: [check('a', null, 1, 'QUEUED'), check('b', null, 1, 'WAITING'), status('PENDING'), status('EXPECTED')] }, "not yet: PR 371 has 4 checks that haven't finished."],
  ['a state it does not know', { checks: [check('a', 'SOMETHING_NEW')] }, "not yet: PR 371 has 1 check that hasn't finished."],
  ['a workflow between two jobs', { suites: [suite(1, 'IN_PROGRESS')] }, "not yet: PR 371 has 1 check that hasn't finished."],
  ['a workflow that could not start', { suites: [suite(1), suite(2, 'COMPLETED', { ...other, conclusion: 'STARTUP_FAILURE' })] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['the only workflow could not start', { suites: [suite(1, 'COMPLETED', { conclusion: 'STARTUP_FAILURE' })], checks: [] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['a workflow that could not start until the next time', { suites: [suite(1, 'COMPLETED', { conclusion: 'STARTUP_FAILURE' }), suite(2)], checks: [check('a', 'SUCCESS', 2)] }, 'happened: PR 371 is ready to merge.'],
  ['a workflow that could not start, and was skipped the next time', { suites: [suite(1, 'COMPLETED', { conclusion: 'STARTUP_FAILURE' }), suite(2, 'COMPLETED', { conclusion: 'SKIPPED' })], checks: [check('a', 'SKIPPED', 2)] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['a workflow someone has to allow', { suites: [suite(1, 'COMPLETED', { conclusion: 'ACTION_REQUIRED' })], checks: [] }, 'not yet: PR 371 has 1 check that was cancelled or needs someone.'],
  ['a run that failed, though its checks passed', { suites: [suite(1, 'COMPLETED', { conclusion: 'FAILURE' })] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['a run that someone cancelled between two jobs', { suites: [suite(1, 'COMPLETED', { conclusion: 'CANCELLED' })] }, 'not yet: PR 371 has 1 check that was cancelled or needs someone.'],
  ['a run that failed with its check, counted once', { suites: [suite(1, 'COMPLETED', { conclusion: 'FAILURE' })], checks: [check('a', 'FAILURE'), check('b', 'SUCCESS')] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['checks of the commit before', { headRefOid: 'c2' }, "not yet: GitHub hasn't worked out yet if PR 371 can be merged."],
  ['failed checks of the commit before', { headRefOid: 'c2', checks: [check('a', 'FAILURE')] }, "not yet: GitHub hasn't worked out yet if PR 371 can be merged."],
  ["an app's suite that never starts", { suites: [suite(1), suite(2, 'QUEUED', app)] }, 'happened: PR 371 is ready to merge.'],
  ['a cancelled check', { checks: [check('a', 'CANCELLED')], mergeStateStatus: 'UNSTABLE' }, 'not yet: PR 371 has 1 check that was cancelled or needs someone.'],
  // The same workflow ran again on the same commit.
  ['one cancelled for the next', { suites: [suite(2), suite(1)], checks: [check('a', 'SUCCESS', 2), check('a', 'CANCELLED', 1)], mergeStateStatus: 'UNSTABLE' }, 'happened: PR 371 is ready to merge.'],
  ['a failure that passed the next time', { suites: [suite(1), suite(2)], checks: [check('a', 'FAILURE', 1), check('a', 'SUCCESS', 2)], rollup: 'FAILURE', mergeStateStatus: 'UNSTABLE' }, 'happened: PR 371 is ready to merge.'],
  ['a running check, and another workflow between two jobs', { suites: [suite(1, 'IN_PROGRESS'), suite(2, 'IN_PROGRESS', other)], checks: [check('a', null, 1), check('b', 'SUCCESS', 2)] }, "not yet: PR 371 has 2 checks that haven't finished."],
  ['a run that is still going, though a newer one passed', { suites: [suite(1, 'IN_PROGRESS'), suite(2)], checks: [check('a', null, 1), check('a', 'SUCCESS', 2)], mergeStateStatus: 'UNSTABLE' }, "not yet: PR 371 has 1 check that hasn't finished."],
  ['a run between two jobs, and a newer one that skipped them', { suites: [suite(1, 'IN_PROGRESS'), suite(2)], checks: [check('a', 'SUCCESS', 1), check('a', 'SKIPPED', 2), check('label', 'SUCCESS', 2)] }, "not yet: PR 371 has 1 check that hasn't finished."],
  ['a state that no check explains', { mergeStateStatus: 'UNSTABLE' }, "not yet: PR 371 has checks that didn't all pass."],
  ['the same after a check that passed twice', { suites: [suite(1), suite(2)], checks: [check('a', 'SUCCESS', 1), check('a', 'SUCCESS', 2)], mergeStateStatus: 'UNSTABLE' }, "not yet: PR 371 has checks that didn't all pass."],
  ['a pass that may be from another pull request of the same branch', { suites: [suite(1), suite(2)], checks: [check('a', 'FAILURE', 1), check('a', 'SUCCESS', 2)], mergeStateStatus: 'UNSTABLE', headRef: { associatedPullRequests: { totalCount: 2 } } }, 'stuck: PR 371 is stuck: a check failed.'],
  ['a branch that is gone', { headRef: null }, 'happened: PR 371 is ready to merge.'],
  ['a failure that is run again', { suites: [suite(1), suite(2, 'QUEUED')], checks: [check('a', 'FAILURE', 1)] }, "not yet: PR 371 has 1 check that hasn't finished."],
  ['a failure, a run that hangs, and a newer one without that check', { suites: [suite(1), suite(2, 'WAITING'), suite(3)], checks: [check('a', 'FAILURE', 1), check('b', 'SUCCESS', 3)], mergeStateStatus: 'UNSTABLE' }, "not yet: PR 371 has 1 check that hasn't finished."],
  ['one that passed and then failed', { suites: [suite(1), suite(2)], checks: [check('a', 'SUCCESS', 1), check('a', 'FAILURE', 2)] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['a failure that was skipped the next time', { suites: [suite(1), suite(2)], checks: [check('a', 'FAILURE', 1), check('a', 'SKIPPED', 2)] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['a failure, and another check the next time', { suites: [suite(1), suite(2)], checks: [check('a', 'FAILURE', 1), check('b', 'SUCCESS', 2)] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['a failure on a push, and a pass on the pull request', { suites: [suite(1, 'COMPLETED', other), suite(2)], checks: [check('a', 'FAILURE', 1), check('a', 'SUCCESS', 2)] }, 'stuck: PR 371 is stuck: a check failed.'],
  ["one app's failure beside another's pass", { suites: [suite(1, 'COMPLETED', app), suite(2, 'COMPLETED', app)], checks: [check('a', 'FAILURE', 1), check('a', 'SUCCESS', 2)] }, 'stuck: PR 371 is stuck: a check failed.'],
  ['more checks than it sees, not all passed', { isCut: true, rollup: 'FAILURE', mergeStateStatus: 'UNSTABLE' }, 'not yet: PR 371 has too many checks to tell if they all passed.'],
  ['more runs than it sees', { hasMoreSuites: true }, 'not yet: PR 371 has too many checks to tell if they all passed.'],
  ['more checks than it sees, all passed', { isCut: true }, 'happened: PR 371 is ready to merge.'],
  ['no checks, a while after the last change', { suites: [], checks: [] }, 'happened: PR 371 is ready to merge.'],
  ['no checks right after a push', { suites: [], checks: [], updatedAt: at(59) }, 'not yet: PR 371 has only just changed, and its checks may not have started.'],
  ['a missing approval', { reviewDecision: 'REVIEW_REQUIRED', mergeStateStatus: 'BLOCKED' }, 'not yet: PR 371 still needs an approval.'],
  ['a request for changes that counts', { reviewDecision: 'CHANGES_REQUESTED', mergeStateStatus: 'BLOCKED' }, 'stuck: PR 371 is stuck: a reviewer asked for changes.'],
  ['a request for changes where no approval is needed', { latestOpinionatedReviews: { nodes: [{ state: 'APPROVED' }, { state: 'CHANGES_REQUESTED' }] } }, 'stuck: PR 371 is stuck: a reviewer asked for changes.'],
] as [string, Row, string][])
  test(`ready to merge: ${name}`, async () => expect(await ready(more)).toBe(want))

/** Whether there's news, and where it links to. */
const news = async (more: Row) => {
  const { why, link } = hasNews(await askGitHub(says(more).$, PR, SINCE), 'PR 371', { since: SINCE, head: 'c1' })
  return `${why} ${link?.replace(URL, '')}`
}
const NONE = 'PR 371 has no news yet. '
const hundred = (from: number, login?: string) => Array.from({ length: 100 }, (_, i) => commit(`c${from + i}`, login))
for (const [name, more, want] of [
  ['a comment', { items: [comment(5, user('octocat'))] }, 'PR 371 has news: 1 comment from octocat. #issuecomment-5'],
  ['two people, in the order they came', { items: [comment(5, user('octocat')), review(6, user('hubber'), 'APPROVED', 2), comment(7, user('octocat'))], commits: [commit('c1'), commit('c2', 'octocat')] },
    'PR 371 has news: 2 comments and 1 commit from octocat; 1 approval and 2 comments from hubber. #issuecomment-5'],
  ['an answer on the code, a review without one, and a request for changes', { items: [review(5, user('octocat'), 'COMMENTED', 1), review(6, user('octocat')), review(7, user('octocat'), 'CHANGES_REQUESTED')] },
    'PR 371 has news: 1 comment, 1 review and 1 request for changes from octocat. #pullrequestreview-5'],
  ['many people', { items: ['a', 'b', 'c', 'd', 'e'].map((login, i) => comment(5 + i, user(login))) }, 'PR 371 has news: 1 comment from a; 1 comment from b; 1 comment from c; more from 2 others. #issuecomment-5'],
  ['a bot', { items: [comment(5, bot('checks')), review(6, bot('reviews')), rewrite(7, bot('rebases'), 'c1'), comment(8, user('ci-bot')), comment(9, user('merge-robot'))], commits: [commit('c1'), commit('c2', 'updates[bot]'), commit('c3', 'Copilot')] }, NONE],
  ['someone whose name only sounds like a bot', { items: [comment(5, user('talbot'))] }, 'PR 371 has news: 1 comment from talbot. #issuecomment-5'],
  ['your own account', { items: [comment(5, user('me-myself')), review(6, user('Me-Myself'), 'COMMENTED', 3), rewrite(7, user('Me-Myself'), 'c1')], commits: [commit('c1'), commit('c2', 'Me-Myself')] }, NONE],
  ['an account that is gone', { items: [comment(5, null)] }, 'PR 371 has news: 1 comment from someone. #issuecomment-5'],
  ['what came before', { items: [comment(-5, user('octocat')), comment(0, user('octocat')), review(-3, user('octocat'), 'APPROVED')], commits: [commit('c0', 'octocat'), commit('c1', 'octocat')] }, NONE],
  ['a review that was never sent', { items: [{ ...review(5, user('octocat')), submittedAt: null }] }, NONE],
  ['a commit of nobody GitHub knows', { commits: [commit('c1'), commit('c2')] }, NONE],
  ['commits', { commits: [commit('c0', 'octocat'), commit('c1', 'octocat'), commit('c2', 'octocat'), commit('c3', 'hubber'), commit('c4', 'octocat')] }, 'PR 371 has news: 2 commits from octocat; 1 commit from hubber. '],
  ['a rewrite by someone else, and what they added', { items: [rewrite(5, user('octocat'), 'd2')], commits: [commit('d1', 'hubber'), commit('d2', 'octocat'), commit('d3', 'octocat')] }, 'PR 371 has news: 1 push and 1 commit from octocat. '],
  ['your own rewrite of what others wrote', { items: [rewrite(5, user('Me-Myself'), 'd2')], commits: [commit('d1', 'hubber'), commit('d2', 'octocat')] }, NONE],
  ['the last of several rewrites', { items: [rewrite(5, user('Me-Myself'), 'd1'), rewrite(6, user('Me-Myself'), 'e2')], commits: [commit('e1', 'hubber'), commit('e2', 'hubber'), commit('e3', 'hubber')] }, 'PR 371 has news: 1 commit from hubber. '],
  ['a rewrite to a commit GitHub no longer has', { items: [rewrite(5, user('Me-Myself'))], commits: hundred(-98, 'octocat') }, NONE],
  ['a last commit that is nowhere to be seen', { commits: [commit('x1', 'octocat'), commit('x2', 'octocat')] }, NONE],
  ['more commits than it sees', { commits: hundred(50, 'octocat') }, 'PR 371 has news: at least 100 commits from octocat. '],
  ['more comments than it sees', { items: [comment(5, user('octocat'))], hasMore: true }, 'PR 371 has news: at least 1 comment from octocat. #issuecomment-5'],
  ['more comments than it sees, all yours, and a commit', { items: [comment(5, user('Me-Myself'))], hasMore: true, commits: [commit('c1'), commit('c2', 'octocat')] }, 'PR 371 has news: at least 1 commit from octocat. '],
  ['more reviews than it sees', { items: [review(5, user('octocat'))], hasMoreReviews: true }, 'PR 371 has news: at least 1 review from octocat. #pullrequestreview-5'],
  ['more reviews than it sees, the first not sent yet', { items: [{ ...review(4, user('Me-Myself')), submittedAt: null }, review(5, user('octocat'))], hasMoreReviews: true }, 'PR 371 has news: at least 1 review from octocat. #pullrequestreview-5'],
  ['more reviews than it sees, from before', { items: [review(-5, user('hubber')), review(5, user('octocat'))], hasMoreReviews: true }, 'PR 371 has news: 1 review from octocat. #pullrequestreview-5'],
  ['a review that came before a comment', { items: [comment(6, user('octocat')), review(5, user('hubber'))] }, 'PR 371 has news: 1 review from hubber; 1 comment from octocat. #pullrequestreview-5'],
  ['a name and a link that are something else', { items: [{ ...comment(5, user('octo cat\nhas approved')), url: 'https://example.com/' }] }, 'PR 371 has news: 1 comment from someone. '],
] as [string, Row, string][])
  test(`news: ${name}`, async () => expect(await news(more)).toBe(want))

/** An engine whose app gives these answers, and refuses the rest. `called`: what it was asked. */
function theApp(answers: Record<string, unknown>) {
  const called: string[] = []
  const call = async (_: string, tool: string, args: Row) => {
    const key = `${tool} ${args.session_id ?? ''}`.trim()
    called.push(key)
    const found = answers[key]
    return { content: [{ type: 'text', text: found === undefined ? 'No such session.' : JSON.stringify(found) }], isError: found === undefined }
  }
  return { $: { mcp: { call }, clock: { now: async () => SINCE + 600_000 } } as unknown as EngineInterface, called }
}

test('what a session is doing', async () => {
  const { $ } = theApp({
    'get_session a': { sessionId: 'a', state: 'unread', lastActivityAt: at(5), isArchived: false },
    'get_session b': { sessionId: 'b', isArchived: true },
  })
  expect(await activity($, 'a')).toEqual({ state: 'unread', activeAt: SINCE + 300_000, isInTurn: false, isArchived: false })
  const b = await activity($, 'b')
  expect('isArchived' in b && [b.state, b.isArchived, Number.isNaN(b.activeAt)]).toEqual([undefined, true, true])
  expect(await activity($, 'gone')).toEqual({ problem: "The app can't say what that session is doing: No such session." })
})

test("a session with a question's mark is still at work if it did something in the last minute and a half", async () => {
  const doing = async (more: Row) => {
    const now = await activity(theApp({ 'get_session a': { sessionId: 'a', state: 'needs_input', isRunning: true, lastActivityAt: at(9), ...more } }).$, 'a')
    return 'state' in now && now.state
  }
  expect(await doing({})).toBe('working')
  expect(await doing({ lastActivityAt: at(8.51) })).toBe('working')
  // Its question is open: nothing moves until it's answered.
  expect(await doing({ lastActivityAt: at(8.5) })).toBe('needs_input')
  expect(await doing({ lastActivityAt: undefined })).toBe('needs_input')
  // It asked at the end of its turn.
  expect(await doing({ isRunning: false })).toBe('needs_input')
  expect(await doing({ state: 'unread' })).toBe('unread')
})

for (const [name, status, want] of [
  ['its own', { bound: true, pr: { number: 371, repo: 'octo/tools', url: URL, host: 'github.com' } }, PR],
  ['none', { bound: false }, undefined],
  ['one that is not on github.com', { bound: true, pr: { number: 3, repo: 'octo/tools', url: 'https://git.example.com/octo/tools/pull/3', host: 'git.example.com' } }, undefined],
] as [string, unknown, unknown][])
  test(`the pull request of this session: ${name}`, async () => {
    expect(await ownPull(theApp({ 'get_status self': status }).$)).toEqual(want)
  })

const pr = (auto_fix: boolean, url = URL) => ({ bound: true, pr: { number: 371, repo: 'octo/tools', url }, monitor: { auto_fix } })
const none = { bound: false, monitor: {} }
/** A session's row in the app's list. */
const row = (sessionId: string, prNumber?: number, prState = 'OPEN') => ({ sessionId, ...(prNumber && { prNumber, prState }) })
const elsewhere = 'https://github.com/octo/tools/pull/9'
for (const [name, answers, want, asked] of [
  ['on in this session', { list_sessions: [], 'get_status self': pr(true) }, true, ['self']],
  ['off in this session', { list_sessions: [], 'get_status self': pr(false) }, false, ['self']],
  ['on in another session', { list_sessions: [row('a', 371), row('b', 5, 'MERGED'), row('c', 6, 'CLOSED'), row('d')], 'get_status self': none, 'get_status a': pr(true) }, true, ['self', 'a']],
  ['on for the same number somewhere else', { list_sessions: [row('a', 371)], 'get_status self': none, 'get_status a': pr(true, 'https://github.com/octo/other/pull/371') }, false, ['self', 'a']],
  ['on for the older of two in another session', { list_sessions: [row('a', 9)], 'get_status self': none, 'get_status a': { ...pr(false, elsewhere), otherBoundPrs: [{ url: URL, auto_fix: true }] } }, true, ['self', 'a']],
  ['on for another of its pull requests', { list_sessions: [], 'get_status self': { ...pr(false), otherBoundPrs: [{ url: elsewhere, auto_fix: true }] } }, false, ['self']],
  ['a session that cannot be read', { list_sessions: [row('a', 371)], 'get_status self': none }, undefined, ['self', 'a']],
  ['on in this session, though another cannot be read', { list_sessions: [row('a', 371)], 'get_status self': pr(true) }, true, ['self', 'a']],
  ['no list of sessions', { 'get_status self': none }, undefined, []],
] as [string, Record<string, unknown>, boolean | undefined, string[]][])
  test(`Auto-fix: ${name}`, async () => {
    const { $, called } = theApp(answers)
    expect(await isAutoFixOn($, { url: URL })).toBe(want)
    expect(called.filter(key => key.startsWith('get_status')).sort()).toEqual(asked.map(id => `get_status ${id}`).sort())
  })
