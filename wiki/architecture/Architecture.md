<!-- mode: index -->
# How crickets fits together

Crickets is a set of plugins for Claude Code and Antigravity. Here's how they are built, how each host gets them, how they add to each other, and what AgentM adds.

```mermaid
flowchart LR
    subgraph build["Built once"]
        src["src/<br/>(one folder per plugin)"]
        cc["dist/claude-code/"]
        ag["dist/antigravity/"]
        src -- "generate.py" --> cc
        src -- "generate.py" --> ag
    end
    stable["stable branch<br/>(releases only)"]
    host["Claude Code<br/>or Antigravity"]
    cc -- "release" --> stable
    ag -- "release" --> stable
    stable -- "installer or plugin command" --> host
    subgraph session["In your session"]
        dl["Development Lifecycle"]
        cr["Code Review"]
        am[("AgentM<br/>(optional)")]
        cr -. "adds its reviewers" .-> dl
        am -. "keeps plans" .-> dl
    end
    host --> session
```

Solid arrows happen for every install. Dotted arrows happen when the other piece is installed too.

## One source, two hosts

Each plugin is written once, in its own folder under `src/`. `generate.py` turns that folder into a native plugin for each host and writes it to `dist/claude-code/` and `dist/antigravity/`, which are committed. A check in CI rebuilds both and fails if either differs from what is committed, so the two hosts' copies can't drift from the source or from each other.

A release moves the `stable` branch to the released commit. The installer and each host's plugin command read `stable`, so you always get a release.

## What differs on each host

The plugins are the same on both hosts, apart from three things:

- **Commands.** Antigravity plugins have no commands, so each command ships as a skill, a set of instructions the agent loads when you call it. You still type it as `/name`. Antigravity has its own `/plan`, so crickets' is `/development-lifecycle:plan` there.
- **Hooks.** A hook is a small script the host runs at a set moment, such as before each tool call. Hooks run on both. On Antigravity a small adapter turns each hook's answer into the form Antigravity reads. Two hooks are Claude Code only.
- **Claude Code only.** A few parts have nowhere to go on Antigravity. The status-line meter, which shows a session's cost under the prompt, is one.

[Compatibility](Compatibility) lists every difference, plugin by plugin.

## How plugins add to each other

Plugins connect in two ways:

- **Requires** means installed together. Six plugins require Development Lifecycle. Claude Code installs it with any of them, and the one-command installer installs every plugin on both hosts.
- **Adds to** means a plugin does more when another one is installed, and works without it:
  - Code Review gives its reviewers to `/build-it` and `/work`, which build a change and work through a plan.
  - Developer Safety guards every step `/work` and `/release` take: a file that stops the session, a save when a session ends, and a check before a force push.
  - Wiki keeps the docs current: `wiki-author` updates a page on request, and `/wiki-watch` catches the wiki up on a schedule.
  - Diagnostics records each failure that Maintenance's `dependabot-fixer` meets while it repairs a dependency-update pull request.

A plugin checks for the other one when it runs. Nothing breaks when it isn't there.

## What AgentM adds

[AgentM](https://github.com/alexherrero/agentm) is a separate install that keeps plans and memory between sessions. Some plugins never touch it. Some use it when it is there and do a little less without it. A few, such as Research and Diagnostics, can't do their main job without it, and Development Lifecycle needs it for `/plan`, `/work` and `/setup`, the commands that write a plan, work through it and set a project up. [What AgentM adds](What-AgentM-Adds) has the full table.

## Going deeper

- [Plugins](Plugins): what each plugin adds and what it needs.
- [What AgentM adds](What-AgentM-Adds): plugin by plugin, with AgentM and without it.
- [Compatibility](Compatibility): what runs on each host and each OS.

These pages are written for people who work on crickets:

- [Build & distribution](Build-And-Distribution)
- [Customization model](Customization-Model)
- [Host adapters](Host-Adapters)

[Home](Home)
