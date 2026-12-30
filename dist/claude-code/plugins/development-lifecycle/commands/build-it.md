---
name: build-it
description: "The old name of /developer-workflow, kept for one release."
kind: command
supported_hosts: [claude-code, antigravity]
version: 0.6.0
deprecated: renamed to /developer-workflow
argument-hint: <task, or a plan step>  |  --spec <file>  |  --size small|medium|large  |  --check <PR number | A..B | diff file> [--council]
---

Print exactly this one line: `/build-it` is now `/developer-workflow`.

Then run `/developer-workflow` with the same arguments, unchanged: $ARGUMENTS

In Claude Code, run it with the Skill tool as `development-lifecycle:developer-workflow`. If you can't run a command by name, read [developer-workflow](developer-workflow.md) and follow it.
