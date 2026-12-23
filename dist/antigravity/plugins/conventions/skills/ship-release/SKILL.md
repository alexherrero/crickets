---
name: ship-release
description: Release discipline and mechanics in one skill — pre-release checklist (CI green on every OS, version bump committed, CHANGELOG authored, dist/ committed, paired-release order locked for cross-repo releases), then the mechanical cut (conventional-commit semver auto-sizing, CHANGELOG prepend, tag, push, `gh release create`).
kind: skill
supported_hosts: [claude-code, antigravity]
version: 0.4.0
---

You are running the `ship-release` skill. Work through the pre-release checklist below before cutting anything, then run the mechanical workflow to tag and publish. Trigger phrases: "ship a release", "cut a release", "tag a release", or reviewing a diff that claims to be "release-ready."

## When to invoke

- Before tagging a release commit.
- Before publishing an updated plugin to any marketplace.
- When reviewing a diff that claims to be "release-ready."

## Pre-release checklist

Work through every item. If any is incomplete, fix it before proceeding — do not tag a release to force a fix.

1. **CI green across the full OS matrix.** Every job (Linux, macOS, Windows) must be green on the release commit. A red job on any OS is a hard block — not a known issue to ship around.
2. **Version bumped.** The affected group's `group.yaml` `version` field must be incremented from the base branch. Semver rules (see **Version bump policy** below). Never tag a release whose `group.yaml` version matches the prior tag.
3. **CHANGELOG authored.** A CHANGELOG entry exists for this release under the correct version heading. It follows the project's changelog shape (see **Changelog shape** below).
4. **`dist/` regenerated and committed.** For repos where `dist/` is generated from `src/` (e.g. crickets), `generate.py build` must have been run and the result committed. The drift gate (`generate drift` in `check-all.sh`) enforces this — run it before tagging.
5. **The plan's tracker is `done`.** Features still under development must not appear in the release notes.
6. **No orphan PRs.** No open PRs that should be part of this release are left unmerged. A release should represent a complete, coherent unit of work.
7. **`check-all.sh` green.** Run the full gate battery (`bash scripts/check-all.sh`) on the release commit and confirm every gate passes before tagging.
8. **Cadence and commit-subject vocabulary** (see the [`release-cadence`](../../rules/release-cadence.md) rule). A finished plan that changes behavior gets its own release — don't bundle it into a later one. Every commit subject in the range reads plainly to a stranger, keeps its conventional prefix, names a roadmap id where one applies, and carries no internal codename.
9. **Design notes current.** If the release changes what a living design says, update the note in the same landing, not as a follow-up. A judgment call, not a mechanical gate.

## Changelog shape

Follow the project's changelog convention: look in its `CLAUDE.md` or `AGENTS.md`, then in the user's own global `CLAUDE.md` (a "CHANGELOG + ADR shapes" section, or whatever they call it). If none of them has one, use [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The key requirements:

- Lead with a framing paragraph explaining what this release is about (not just a list of commits).
- Sections: **Added** (new user-visible capabilities), **Changed** (modifications to existing behavior), **Internal** (infrastructure, refactors, CI) — omit empty sections.
- For paired releases across sibling repos, URL-link the sibling's release page in the entry. Never describe a paired release without the cross-link.

## Paired-release discipline

When two or more repos release together (e.g. `crickets` + `agentm`):

1. **Lock the order explicitly** in the plan before any tagging begins. State which repo ships first and which URL-links the other. The second repo ships after the first release URL exists.
2. **CI green on both release commits** before closing the plan. Never close a paired release with one side green and the other red.
3. **Don't leave one side tagged overnight.** A tagged release on one side with the other side still open creates a window where the cross-linked URL is missing. Complete both sides in the same session.
4. **Document the order in the plan's locked design calls** so a future session resuming the work knows which side to land first.

## Version bump policy

- **Patch** — bug fixes only; no new primitives, no changed behavior.
- **Minor** — new primitives (skills, rules, commands, agents), new commands, new user-visible capabilities.
- **Major** — breaking changes: removed primitives, changed frontmatter schema, incompatible behavioral changes.
- **Bump only the affected group's `group.yaml`.** A change to `development-lifecycle` does not bump `code-review`. Each group versions independently.
- **Each PR bumps what it changes.** Every plan lands as its own PR, and that PR bumps the `group.yaml` of each group it touches. There is no integrator to batch the bumps.
- **Never skip a version.** If the last release was `0.3.1` and you're shipping a minor, the next version is `0.4.0`, not `0.5.0` or `1.0.0`.

## Mechanical workflow

Once the pre-release checklist above is satisfied, cut the release.

**Show, then carry on.** Invoking this skill authorizes the release. Show the draft notes and each diff as you go, and don't wait for an answer. Once the checklist and the preconditions pass, stop and ask only when:

- the size you were given is smaller than the one the commits call for (step 1);
- the versions disagree (step 2);
- a step can't be undone, such as publishing a package version.

### Preconditions (check first, abort if not met)

1. `gh auth status` — authenticated.
2. `HEAD` is the tip of the remote default branch, so the notes miss no merged commit: `git fetch origin`, then `git rev-list --left-right --count origin/<default branch>...HEAD` prints two zeros (`gh repo view --json defaultBranchRef -q .defaultBranchRef.name` names it). The local branch doesn't matter: a detached `HEAD` or a release branch will do.
3. Working tree clean: `git status --porcelain` empty.
4. At least one commit since the last tag. If `git describe --tags HEAD` equals the last tag exactly, abort with "nothing to ship".
5. **Coalescence close-out assertions pass (deterministic).** Run `python3 <conventions-plugin-root>/scripts/coalescence_checks.py --tag vX.Y.Z --repo-root .` (on Claude Code, `<conventions-plugin-root>` is `${CLAUDE_PLUGIN_ROOT}`; on a host that doesn't set it, locate the installed `conventions` plugin's own `scripts/` dir). A project whose narrative page lives in agentm (crickets) checks agentm's copy: an installed agentm release carries no wiki, so set `AGENTM_SCRIPTS_DIR` to the `scripts/` folder of an agentm clone that has the release's row, or the check skips. Pass `--item-id <board item id>` when this release's shipping item is tracked in `.harness/project.json`'s board — omit it to skip that sub-check gracefully rather than guess at an id. This mechanizes three of the seven [`coalescence-gate`](../../rules/coalescence-gate.md) items so a release can no longer complete without ever actually having satisfied them: (1) the tag has a matching row in this project's Completed-Features.md-equivalent narrative page (or, for a project with no local copy of its own, in a configured sibling's), (5) no `PLAN.archive.*` file sits flat in `.harness/` outside `.harness/archive/`, and (3) — when an item id is given — that item's board row is closed. A **FAIL** aborts the cut with the script's own specific message; a **SKIP** (the convention isn't wired up in this project, or no item id resolves) does not block. Once the notes are drafted (step 3), run it again with `--release-body .release-notes.md`: every `GH #N` they name must be a closed issue. The remaining four `coalescence-gate` items (release-body roadmap ids, a plain-English board pass, dark-registry reconciliation, an orphan census) stay session discipline — they need human judgment this script can't cheaply substitute for.

### Input handling

The user may pass:
- **No argument** → auto-size from commits.
- **`patch` / `minor` / `major`** → force that size.
- **`vX.Y.Z`** → use verbatim, skip auto-sizing.
- **`--dry-run`** → compute + print, don't tag.
- **`--draft`** → create as draft release.

### 1. Classify commits in the range

```bash
PREV=$(git describe --tags --abbrev=0 2>/dev/null || echo "")
RANGE="${PREV:+${PREV}..}HEAD"
git log "$RANGE" --pretty=format:'%s%n%b%n---COMMIT---'
```

Classification rules:
- `feat!:`, `fix!:`, any `!:` subject, or body contains `BREAKING CHANGE:` → **major**
- `feat:` or `feat(scope):` → **minor**
- `fix:`, `perf:`, `refactor:` → **patch**
- `docs:`, `chore:`, `test:`, `ci:`, `build:` → **no-bump**
- Anything else → **patch**

Take the max across all commits. Respect the user's size hint if it's *larger*; stop and ask if it's *smaller*.

### 2. Compute next version

Parse `PREV` as `vMAJOR.MINOR.PATCH`. Bump per the resolved size. If no prior tag, propose `v0.1.0`. This should already match the `group.yaml` bump from checklist item 2 — if it doesn't, stop and report the mismatch rather than tag a different version than what shipped.

### 3. Draft release notes

Group commits by section (Added / Changed / Fixed / Breaking / Internal), newest first, following the **Changelog shape** above. Sections with no commits are omitted. Save the draft to `.release-notes.md` (never commit it), show it, and carry on. Then run precondition 5's check again on that file.

### 4. Update CHANGELOG.md

Prepend a new section to `CHANGELOG.md` at repo root (create if missing, with a Keep-a-Changelog-style header). Show the diff and carry on. Do not commit yet — the latest-release note (next step) lands in the same commit.

### 5. Update the latest-release note (if the repo has one)

Many repos carry a one-line **latest-release note** — a blockquote callout in `README.md` and the wiki `Home.md` of the form `**Latest release: [vX.Y.Z](…/releases/tag/vX.Y.Z).** <one plain-language sentence on what shipped>`. It is a documented, release-driven element (see the project's `documentation` convention, "Home.md and the repo README"): the README mirrors Home, so update **both** in the same pass. Rewrite the version number, the release-tag link, and the summary sentence so it describes *this* release in plain, user-facing terms — a benefit or headline change, not a changelog dump. Then commit `CHANGELOG.md` + both notes together with message `chore(release): vX.Y.Z`, showing the diff as you do.

If the repo has no such note, skip this step. Leave the wiki Architecture "Recent changes" block alone — that is a separate, as-needed architectural narrative, not a per-release element.

### 6. Land the release commit, then tag + release

Get the release commit onto the default branch the way the repo lands commits: through a pull request when that branch takes no direct push, else `git push origin HEAD:<default branch>`. If it is already there, push nothing. Wait for its checks to pass, `git fetch origin`, and tag the commit **as it is on the default branch**: a squash merge gives it a new SHA.

```bash
git tag -a "vX.Y.Z" -m "Release vX.Y.Z — <title>" <release commit>
git push origin "vX.Y.Z"
gh release create "vX.Y.Z" \
  --title "vX.Y.Z — <title>" \
  --notes-file .release-notes.md \
  --verify-tag
```

If the tag push fails, keep the local tag and print the commands left to run by hand. Delete the local tag (`git tag -d vX.Y.Z`) only when it points at the wrong commit and was never pushed.

### 7. Move the branches that installs follow (crickets)

Skip this when the repo has no `scripts/promote.py`. In crickets, installs follow the `stable` branch, so a tag alone reaches nobody:

```bash
python3 scripts/promote.py rc <release commit>
python3 scripts/promote.py stable
```

`stable` moves to the commit `rc` holds. Each move is refused while a check on that commit is still running: wait, then run it again. Both can be moved back (`--rollback vX.Y.Z`). Then `crickets-update` brings this machine to the release, and `crickets-update --check` confirms it.

### 8. Print the release URL

`gh release view vX.Y.Z --json url -q .url`.

### 9. Confirm + link

Print the release URL. If the project's wiki has a `how-to/Cut-A-Release.md` or `operational/Runbook.md`, remind the user to note anything about the release that a future operator would need to know (rollback steps, migrations).

## Guardrails

- Never tag a commit that is not on the default branch.
- Never overwrite or move existing tags.
- Never include uncommitted changes.
- Never amend the release commit after tagging.

## Output contract

On success:

```
ship-release: cut vX.Y.Z
  commits:   N (maj/min/patch classification)
  notes:     CHANGELOG.md + latest-release note (README + Home) updated + pushed
  release:   https://github.com/<owner>/<repo>/releases/tag/vX.Y.Z
  installs:  stable moved to vX.Y.Z (only in a repo with scripts/promote.py)
```

On abort, one line: what failed and what the user should do next.

## Failure modes

- **`HEAD` holds commits the remote default branch doesn't** → abort until they land. The release tag must point at a commit that's on the remote, otherwise the GitHub release references a SHA collaborators don't have.
- **Dirty working tree** → abort. Don't force-stash.
- **Existing tag collision** → abort. Never overwrite.
- **The default branch refuses the push** (protected) → land the release commit through a pull request.
- **The tag push fails** (auth, network) → keep the local tag; print the `git push` and `gh release create` commands to run by hand.
- **The user wants the notes changed** → edit the CHANGELOG entry and `.release-notes.md`. After publishing, `gh release edit vX.Y.Z --notes-file .release-notes.md` replaces them.
