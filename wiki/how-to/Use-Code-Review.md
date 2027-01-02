# How to review a change

> [!NOTE]
> **Goal:** Review a change someone already made (a pull request, a range of commits or a diff file) and get a report of real findings, each with the line it is about. It never edits the code.
> **Prereqs:** `git`, and the Development Lifecycle and Code Review plugins ([Install crickets](Install-Crickets-Plugins)). Optional: `agy` (the Antigravity command line), for a second opinion from Gemini, and `gh`, signed in, to review a pull request by number or to get that opinion on a repository on GitHub.

`/developer-workflow --check` runs the same review passes `/work` runs on each step, on work that is already done. It reports, and the fixes are yours. Without the Code Review plugin it still runs, says so, and gives each pass to a plain read-only reviewer on Sonnet.

## Steps

1. Run it on the change:

   ```text
   /developer-workflow --check 123             # a PR by number (needs gh)
   /developer-workflow --check main..HEAD      # a commit range
   /developer-workflow --check change.diff     # a diff file
   ```

   To review uncommitted work, write it to a file first: `git diff HEAD > change.diff`.

2. Check what it held the change to. It uses the plan's spec when there is one. Otherwise the pull request description or commit messages say what the change should do, and the repo's `AGENTS.md` supplies the rules. The report says which it used, and says so when it found no rules.

3. Check the size it picked, and override it for more passes. It sizes the change from the diff:

   | Size | Passes |
   |---|---|
   | `small` | none — free checks only |
   | `medium` | correctness |
   | `large` | correctness at the `high` tier |

   The correctness pass also holds the change to simplicity: code the spec does not need, where a smaller change would meet it, is a real finding. Add `--size large` to run it on the `high` tier for a smaller change. A security pass (`security-auditor`) joins when the change touches auth, secrets, shell execution or network input.

4. Read the report. The repo's own checks run first, on that version of the code, and anything that could not run is listed under **Not checked**. Each pass runs once. Every finding cites a `path:LINE` and is sorted as real, a tradeoff, a misread or noise. A real finding stays **OPEN**, because a review never fixes anything. A change in behaviour with no test that would catch it breaking again also counts as a real finding.

5. Fix the real findings yourself, then run `/developer-workflow --check` again on the new range.

## Ask three reviewers at once

For a pull request where a missed bug would cost you, add `--council`:

```text
/developer-workflow --check 123 --council
```

Gemini looks for bugs, a tech lead asks whether the change is simple and does what it claims, and a security reviewer looks for unchecked input. Each looks at the change alone. Your session checks what they found against the code and shows you one answer in plain words. If one of them couldn't run, the answer says which and why. Gemini never sees a private repository that isn't yours; the bug reviewer takes its place there. Nothing is posted.

The same flag works while you build: `/developer-workflow <task> --council` gives the first review of your own change to these three. See [the code council](Development-Lifecycle#the-code-council).

## Cross-review privacy note

The second-opinion reviewer sends the review material (the diff, what the change should do, and the rules) to **Gemini, through `agy`, so it goes to Google**:

- It runs when `agy` is on your PATH **and the code may go to Google**. A private repository that isn't yours is never sent, and neither is one that can't be told about. [Code Review](Code-Review#whose-code-gemini-may-see) says how that is decided, and how to count a Git server of your own. Check mode also skips Gemini for a diff file, or for another repository's pull request. Without `agy`, each pass falls back to a Sonnet reviewer and the material goes to no outside model.
- It **tells you when it can't run**. If the code may not go to Google or that can't be checked, if `agy` is missing, fails, or times out (300 seconds on the `default` tier, 480 on `high`; see [Code Review](Code-Review#cross-review-tiers)), or if the material exceeds `cross-review.sh`'s size ceiling, the script prints `CROSS-REVIEW-DEGRADED: <reason>`. `/developer-workflow` says so in one line and runs that pass on a Sonnet reviewer.
- It **stops for a sign-in**. If `agy` or the `claude` CLI is signed out, the script prints `CROSS-REVIEW-NEEDS-LOGIN: <which CLI> signed out: <what to run>` and `/developer-workflow` asks you to sign in, then runs the round again. Nothing falls back.

## Verify

The report names each pass it ran, lists every finding with its `path:LINE` and how it was sorted, and ends with what it couldn't check. To see a real finding, review a change with a known bug, as [Your first ten minutes](First-Ten-Minutes) does.

## See also

- [Your first ten minutes](First-Ten-Minutes): a first review, start to finish.
- [Development Lifecycle](Development-Lifecycle): `/developer-workflow` and the rest of the loop.
- [Code Review](Code-Review): the reviewers and the review levels.
- Claude Code's own `/code-review` and `/simplify` still work for a quick look. They aren't part of crickets.
