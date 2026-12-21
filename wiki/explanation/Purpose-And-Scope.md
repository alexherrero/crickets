# Purpose and scope

Crickets is a set of plugins for Claude Code and Antigravity: commands, skills, helpers and hooks that change how your coding agent works. It exists so those pieces have one home that travels with you, from project to project and from one host to the other.

## What it's for

- **Every project, with one install.** Your host's plugin manager makes a plugin available everywhere. Nothing is copied into each project.
- **Both hosts, from one source.** Each plugin is written once and built for Claude Code and for Antigravity. Where a host can't run a part, [Compatibility](Compatibility) says so.
- **Opinions you can read.** Every plugin is Markdown and a little Python. You can read what it tells your agent before you install it, and every change shows up as a diff.
- **Small and deliberate.** Thirteen plugins, each doing one job. A plugin earns its place by being used.

## What it isn't for

- **Remembering.** Plans, progress and memory belong to [AgentM](https://github.com/alexherrero/agentm). The commands that keep a plan, such as `/plan` and `/work`, read and write through AgentM instead of keeping their own copies, and stop and say so when it isn't there.
- **One project's settings.** A project's own lint rules or `.claude/` files belong in that project's repo. Crickets holds what's useful in any project.
- **Making every part run everywhere.** A part that needs something only one host has, such as a hook that runs at the start of a session, ships for that host alone.

## How it relates to AgentM

AgentM remembers; crickets acts. Most plugins work without AgentM, and some do more with it. [What AgentM adds](What-AgentM-Adds) lists what each plugin does with it and without it. The two install and release separately.

## See also

- [How crickets fits together](Architecture): the plugins and how they connect.
- [Install crickets](Install-Crickets-Plugins): get started.
- [Plugins](Plugins): the full list.
