<!-- mode: explanation -->
# Obsidian vault backend

The Obsidian Vault plugin lets AgentM keep its memory in your own Obsidian vault, instead of a folder tucked away on one machine. Everything the agent remembers is a plain Markdown note you can open, read and edit in Obsidian. If the vault syncs through Google Drive, the memory follows you from one machine to the next.

It needs AgentM, and does nothing on its own. You turn it on once ([Install the vault backend](Install-The-Vault-Backend)); after that AgentM uses it for every save, and nothing in your day-to-day work calls it.

## How it works

AgentM hands each save to the plugin, which writes it as Markdown into your vault. The same vault can be open on two machines at once, so before it writes, the plugin checks that no other session changed the note since it was read. If one did, it refuses the write rather than overwrite that work.

Cloud sync leaves litter when two machines touch the same file: a duplicate here, a "conflicted copy" there. The plugin knows what those files look like and points them out at the start of each session. `vault-doctor` checks on request: it confirms your vault path, that AgentM is using the vault, and that no conflict files are left. It changes nothing; deciding which copy to keep is up to you.

## Your vault, your config

The plugin reads your vault's location from AgentM's settings and never writes it. Turning it on moves no data and changes no settings beyond telling AgentM to use the vault. If you tell AgentM to use the vault and the plugin isn't installed, AgentM stops and says so rather than quietly saving somewhere else.

## When not to use it

- You don't keep an Obsidian vault. AgentM's own store needs no plugin and no setup.
- You want your memory encrypted. The vault holds plain Markdown.
- You'd rather never see sync-conflict files. Syncing across machines makes them; the plugin finds them, and you still choose which copy to keep.

## See also

- [Install the vault backend](Install-The-Vault-Backend): turn it on.
- [Obsidian Vault](Plugins#obsidian-vault) in the plugin list.
- [Compatibility](Compatibility): what runs on each host.
