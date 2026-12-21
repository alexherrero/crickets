<!-- mode: reference -->
# Maintainer troubleshooting

The failures you meet when you change crickets itself. A user's troubleshooting page is [Troubleshooting](Troubleshooting).

## ⚡ Quick Reference

| What you see | Start at |
|---|---|
| A host update broke a plugin | [A host update broke something](#a-host-update-broke-something) |
| CI is red | [CI is red](#ci-is-red) |
| The wiki published wrong | [The wiki published wrong](#the-wiki-published-wrong) |
| `--plugin-dir` loads nothing | [Local plugin loads nothing](#local-plugin-loads-nothing) |
| Antigravity gained or lost a surface | [Recording an Antigravity gap](#recording-an-antigravity-gap) |

## A host update broke something

A host release can change its plugin surface: paths, the manifest schema or hook events.

1. **Read the host's release notes** for plugin-surface changes.
2. **Reproduce cheaply.** Run `claude plugin validate dist/claude-code/plugins/<plugin>`, or load it with `--plugin-dir`. On Antigravity, run `agy plugin validate` against `dist/antigravity/plugins/<plugin>`.
3. **Fix it in the right place.** Host details live in the per-host emitters (`scripts/emit_claude.py`, `scripts/emit_antigravity.py`), so a surface change is usually one emitter fix. If the host dropped a capability, narrow the primitive's `supported_hosts:` instead.
4. **Regenerate, try it, and commit `src/` and `dist/` together** ([Modify a plugin](Modify-A-Plugin)). Record an Antigravity gap as below.

## CI is red

1. Open the failing run from the badge, pick the failing OS, and find the failing step. Steps are named after gates.
2. Reproduce locally with `bash scripts/check-all.sh`, which runs the same gates ([CI gates](CI-Gates)).
3. Quick answers per gate:
   - **generate drift:** you edited `src/`, or `dist/` by hand, without regenerating. Run `python3 scripts/generate.py build` and commit both.
   - **check-wiki:** each finding names the rule and the line. Fix the page, not the linter.
   - **check-no-pii or gitleaks:** scrub a real leak. Put a false positive in the allowlist, at match level or, for a line proven safe by its context such as a SHA-pinned `uses:`, at line level. Say why in the commit.
   - **Windows only:** usually encoding or path translation. The `validate` job pins `PYTHONUTF8=1`, and generated files are written as bytes; start from whichever the failing code assumes otherwise.

## The wiki published wrong

- **A page shows another page's content.** Almost always two pages whose names differ only by case. `check-wiki` rule g and the deploy job both guard it; read the failing run first.
- **The sidebar looks stale.** The wiki is mirrored again on every push that touches `wiki/**`, so the next green push fixes a bad publish.

## Local plugin loads nothing

With `--plugin-dir`, point at the generated plugin (`dist/claude-code/plugins/<plugin>`), never at `src/`. Regenerate after each edit.

## Recording an Antigravity gap

[Antigravity limitations](Antigravity-Limitations) lists each gap with what it affects, what to do and what would close it.

- **A new gap** gets a row in the table and a numbered section, at 🟡 worked around.
- **The evidence behind today's gaps:** gap 4 was checked by hand on 2026-07-06 (a task due in three minutes, with the app closed past that time, showed as `CANCELED` on reopening). For gap 5, `agy plugin validate` skipped nine agents on 2026-10-30.
- **A closed gap:** confirm crickets can use the new surface without a Python SDK environment, update the affected primitive and note it in the CHANGELOG. Then set the row to ✅ resolved with the date, and keep its section as a short history.
