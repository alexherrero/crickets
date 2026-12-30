#!/usr/bin/env bash
# check-all.sh — run the full local gate battery (the deterministic checks CI runs).
# Prints a PASS/FAIL table and exits non-zero if any gate fails. No host CLIs needed.
#
#   bash scripts/check-all.sh
#
# Mirrors CI's deterministic gates: lint_src · capability-naming ·
# no-dangling-name · no-duplicate-diagnosis (the "no two diagnosis engines"
# regression net — dependabot-fixer/bugfix.md must delegate to diagnose.py,
# never re-grow their own inline category+confidence judgment) · unit tests ·
# vault-content tests (test_voice_kernel, run un-isolated against the real
# vault; skips itself when none resolves, so it is a no-op in CI) ·
# generate drift ·
# old-loop-names (no file uses the two loop commands' old names, outside the
# changelog, past design entries, version notes and the two pointers) ·
# dist-references (every emitted plugin's relative links + ${CLAUDE_PLUGIN_ROOT}
# paths resolve inside the emitted tree; grandfathers known pre-existing gaps) ·
# agy plugin shape (the Antigravity plugins have the shape `agy` loads: skills
# not commands, rules with a trigger, list-style agent tools, well-formed
# hooks.json — the checkable half of `agy plugin validate`) ·
# version bump · release version bump (a plugin whose dist/ changed since the
# last vX.Y.Z tag has a higher version than it had there) · check-wiki --strict
# (a user-facing sidebar links nothing in the
# two folders the publish step leaves out) · check-insider-words --strict
# (blocking: no internal vocabulary on the README or user-facing wiki pages,
# its count shown in the table) · check-slop --strict (CONS-3, flipped
# from report-only 2026-07-10 — blocks on warning-tier+; suggestion-tier
# never fails, by the gate's own design) · check-syntax · hook-parity ·
# check-no-pii · opinion-snapshot-parity + opinion-self-provider-drift
# (both report-only) + cross-repo-script-parity (blocking since task 109); all
# three graceful-skip when no agentm sibling to diff against · board sync
# (graceful-skips when no .harness/project.json or no gh) · tag-reachability
# (all tags must point to main-reachable commits; graceful-skip when no main
# branch exists).
# (Host plugin validation — `claude plugin validate` runs as a separate CI
# step in tests-linux.yml, installing @anthropic-ai/claude-code first; this
# script skips it since not every dev machine has that CLI. `agy plugin
# validate` has no CI-installable form — agy is not npm-distributed — so it
# stays dogfood-only, per wiki/reference/CI-Gates.md.)
#
# The "version bump" gate compares against origin/main by default and
# graceful-skips when that ref is unresolvable (see scripts/check-version-bump.py).
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 2

names=(); results=(); fail=0
log="$(mktemp)"
trap 'rm -f "$log"' EXIT

run() {
  local name="$1"; shift
  printf '── %s …\n' "$name"
  if "$@" >"$log" 2>&1; then
    names+=("$name"); results+=("PASS")
  else
    names+=("$name"); results+=("FAIL"); fail=1
    echo "── $name FAILED ──────────────────────────────"
    cat "$log"
    echo "──────────────────────────────────────────────"
  fi
}

# gate_count "<name>" <command...>  — a gate whose count belongs in the
# table. It passes or fails like `run`, and on a pass it shows the command's
# last line beside the result, so today's number is read at a glance instead
# of hiding in a log nobody opens. Same helper as agentm's check-all.sh.
gate_count() {
  local name="$1"; shift
  printf '── %s …\n' "$name"
  if "$@" >"$log" 2>&1; then
    names+=("$name"); results+=("PASS  $(tail -1 "$log")")
  else
    names+=("$name"); results+=("FAIL"); fail=1
    echo "── $name FAILED ──────────────────────────────"
    cat "$log"
    echo "──────────────────────────────────────────────"
  fi
}

run "lint_src"       python3 scripts/lint_src.py
run "capability naming" python3 scripts/check-capability-naming.py
run "no-dangling-name" python3 scripts/check-no-dangling-name.py
run "no-duplicate-diagnosis" python3 scripts/check-no-duplicate-diagnosis.py
run "no-harness-paths" python3 scripts/check-no-harness-paths.py
run "no-clone-path"  python3 scripts/check-no-clone-path.py
run "old-loop-names" python3 scripts/check-old-loop-names.py
run "conventions conformance" python3 scripts/check_conventions_conformance.py
# AGENTM_INSTALL_PREFIX + MEMORY_ROOT (+ its deprecated alias MEMORY_VAULT_PATH,
# which every reader falls back to): isolate the suite from this MACHINE's own
# ~/.claude/.agentm-config.json and vault, so a test that reaches agentm by
# discovery sees no configured vault rather than the operator's live one. Point
# the config lookup at a scratch path that never has a config file.
run "unit tests"     env AGENTM_INSTALL_PREFIX="$ROOT/.no-such-agentm-prefix" MEMORY_ROOT="" MEMORY_VAULT_PATH="" bash -c "cd scripts && python3 -m unittest discover -p 'test_*.py'"
# Vault-content tests, run WITHOUT the isolation above — they assert facts about
# the operator's real vault (the voice kernel, the demoted genre files), so the
# scratch prefix that protects the suite above makes them skip themselves into
# silence. They already skipUnless a vault resolves, so this is a no-op in CI
# and on any machine without one. Split out as its own step because it needs the
# opposite environment from every other test, not because it is a different kind
# of check. Four of these were failing against a healthy vault, unnoticed, for
# exactly as long as nothing ran them.
run "vault-content tests" python3 scripts/test_voice_kernel.py
run "generate drift" python3 scripts/generate.py check
# Plugins that ship code Claude Code runs itself. Skips without the claude CLI;
# CI passes --require-cli, so there it can't.
run "plugin code"    python3 scripts/check-plugin-code.py
run "dist-references" python3 scripts/check-dist-references.py
run "agy plugin shape" python3 scripts/check-agy-plugin-shape.py
run "version bump"   python3 scripts/check-version-bump.py
run "release version bump" python3 scripts/check-release-version-bump.py
# wiki/wiki.json marks designs/ and internals/ unpublished (the publish step
# reads the same file), so no user-facing sidebar may link into them.
run "check-wiki"     python3 src/wiki/scripts/check-wiki.py --strict
# Blocking since the maintainer pages moved to Internals. Reads the README and
# every wiki page outside the folders wiki/wiki.json keeps for maintainers,
# where the word lists are too. Its reading warnings are counted, never blocking.
gate_count "check-insider-words" python3 src/wiki/scripts/check-insider-words.py --strict --summary
# Home is the README's body with its links rewritten; --fix rebuilds it.
run "home-from-readme" python3 src/wiki/scripts/home-from-readme.py
run "check-slop"     python3 scripts/check-slop.py --strict wiki
run "voice-floor-parity" python3 scripts/check-voice-floor-parity.py --report
run "opinion-snapshot-parity" python3 scripts/check-opinion-snapshot-parity.py --report
run "opinion-self-provider-drift" python3 scripts/check-opinion-self-provider-drift.py --report
run "cross-repo-script-parity" python3 scripts/check-cross-repo-script-parity.py
run "check-syntax"   bash scripts/check-syntax.sh
run "hook-parity"    python3 scripts/check-hook-parity.py
run "check-no-pii"   bash scripts/check-no-pii.sh --all
run "board sync"     python3 src/github-projects/scripts/check_project_sync.py
# Different axis from "board sync" above: that one diffs rendered issue BODIES,
# and `status` is in no template — so a Todo row whose issue closed months ago
# is zero drift there, by construction. This asserts status vs issue state.
run "status invariant" python3 src/github-projects/scripts/check_status_invariant.py
run "tag-reachability" python3 scripts/check_tag_reachability.py

echo
echo "════════════════ check-all ════════════════"
for i in "${!names[@]}"; do
  printf '  %-16s %s\n' "${names[$i]}" "${results[$i]}"
done
echo "════════════════════════════════════════════"
if [ "$fail" -ne 0 ]; then
  echo "check-all: FAIL — fix the gate(s) above."
  exit 1
fi
echo "check-all: PASS"
