<!-- mode: explanation -->
# Conventions

The Conventions plugin is a set of house rules for testing and releasing, plus `ship-release`, a skill that cuts a release. On Antigravity, your agent can load a rule when it applies. Claude Code doesn't load a plugin's rules, so there they are pages to read, and `ship-release` links to two of them. They're opinions, so read them before you take them on.

## What it changes

Without it, the agent decides each time whether a skipped test is fine, whether a change needs a version bump, and what a release has to check. With the rules, those answers are written down:

- A test is never skipped without a comment saying what blocks it and where that is tracked. "TODO" and "flaky" don't count.
- A change that adds, changes or removes something users see bumps the plugin's version.
- One command runs every check before each commit, and each new kind of check is added to it.
- A finished piece of work that changes behaviour gets its own release, with a commit subject a stranger can read.
- Every wiki page does one job, as the wiki check enforces.

## How a release works

`ship-release` runs a checklist before it tags anything: tests passing on every operating system, the version bumped, a changelog entry written, everything committed. Only when every item passes does it size the version from your commit messages, add the changelog entry, tag, push and create the GitHub release. When two repos release together, it settles which ships first, so each release can link the other.

Development Lifecycle's `/release` uses `ship-release` to cut the release when it is installed, and does those steps by hand when it isn't. Conventions requires Development Lifecycle.

## The rules

| Rule | What it asks |
|---|---|
| `no-skip-tests` | A skipped test carries a comment naming what blocks it. |
| `version-bump-required` | A change to something users see bumps the plugin's version. |
| `ci-battery` | One command runs every check, before every commit. |
| `release-cadence` | Each finished piece of work that changes behaviour gets its own release. |
| `documentation` | Each wiki page does one job and stays within a length limit. |
| `coalescence-gate` | Closing a large piece of work runs a close-out checklist. |
| `dark-registry` | Anything built but switched off, or designed but not built, names an owner and when it will be decided. |
| `coordinator-dispatch` | A job that spans several sessions is written as one set of instructions with a log, not pasted prompt by prompt. |

The last three come from how crickets itself is built. They are there if you want them, and nothing else depends on them.

## When not to use it

- Your project already has its own release tool or rules, and a second set would fight it.
- You want a different changelog format or version policy.
- The project is a throwaway, where a release checklist is more than the work needs.

## See also

- [Development Lifecycle](Development-Lifecycle): `/release` and the rest of the loop.
- [Review a change](Use-Code-Review): where missing and unproven tests are caught.
- [Conventions](Plugins#conventions) in the plugin list.
