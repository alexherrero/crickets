<!-- mode: tutorial -->
# Your first ten minutes

> [!NOTE]
> **Goal:** Install crickets, plant a bug in a throwaway repo, and watch a review catch it.
> **Time:** ~10 minutes.
> **Prereqs:** macOS or Linux; Python 3; `git`, set up to make commits; Claude Code (`claude`) on your PATH.

You'll install the plugins, commit a function that breaks its own promise, and run `/developer-workflow --check` on it. By the end you'll know what a crickets review returns and what it leaves to you.

## Step 1 — Install crickets

Run the installer:

```bash
curl -fsSL https://raw.githubusercontent.com/alexherrero/crickets/stable/bootstrap.sh | bash
```

It installs all fourteen plugins into Claude Code, and into Antigravity too if `agy`, Antigravity's command-line tool, is on your PATH. It takes under a minute. Check that the two plugins this guide uses are there:

```bash
claude plugin list
```

You should see `development-lifecycle@crickets` and `code-review@crickets`, each enabled. `/developer-workflow` comes from the first; the reviewer it calls comes from the second.

## Step 2 — Commit a bug in a scratch repo

Make a throwaway repo. Commit a function whose docstring says one thing while its code does another, with a commit message that says what it should do:

```bash
SCRATCH=$(mktemp -d) && cd "$SCRATCH" && git init -q
git commit -q --allow-empty -m "init"   # a first commit to review against
cat > lists.py <<'PY'
def last_n(items, n):
    """Return the LAST n items of the list, in order."""
    return items[:n]   # bug: this returns the FIRST n
PY
git add lists.py
git commit -q -m "Add last_n: return the last n items of a list, in order"
```

The docstring and the commit message promise the *last* `n` items. The code returns the *first* `n`.

## Step 3 — Run the review

Start Claude Code in the scratch repo:

```bash
claude
```

In the session, review the last commit:

```
/developer-workflow --check HEAD~1..HEAD --size medium
```

`--check` reviews a change that already exists. `--size medium` makes sure the review pass runs: a change judged small gets none. With no spec in the repo, the commit message is the promise the change is held to, and the report says so.

## Step 4 — Read the finding

Each finding is a failing test, a defect at a file and line, or "no issues found". For the planted bug, expect a real finding at `lists.py:3`: `last_n([1, 2, 3], 2)` returns `[1, 2]` when the promise is `[2, 3]`. You may also see that the commit adds no test, which counts as a real finding too.

A real finding stays open until the code changes. Check mode reports and never edits, so the fix is yours. The report ends with what it did not check, such as a second-model review that could not run. Its record goes in a `.harness/` folder in the repo.

## Step 5 — Fix it and review again

Leave the session with `/exit`. Back in the terminal, fix the slice, add a test, and commit:

```bash
cat > lists.py <<'PY'
def last_n(items, n):
    """Return the LAST n items of the list, in order."""
    return items[max(len(items) - n, 0):]
PY
cat > test_lists.py <<'PY'
from lists import last_n

def test_last_n():
    assert last_n([1, 2, 3], 2) == [2, 3]
    assert last_n([1, 2, 3], 0) == []
    assert last_n([1, 2, 3], 5) == [1, 2, 3]
    assert last_n([], 3) == []
PY
git add lists.py test_lists.py
git commit -q -m "Fix last_n to return the last n items; add a test"
```

Start `claude` again and review both commits:

```
/developer-workflow --check HEAD~2..HEAD --size medium
```

With the code fixed and the edge cases tested, expect no real finding. If the reviewer names a case you missed, add it and review again: catching that is its job.

## Step 6 — Clean up

Leave the session with `/exit`, then remove the scratch repo:

```bash
rm -rf "$SCRATCH"
```

The plugins stay installed. To remove crickets, see [Install crickets plugins](Install-Crickets-Plugins).

## What you learned

- **`/developer-workflow --check` reviews a change that already exists:** a pull request number, a commit range (`A..B`) or a diff file. It reports and never fixes.
- **The reviewer assumes there is a bug.** It answers with a failing test, a defect at a file and line, or "no issues found" ([why that matters](Why-Adversarial-Review)).
- **The size picks the passes:** `small` runs none; `medium` and `large` run a correctness pass that also looks for needless complexity. `--size` overrides the guess.
- **A second model can review too.** When `agy` is installed, the pass goes to a different model; when it can't, the report says the review was the same model's.
- **Inside `/work`, the same passes run on every step,** and the real findings get fixed before the step ends. `/work` needs [AgentM](https://github.com/alexherrero/agentm), a separate memory engine that keeps plans and notes between sessions.

## Next

- [Plugins](Plugins): what each plugin adds and what it needs, so you can keep only the ones you want.
- [Review an existing change](Use-Code-Review): the short recipe, once you've done this once.
- [Why adversarial review](Why-Adversarial-Review): why "assume there is a bug" finds bugs a friendly read misses.
- [Install crickets plugins](Install-Crickets-Plugins): choosing plugins, Antigravity, updates and removal.
