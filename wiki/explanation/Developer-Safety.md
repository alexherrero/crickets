<!-- mode: explanation -->
# Developer Safety

The Developer Safety plugin keeps you in charge of an agent that works on its own. The longer an agent runs without you watching, the more you want a way to stop it, the confidence that nothing is lost if a session ends badly, and a clear line between what it may do alone and what it must ask about. It needs nothing else to work.

## What it does

- **A stop switch.** Create a file named `STOP` in the project's `.harness/` folder and the agent stops before its next step. Delete the file and it carries on, with no restart.
- **A snapshot when a turn ends.** If a turn ends with changes that aren't committed, the plugin saves a copy of them out of the way, under `refs/auto-save/`. Your branch and your files stay as they were, and nothing is pushed. If a session dies mid-change, the work is still there.
- **A check before risky pushes.** Before the agent runs a `git push` that could lose work, one that forces, deletes a branch or tag, mirrors or prunes, you're asked first.
- **A rule for deciding alone.** Before it acts, the agent asks whether the action can be undone. If it can, such as an ordinary push, a tag or a merged pull request, it goes ahead and tells you. If it can't, such as rewriting history others share or deleting work that exists nowhere else, it stops and asks.

To steer an agent that's running, type the new instruction into the prompt.

## Two git hooks you can add

The plugin also carries two git hooks. They work for any tool that commits through git, not only your agent, so you add them yourself:

- **`coauthor-guard`** takes out any `Co-Authored-By` line that names an AI agent, so commits are credited to you. A line naming a person stays. You install it once for every repo on the machine with the `install-global.sh` script in the plugin's `hooks/coauthor-guard/` folder, and the plugin tells you at the start of a session if that install breaks.
- **`commit-msg-gate`** rejects a commit subject that uses an internal code name. You copy it into each repo where you want it.

## On Antigravity

The stop switch and the snapshot work on both hosts. [Compatibility](Compatibility) has the details for each hook.

The stop switch and the push check refuse a call when they run out of time to look at it, and say so. On a very busy machine that can stop a harmless call. Trying again is safe.

## When not to use it

- You never leave an agent running on its own.
- You already have your own stop switch or snapshot tooling.
- You want the agent to ask before every push, not only the ones that can't be undone. Then use your host's permission settings instead.

## See also

- [Hooks](Hooks): every crickets hook and what fires it.
- [Developer Safety](Plugins#developer-safety) in the plugin list.
- [Compatibility](Compatibility): what runs on each host.
