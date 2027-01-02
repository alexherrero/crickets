// Reads what a snooze can wait for: a pull request that is ready, merged or has
// news, or a session that finishes. Plain functions: nothing here asks GitHub or
// the app. Only these four wordings count, since near ones promise something
// else: `is done` is more than a session stopping, `is ready` may mean review.

/** `own`: this session's own. With no `repo`, it's in the repository this session works in. */
export type PullRequest = 'own' | { number: number; repo?: string }

type OnGitHub = { what: 'ready' | 'merged' | 'news'; pr: PullRequest }
/** What was typed: a session is only a name until it's looked up. */
export type Thing = OnGitHub | { what: 'finishes'; name: string }
/** What a snooze waits for. */
export type Until<Session> = OnGitHub | { what: 'finishes'; session: Session }

/** What a line ends in: `said` is `until <thing>` as typed, `by` the words after its `or`. */
export type Waiting = { thing: Thing; before: string; said: string; by?: string }

/** What has to happen, in words. */
export const HAPPENS = { ready: 'is ready to merge', merged: 'is merged', news: 'has news', finishes: 'finishes' } as const

export const THE_FOUR =
  '`until PR 371 is ready to merge`, `until PR 371 is merged`, `until PR 371 has news` or `until NAS finishes`'

const WORDINGS: [RegExp, Thing['what']][] = [
  [/\sis\s+ready\s+to\s+merge$/i, 'ready'],
  [/\sis\s+merged$/i, 'merged'],
  [/\shas\s+news$/i, 'news'],
  [/\sfinishes$/i, 'finishes'],
]
/** Longer than any wording, or `or` and a deadline, in characters. */
const LONGEST_ENDING = 70

const REPO = String.raw`[a-z\d][a-z\d-]{0,38}/(?!\.{1,2}[#/])[\w.-]{1,100}`
// GitHub counts no higher than nine digits for a long time to come.
const NUMBER = String.raw`[1-9]\d{0,8}`
const PR_AT_END = new RegExp(
  String.raw`(?:^|[\s,])(?:until|till)\s+(?:${[
    String.raw`(?<own>the\s+PR)`,
    String.raw`PR\s*#?(?<here>${NUMBER})`,
    String.raw`(?:PR\s+)?(?<repo>${REPO})#(?<there>${NUMBER})`,
    String.raw`(?:https?://)?(?:www\.)?github\.com/(?<linkRepo>${REPO})/pull/(?<linked>${NUMBER})(?:[/?#]\S*)?`,
  ].join('|')})$`,
  'i',
)

type Groups = Record<string, string | undefined>
function pullRequestOf({ own, here, repo, there, linkRepo, linked }: Groups): PullRequest {
  const inRepo = repo ?? linkRepo
  return own ? 'own' : { number: Number(here ?? there ?? linked), ...(inRepo && { repo: inRepo }) }
}

/** A text with each link to GitHub in its short form: `acme/app#371`. */
const inShort = (text: string) => text.replace(/(?<![\w./-])(?:https?:\/\/)?(?:www\.)?github\.com\//gi, '').replace(/\/pull\/(\d+)\S*/gi, '#$1')

/** Whether a text names a repository, with its slash. `tidy up` is none called tidy/up, and a part of a longer path is none either. */
export function isRepoIn(repo: string, text: string): boolean {
  return new RegExp(String.raw`(?<![\w./-])${repo.replaceAll('.', String.raw`\.`)}(?![\w-]|[./]\w)`, 'i').test(inShort(text))
}

/** The pull request that `text` names, however it was typed: `371`, a link, `12 in acme/tools`, `acme/app's PR 371`, or `own`. */
export function pullRequestIn(text: string): PullRequest | undefined {
  if (/^\s*(?:own|(?:(?:the|this|my|its|our)\s+)?(?:PR|pull\s+request))\s*$/i.test(text)) return 'own'
  const plain = inShort(text)
  const repo = new RegExp(String.raw`(?<![\w./-])${REPO}(?<=\w)`, 'i').exec(plain)?.[0]
  const rest = plain.replace(repo ?? '', ' ')
  const [number = '', other] = rest.match(/\d+/g) ?? []
  // What's left of a link to another site has a slash.
  return new RegExp(`^${NUMBER}$`).test(number) && !other && !rest.includes('/') ? { number: Number(number), ...(repo && { repo }) } : undefined
}

/** Stands before a thing, and before some times: `until 8am`. */
export const UNTIL = /(?<=^|[\s,])(?:until|till)(?=\s)/gi
const IN_QUOTES = /^["“”][^"“”]+["“”]$/

/** Reads a thing that ends `text`, with no deadline after it. */
function thingAtEnd(text: string, isTitle: (name: string) => boolean): Omit<Waiting, 'by'> | undefined {
  const tail = text.slice(-LONGEST_ENDING)
  for (const [wording, what] of WORDINGS) {
    const words = wording.exec(tail)?.[0]
    if (!words) continue
    const subject = text.slice(0, -words.length).trimEnd()
    const from = (at: number) => ({ before: text.slice(0, at).trim(), said: text.slice(at).replace(/^[\s,]+/, '') })
    if (what === 'finishes') {
      const starts = [...subject.matchAll(UNTIL)].map(m => ({ at: m.index, name: subject.slice(m.index + m[0].length).trim() }))
      // A name may hold `until` itself, so one that is surely whole goes first.
      const start = starts.find(({ name }) => IN_QUOTES.test(name) || isTitle(name)) ?? starts.at(-1)
      return start && { thing: { what, name: start.name }, ...from(start.at) }
    }
    const found = PR_AT_END.exec(subject)
    if (!found) return undefined
    return { thing: { what, pr: pullRequestOf(found.groups!) }, ...from(found.index) }
  }
  return undefined
}

/** What the end of `text` waits for, if anything. `isTitle`: a session has exactly this name. */
export function waitAtEnd(typed: string, isTitle: (name: string) => boolean): Waiting | undefined {
  const text = typed.trimEnd()
  const whole = thingAtEnd(text, isTitle)
  if (whole) return whole
  // From the last `or` back, since a session's name may hold one too.
  const tail = text.slice(-LONGEST_ENDING)
  for (const or of [...tail.matchAll(/,?\s+or\s/gi)].reverse()) {
    const from = text.length - tail.length + or.index
    const waiting = thingAtEnd(text.slice(0, from), isTitle)
    if (waiting) return { ...waiting, by: text.slice(from + or[0].length).trim() }
  }
  return undefined
}
