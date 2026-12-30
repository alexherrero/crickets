# Gate-battery inventory

Objective house facts, cited by `conventions` rules — descriptive, edited by hand when `scripts/check-all.sh` changes. A unit test compares the gate names below with that file's, so a gate added there needs a row here.

The `bash scripts/check-all.sh` battery this repo's own [`ci-battery`](../rules/ci-battery.md) rule requires, as of this writing:

| Gate | What it checks |
|---|---|
| `lint_src` | `src/` tree structural validity — `group.yaml` fields, primitive frontmatter, kind/host expressibility |
| `capability naming` | declared `capabilities:` names follow the naming convention |
| `no-dangling-name` | no plugin/capability name is referenced but never declared |
| `no-duplicate-diagnosis` | `dependabot-fixer` and `/bugfix` call the shared `/diagnose` engine instead of growing their own |
| `no-clone-path` | no shipped file names a development clone of agentm or crickets |
| `old-loop-names` | no file uses the two loop commands' old names, outside the changelog, past design entries, version notes and the two pointer commands |
| `conventions conformance` | a plugin marking `<!-- consults-conventions-domain: X -->` in a command/skill declares `conventions` in `requires:`/`enhances:` |
| `unit tests` | the full `scripts/test_*.py` suite via `unittest discover` |
| `vault-content tests` | facts about the operator's own vault, such as the voice section; skips itself where no vault resolves |
| `generate drift` | `dist/` matches what `scripts/generate.py build` would produce from `src/` |
| `plugin code` | each plugin with code Claude Code runs itself validates and passes its own tests |
| `dist-references` | every emitted cross-file reference resolves inside its own plugin tree |
| `agy plugin shape` | the Antigravity plugins have the shape `agy` loads |
| `version bump` | a plugin whose `src/<slug>/**` changed also bumped `group.yaml`'s `version:` |
| `release version bump` | a plugin whose `dist/` changed since the last release carries a higher version than it did there |
| `check-wiki` | wiki structural rules (mode declarations, headings, length ceilings, naming, link resolution) |
| `home-from-readme` | a wiki Home that is built from the README still matches it |
| `check-insider-words` | no project shorthand on the README or the user-facing wiki pages |
| `check-slop` | anti-slop prose sweep (banned LLM-tell phrases) |
| `voice-floor-parity` | the always-load voice floor stays a superset of the voice rule pack |
| `opinion-snapshot-parity` | the committed copies of agentm's opinions match agentm's own; skips without agentm |
| `opinion-self-provider-drift` | an agentm opinion that summarizes a crickets agent still agrees with it; skips without agentm |
| `cross-repo-script-parity` | `check-no-pii.sh` and `check-wiki.py` keep the same rules as agentm's copies; skips without agentm |
| `check-syntax` | every shell/PowerShell script under `src/` parses cleanly |
| `hook-parity` | every developer-safety hook's `.sh`/`.ps1` twins stay behaviorally paired |
| `no-harness-paths` | no tracked file names the retired vault harness directory, outside a `harness-deprecation:` marker or a shrinking exemption list |
| `check-no-pii` | no personal information (emails, personal paths, API keys, phone numbers) in the tracked tree |
| `board sync` | the vault's `board-items.json` and the GitHub Project board agree |
| `status invariant` | a board row's status agrees with whether its GitHub issue is open or closed |
| `tag-reachability` | every release tag points at a commit reachable from `main` |

CI additionally runs a heavier `smoke-install` + `gitleaks` pass on every push (not part of the local `check-all.sh` battery, since both are slower than a pre-commit run should be).

This table is descriptive, not authoritative — `scripts/check-all.sh` itself is the single source of truth (per the `ci-battery` rule's own framing); re-derive this table from that file's `run "<name>" …` lines if the two ever disagree.
