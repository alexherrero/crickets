<!-- mode: reference -->
# Code Review

## Architecture

Code Review gives your agent a skeptical second pair of eyes on any change. It does not confirm your code looks fine. It assumes there is a bug. It tries to prove the bug exists. It catches real problems that a rubber-stamp review misses.

### Diagram

![How code-review plugs into development-lifecycle — its adversarial reviewers run /developer-workflow's review passes (and /developer-workflow --check)](diagrams/code-review-composition.svg)

### How it works

It reviews a diff or a PR adversarially. A reviewer reads the change. It assumes the change contains a bug. When Gemini is available, a second reviewer does the same from a different model. The two reviewers do not share one model's blind spots. Each reviewer returns an actionable result. It returns a failing test, a `DEFECT: file:line`, or `NO ISSUES FOUND`. It never returns loose prose.

When you install `development-lifecycle`, these reviewers run `/developer-workflow`'s review passes: in each `/work` step's loop, and in `/developer-workflow --check <PR number | A..B | diff file>` on a change someone already made. The correctness pass also flags missing and unproven tests: a behaviour change with no test that would catch its regression, a claim no test would fail on, a regression test never shown to fail on the pre-fix code, or an assertion too generic to name the behaviour. `security-auditor` is the extra pass when a change touches auth, secrets, shell execution or network input. With [`--council`](Development-Lifecycle#the-code-council), `tech-lead` and `security-auditor` review the first round beside Gemini. The plugin ships no commands of its own.

### Composition

| Direction | Plugin | How |
|---|---|---|
| Enhances (soft) | [Development Lifecycle](Development-Lifecycle) | Its reviewers and `cross-review.sh` run `/developer-workflow`'s review passes — only when both are installed. |
| Enhanced by (soft) | — | None. |
| Requires (hard) | — | None. Code Review is fully standalone. |
| Required by (hard) | [GitHub Watch](GitHub-Watch) | Its prompts ask for the council, which uses `tech-lead`, `security-auditor` and, when Gemini can't take part, `adversarial-reviewer`. |

### Why not

Code Review is opinionated. It does not fit every workflow. Choose something else if:

- You trust another review pass. This pass could be a human reviewer, a linter suite, or a different AI reviewer. You do not want a second opinion on every change.
- You want a reviewer that explains its reasoning. This reviewer deliberately answers only with a failing test, a `DEFECT: file:line`, or `NO ISSUES FOUND`.
- You want the reviewer to assume the code is fine. The assume-a-bug framing is adversarial. It feels like overkill on small or throwaway changes.

## Reference

### Commands & skills

Each primitive links to the source that implements it.

| Primitive | Kind | What it does |
|---|---|---|
| [`adversarial-reviewer`](https://github.com/alexherrero/crickets/blob/main/src/code-review/agents/adversarial-reviewer.md) | sub-agent | Assume-bugs critic; returns a failing test or a `DEFECT`. Its checklist includes missing tests (a behaviour change with no test that would catch its regression) and unproven tests (a claim no test would fail on, a regression test never shown to fail on the pre-fix code, an assertion too generic to name the behaviour). |
| [`adversarial-reviewer-cross`](https://github.com/alexherrero/crickets/blob/main/src/code-review/agents/adversarial-reviewer-cross.md) | sub-agent | The same, cross-model via Gemini; degrades visibly — a `CROSS-REVIEW-DEGRADED: <reason>` line, never a silent same-model swap, whenever `cross-review.sh` cannot return a review (an unknown `--tier` or argument exits 2 first, with no marker): `agy` missing or failing, its print timeout running out, material over the size ceiling, or a reply that breaks the output contract twice. |
| [`cross-review-unsandboxed`](https://github.com/alexherrero/crickets/blob/main/src/code-review/rules/cross-review-unsandboxed.md) | rule (Antigravity) | Directs Antigravity agents to write review material in the sandbox and run `cross-review.sh` standalone with `BypassSandbox: true`. |
| [`security-auditor`](https://github.com/alexherrero/crickets/blob/main/src/code-review/agents/security-auditor.md) | sub-agent | Finds the unvalidated boundary crossing. `/developer-workflow` runs it as the security pass when a change touches auth, secrets, shell execution or network input, and in the council, where it also looks for lost saves and crashes on bad input. |
| [`tech-lead`](https://github.com/alexherrero/crickets/blob/main/src/code-review/agents/tech-lead.md) | sub-agent | Asks whether a change does what was asked, could be simpler, will be easy to change, fits the code around it and has tests worth keeping. Each finding has to show proof. Runs in the council. |
| [`cross-review.sh`](https://github.com/alexherrero/crickets/blob/main/src/code-review/scripts/cross-review.sh) | script | The cross-model review itself: material in, a failing test, a `DEFECT` or `NO ISSUES FOUND` out. Picks its model by tier (below). |
| [`whose_code.py`](https://github.com/alexherrero/crickets/blob/main/src/code-review/scripts/whose_code.py) | script | Says whether the code in this folder may go to Google: exit 0, or exit 1 with the reason. `cross-review.sh` runs it. |
| [`review_material.py`](https://github.com/alexherrero/crickets/blob/main/src/code-review/scripts/review_material.py) | script | Builds the text a reviewer sees: `ARTIFACT`, `CONTRACT`, `RULES`. Pipe it into `cross-review.sh`. |

### Configuration

You do not need to configure anything. The plugin works out of the box. The cross-model reviewer's model, timeout and size ceiling are tunable, as below.

#### Whose code Gemini may see

Gemini never sees a private repository that isn't yours. Before a review, `cross-review.sh` checks the repository in the folder you run it in, so run it from there. When the material is a range of commits, `--range A..B` has those commits checked in place of the folder's `HEAD`, and a range that can't be read counts as can't be told. It checks that folder, not where a change came from, so `/developer-workflow --check` on a diff file, or on another repository's pull request, doesn't call Gemini. Every remote has to be a public repository on GitHub, a private one of yours, or a server you named as your own. A fork's source counts too. Commits that are on no remote have to be yours. When that fails, or can't be told, Gemini isn't called: the script prints a `CROSS-REVIEW-DEGRADED` line with the reason, and Claude reviews the change instead. A repository on GitHub needs `gh`, signed in.

To count a server of your own, such as one at home, name it in your global Git configuration:

```bash
git config --global --add crickets.ownServer homeserver
```

The name is the host exactly as it stands in the remote's address, in `homeserver:photos.git` or `ssh://me@homeserver/photos.git`. A repository's own configuration can't set it. An address that holds anything but letters, digits and `. _ ~ @ : / + -` can't be told. A remote whose address is only a word, such as `DISABLED`, is ignored, unless the folder holds something git would fetch by that name, such as `DISABLED.git`.

On Antigravity the reviewer is Claude, so this check doesn't run there.

#### Cross-review tiers

`cross-review.sh` picks its Gemini model by tier. Select one with `--tier <name>` or the `CROSS_REVIEW_TIER` environment variable; the flag wins. With neither, the tier is `default`.

| Tier | Model it prefers | Print timeout | Material ceiling | Use for |
|---|---|---|---|---|
| `default` | Helium at High, then Neon at High | 300 s | 160 KB | Ordinary review passes. |
| `high` | Neon at High | 480 s | 160 KB | Direction checks; correctness on large tasks. |
| `wording` | Helium at High, then Hydrogen at High | 300 s | 160 KB | Wording and voice only. |

The script reads `agy models` before each review and asks for the newest version of the first model on the tier's list. When `agy` serves none of them, it prints a `CROSS-REVIEW-DEGRADED` line that names the models `agy` does serve, and Claude reviews the change instead. To choose a model yourself, set `CROSS_REVIEW_MODEL` to a name `agy models` prints. It is used as given.

Helium leads the `default` tier because it caught more on ten past changes that held 54 known defects: 15, against 10 for Neon at Medium. It also reports more that isn't worth acting on, about five findings a review against one, so expect to set some aside. The `high` tier hasn't been compared yet.

On Antigravity the reviewer is Claude, chosen the same way: Opus at High for the `high` tier, Sonnet at Medium for the others. `cross-review.sh --tiers` prints both tables.

160 KB is the largest change shown to work: at that size each model still caught every bug planted across two distant files. `agy` cuts any prompt at about 190 KB without saying so, so `cross-review.sh` never sends a longer one, even with the ceiling turned off. On Linux a prompt over 131 KB can't be passed to `agy` at all, so larger changes fall back there.

#### Kinds of pass

`--pass <name>` tells the reviewer what it is looking at. Without it, the pass is `correctness`.

| Pass | What the reviewer is asked |
|---|---|
| `direction` | Would this plan, carried out as written, meet the contract? |
| `correctness` | What is wrong with this code? |
| `likeness` | Which likeness lines does the made work miss, going by its text and measurements? |
| `craft` | What is badly made? |

The answer lists every defect the reviewer can support, each as a failing test or a `DEFECT path:line`. When there are none, it is `NO ISSUES FOUND`. Bold text, a list marker or a heading around one is fine. A `DEFECT` with no line number is not: the script asks once more, showing the reviewer its first answer and what was missing. After a review, stderr names the model: `cross-review: reviewed by Gemini Neon (Medium) in 74s`.

An unknown tier or pass, or any other unknown argument, exits 2 before `agy` is called and prints no `CROSS-REVIEW-DEGRADED` line.

#### When a reviewer CLI is signed out

When `agy` or the `claude` CLI is signed out, `cross-review.sh` exits 3 and prints one line, with no `CROSS-REVIEW-DEGRADED` line:

```
CROSS-REVIEW-NEEDS-LOGIN: agy is signed out: run `agy` in a terminal and finish the sign-in it opens, then run the review again
```

This is not a fallback. `/developer-workflow` and `/creative-workflow` stop, even in the middle of `/work`, quote the line and ask you to sign in, then run the same round again. The script reads the sign-in messages only from a call that gave no review:

- **agy:** "Waiting for authentication", "authentication timed out" or "authentication failed or timed out". With no session, `agy -p` starts a browser sign-in and waits 60 s for it.
- **claude CLI:** "Not logged in", "Please run /login", "Failed to authenticate", an expired OAuth session, or "Invalid API key". Sign in with `claude` in a terminal, then `/login`.

On Antigravity, a signed-out `agy` stops the run before the `claude` CLI is tried. If `claude auth status` also says the CLI is signed out, the line names both, so one stop covers both sign-ins. agentm's machinery doctor reports both sign-ins in its `cross-review-logins` row.

The reviewer sees only the material. Each `agy` call runs from a fresh empty temp folder, not your repo, and a `PreToolUse` hook in that folder denies every tool, so `agy` cannot run commands or read files.

#### Cross-review on Antigravity

On Antigravity the host model is Gemini, so the cross-model reviewer is Claude. The script tries, in order:

1. Claude through `agy`: Claude Sonnet 5.5 (Medium), or Claude Opus 5.5 (High) on the `high` tier.
2. The local `claude` CLI, when `agy` gives no review (its Claude quota spent, a timeout, a failure, or no `agy`). It runs `claude -p --safe-mode --tools "" --no-session-persistence` with `sonnet`, or `opus` on `high`, so it uses your Claude Code quota and reads none of your CLAUDE.md, plugins, hooks or MCP servers. The tier's timeout stops it.
3. The `CROSS-REVIEW-DEGRADED` line, naming both failures. The caller then runs a fresh same-family reviewer. A sign-in failure at step 1 or 2 stops instead (see [When a reviewer CLI is signed out](#when-a-reviewer-cli-is-signed-out)).

A contract violation through `agy` (exit 2) stands; it is not retried with the `claude` CLI. On Antigravity, agents write the material file in the sandbox and invoke `cross-review.sh` standalone with `BypassSandbox: true` because the terminal sandbox blocks network and Keychain auth (`needs_login()` prints this hint on stderr when `HOST == antigravity`). The host is `CROSS_REVIEW_HOST` (`antigravity` or `claude-code`) when set. Otherwise it is Antigravity when `ANTIGRAVITY_AGENT` is set (Antigravity's agent exports it) and `CLAUDECODE` is not. On Claude Code nothing changes.

#### Cross-review overrides

Each override applies on top of the chosen tier.

| Variable | Effect |
|---|---|
| `CROSS_REVIEW_MODEL` | Exact `agy models` display string; beats any tier's model. |
| `CROSS_REVIEW_CLAUDE_MODEL` | On Antigravity, the model the `claude` CLI fallback asks for (`sonnet`, `opus` or a full id); beats the tier's. |
| `CROSS_REVIEW_CHECKED` | `1` skips the check of whose code it is. `council.py` and `council_review.py` set it after their own check. Don't set it yourself. |
| `CROSS_REVIEW_HOST` | `antigravity` or `claude-code`; beats the detected host. Any other value is ignored with a note on stderr. |
| `CROSS_REVIEW_TIMEOUT_SECS` | Positive integer seconds; replaces the tier's print timeout. A malformed value is ignored with a note on stderr. |
| `CROSS_REVIEW_MAX_BYTES` | Byte count; replaces the tier's material ceiling. `0` turns the check off, up to the most `agy` reads in one prompt. A malformed value is ignored with a note on stderr. |

#### Review material

`review_material.py` prints three blocks: `=== ARTIFACT ===` (the change), `=== CONTRACT ===` (what it was meant to do), and `=== RULES ===` (the rules it must follow, one per line). It reads no reasoning and takes no suspected bug. Standard library only; needs `git`, plus `gh` for `--pr`. Files your `.gitattributes` marks generated are left out of a diff. The text then starts by saying how many, and names them, so a reviewer knows they changed too.

| Option | Effect |
|---|---|
| `--range A..B` · `--worktree` · `--pr N` · `--files PATH...` | The artifact: a git range, the working tree against `HEAD`, untracked files included as new files, a PR diff, or files as they are. |
| `--contract TEXT` · `--contract-file F` | The contract text. |
| `--anchor FILE` | The spec, plan or design the change is held to. Without one, `RULES` is empty and says why; exit 0. |
| `--design FILE` | A design the change is also held to, kept outside the repo's `wiki/designs/`, such as a vault note. Repeatable. A missing file is noted on stderr, not an error. |
| `--repo-root DIR` | The repo whose `AGENTS.md` and `CLAUDE.md` are searched. Default: the current directory. |
| `--tier default\|high\|wording` | Picks the byte ceiling: 160 KB for each. |
| `--max-rule-lines N` · `--max-bytes N` | Cap the rule lines (default 40); override the ceiling (`0` = none). |

`RULES` draws first from the anchor: a spec's Rules with their sources, else a plan or design's Locked design calls and Constraints, plus any Likeness list. Next come the Locked design calls of each design that governs the change: the repo's live `wiki/designs/` pages whose `governs:` names a changed path, plus any `--design` file. For each path only the most specific design counts, so one that claims the whole tree speaks only where nothing narrower does. Last come the paragraphs that share the most terms with the changed paths and identifiers, rarer terms counting more: from `AGENTS.md`, `CLAUDE.md` and those designs' `Design` (or `Current design`) sections, with at most 8 from the designs. The same inputs give the same output. Exit 2 on a usage error, an unreadable input, or an empty artifact ("nothing to review").

## See also

- [Your first ten minutes](First-Ten-Minutes) — the tutorial.
- [Review an existing change](Use-Code-Review) — the how-to.
- [Why adversarial review](Why-Adversarial-Review) — why the assume-bugs framing works.

[Reference](Reference) · [Architecture](Architecture) · [Home](Home)
