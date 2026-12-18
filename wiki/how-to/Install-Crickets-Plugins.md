# How to install crickets plugins

> [!NOTE]
> **Goal:** Install the crickets plugins into Claude Code and/or Antigravity from a released commit, keep them updated, go back to an earlier release, and uninstall.
> **Prereqs:** `claude` (Claude Code) and/or `agy` (Antigravity) on your PATH, with `git` and `python3`. No clone of crickets. The script checks these first and names everything missing before it fetches anything.

crickets ships as **native host plugins** generated from one source ([Build system design](crickets-build-system)). Installs follow the **`stable`** branch on GitHub, which only ever holds a released commit. A candidate is tried on the **`rc`** branch first. The default set is thirteen ([the full roster](Plugins)).

## Steps

**1. Install.** The one-liner installs the default set on whichever host is present:

```bash
curl -fsSL https://raw.githubusercontent.com/alexherrero/crickets/stable/bootstrap.sh | bash
```

- **Claude Code** gets the GitHub marketplace at `stable` (`alexherrero/crickets#stable`) and installs each plugin into its plugin cache, `~/.claude/plugins/cache/crickets/`.
- **Antigravity** has no marketplace, so the script checks the same commit out into a temporary folder, has `agy` copy each plugin from it (into `~/.gemini/config/plugins/`), and removes the folder.
- Plugins install dependency-first: six require `development-lifecycle`, and `agy` resolves no dependencies itself.
- The script also installs itself as `~/.local/bin/crickets-update`.

**2. Update.** Run `crickets-update`. It moves both hosts to whatever `stable` holds now and reports whether they agree.

**3. Go back to a release.** Name the release tag:

```bash
crickets-update v8.2.0
```

Claude Code keeps one source per marketplace, so this removes the `crickets` marketplace and adds it back at the tag. Removing it uninstalls its plugins, and the script reinstalls the same set. **Options you saved for those plugins are reset.** `crickets-update` with no tag comes forward to `stable` again.

**4. One plugin only (Claude Code).** Add the marketplace and install by name:

```bash
claude plugin marketplace add alexherrero/crickets#stable
claude plugin install privacy@crickets
```

**5. Uninstall.** One command removes crickets from both hosts:

```bash
crickets-update --uninstall
```

- **Claude Code**: `crickets-update` uninstalls each crickets plugin and removes the `crickets` marketplace. Options saved for those plugins go with them.
- **Antigravity**: it uninstalls each plugin whose `plugin.json` names the crickets repository. Your own plugins and AgentM's stay, even one with the same name as a crickets plugin.
- Then it removes `crickets-update`, its helper in `~/.local/share/crickets`, and its record in `~/.local/state/crickets`. It does this only once nothing is left on either host. If a host command fails, or `claude` or `agy` is not on your PATH, it names what is left, keeps `crickets-update`, and exits 1.
- Without `crickets-update`, the one-liner does the same: `curl -fsSL https://raw.githubusercontent.com/alexherrero/crickets/stable/bootstrap.sh | bash -s -- --uninstall`.

It never touches AgentM, your vault or your own settings.

## Verify

```bash
crickets-update --check   # each host's commit and versions; changes nothing
```

It prints one line per host, such as `claude-code: 13 plugins, commit 13e836d5e8e5`. It exits 1 and names each difference when a host is on another commit, a version differs from the release, a plugin is on one host only, or a Claude Code plugin sits outside its cache. A Claude Code plugin whose version did not change in a release keeps the commit it was installed from, so it can show an older commit while its files match the release; the check counts it as current and says how many it found. `claude plugin list` and `agy plugin list` show the same plugins.

Some plugins have limited compatibility on Antigravity; see [Compatibility](Compatibility).

## For maintainers: moving `rc` and `stable`

`scripts/promote.py` pushes commits that are already on `main`. Nothing is committed to `rc` or `stable` directly.

```bash
python3 scripts/promote.py rc v8.3.0     # on main, checks green, a fast-forward
python3 scripts/promote.py stable        # to the commit rc holds; green; a fast-forward
python3 scripts/promote.py stable --rollback v8.2.0   # an earlier release, for everyone
```

Add `--dry-run` to see the move first.

## See also

- [Modify a crickets plugin](Modify-A-Plugin): the source → generate → dogfood loop.
- [Try a change and release it](Develop-And-Release): the dev session, the candidate on `rc` and the release on `stable`.
- [CI gates](CI-Gates): the release version check that keeps updates reachable.
- [Compatibility](Compatibility): the per-host component and hook matrix.
