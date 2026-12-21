<!-- mode: explanation -->
# Maintenance

The Maintenance plugin fixes dependency updates that break your build. When Dependabot opens a pull request to bump a package and your checks fail, its `dependabot-fixer` skill reads what broke and tries to patch it, so routine breakage gets cleared without you stopping for each one.

## How it works

The skill starts when a Dependabot pull request fails its checks and you're on that branch, or when you ask it to fix one. It reads the failing check logs and the package's changelog side by side, so the fix follows what actually changed. If your project keeps its own notes on moving to a new version of that package, in `.harness/known-migrations.md`, it tries those first.

Then it works in a short loop on your machine: make a fix, run your project's checks (`.harness/verify.sh`), and try again if they still fail. It makes at most three tries. When it has never seen a failure like this before, it makes one try if it's confident of the cause, and none if it isn't. Once the checks pass, it pushes the fix to the Dependabot branch and comments on the pull request with what it changed and what you should still look at. When it can't fix the update, such as when an API was redesigned, it stops, undoes its partial fix, and comments with what it found and what to try next.

It never merges. That stays with you.

## Setting

| Setting | Default | What it does |
|---|---|---|
| `DEPENDABOT_FIX_BUDGET` | `3` | How many fixes it tries before it stops. |

## When not to use it

- Your updates break in ways that need design work, not a small patch.
- You already run a tool you trust to fix or merge dependency updates.
- The bump is small enough that fixing it by hand is quicker.

## See also

- [Development Lifecycle](Development-Lifecycle): the plugin Maintenance requires.
- [Maintenance](Plugins#maintenance) in the plugin list.
