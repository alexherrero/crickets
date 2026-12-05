<!-- mode: how-to -->
# How to try a change and release it

> [!NOTE]
> **Goal:** Take a change to a crickets plugin from your working copy, through a release candidate, to the `stable` branch that every install follows, without touching the installed plugins until the release.
> **Prereqs:** A working copy of crickets (a clone or worktree), `python3` with PyYAML, `gh`, and `claude` and/or `agy`. Trying crickets and AgentM together needs an AgentM working copy too.

A change goes through five stages after it is written: a dev session, the pull request's checks, a candidate on `rc`, an optional trial, and the release on `stable`. Only the release reaches the plugins your hosts run every day. `stable` and `rc` only ever move forward to commits already on `main`, so the release is the exact commit the candidate was.

## Steps

1. **Build and try it in one folder.** Edit `src/`, then run `python3 scripts/generate.py build`. [Modify a plugin](Modify-A-Plugin) covers trying one plugin with `claude --plugin-dir`. To try crickets with AgentM, turn on AgentM's dev session in the folder you work in. Its [Develop and release page](https://github.com/alexherrero/agentm/wiki/Develop-And-Release) has the details:

   ```bash
   python3 ../agentm/scripts/dev_session.py on --crickets .
   ```

   Sessions started in that folder load your dev plugins. Sessions anywhere else keep the installed ones.

2. **Open the pull request.** Commit `src/` and `dist/` together, and bump the version of each plugin you changed. Besides the usual suites, CI checks that every changed plugin carries a higher version than at the last release tag. It also tests this change against AgentM's latest release, and fails if AgentM is older than the version crickets needs.

3. **Write the release commit.** After the change merges, a release commit on `main` adds the CHANGELOG entry and the README and Home "Latest release" line.

4. **Make it the candidate.** Move `rc` to that commit. The script refuses unless the commit is on `main`, its checks are green, and the move is a fast-forward:

   ```bash
   python3 scripts/promote.py rc <commit>
   ```

   To test the candidate in a scratch home with AgentM, run AgentM's `candidate_test.py` with `--crickets` pointed at an export of the `rc` commit.

5. **Try it for a day (optional).** Move this machine to the candidate, then back once the release is out:

   ```bash
   CRICKETS_REF=rc crickets-update
   ```

   Skip this only for a small fix.

6. **Release it.** Tag the commit `vX.Y.Z` and create its GitHub release. Then move `stable` to the commit `rc` holds:

   ```bash
   python3 scripts/promote.py stable
   ```

   It refuses while any check on that commit is still running. Wait, then run it again.

7. **Update.** `crickets-update` brings both hosts to `stable`, and `crickets-update --check` says whether they agree.

## Go back

`python3 scripts/promote.py stable --rollback vX.Y.Z` moves `stable` back to an earlier release, for everyone. `crickets-update vX.Y.Z` holds only this machine there. Add `--dry-run` to `promote.py` to see a move before making it.

## See also

- [Install crickets plugins](Install-Crickets-Plugins): installing, updating and going back as a user.
- [CI gates](CI-Gates): the version checks a pull request must pass.
- [Build system design](crickets-build-system): why installs follow a released commit.
