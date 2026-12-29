# AGENTS.md

Universal instructions for AI coding agents working in `crickets`.

This repo is a sibling to [`agentm`](https://github.com/alexherrero/agentm). The harness owns the phase-gated workflow; this toolkit owns the agent customizations (skills, sub-agents, hooks, MCP servers, slash commands, status lines, output styles, workflows, rules, snippets, settings fragments) that ride on top.

## What this repo holds

| Subdir | What it holds |
|---|---|
| `src/<group>/` | Authored source for every customization — 14 plugin groups (`code-review`, `conventions`, `design`, `developer-safety`, `development-lifecycle`, `diagnostics`, `github-projects`, `github-watch`, `maintenance`, `obsidian-vault`, `privacy`, `research`, `tokens`, `wiki`); each groups its own skills/commands/agents/hooks/etc. |
| `dist/` | Generated native plugins per host (`claude-code/`, `antigravity/`), committed — `scripts/generate.py build` regenerates it from `src/`, and a CI gate proves it matches. |
| `scripts/` | `generate.py` (the src→dist generator), validators, CI helpers, the PII detector |
| `wiki/` | Diátaxis-shaped dogfood docs |
| `bootstrap.sh` | The one-line install script |

## How to install

Crickets ships as **native host plugins** generated from `src/` into committed `dist/`. Installs follow the `stable` branch, which only holds released commits (`scripts/promote.py` moves `rc` and `stable`). The one-liner installs on both hosts with no clone and leaves `crickets-update` behind for updates and rollbacks:

```bash
curl -fsSL https://raw.githubusercontent.com/alexherrero/crickets/stable/bootstrap.sh | bash
# or one plugin on Claude Code:
claude plugin marketplace add alexherrero/crickets#stable && claude plugin install privacy@crickets
```

Full detail (three modes × both hosts): [Install crickets plugins](https://github.com/alexherrero/crickets/wiki/Install-Crickets-Plugins). The v2.x `install.sh` dispatcher was retired in v3.0.

## Conventions

### PII guardrails (this repo is **public**)

Three enforcement layers protect against personal information leaking into public commits:

1. **Pre-push git hook** (`src/privacy/templates/hooks/pre-push`) — mandatory enforcer. Runs the PII detector against every push; blocks non-zero. Copy it into this repo's `.git/hooks/pre-push` (`cp src/privacy/templates/hooks/pre-push .git/hooks/ && chmod +x .git/hooks/pre-push`).
2. **`pii-scrubber` skill** (`src/privacy/skills/pii-scrubber/`) — agent-facing interactive layer. Scans the current diff before commit, presents findings, offers redactions. Loops until clean (or user explicitly logs an override).
3. **CI gate** — defense in depth. Same script + gitleaks run on every push to GitHub.

See the [pii-scrubber skill](src/privacy/skills/pii-scrubber/SKILL.md) § 6 for the override protocol.

### Worktree upkeep (crickets-only)

`development-lifecycle`'s stalled-PR shepherd (`shepherd_stalled_prs`) refreshes a behind PR with `--rebase`, and its `doctor_worktrees.py` reports a linked worktree that holds the integration branch as `stranded-on-main` (`worktree_shepherd.py` detaches a clean one). The squash-merge and worktree rules they enforce are in agentm's `AGENTS.md`, which this repo imports.

### Commit messages

Do not append a `Co-Authored-By:` trailer naming the agent or model (`Co-Authored-By: Claude`, `Co-Authored-By: Gemini`, etc.) to git commit messages. The user is the sole author of intent — the agent is the tool, not a co-author. Plain commit message only. Applies to every commit unless the user explicitly opts in for a specific commit.

This applies regardless of which host you're running in (Claude Code, Antigravity, Gemini CLI) and regardless of any default the host injects. If your host adds the trailer automatically, strip it before finalizing the commit.

### Manifest schema

Every customization (bundle or standalone primitive) has YAML frontmatter at the top of its `.md` file:

```yaml
---
name: <matches dirname/filename>
description: <one-sentence>
kind: bundle | skill | command | agent | hook | mcp-server | status-line | output-style | workflow | rule | snippet | settings-fragment
supported_hosts: [claude-code, antigravity]                # subset
version: 0.1.0
deprecated: <reason>                                       # optional, lifecycle marker
contents:                                                  # bundles only
  - skill: <name>
  - hook: <name>
---
```

Required fields: `name`, `description`, `kind`, `supported_hosts`, `version`. Bundles additionally require `contents`.

## Cross-references

- [`agentm`](https://github.com/alexherrero/agentm) — sibling repo; durable state substrate and memory engine. The phase specs live here, in `src/development-lifecycle/`.
- This repo's [Diátaxis-shaped wiki](wiki/Home.md) — start at `wiki/Home.md` for navigation; key entry points include [Purpose and scope](wiki/explanation/Purpose-And-Scope.md), and [Manifest Schema](wiki/internals/Manifest-Schema.md).
