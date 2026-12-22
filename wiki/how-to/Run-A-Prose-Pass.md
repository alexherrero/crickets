# How to run a cross-model prose pass

> [!NOTE]
> **Goal:** Simplify a finished design note (or any authored prose) with a second model, then verify nothing drifted before deploying the result.
> **Prereqs:** the `design` plugin installed ([Install crickets plugins](Install-Crickets-Plugins)); the `agy` CLI signed in; a vault with your voice notes, set with `python3 ~/.local/share/agentm/current/scripts/agentm_config.py --vault-path <path>`.

The pass is two steps: **Gemini simplifies, Claude verifies.** A simplification pass run by the model that wrote the prose is an echo chamber — it cannot see the sentences only the author can parse. The `prose-pass` skill sends the document to Gemini (via `agy`) for the readability edit, then your agent verifies every guarded fact held before anything overwrites the original. It is the prose sibling of code-review's `cross-review.sh`.

> [!NOTE]
> **Automatic for wiki pages, offered for design notes.** The wiki `documenter` agent runs this pass on every drafted page before its preview, and reports the fallback if `agy` degrades. `/design` runs it only when you ask; see [Author a design](Author-A-Design). Use this page to run the pass **by hand** on any other prose — a README, a design note, or anything you're simplifying standalone.

## Steps

1. **Settle the content first.** Run the pass on a document whose meaning is final — a design note whose log of changes is current, a page you've checked against the code. The pass improves readability; it never decides what the document says.

2. **Write the fact-guard list.** Three to eight lines, each a truth in this document that a simplifier could plausibly invert:

   ```text
   archived items are hidden from search, not deleted
   the nightly job only reports; it never merges anything
   the retry limit is three attempts, then it stops
   ```

   The list is required: the pass refuses to run without it.

3. **Ask for the pass.** In a session, ask for a prose pass on the file and give it your guard list, for example: `run a prose pass on docs/intro.md with these guards: …`. The `prose-pass` skill takes it from there.

   It sends `agy` one prompt: the rules, your guards, your voice notes from the vault and the document. It uses Gemini Helium at High, or Hydrogen when `agy` no longer serves Helium. Set `PROSE_PASS_MODEL` to use another model. The headings, tables and frontmatter must come back unchanged, and the text may not get longer. If either check fails it retries once, then gives up.

4. **Check the result.** Your agent compares the revision with the original and works through a checklist: every guard held, technical claims checked against the code, lines you wrote yourself restored word for word, and filler words removed. Read the diff it shows you.

5. **Apply it.** Only after the checklist passes does the revision replace the original.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `PROSE-PASS-DEGRADED: agy CLI unavailable` (exit 1) | `agy` is not installed | Install `agy`, or run the skill's Claude-only fallback pass |
| `PROSE-PASS-NEEDS-LOGIN: agy is signed out: ...` (exit 3) | `agy` has no session, so its sign-in timed out | Run `agy` in a terminal, finish the sign-in it opens, then run the pass again. There is no Claude-only fallback for this one |
| `PROSE-PASS-DEGRADED: agy serves no ...` (exit 1) | `agy` serves neither model the pass prefers. The line lists the ones it does serve | Set `PROSE_PASS_MODEL` to one of them, or update crickets |
| `PROSE-PASS-DEGRADED: agy call failed` (exit 1), and stderr says the model `is not recognized as a known model` | `agy` does not serve the model you named | Pick a name from `agy models`, or unset `PROSE_PASS_MODEL` |
| `PROSE-PASS-DEGRADED: vault unresolved` / `voice pack unresolved` (exit 1) | No vault path set, or no voice notes (`standards/user-preferences.md`) in the vault | Run `python3 ~/.local/share/agentm/current/scripts/agentm_config.py --vault-path <path>`, or add the voice notes to the vault |
| `a FACT-GUARD list is required` (exit 2) | No guards passed | Write the guard list (step 2); it is not optional |
| `structural contract violated twice` (exit 2) | The model kept rewriting structure, or kept returning a revision with more words than the original | Re-run; if it persists, pass sections separately or fall back to the Claude-only pass |
| Revision reads generic, voice gone | No voice note matched this kind of document | Add one under `standards/voice/` in the vault |

## See also

- [Author a design](Author-A-Design) — write the design note this pass can polish
- [Review an existing change](Use-Code-Review) — the code sibling of this pass
- [Code Review](Code-Review) — the second-model review this pass is modelled on
