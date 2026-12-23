---
name: recent-wiki-changes
description: Show wiki pages modified recently across registered repos. Walks agentm's repo registry and emits a one-row-per-page table sorted by mtime. Default 7-day window; --repo + --days + --limit flags.
kind: command
supported_hosts: [claude-code]
version: 0.1.1
---

Show wiki pages modified recently across all registered repos.

Invokes `${CLAUDE_PLUGIN_ROOT}/scripts/recent-wiki-changes.sh` (or `.ps1` on Windows) and passes through any operator-supplied flags. The script walks `repo_registry.list_repos()` (the registry is `repos.json` in agentm's engine state directory); for each registered repo's `root_path`, it walks the `wiki/` subtree for files modified within the configured window.

## Usage

```bash
# Default — all registered repos, last 7 days, up to 50 rows:
/recent-wiki-changes

# Filter to one repo:
/recent-wiki-changes --repo agentm

# Custom window (14 days; overrides $AGENTM_WIKI_RECENT_DAYS env):
/recent-wiki-changes --days 14

# Cap output:
/recent-wiki-changes --limit 10

# Combine:
/recent-wiki-changes --repo crickets --days 30 --limit 20
```

## Output

Tab-aligned table:

```
SLUG     MODE         PAGE                                     MODIFIED
-------  -----------  ---------------------------------------  ----------------
agentm   how-to       how-to/Use-Recent-Wiki-Changes.md        2026-05-28 09:14
agentm   —            designs/agentm-memory.md                 2026-05-27 21:26
myapp    reference    reference/CI-Conventions.md              2026-05-27 14:00
...

(N row(s); last 7 day(s); --limit 50)
```

`MODE` names the page's folder when it is `how-to`, `reference` or `explanation`. Pages in any other folder, and top-level ones like `Home.md`, show `—`.

## Graceful-skip

- **`MEMORY_ROOT` unset (its deprecated alias `MEMORY_VAULT_PATH` is read as a fallback) OR vault missing** → exits 1 with `{"skipped": true, "reason": "..."}` JSON marker.
- **No repos registered** → prints an actionable hint with the `repo_registry register` command.
- **No recent changes** → prints "No wiki changes in the last N day(s)" and exits 0.

## Related

- The `wiki-author` skill writes pages. This command only reads.
