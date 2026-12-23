---
name: handoff
description: Snapshot an expensive session's outputs into a vault handoff directory, then hand each downstream step to a fresh session — as a one-click background-task chip where the host offers them, and always as paste-ready prompts carrying a machine-readable tier/model label.
kind: command
supported_hosts: [claude-code]
version: 0.2.1
argument-hint: "<dest-dir> [--title <entry title> --model <model-id> --tier <tier> --effort <effort> --prompt <text>]..."
---

You are running `/handoff` — it generalizes the Mythos `PROMPTS.md` pattern (the Mythos readiness handoff, now in the agentm vault project's `completed/`): when a session did expensive, hard-won work and the remaining steps are cheap and mechanical, snapshot the outputs and hand off to fresh, cheaper sessions instead of continuing in the expensive one.

**Arguments:** $ARGUMENTS

## What to do

1. **Resolve the destination directory.** The first positional argument, when given, is the destination, and it wins. With none, pick a short `<handoff-slug>` and use the project's own `desk/`: `handoff_pack.default_destination("<handoff-slug>")` returns `<desk>/<handoff-slug>/`, with `<desk>` named by agentm (never compose a vault or project path yourself). When it returns `None` — agentm absent, or no vault for the project — there is no default: ask the operator where the pack should go.

2. **Identify the session outputs to snapshot.** These are the files this session produced that a downstream session needs to read — findings, draft plans, research JSON, anything the paste-ready prompts below will reference. Read their current contents.

3. **Author one `HandoffEntry` per downstream prompt.** For each step you're handing off, decide: a title, the paste-ready prompt text (self-contained — the downstream session has no memory of this one), and its **tier/model/effort** classification via `${CLAUDE_PLUGIN_ROOT}/scripts/classify_work_type.py`'s `classify_work_type()` (or a direct table lookup against `routing_table.py` if the work-type is already known) — never guess a model name freehand.

4. **Build the pack.** Call the backing script:

   ```bash
   python3 -c "
   import sys, json
   sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/scripts')
   from handoff_pack import HandoffEntry, build_handoff_pack
   from pathlib import Path
   entries = [HandoffEntry(**e) for e in json.load(open('/tmp/handoff_entries.json'))]
   outputs = json.load(open('/tmp/handoff_outputs.json'))
   manifest = build_handoff_pack(entries, outputs, Path('<dest-dir>'))
   print(json.dumps(manifest, indent=2))
   "
   ```

   (Write the entries/outputs to a temp JSON file first, or call `build_handoff_pack` directly from a short inline script — either way, the write path is the one deterministic function, never hand-authored file-by-file.) This writes `<dest-dir>/prompts.json` (the structured manifest — every prompt's label is a `{tier, model_id, effort}` dict, not prose) and `<dest-dir>/PROMPTS.md` (the paste-ready human rendering, generated from the same data).

   A snapshotted Markdown note whose frontmatter carries a `kind:` or `type:` lands as `kind: handoff-artifact`, and `prompts.json`'s `snapshot_kinds` records what it was. The copy is not the note: a task's `tracker.md` snapshotted with its `kind: tracker` is a second tracker outside a tracker's place, which agentm's tracker-schema gate fails. Snapshot the note anyway — only the copy's kind changes, never its body.

5. **Offer each prompt as a background-task session (graceful-skip).** The pack's whole cost to the operator is opening a session and pasting; a started session or a chip removes both. Pick the tool the host exposes, and call it **once per entry in `manifest["prompts"]`, in the order they appear**:

   - **`mcp__ccd_session__start_session`** (interactive desktop sessions). Call it with `initiation: "own_initiative"`, so each downstream step becomes a card the operator starts with one click. Pass the entry's `title`, `prompt`, a `background` of at least 80 characters (what this session already did, and what the new one will finish), and the entry's `model` and `effort`, so a cheaper step runs at its routed tier instead of inheriting this session's. The tool can lower the model or effort but never raise either above this session's: a higher value is ignored. Write the entry's label into the prompt as a plain line for those entries too, and name them in step 6. Add `cwd` only when the entry's work belongs to a different repo than this session's.
   - **`mcp__ccd_session__spawn_task`** (scheduled-task sessions, which still expose it). A chip has `title`, `prompt`, a one- or two-sentence `tldr` and an optional `cwd`, but no `model` or `effort`: write the label into the prompt as a plain line (`Run this at tier <tier> · model <model_id> · effort <effort>.`, filled from the entry) and tell the operator in step 6 which chips need the model switched after opening.
   - **Neither tool** (terminal Claude Code, Antigravity): **skip this step silently**. `PROMPTS.md` is the unchanged fallback, and step 6 still reports every prompt.

   Build each call from the manifest entry, never from a re-derivation:

   - **`title`** — the entry's `title`, trimmed to an imperative phrase under 60 chars.
   - **`prompt`** — the entry's `prompt_text`, prefixed with `handoff_pack.HANDOFF_MARKER` on its own first line. The marker matters as much here as in `PROMPTS.md`: the prompt lands as the first *user* turn of the new session, so without it agentm's reflect miner mines agent-authored text as the operator's own words. Import the constant; never retype it.

   The structured label in `prompts.json` stays the machine-readable source.

   Record each returned task or proposal id: step 6 reports it, and it is what `dismiss_task` needs if a card is superseded before the operator clicks it.

6. **Report.** Print the destination path, the list of snapshotted files, and each prompt's title + label. When sessions or chips were offered, say so, and name the ones the operator has to switch on open: a `spawn_task` chip whose label differs from this session's model or effort, and a `start_session` card whose label is above it. Tell the operator: *"Handoff pack written to `<dest-dir>`. Click a chip to start that step, or paste from `PROMPTS.md` into a fresh session at the stated model."* When chips were skipped, drop the first clause and say why (the host has no chip surface).

## Recoverability gate

Writing a new handoff directory is **recoverable** (it's a fresh directory of copies, not an edit to existing state) — announce the destination path and proceed, no confirmation needed. If `<dest-dir>` already contains a `prompts.json` from a prior pack, warn before overwriting (an accidental double-invocation clobbering a still-in-use pack is the one recoverable-but-worth-flagging case here).

Spawning a chip is **recoverable** too, and weaker than a write: a chip starts nothing on its own — it waits for the operator's click, and `dismiss_task` withdraws one that goes stale. Announce the count and proceed. Do **not** silently spawn chips for a pack the operator did not ask you to build.
