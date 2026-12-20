# How to install crickets

> [!NOTE]
> **Goal:** Choose your plugins, install them on Claude Code or Antigravity, keep them up to date, go back to an earlier release, and uninstall them.
> **Prereqs:** macOS or Linux, `python3`, `git`, and `claude` (Claude Code) or `agy` (Antigravity) on your PATH. The installer checks these first and names anything missing before it downloads a thing.

Crickets installs from its `stable` branch, which only ever holds a released version. Nothing is cloned onto your machine.

## Steps

**1. Choose your plugins.** The [plugin table](Home#plugins) says what each plugin adds and whether it works alone. [What AgentM adds](What-AgentM-Adds) says what each one does with AgentM and without it. Then pick how to install:

- **Everything, on both hosts.** The one-line installer in step 2 installs all thirteen plugins on whichever of Claude Code and Antigravity you have. On Antigravity this is the only way: the installer always installs every plugin.
- **Only some, on Claude Code.** Add crickets as a marketplace and install each plugin by name. Claude Code also installs any plugin it requires, such as Development Lifecycle:

  ```bash
  claude plugin marketplace add alexherrero/crickets#stable
  claude plugin install code-review@crickets
  ```

  Install more the same way. The rest of this page is for the one-line installer. If you install by name, Claude Code's own `claude plugin update` and `claude plugin uninstall` look after your plugins instead: `crickets-update` always installs the full set.

**2. Install.**

```bash
curl -fsSL https://raw.githubusercontent.com/alexherrero/crickets/stable/bootstrap.sh | bash
```

- On **Claude Code** it adds the `crickets` marketplace at `stable` and installs each plugin.
- On **Antigravity**, which has no marketplace, it downloads the release to a temporary folder, has `agy` install each plugin from it, and deletes the folder.
- It also installs itself as `crickets-update` in `~/.local/bin`, for the steps below.

**3. Update.** Run `crickets-update`. It moves both hosts to the current release and tells you whether they match.

**4. Go back to an earlier release.** Name its version:

```bash
crickets-update v8.2.0
```

On Claude Code this removes the `crickets` marketplace and adds it back at that version, which reinstalls every plugin. **Options you saved for crickets plugins are reset.** Run `crickets-update` with no version to come back to the current release.

## Verify

```bash
crickets-update --check
```

It changes nothing. It prints one line per host, such as `claude-code: 13 plugins, commit 13e836d5e8e5`, and exits 1 if the hosts disagree, a plugin is missing on one of them, or a version doesn't match the release. A Claude Code plugin that didn't change in a release can show an older commit; the check counts it as current. `claude plugin list` and `agy plugin list` show the same plugins.

A few parts work only on Claude Code. [Compatibility](Compatibility) lists them.

## Uninstall

One command removes crickets from both hosts:

```bash
crickets-update --uninstall
```

- On **Claude Code** it uninstalls each crickets plugin and removes the `crickets` marketplace. Options you saved for those plugins go too.
- On **Antigravity** it uninstalls only the plugins that came from crickets. Your own plugins stay, even one with the same name.
- Then it deletes `crickets-update` and its files in `~/.local/share/crickets` and `~/.local/state/crickets`. If anything is still installed, or `claude` or `agy` can't be found, it lists what is left, keeps `crickets-update`, and stops.

It never touches AgentM, your vault or your own settings. If `crickets-update` is gone, the one-line installer does the same job: add `-s -- --uninstall` after `bash`.

## See also

- [Your first ten minutes](First-Ten-Minutes): a first real result after installing.
- [What AgentM adds](What-AgentM-Adds): what each plugin does with AgentM and without it.
- [Compatibility](Compatibility): what runs on each host.
- [Troubleshooting](Troubleshooting): when something doesn't install.
