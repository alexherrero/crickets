# How to install the vault backend

> [!NOTE]
> **Goal:** Keep AgentM's memory in an Obsidian vault, through the `obsidian-vault` plugin.
> **Prereqs:** AgentM installed, and a folder for the vault. It can sit inside Google Drive to share it between machines ([AgentM's Google Drive guide](https://github.com/alexherrero/agentm/wiki/Setup-Guide#sync-with-google-drive)).

## Steps

1. **Install the plugin.** The one-line installer already includes it. To add it on its own on Claude Code:

   ```bash
   claude plugin install obsidian-vault@crickets
   ```

2. **Point AgentM at your vault.** This saves the vault's path and switches AgentM to the vault backend:

   ```bash
   python3 ~/.local/share/agentm/current/scripts/agentm_config.py --vault-path "/path/to/your/vault"
   ```

3. **Check it.** Run `/vault-doctor` in a session.

## Verify

`/vault-doctor` reports three rows: the vault path, the backend and conflicts. Three `[OK]` rows mean the plugin is set up. It only reads: it changes neither your vault nor AgentM's settings.

## Troubleshooting

- **AgentM refuses to start the vault backend.** It can't find the plugin. Install it (step 1). AgentM never quietly falls back to another backend.
- **The vault path row says `[FAIL]`.** The folder can't be reached, for example because Google Drive isn't mounted. Mount it and run `/vault-doctor` again.
- **It lists conflict files.** Google Drive made conflicted copies of some notes. Merge or delete each copy. The plugin also lists them when a session starts.

## See also

- [Obsidian vault backend](Obsidian-Vault-Backend): what the plugin does and when to use it.
- [Install crickets plugins](Install-Crickets-Plugins): install, update and uninstall.
- [Hooks](Hooks): the check that lists conflict files when a session starts.
