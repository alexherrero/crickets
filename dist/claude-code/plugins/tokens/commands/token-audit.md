---
name: token-audit
description: Print a deterministic cost breakdown for a Claude Code session transcript — total cost, cache-read vs cache-write vs fresh-input split (% served from cache), 5h rolling window sums, floor breakdown, and per-message cost curve.
kind: command
supported_hosts: [claude-code]
version: 0.1.1
argument-hint: "[--session <session-id>] [--by-phase] [--routing [--routing-fixture <path>]]"
---

You are running `/token-audit` — a deterministic cost analyzer for Claude Code session transcripts. All numbers come from `message.usage` fields in the JSONL + a pinned pricing table. No LLM estimation.

**Arguments:** $ARGUMENTS

## What to do

1. **Resolve the session JSONL path.**

   - If `--session <id>` is given, look for the JSONL at `~/.claude/projects/<cwd-slug>/<id>.jsonl` where `<cwd-slug>` is the current working directory with every character but letters and digits → `-` (same convention Claude Code uses for project storage).
   - Otherwise, use this session's id: `${CLAUDE_SESSION_ID}`. Claude Code fills it in; on a host that leaves the placeholder as written, go to the next line.
   - If neither is present, scan `~/.claude/projects/<cwd-slug>/` for the most-recently modified `.jsonl` file and use it. Print a note: `Using most-recent session: <id>`.
   - If no JSONL is found, print: `No session transcript found. Pass --session <id> to specify one.` and stop.

2. **Run the analyzer.**

   Run it and print its output as-is; it is already the report. Pass `--by-phase` through to enable phase attribution.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/analyzer.py" <path> [--by-phase]
   ```

   The report has, in order: a headline (session, total cost, % served from cache), the cache split (prompt tokens by fresh input, cache write, cache read, and output), a per-message cost table, 5h window sums, the floor breakdown (messages with zero cache hits), and, with `--by-phase`, a cost split by phase. Do not retype or reformat it; a re-typed table adds cost and transcription risk.

3. **Optional: routing conformance (`--routing` only).**

   Model-used vs. work-type, cross-referenced against `routing_table.py` and counting no-announcement dispatches in older transcripts as violations.

   **NOTE:** the phase commands no longer print a fan-out announcement (crickets plan 104), so only older transcripts or a fixture carry one: extract records from those (role · agent count · model · tier source), or pass `--routing-fixture <path>` to a JSON file of `{role, agent_count, model_id, tier_source}` objects (`tier_source: null` and `model_id: null` together mean "no announcement at all" — the violation case). Call:

   ```bash
   python3 -c "
   import sys, json
   sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/scripts')
   from routing_conformance import DispatchRecord, conformance_report
   records = [DispatchRecord(**r) for r in json.load(open('<records-path>'))]
   print(json.dumps(conformance_report(records), indent=2))
   "
   ```

   Render:
   ```
   Routing conformance
     N dispatches  ·  M matched  ·  K mismatched  ·  V violation(s) (no announcement)
     <role>  expected <model>  got <model or "NONE ANNOUNCED">  <MATCH|MISMATCH|VIOLATION-NO-ANNOUNCEMENT>
     …
   ```

4. **Implementation note for the operator.**

   The analyzer logic lives in `${CLAUDE_PLUGIN_ROOT}/scripts/analyzer.py`; the pricing table in `${CLAUDE_PLUGIN_ROOT}/scripts/pricing.py`. Both are pure Python stdlib — no dependencies. Part C (status-line meter) reuses `pricing.py` directly.

   To update pricing: edit `src/tokens/scripts/pricing.py` and regen `dist/` with `python3 scripts/generate.py build`.

## Recoverability gate

Before any operation, check recoverability:
- **All operations here are read-only** (transcript JSONL is never written). Announce the resolved session path and proceed — no confirmation needed.
- If the JSONL path cannot be resolved, report clearly and stop (no crash, no silent empty output).
