// Asks GitHub about a pull request, through the `gh` command and the sign-in it
// already has. This is the only file that runs `gh`. One request answers whether
// a pull request is ready, merged or has news. It asks for no title, comment,
// review or commit text. The names of checks are only compared with each other.
import type { EngineInterface } from 'claude-code'

import { words } from './text'

/** With no `repo`, it's in the repository of the session this runs in. */
export type Address = { number: number; repo?: string }
/** Why GitHub or the app couldn't be asked, in words for the person. */
export type Problem = { problem: string }
/** The one problem in which GitHub was never asked. */
export const NO_GH = "The `gh` command didn't start. It has to be installed on this Mac."

/** One thing someone else did. `who` is left out for an account that is gone, or a name that doesn't look like one. */
export type Did = { at: number; who?: string; what: What; count: number; url: string }
export type What = 'comment' | 'review' | 'approval' | 'request for changes' | 'push'

/** What GitHub says about a pull request. Its own words for a state stay as they are. */
export type Pull = {
  number: number
  repo: string
  url: string
  state: string
  isDraft: boolean
  changedAt: number
  mergeable: string
  mergeState: string
  isApprovalMissing: boolean
  areChangesRequested: boolean
  /**
   * The newest run of each check. `isCut`: there are more than this shows, and
   * those may not have passed. `isMixed`: some run didn't pass, replaced ones included.
   */
  checks: { total: number; failed: number; unfinished: number; stopped: number; isCut: boolean; isMixed: boolean }
  /** The last commit. */
  head: string
  /**
   * What others did, oldest first. It holds older things too, so go by `at`.
   * `isCut`: there is more since the time asked about than this shows.
   */
  done: Did[]
  isCut: boolean
  /** Rewrites of the branch in that time, by anyone. `to`: its last commit then, if GitHub still knows it. */
  rewrites: { at: number; to?: string }[]
  /** The last 100 commits, oldest first. `who`: the account of someone else that GitHub ties it to. */
  commits: { id: string; who?: string }[]
}

const QUERY = `query($owner:String!,$name:String!,$number:Int!,$since:DateTime!){
  viewer{login}
  repository(owner:$owner,name:$name){nameWithOwner pullRequest(number:$number){
    state isDraft updatedAt mergeable mergeStateStatus reviewDecision headRefOid
    headRef{associatedPullRequests(first:1,states:OPEN){totalCount}}
    latestOpinionatedReviews(first:100,writersOnly:true){nodes{state}}
    head:commits(last:1){nodes{commit{oid
      checkSuites(last:100){pageInfo{hasPreviousPage} nodes{databaseId status conclusion workflowRun{event workflow{databaseId}}}}
      statusCheckRollup{state contexts(first:100){pageInfo{hasNextPage} nodes{__typename
        ...on CheckRun{name status conclusion checkSuite{databaseId}}
        ...on StatusContext{state}}}}}}}
    commits(last:100){nodes{commit{oid authors(first:1){nodes{user{login}}}}}}
    reviews(last:100){pageInfo{hasPreviousPage} nodes{__typename submittedAt state url author{__typename login} comments{totalCount}}}
    timelineItems(since:$since,last:100,itemTypes:[ISSUE_COMMENT,HEAD_REF_FORCE_PUSHED_EVENT]){
      pageInfo{hasPreviousPage} nodes{__typename
        ...on IssueComment{createdAt url author{__typename login}}
        ...on HeadRefForcePushedEvent{createdAt actor{__typename login} afterCommit{oid}}}}
  }}}`

const REPO = /^([a-z\d][a-z\d-]{0,38})\/(?!\.{1,2}$)([\w.-]{1,100})$/i
const LOGIN = /^[a-z\d][\w-]{0,99}(?:\[bot\])?$/i
/** Accounts that GitHub counts as people, or as commit authors, though they're bots. */
const BOT = /(?:\[bot\]|-(?:ro)?bot|^copilot)$/i

type Actor = { __typename?: string; login?: string } | null
type Suite = { databaseId: number; status: string; conclusion: string | null; workflowRun: { event: string; workflow: { databaseId: number } } | null }
type Check = { __typename: string; name?: string; status?: string; conclusion?: string | null; checkSuite?: { databaseId: number } | null; state?: string }

const FINE = ['SUCCESS', 'NEUTRAL', 'SKIPPED']
const FAILED = ['FAILURE', 'TIMED_OUT', 'STARTUP_FAILURE', 'ERROR']
/** Finished without a result: someone cancelled it, or it waits for someone. */
const STOPPED = ['CANCELLED', 'ACTION_REQUIRED', 'STALE']

/** Asks about one pull request, and what others did on it after `since`. */
export async function askGitHub($: EngineInterface, { number, repo }: Address, since: number): Promise<Pull | Problem> {
  const [, owner, name] = REPO.exec(repo ?? '') ?? []
  if (!Number.isInteger(number) || number < 1 || number > 999_999_999 || (repo !== undefined && !name))
    return { problem: "That isn't a pull request on GitHub." }
  const values = {
    // `-f` sends the words as they are. `-F` has `gh` fill in the repository it's run in.
    ...(name ? { '-f owner': owner, '-f name': name } : { '-F owner': '{owner}', '-F name': '{repo}' }),
    '-F number': number,
    '-f since': new Date(since).toISOString(),
    '-f query': QUERY,
  }
  const argv = ['gh', 'api', 'graphql']
  for (const [key, value] of Object.entries(values)) argv.push(key.slice(0, 2), `${key.slice(3)}=${value}`)
  let ran
  try {
    // Without this, a folder from another host would be looked up on github.com, where its name is someone else's.
    ran = await $.process.run(argv, { env: { GH_HOST: 'github.com' }, timeoutMs: 20_000 })
  } catch (error) {
    return { problem: /tim(?:ed? ?out|eout)|still running/i.test(words(error)) ? 'GitHub took too long to answer.' : NO_GH }
  }
  try {
    const answer = JSON.parse(ran.stdout || 'null')
    if (ran.exitCode !== 0 || !answer?.data?.repository?.pullRequest) return { problem: whyNot(ran, answer, { number, repo }) }
    return asPull(answer.data, number, since)
  } catch {
    return { problem: ran.exitCode === 0 ? "GitHub's answer couldn't be read." : whyNot(ran, null, { number, repo }) }
  }
}

/** Says in plain words why there's no answer. What `gh` said itself is only looked at. */
function whyNot({ exitCode, stderr }: { exitCode: number; stderr: string }, answer: any, { number, repo }: Address): string {
  const errors: { type?: string; path?: unknown[] }[] = Array.isArray(answer?.errors) ? answer.errors : []
  const isType = (type: string) => errors.some(error => error.type === type)
  // With no sign-in at all, GitHub speaks of its rate limit, and of the higher one with a sign-in.
  if (/HTTP 401|authenticated requests get/i.test(stderr)) return "You're signed out of GitHub. Run `gh auth login` in a terminal."
  if (isType('RATE_LIMITED') || /rate limit|HTTP 429/i.test(stderr)) return 'GitHub has had too many questions from this account for now.'
  if (/not a git repository|git remotes?/i.test(stderr))
    return `This session's folder isn't in a repository on GitHub. Use the pull request's link, or \`owner/repo#${number}\`.`
  if (isType('FORBIDDEN') || /HTTP 403/.test(stderr)) return "GitHub doesn't let this account see that."
  const where = repo ? `\`${repo}\`` : "this session's repository"
  if (isType('NOT_FOUND'))
    return errors.some(error => error.path?.includes('pullRequest')) ? `There's no PR ${number} in ${where}.` : `GitHub can't find ${where}, or doesn't let this account see it.`
  return exitCode === 0 ? "GitHub's answer couldn't be read." : "GitHub can't be reached right now."
}

function asPull({ viewer, repository }: any, number: number, since: number): Pull {
  const pull = repository.pullRequest
  if (!REPO.test(repository.nameWithOwner)) throw new Error('no repository')
  const url = `https://github.com/${repository.nameWithOwner}/pull/${number}`
  const last = pull.head.nodes[0]?.commit
  // Right after a push, GitHub may still show the commit before it, whose checks say nothing about the new one.
  const isCurrent = last?.oid === pull.headRefOid
  const link = (typed: unknown) => (String(typed).startsWith(`${url}#`) && /^[\w#:/.-]+$/.test(String(typed)) ? String(typed) : url)
  const isMe = (login?: string) => login?.toLowerCase() === viewer.login.toLowerCase()
  const isOther = (actor: Actor) => !actor || (!isMe(actor.login) && actor.__typename !== 'Bot' && !BOT.test(actor.login ?? ''))
  const nameOf = (actor: Actor) => (LOGIN.test(actor?.login ?? '') ? { who: actor!.login! } : {})

  const done: Did[] = []
  const rewrites: Pull['rewrites'] = []
  // The timeline has reviews too, but leaves out answers to comments on the code.
  for (const item of [...pull.timelineItems.nodes, ...pull.reviews.nodes]) {
    const at = Date.parse(item.createdAt ?? item.submittedAt)
    const actor: Actor = item.author ?? item.actor ?? null
    const add = (what: What, count = 1) => {
      if (count && isOther(actor)) done.push({ at, ...nameOf(actor), what, count, url: link(item.url) })
    }
    if (item.__typename === 'HeadRefForcePushedEvent') {
      rewrites.push({ at, to: item.afterCommit?.oid })
      add('push')
    } else if (item.__typename === 'IssueComment') add('comment')
    else {
      // An answer to a comment on the code is a review with 1 comment.
      const comments = item.comments.totalCount
      if (item.state === 'APPROVED') add('approval')
      else if (item.state === 'CHANGES_REQUESTED') add('request for changes')
      else if (!comments) add('review')
      add('comment', comments)
    }
  }
  return {
    number,
    repo: repository.nameWithOwner,
    url,
    state: pull.state,
    isDraft: pull.isDraft,
    changedAt: Date.parse(pull.updatedAt),
    mergeable: pull.mergeable,
    mergeState: isCurrent ? pull.mergeStateStatus : 'UNKNOWN',
    isApprovalMissing: pull.reviewDecision === 'REVIEW_REQUIRED',
    areChangesRequested:
      pull.reviewDecision === 'CHANGES_REQUESTED' ||
      pull.latestOpinionatedReviews.nodes.some((review: { state: string }) => review.state === 'CHANGES_REQUESTED'),
    checks: countChecks(isCurrent ? last : null, pull.headRef?.associatedPullRequests.totalCount > 1),
    head: pull.headRefOid,
    done: done.sort((a, b) => a.at - b.at),
    isCut: pull.timelineItems.pageInfo.hasPreviousPage || (pull.reviews.pageInfo.hasPreviousPage && !(Date.parse(pull.reviews.nodes[0]?.submittedAt) <= since)),
    rewrites,
    commits: pull.commits.nodes.map(({ commit }: any) => {
      const user: Actor = commit.authors.nodes[0]?.user ?? null
      // One that GitHub ties to no account may be yours.
      return { id: commit.oid, ...(user && isOther(user) && nameOf(user)) }
    }),
  }
}

type Commit = {
  checkSuites: { pageInfo: { hasPreviousPage: boolean }; nodes: Suite[] } | null
  statusCheckRollup: { state: string; contexts: { pageInfo: { hasNextPage: boolean }; nodes: Check[] } } | null
}

/**
 * Counts the newest run of each check. GitHub's own totals hold older runs that
 * were replaced. `isShared`: the branch has another open pull request, whose runs
 * are on this commit too. Nothing tells them apart, so all of them count.
 */
function countChecks(commit: Commit | null, isShared: boolean): Pull['checks'] {
  const suites = commit?.checkSuites?.nodes ?? []
  const rollup = commit?.statusCheckRollup
  const nodes = rollup?.contexts.nodes ?? []
  const isOpen = (suite: Suite) => suite.status !== 'COMPLETED'
  // The newer one has the higher id. Their times can be the same second: a new pull request with a label starts a workflow twice.
  const again = (a: Suite, b: Suite) =>
    !isShared && !!a.workflowRun && !!b.workflowRun && b.databaseId > a.databaseId &&
    a.workflowRun.workflow.databaseId === b.workflowRun.workflow.databaseId && a.workflowRun.event === b.workflowRun.event
  // Replaced when its workflow ran again and is still going, or ran this check again and didn't skip it.
  const isReplaced = (check: Check) => {
    const own = suites.find(suite => suite.databaseId === check.checkSuite?.databaseId)
    return !!own && suites.some(suite => again(own, suite) && (isOpen(suite) ||
      nodes.some(other => other.checkSuite?.databaseId === suite.databaseId && other.name === check.name && other.conclusion !== 'SKIPPED')))
  }
  const resultOf = (check: Check) => (check.__typename === 'CheckRun' ? (check.status === 'COMPLETED' ? check.conclusion : check.status) : check.state) ?? ''
  // A state that isn't known here counts as unfinished.
  const isUnfinished = (result: string) => ![...FINE, ...FAILED, ...STOPPED].includes(result)
  const counted = nodes.filter(check => !isReplaced(check))
  // A run counts by itself when its checks don't tell how it stands: it's between two of them, or it
  // ended badly without one that did, because it couldn't start or someone has to allow it.
  const ofRun = (suite: Suite) => {
    const own = counted.filter(check => check.checkSuite?.databaseId === suite.databaseId).map(resultOf)
    // One without a workflow is an app's, and may stay open for good.
    if (isOpen(suite)) return suite.workflowRun && !own.some(isUnfinished) ? [suite.status] : []
    if (suites.some(other => again(suite, other) && other.conclusion !== 'SKIPPED')) return []
    return own.every(result => FINE.includes(result)) ? [suite.conclusion ?? ''] : []
  }
  const results = [...counted.map(resultOf), ...suites.flatMap(ofRun)]
  const count = (states: string[]) => results.filter(result => states.includes(result)).length
  return {
    total: results.length,
    failed: count(FAILED),
    unfinished: results.filter(isUnfinished).length,
    stopped: count(STOPPED),
    isCut: !!commit?.checkSuites?.pageInfo.hasPreviousPage || (!!rollup?.contexts.pageInfo.hasNextPage && rollup.state !== 'SUCCESS'),
    isMixed: nodes.some(check => !FINE.includes(resultOf(check))),
  }
}
