#!/usr/bin/env bash
# cross-review.sh — adversarial review via a different model (Gemini, over
# the Antigravity CLI).
#
# The in-process adversarial-reviewer runs on the same model that wrote the
# code; same-model review is an echo chamber. This script shells out to
# `agy` (Antigravity's CLI) for a cross-model second opinion.
#
# V8 proving Lane G, 2026-07-13: retargeted from the standalone `gemini` CLI
# to `agy` -- Google discontinued Gemini CLI for individuals ("migrate to
# the Antigravity suite of products"), and `agy` is the replacement that
# still serves Gemini models. One real behavioral difference drove the
# adaptation below: `gemini -p` appended piped stdin to the prompt; `agy -p`
# does NOT (confirmed live -- piped stdin is silently ignored, verified with
# a probe that echoed a stdin-only token and got back "no extra input"). So
# the review material is now concatenated directly into the `-p` argument
# string instead of piped -- `agy`'s own stdin is closed (`< /dev/null`)
# rather than left connected, since a connected-but-unread pipe was observed
# to intermittently hang the CLI until `--print-timeout` fired.
#
# Usage:
#   cat review-material.txt | .harness/scripts/cross-review.sh
#
# The stdin "review material" is already-assembled text built by the caller
# (review_material.py, for /developer-workflow, /creative-workflow and the
# adversarial-reviewer-cross sub-agent), in three delimited sections: ARTIFACT,
# CONTRACT and RULES. The prompt names them. This is cross-review.sh's OWN
# stdin contract with its caller; only the internal agy invocation stopped
# using stdin.
#
# Before a Gemini review, whose_code.py beside this script says whether the
# repository in the folder this runs in may go to Google: run it from that
# folder, and give --range A..B when the material is a range of commits, so that
# those commits are the ones looked at. A no, or a check that can't run, is the
# marker and exit 1, and nothing is read or sent. Not on Antigravity, where the reviewer is Claude.
# CROSS_REVIEW_CHECKED=1 skips the check: council.py and council_review.py set
# it, having checked already.
#
# --pass direction|correctness|likeness|craft says what kind of review this is,
# and picks the reviewer's opening and check list (set_framing). Correctness is
# the default.
#
# Exit codes:
#   0 — review produced, output on stdout matches the contract
#   1 — no cross-model review this time — caller should fall back: the code may
#       not go to Google or that can't be told, agy is
#       not installed; agy failed, returned nothing, or ran out of its print
#       timeout; or the material is over MAX_MATERIAL_BYTES, or the whole
#       prompt over AGY_PROMPT_MAX_BYTES, so agy was never called
#   2 — no review material on stdin, or agy ran but violated the output
#       contract twice — caller decides
#   3 — a reviewer CLI is signed out. Stdout is one
#       "CROSS-REVIEW-NEEDS-LOGIN: ..." line naming the CLI and the command
#       that signs it back in. The caller stops and asks the operator to sign
#       in, then runs the review again; it does not fall back. Only the
#       operator can sign in, and a fallback hides that they need to: on
#       2026-11-26 an Antigravity /work run met agy's sign-in timing out and
#       the claude CLI saying "Not logged in", took the same-model fallback on
#       every pass, and the operator learnt of it only by reading the
#       transcript.
#
# On Antigravity the host model is Gemini, so the cross-model reviewer is
# Claude, tried in this order:
#   1. a Claude model through `agy` (Antigravity's own, small Claude quota);
#   2. when that gives no review (quota spent, timeout, failure, or no agy),
#      the local `claude` CLI in print mode, on the operator's Claude Code
#      quota, with every customization off (--safe-mode) and no tools;
#   3. the degrade marker: the caller runs a fresh same-family reviewer and
#      the done-report says so.
# The host is CROSS_REVIEW_HOST (antigravity or claude-code) when set, else
# Antigravity when ANTIGRAVITY_AGENT is set (Antigravity's agent exports it
# to the commands it runs) and CLAUDECODE is not; else Claude Code, where
# nothing changes: Gemini through agy, then the marker.
#
# The contract (what stdout must match): one block of form 1 or 2 for each
# defect, or form 3 alone when there is none
#   1. A failing test inside a fenced code block that starts with its path
#   2. A line starting with `DEFECT: path:line`
#   3. A block starting with `NO ISSUES FOUND`
# Prose-only responses are rejected. Markdown around a form (bold, a list
# marker, a heading) is not a violation: nothing downstream parses it, and a
# retry is a second full call with all the material (validate).
#
# After a review, stderr has one "cross-review: reviewed by <model> in <n>s"
# line, for the caller to put in its loop record.
#
# agy's print timeout does not fail the call. agy 1.2.2 writes "[agy] print
# timeout after <duration> with turn in progress; returning partial output"
# to stderr and exits 0 with what it had, usually nothing. Until 2026-09-13
# this script sent agy's stderr to /dev/null and had no marker on that
# branch: five runs of an agentm plan review left only "agy call failed
# (exit 0)" on stderr. agy's stderr is kept now, so the reason names the
# timeout, and a cut-off answer is never passed off as a finished review.
#
# Degradation is never silent: every non-zero exit goes through degrade(),
# which prints one "CROSS-REVIEW-DEGRADED: <reason>, using same-model
# reviewer" line on stdout, and nothing else there, in addition to the
# diagnostic on stderr. A missing/broken agy CLI used to leave only a stderr
# line + the exit code as evidence -- easy to miss in a transcript, and
# invisible to anything that only captures stdout. The marker text is a
# stable, grep-able contract of its own (see
# scripts/test_cross_review_degradation.py): callers should relay it verbatim
# rather than paraphrase it away (adversarial-reviewer-cross.md's Step 4
# does exactly that).

set -uo pipefail

# Model tiers. A tier is an ordered list of model families, one effort, one
# print timeout and one material ceiling; --tier <name> or CROSS_REVIEW_TIER
# picks it (the flag wins).
#   default -- Helium at High, then Neon: the reviewer for ordinary passes.
#   high    -- Neon at High: direction checks and correctness on large tasks,
#              where a slower, deeper read is worth the wait.
#   wording -- Helium at High, then Hydrogen: wording and voice only.
#
# The model's name is read from `agy models` just before the review
# (resolve_model): the first family on the list that agy serves at the tier's
# effort, newest version first. No full name is written here, because agy
# renames and retires models: a fixed "Gemini 3.1 Pro (High)" degraded every
# review from 2026-10-16, and agy 1.6.1 dropped the "4" from "Gemini 4 Neon
# (Medium)" on 2026-12-19. When agy serves no family on the tier's list, the
# review degrades and the marker says what agy does serve.
#
# CROSS_REVIEW_MODEL names a model instead (the display name `agy models`
# prints); it is passed to agy as given and the list is not read.
# CROSS_REVIEW_TIMEOUT_SECS / CROSS_REVIEW_MAX_BYTES override the tier's print
# timeout and material ceiling. `cross-review.sh --tiers` prints the table;
# agentm's daily model watch reads it, to say when a family here is gone.
#
# Review material over a tier's ceiling degrades before agy is called (exit 1).
#
# Measured 2026-12-22 on agy 1.6.1 (agentm task 235): 63 reviews of real diffs
# up to 160 KB, one call per point, print timeout raised to 900s. 36 held a bug
# that shows only when two files far apart are read together; the rest were as
# they shipped, which takes longest, because there is no planted bug to stop at.
#                            bug caught, 80 KB / 160 KB    slowest answer
#   Gemini Neon (Medium)       6 of 6 / 6 of 6              128s
#   Gemini Neon (High)         6 of 6 / 6 of 6              235s, and one at 701s
#   Gemini Helium (High)       6 of 6 / 6 of 6              98s (documents: 49s)
# 160 KB is the largest size shown to work, so it is every tier's ceiling. The
# timeouts are about twice the slowest usual answer; the 701s one would still be
# cut. A ceiling moves only on another measurement. Before this the ceilings
# were 80, 130 and 80 KB and the timeouts 180, 300 and 180 seconds.
#
# At 320 KB all three missed every bug, because they never saw it: agy cuts a
# prompt at about 191,600 bytes and tells only the model ("<truncated N
# bytes>"). The end goes first, and the end holds CONTRACT and RULES.
# AGY_PROMPT_MAX_BYTES is the guard: a prompt over it is never sent.
#
# Replayed 2026-12-22 (agentm task 235): ten past changes, 28 to 151 KB, holding
# 54 defects already on record, one call each, scored without the model's name.
#                            known caught   new real   not worth acting on   slowest
#   Gemini Helium (High)       15 of 54       8          48 of 72 findings     198s
#   Gemini Neon (Medium)       10 of 54       4           9 of 23 findings     287s
# So default prefers Helium. Neon (High) was not in the replay, so high stays on
# it until the two are compared.
#
# CROSS_REVIEW_MAX_BYTES overrides the ceiling; 0 turns the check off. Neither
# lifts AGY_PROMPT_MAX_BYTES.
TIER="${CROSS_REVIEW_TIER:-default}"
# How long `agy models` may take. It answers in about 3s; a signed-out agy
# waits 60s for a sign-in before it says so, and that must be heard.
MODELS_TIMEOUT_SECS=90
# The largest whole prompt agy is given, in bytes: under the size agy cuts at.
# Linux refuses a single argument of 131072 bytes or more, and the prompt is one.
AGY_PROMPT_MAX_BYTES=190000
case "${OSTYPE:-}" in linux*) AGY_PROMPT_MAX_BYTES=131000 ;; esac

# tier_defaults <tier> -- the tier table: sets FAMILIES (comma-separated, in
# order of preference), EFFORT, PRINT_TIMEOUT_SECS and MAX_MATERIAL_BYTES.
# Returns 1 on an unknown tier. A test that cannot wait out a real timeout or
# push a real ceiling's worth of bytes redefines this one function after
# sourcing the script; the override logic below stays real.
# test_prose_pass.py holds prose_pass.py's preference to the wording row.
tier_defaults() {
  case "$1" in
    default) FAMILIES="Gemini Helium,Gemini Neon"; EFFORT="High"; PRINT_TIMEOUT_SECS=300; MAX_MATERIAL_BYTES=160000 ;;
    high)    FAMILIES="Gemini Neon"; EFFORT="High";   PRINT_TIMEOUT_SECS=480; MAX_MATERIAL_BYTES=160000 ;;
    wording) FAMILIES="Gemini Helium,Gemini Hydrogen"; EFFORT="High"; PRINT_TIMEOUT_SECS=300; MAX_MATERIAL_BYTES=160000 ;;
    *) return 1 ;;
  esac
}

# tier_settings <tier> -- the tier's values, then the three overrides on top.
# MODEL is the caller's named model, or empty for resolve_model to fill.
# Returns 1 on an unknown tier. A malformed timeout or byte-count override is
# ignored with a note on stderr, not an error: it is a typo in the
# environment, not a reason to lose the review.
tier_settings() {
  tier_defaults "$1" || return 1
  MODEL="${CROSS_REVIEW_MODEL:-}"
  case "${CROSS_REVIEW_TIMEOUT_SECS:-}" in
    '') ;;
    *[!0-9]*) echo "cross-review: ignoring CROSS_REVIEW_TIMEOUT_SECS='${CROSS_REVIEW_TIMEOUT_SECS}', not a positive number of seconds" >&2 ;;
    # read it as a number before testing it: "00" is zero too
    *) if (( 10#$CROSS_REVIEW_TIMEOUT_SECS == 0 )); then
         echo "cross-review: ignoring CROSS_REVIEW_TIMEOUT_SECS='${CROSS_REVIEW_TIMEOUT_SECS}', not a positive number of seconds" >&2
       else
         PRINT_TIMEOUT_SECS=$((10#$CROSS_REVIEW_TIMEOUT_SECS))
       fi ;;
  esac
  case "${CROSS_REVIEW_MAX_BYTES:-}" in
    '') ;;
    *[!0-9]*) echo "cross-review: ignoring CROSS_REVIEW_MAX_BYTES='${CROSS_REVIEW_MAX_BYTES}', not a byte count" >&2 ;;
    *) MAX_MATERIAL_BYTES=$((10#$CROSS_REVIEW_MAX_BYTES)) ;;
  esac
  return 0
}
# detect_host -- sets HOST to antigravity or claude-code (see the header).
detect_host() {
  case "${CROSS_REVIEW_HOST:-}" in
    antigravity|claude-code) HOST="$CROSS_REVIEW_HOST"; return 0 ;;
    '') ;;
    *) echo "cross-review: ignoring CROSS_REVIEW_HOST='${CROSS_REVIEW_HOST}', not antigravity or claude-code" >&2 ;;
  esac
  if [[ -n "${ANTIGRAVITY_AGENT:-}" && -z "${CLAUDECODE:-}" ]]; then
    HOST=antigravity
  else
    HOST=claude-code
  fi
}

# claude_models <tier> -- on Antigravity, the Claude models for a tier:
# FAMILIES and EFFORT for agy, CLAUDE_MODEL and CLAUDE_EFFORT as the claude CLI
# takes them (without an effort it runs at its own default, medium). The
# tier keeps its print timeout and material ceiling. CROSS_REVIEW_MODEL and
# CROSS_REVIEW_CLAUDE_MODEL override them.
claude_models() {
  case "$1" in
    high) FAMILIES="Claude Opus";   EFFORT="High";   CLAUDE_MODEL=opus;   CLAUDE_EFFORT=high ;;
    *)    FAMILIES="Claude Sonnet"; EFFORT="Medium"; CLAUDE_MODEL=sonnet; CLAUDE_EFFORT=medium ;;
  esac
  [[ -n "${CROSS_REVIEW_CLAUDE_MODEL:-}" ]] && CLAUDE_MODEL="$CROSS_REVIEW_CLAUDE_MODEL"
  return 0
}

# print_tiers -- the tier table for another program: one
# "<tier><TAB><families, comma-separated><TAB><effort>" line per tier, then
# the same for the Claude reviewers an Antigravity session gets.
print_tiers() {
  local t
  for t in default high wording; do
    tier_defaults "$t"
    printf '%s\t%s\t%s\n' "$t" "$FAMILIES" "$EFFORT"
  done
  for t in default high wording; do
    claude_models "$t"
    printf 'antigravity %s\t%s\t%s\n' "$t" "$FAMILIES" "$EFFORT"
  done
}

detect_host
tier_settings default

# What every reviewer is told, whatever the pass: the sections it is given and
# the three forms an answer can take. `read -r -d ''` rather than `$(cat <<EOF)`,
# which gets confused by the backticks in the text.
IFS='' read -r -d '' ANSWER_FORMS <<'FORMS_EOF' || true
The review material has three sections:
- ARTIFACT: the thing under review.
- CONTRACT: what it was meant to do.
- RULES: the rules it has to follow, each with its source.

Report every defect you can support, not only the worst one: one FORM 1 or FORM 2 block for each, the most serious first, with a blank line between blocks. Leave out a defect you cannot tie to a line and a case that fails. When there is none, answer with FORM 3 alone. The blocks are your entire response: no prose preamble, no prose afterword.

FORM 1 — failing test (preferred when the ARTIFACT is code):
Start with a triple-backtick fenced code block whose first line is a comment (// or #) giving the test file's path. Put executable test code that fails against the current implementation inside the fence.

FORM 2 — specific defect reference:
DEFECT: <path/file>:<line>
Spec says: <quote or paraphrase from CONTRACT or RULES>
Actual: <what the ARTIFACT does or says>
Minimal reproducer: <input> → <actual> ≠ <expected>

FORM 3 — explicit no-issues finding, never beside another form (use ONLY if you genuinely found nothing after checking everything on the list below):
NO ISSUES FOUND
Reviewed: <file list>
Categories checked: <the list below, each by name>

Prose-only critiques like "consider adding error handling" or "this could be cleaner" are NOT acceptable output. If you cannot produce one of the three forms, produce NO ISSUES FOUND — but only if you honestly checked the whole list.
FORMS_EOF

# set_framing <pass> -- sets framing, the reviewer's instructions for one kind
# of pass: its opening, ANSWER_FORMS, then what to check. Until 2026-12-22 every
# pass got the correctness text, so a plan was reviewed as code that "likely
# contains bugs". Returns 1 on an unknown pass.
set_framing() {
  local opening checks
  case "$1" in
    correctness)
      IFS='' read -r -d '' opening <<'TEXT_EOF' || true
You are an adversarial code reviewer. The ARTIFACT likely contains bugs — your job is to find them. A review that returns "looks good" is either correct (rare) or a failure of rigor (common). Default to skepticism.
TEXT_EOF
      IFS='' read -r -d '' checks <<'TEXT_EOF' || true
- Spec adherence: what the CONTRACT says must hold, and what its verification would show
- Edge cases not covered by existing tests (empty input, boundary values, concurrent access, error paths)
- Missing tests: a behaviour change with no test that would catch its regression
- Unproven tests: a claimed behaviour with no test that fails if the claim is false; a bug-fix regression test never shown to fail on the pre-fix code in the real failure's shape; assertions too generic to name the behaviour
- API design — public interfaces, naming, error types
- Security concerns not caught by lints
- Dead code or half-finished branches
- Regressions in code unchanged by the diff
TEXT_EOF
      ;;
    direction)
      IFS='' read -r -d '' opening <<'TEXT_EOF' || true
You are checking an approach before anything is built. The ARTIFACT is a short plan, not code. Your job is to find where carrying it out as written would fail the CONTRACT or break a RULE. It is short on purpose: a detail it leaves out is a defect only when leaving it out would lead to the wrong result. Default to skepticism.
TEXT_EOF
      IFS='' read -r -d '' checks <<'TEXT_EOF' || true
- Reach: a Done-when line of the CONTRACT that this approach would not meet
- Mechanism: a step that would not do what the approach says it does
- Place: the wrong files, or a file that has to change and is not named
- Rules: a RULE the approach would break
- Order: a step that needs something a later step makes
- Excess: work the CONTRACT does not ask for, or puts under Not doing
TEXT_EOF
      ;;
    likeness)
      IFS='' read -r -d '' opening <<'TEXT_EOF' || true
You are checking made work against the reference it has to match. The likeness list is in the RULES or the CONTRACT. Go through it line by line and find where the ARTIFACT does not match. You read text and measurements only: you cannot see a picture or hear a sound, so do not guess at one. Default to skepticism.
TEXT_EOF
      IFS='' read -r -d '' checks <<'TEXT_EOF' || true
- Each line of the likeness list that the text or the measurements can settle: does it hold?
- Anything measurable that differs from the reference and that the CONTRACT does not accept
- The lines you could not check from text: name them after "Categories checked"
TEXT_EOF
      ;;
    craft)
      IFS='' read -r -d '' opening <<'TEXT_EOF' || true
You are checking the technical quality of made work: an asset with its measurements, an interface or a piece of prose. Whether it resembles the reference is another reviewer's job. Your job is to find what is badly made. You read text and measurements only: you cannot see a picture or hear a sound, so do not guess at one. Default to skepticism.
TEXT_EOF
      IFS='' read -r -d '' checks <<'TEXT_EOF' || true
- Measurements out of the CONTRACT's limits: size, colours, frames, length, loudness, clipping, loop ends
- Consistency: names, frames, headings or parts that do not follow the pattern the others set
- Structure, for an interface or prose: order, missing parts, a part that contradicts another
- Rules: a RULE the work breaks
- Leftovers: placeholders, unused parts, half-finished pieces
TEXT_EOF
      ;;
    *) return 1 ;;
  esac
  framing="${opening}"$'\n'"${ANSWER_FORMS}"$'\n'"What to check:"$'\n'"${checks}"
}

PASS=correctness
set_framing "$PASS"

# validate <answer> -- the contract check: true when one of the three forms is in
# the answer's first 30 lines. When it is not, reject_reason says why, for the
# retry. Outside a code fence, Markdown decoration is taken off a line before it
# is read. The contract itself is not loosened: a DEFECT needs its path:line, and
# a fenced test needs a path in the comment that opens it, so a heading over a
# bare fence is not a test.
validate() {
  reject_reason=$(printf '%s\n' "$1" | awk '
    NR > 30 { next }
    { sub(/\r$/, "") }
    !/[^ \t]/ { next }
    /^[ \t>]*(([-*+]|[0-9]+[.)])[ \t]+)?(```|~~~)/ { fence = !fence; first = fence; next }
    fence && first && !/^[ \t]*#!/ {
      first = 0
      if ($0 ~ /^[ \t]*(\/\/|#|--|\/\*|<!--)[ \t]*(([Ff]ile|[Pp]ath|[Tt]est)[ \t]*:[ \t]*)?`?[][A-Za-z0-9_@.+$()\/\\-]*([\/\\][][A-Za-z0-9_.()-]+|\.[A-Za-z][A-Za-z0-9]*)([ \t:`]|$)/) good = 1
      else bare = 1
    }
    {
      line = $0
      if (!fence)
        for (i = 0; i < 2; i++) {
          sub(/^[ \t>]+/, "", line)
          sub(/^#+[ \t]+/, "", line)
          sub(/^([-*+]|[0-9]+[.)])[ \t]+/, "", line)
          gsub(/[*`]|__/, "", line)
        }
      sub(/^[ \t]+/, "", line)
      if (line ~ /^NO ISSUES FOUND/) good = 1
      if (line ~ /^DEFECT[ \t]*:/) {
        if (line ~ /^DEFECT[ \t]*:[ \t]*[^ \t]+:[0-9]+/) good = 1
        else lineless = 1
      }
    }
    END {
      if (good) exit
      if (lineless) print "its DEFECT line does not give the place as path/file:line"
      else if (bare) print "its code block does not start with a comment that gives the path of the test file"
      else print "none of the three forms starts a line in its first 30 lines"
    }')
  [[ -z "$reject_reason" ]]
}

# The first line of every prompt agy gets. `agy -p` is a full agent: it has
# run_command, read_file, search and the rest, and print mode asks no
# permission. Given material that names file paths, it went and investigated
# them instead of answering. Measured 2026-12-01 on agy 1.5.21, Gemini 4 Neon
# (High): a 12.8 KB direction review ran 66 agent steps (git log, git show,
# grep in the caller's worktree, reads of live files) and hit the 300s print
# timeout without writing a word. The same material with this line, run from
# an empty folder, answered in one step in 89s.
NO_TOOLS_LINE="Answer from the review material below alone. Do not run commands, read files, search, or call any tool: everything you need is in this prompt. Reply once, in the required format."

# limits_line -- the second line of every prompt: what the reviewer cannot
# see, and how long it has. Before 2026-12-11 the model was told only not to
# use tools, and was left to find out that the repo was out of reach (an empty
# folder and a deny-all hook) and that a hidden print timeout would throw away
# a late answer. It gets the facts now, so it can say what it could not check
# instead of guessing at code it was not shown. Read-only repo access was
# weighed and not built: agy has no read-only tool mode (--mode plan and
# --sandbox are not a promise of one), and a reviewer that wanders the repo is
# what the 2026-12-01 measurement above caught burning its whole timeout.
# The byte ceiling is there because a change over it reaches the reviewer in
# parts, split by hand, and a part used to look like the whole change.
limits_line() {
  local size=""
  (( MAX_MATERIAL_BYTES > 0 )) && size=" One call takes at most ${MAX_MATERIAL_BYTES} bytes of material, so a larger change comes in parts. When the material is marked \"part N of M\", the other parts exist and are reviewed separately: do not report what may be in them as missing."
  printf '%s' "You have no access to the repository: only the review material below. You have ${PRINT_TIMEOUT_SECS} seconds; an answer not finished by then is discarded.${size} If a finding needs code that is not shown, name what you could not check; do not guess at it."
}

# make_agy_workdir -- prints the path of a fresh, empty folder for one agy
# call, holding only the hook that denies every tool. The line above asks
# the model not to use tools; this hook is what stops it if it tries. agy
# loads hooks from .agents/hooks.json in the folder it runs in, and a
# PreToolUse answer of "deny" hard-blocks the call ("tool call denied by
# pre-tool hook", confirmed live on agy 1.5.21 for run_command and
# read_file). The hook drains its JSON input, which carries the whole prompt,
# before it answers. Running in this folder, rather than the caller's, also
# keeps the caller's AGENTS.md and GEMINI.md out of the reviewer's context.
make_agy_workdir() {
  local dir
  dir=$(mktemp -d "${TMPDIR:-/tmp}/cross-review-agy.XXXXXX") || return 1
  mkdir "$dir/.agents" || { rm -rf "$dir"; return 1; }
  printf '%s\n' '{"decision":"deny","reason":"cross-review: answer from the review material alone; tools are off for this call"}' \
    > "$dir/.agents/deny.json"
  # The hook runs with .agents/ as its working folder: sh -c on macOS and
  # Linux, cmd /c on Windows.
  local command='cat > /dev/null; cat deny.json'
  case "${OSTYPE:-}" in msys*|cygwin*|win32*) command='more > nul & type deny.json' ;; esac
  printf '{"cross-review-no-tools":{"PreToolUse":[{"matcher":"*","hooks":[{"type":"command","command":"%s","timeout":10}]}]}}\n' \
    "$command" > "$dir/.agents/hooks.json" || { rm -rf "$dir"; return 1; }
  printf '%s\n' "$dir"
}

# agy_prompt <framing> -- the whole prompt for one agy call.
agy_prompt() {
  # Concatenate the framing + the review material into ONE prompt string
  # passed via -p -- agy does not append piped stdin to the prompt (unlike
  # gemini -p), confirmed live; see the header comment. agy's own stdin is
  # explicitly closed (a connected-but-unread pipe was observed to
  # intermittently hang until --print-timeout fired).
  printf '%s\n%s\n\n%s\n\n=== REVIEW MATERIAL ===\n%s' "$NO_TOOLS_LINE" "$(limits_line)" "$1" "$material"
}

# call_agy <framing> -- one agy call from the empty folder in $agy_workdir.
call_agy() {
  local full_prompt
  full_prompt=$(agy_prompt "$1")
  # AGENTM_AGY_RECALL=off: agentm's agy plugin (when installed) otherwise runs its
  # recall hooks for this call, putting the operator's memory vault in front of
  # the reviewer. A review is meant to judge the material cold, and the recall
  # would also spend plan quota on every call. Harmless when the plugin is absent.
  # CRICKETS_HOOKS=off: every crickets hook skips this call (agy has no flag
  # that turns hooks off), so a review of a diff fires no session-cost
  # or harness-context hook of its own.
  ( cd "$agy_workdir" || exit 1
    CRICKETS_HOOKS=off AGENTM_AGY_RECALL=off agy -p "$full_prompt" --model "$MODEL" --print-timeout "${PRINT_TIMEOUT_SECS}s" \
      < /dev/null 2>"$agy_stderr" )
}

# What a signed-out CLI says. agy 1.5, in print mode with no session: it
# starts a browser sign-in, prints "Waiting for authentication (timeout
# 60s)...", and after 60s "Error: authentication timed out." and "error:
# authentication failed or timed out", then exits 1 with nothing on stdout
# (seen 2026-11-26 and 2026-12-08). The claude CLI: "Not logged in · Please
# run /login", or "Failed to authenticate: OAuth session expired and could
# not be refreshed", or "Invalid API key" -- the same phrases agentm's
# claude_login.py reads, whole phrases only. Both are read only from a call
# that gave no review, so an answer that quotes them cannot trip them.
AGY_SIGNED_OUT='waiting for authentication|authentication timed out|authentication failed or timed out'
CLAUDE_SIGNED_OUT='failed to authenticate|oauth (session|token)[^.]*(expired|revoked|invalid)|not logged in|invalid api key|please run /login'
AGY_SIGN_IN="run \`agy\` in a terminal and finish the sign-in it opens"
CLAUDE_SIGN_IN="run \`claude\` in a terminal, then /login"

# claude_signed_out -- true when `claude auth status` says loggedIn is false.
# No model call. A CLI that is missing or prints no such field is not called
# signed out: that is for the review call itself to find.
claude_signed_out() {
  command -v claude >/dev/null 2>&1 || return 1
  claude auth status 2>/dev/null </dev/null | grep -qE '"loggedIn"[[:space:]]*:[[:space:]]*false'
}

# needs_login <who> <how> [<stderr line>...] -- the way this script stops for
# a sign-in. One "CROSS-REVIEW-NEEDS-LOGIN: <who> signed out: <how>, then
# run the review again" line on stdout, the rest on stderr, exit 3.
needs_login() {
  local who="$1" how="$2"
  shift 2
  echo "CROSS-REVIEW-NEEDS-LOGIN: ${who} signed out: ${how}, then run the review again"
  (( $# )) && printf '%s\n' "$@" >&2
  if [[ "$HOST" == antigravity ]]; then
    echo "cross-review: hint: if this ran inside Antigravity's terminal sandbox (which blocks network and Keychain), rerun standalone with BypassSandbox: true" >&2
  fi
  exit 3
}

# pick_model <families> <effort> -- reads `agy models` rows ("<id><TAB><name>")
# on stdin and prints the name to ask for: the first family with a model at
# <effort>, its newest version. A version is a word of digits and dots, so
# "Gemini 4 Neon (High)" and "Gemini Neon (High)" are both Neon; a name with no
# version is the newest (agy drops the number from its current models). Prints
# nothing when no family matches. agentm's lesson_compile.py reads the list the
# same way.
pick_model() {
  awk -F '\t' -v families="$1" -v effort="$2" '
    function newer(a, b,    x, y, n, m, i) {
      if (a == "" || b == "") return (a == "" && b != "")
      n = split(a, x, "."); m = split(b, y, ".")
      for (i = 1; i <= n || i <= m; i++)
        if (x[i] + 0 != y[i] + 0) return (x[i] + 0 > y[i] + 0)
      return 0
    }
    BEGIN { count = split(families, family, ",") }
    NF >= 2 {
      sub(/\r$/, "", $2)
      words = split($2, word, " "); key = version = ""
      for (i = 1; i <= words; i++)
        if (word[i] ~ /^[0-9][0-9.]*$/) version = word[i]
        else key = key (key == "" ? "" : " ") word[i]
      for (f = 1; f <= count; f++)
        if (key == family[f] " (" effort ")" && (!(f in name) || newer(version, best[f]))) {
          name[f] = $2; best[f] = version
        }
    }
    END { for (f = 1; f <= count; f++) if (f in name) { print name[f]; exit } }'
}

# resolve_model -- fills MODEL from `agy models` when the caller named none.
# Returns only with a model agy says it serves. A list that will not read, or
# holds no family the tier wants, degrades with exit 1: there is no fixed name
# to fall back on, because a name agy does not serve fails every call.
resolve_model() {
  [[ -n "$MODEL" ]] && return 0
  local list_file="${agy_stderr}.models" list rc said served other="" or=" (${EFFORT}) or "
  local wanted="${FAMILIES//,/$or} (${EFFORT})"
  cmd_timeout_flag="${agy_stderr}.timedout"
  run_with_timeout "$MODELS_TIMEOUT_SECS" /dev/null "$list_file" \
    env CRICKETS_HOOKS=off AGENTM_AGY_RECALL=off agy models 2>"$agy_stderr"
  rc=$?
  list=$(grep "$(printf '\t')" "$list_file")
  rm -f "$list_file" "$cmd_timeout_flag"
  # agy draws its progress on stderr, over and over on one line.
  said=$(tr '\r' '\n' < "$agy_stderr" | grep -v 'Fetching available models' | tail -n 5)
  if [[ -n "$cmd_timed_out" || -z "$list" ]] || (( rc != 0 )); then
    if grep -qiE "$AGY_SIGNED_OUT" "$agy_stderr"; then
      needs_login "agy is" "$AGY_SIGN_IN" \
        "cross-review: \`agy models\` is not signed in (exit $rc)" ${said:+"$said"}
    fi
    local why="failed (exit $rc)"
    (( rc == 0 )) && why="listed no models"
    [[ -n "$cmd_timed_out" ]] && why="did not answer in ${MODELS_TIMEOUT_SECS}s"
    degrade 1 "agy models ${why}, so ${wanted} could not be looked up (CROSS_REVIEW_MODEL names a model)" \
      "cross-review: \`agy models\` ${why}" ${said:+"$said"}
  fi
  MODEL=$(printf '%s\n' "$list" | pick_model "$FAMILIES" "$EFFORT")
  if [[ -z "$MODEL" ]]; then
    # Name the models of the reviewer's own kind: Claude's for an Antigravity
    # session, the rest for a Claude Code one.
    [[ "$FAMILIES" == Claude* ]] || other=-v
    served=$(printf '%s\n' "$list" | cut -f 2 | tr -d '\r' | grep $other '^Claude ' | paste -sd , - | sed 's/,/, /g')
    degrade 1 "agy serves no ${wanted} (CROSS_REVIEW_MODEL names another); it serves ${served:-none of that kind}" \
      "cross-review: no model in \`agy models\` fits the tier; agy not called"
  fi
  # A second choice is worth knowing about, so it is said.
  if [[ "$FAMILIES" == *,* && -z "$(printf '%s\n' "$list" | pick_model "${FAMILIES%%,*}" "$EFFORT")" ]]; then
    echo "cross-review: agy serves no ${FAMILIES%%,*} (${EFFORT}); using ${MODEL}" >&2
  fi
}

# check_whose_code [<range>] -- degrades unless whose_code.py, beside this
# script, says the code in this folder may go to Google. Python runs it with -I,
# so that nothing in the repository or in PYTHONPATH can stand in for a module.
check_whose_code() {
  local here py why
  here=$(dirname "${BASH_SOURCE[0]}")
  for py in python3 python; do
    "$py" -I -c '' >/dev/null 2>&1 && break
    py=""
  done
  [[ -n "$py" ]] \
    || degrade 1 "whose code this is couldn't be checked (no Python)" \
         "cross-review: no python3 or python to run whose_code.py with; agy not called"
  if ! why=$("$py" -I "$here/whose_code.py" "$@"); then
    why=${why//$'\r'/}  # Windows ends the line with one
    degrade 1 "${why:-whose code this is could not be checked}" \
      "cross-review: agy not called (whose_code.py, run in $(pwd))"
  fi
}

# degrade <exit-code> <reason> [<stderr line>...] -- the one way this script
# gives up on a cross-model review. The marker is the only line it prints on
# stdout; the remaining arguments go to stderr, one per line, verbatim.
degrade() {
  local code="$1" reason="$2"
  shift 2
  echo "CROSS-REVIEW-DEGRADED: ${reason}, using same-model reviewer"
  (( $# )) && printf '%s\n' "$@" >&2
  exit "$code"
}

# ask_agy <framing> <label> -- one agy call. Returns, with the answer in
# $output, only when agy exited 0 with output and did not report its print
# timeout; every other ending degrades with exit 1. <label> goes into the
# reason (" on retry").
ask_agy() {
  local label="$2" started rc elapsed when said timed_out="" rejected listing size
  # agy would cut a longer prompt without a word to this script, and the review
  # that came back would be of half the change.
  size=$(agy_prompt "$1" | LC_ALL=C wc -c)
  size=$((size))
  if (( size > AGY_PROMPT_MAX_BYTES )); then
    degrade 1 "the whole prompt${label} is ${size} bytes, over the ${AGY_PROMPT_MAX_BYTES} that reach agy's model uncut" \
      "cross-review: agy not called${label}; CROSS_REVIEW_MAX_BYTES does not lift this limit"
  fi
  # A fresh empty folder per call, the retry included: nothing the first call
  # left behind is in front of the second.
  agy_workdir=$(make_agy_workdir) \
    || degrade 1 "no empty folder for agy to run in" "cross-review: mktemp -d failed; agy not called"
  started=$SECONDS
  output=$(call_agy "$1")
  rc=$?
  rm -rf "$agy_workdir"
  elapsed=$((SECONDS - started))
  said=$(tail -n 5 "$agy_stderr")
  # agy 1.4.0, on a model it does not serve: "error: invalid model selection
  # (--model "X" --effort ""): model X is not recognized as a known model or
  # custom model in settings", then an "Available models:" list of about 13
  # lines, which pushes the error line out of $said.
  rejected=$(grep -m 1 -iE 'invalid model selection|not recognized as a known model' "$agy_stderr")
  # agy 1.2.2: "[agy] print timeout after ..."; agy 1.1.26: "Print mode:
  # timed out after ...". A looser "timed out" could be retry chatter under a
  # finished answer.
  grep -qiE 'print timeout|print mode: timed out' "$agy_stderr" && timed_out=1

  if [[ -n "$timed_out" ]]; then
    when="exit $rc after ${elapsed}s; its ${PRINT_TIMEOUT_SECS}s print timeout fired"
  elif (( elapsed >= PRINT_TIMEOUT_SECS )); then
    when="exit $rc after ${elapsed}s; its ${PRINT_TIMEOUT_SECS}s print timeout may have fired"
  else
    when="exit $rc after ${elapsed}s, before its ${PRINT_TIMEOUT_SECS}s print timeout"
  fi

  if { [[ -z "$output" ]] || (( rc != 0 )); } && grep -qiE "$AGY_SIGNED_OUT" "$agy_stderr"; then
    needs_login "agy is" "$AGY_SIGN_IN" \
      "cross-review: agy${label} is not signed in (exit $rc after ${elapsed}s)" ${said:+"$said"}
  fi
  if [[ -n "$rejected" ]] && { [[ -z "$output" ]] || (( rc != 0 )); }; then
    listing=$(sed -n '/^Available models:/,$p' "$agy_stderr")
    degrade 1 "agy does not serve model '${MODEL}' (see agy models; CROSS_REVIEW_MODEL names another)" \
      "cross-review: agy rejected --model '${MODEL}'${label} (exit $rc after ${elapsed}s)" \
      "$rejected" ${listing:+"$listing"}
  fi
  if [[ -z "$output" ]]; then
    degrade 1 "agy returned no output${label} (${when})" \
      "cross-review: agy call${label} ended without a review (${when})" ${said:+"$said"}
  fi
  if [[ -n "$timed_out" ]]; then
    # "returning partial output": the answer was cut off, even when its
    # first lines would pass validate().
    degrade 1 "agy returned partial output${label} (${when})" \
      "cross-review: agy's print timeout cut the answer off${label}; partial output follows" \
      ${said:+"$said"} "$output"
  fi
  if (( rc != 0 )); then
    degrade 1 "agy failed${label} (exit $rc after ${elapsed}s)" \
      "cross-review: agy call${label} failed (exit $rc after ${elapsed}s); its output follows" \
      ${said:+"$said"} "$output"
  fi
  reviewed_by="$MODEL"; review_secs=$elapsed
}

# run_with_timeout <secs> <input-file> <output-file> <cmd...> -- runs cmd with
# stdin from input-file and stdout to output-file, stopped (with its children)
# after <secs>, by KILL if TERM does not end it. The caller sets
# cmd_timeout_flag, a path; afterwards cmd_timed_out is 1 when <secs> ran out,
# else empty. The answer goes to a file, not a pipe: a child left running would hold a pipe, and the caller's wait,
# open past the timeout.
run_with_timeout() {
  local secs="$1" input="$2" out="$3" pid watcher rc
  shift 3
  cmd_timed_out=""
  rm -f "$cmd_timeout_flag"
  "$@" < "$input" > "$out" &
  pid=$!
  # Past <secs> the answer is late, whatever the process does next: the flag
  # comes first. TERM, then KILL after a short grace for one that traps TERM.
  # A sleep cut short means the command ended first and the watcher is being
  # stopped: no flag.
  ( sleep "$secs" || exit 0
    : > "$cmd_timeout_flag"
    command -v pkill >/dev/null 2>&1 && pkill -TERM -P "$pid" 2>/dev/null
    kill -TERM "$pid" 2>/dev/null
    sleep 2 || exit 0
    command -v pkill >/dev/null 2>&1 && pkill -KILL -P "$pid" 2>/dev/null
    kill -KILL "$pid" 2>/dev/null ) >/dev/null 2>&1 &
  watcher=$!
  wait "$pid"
  rc=$?
  command -v pkill >/dev/null 2>&1 && pkill -P "$watcher" 2>/dev/null
  kill "$watcher" 2>/dev/null
  wait "$watcher" 2>/dev/null
  [[ -e "$cmd_timeout_flag" ]] && cmd_timed_out=1
  return "$rc"
}

# ask_claude <framing> <label> -- one call to the claude CLI, cold: no CLAUDE.md,
# plugins, hooks or MCP servers (--safe-mode), no tools, no saved session.
# Returns, with the answer in $output, only when it exited 0 with output in
# time; every other ending degrades with exit 1.
ask_claude() {
  local label="$2" started=$SECONDS rc elapsed said prompt_file
  cmd_timeout_flag="${claude_stderr}.timedout"
  prompt_file="${claude_stderr}.prompt"
  printf '%s\n\n%s\n\n=== REVIEW MATERIAL ===\n%s' "$(limits_line)" "$1" "$material" > "$prompt_file"
  run_with_timeout "$PRINT_TIMEOUT_SECS" "$prompt_file" "${claude_stderr}.out" \
    claude -p --safe-mode --tools "" --no-session-persistence \
      --model "$CLAUDE_MODEL" --effort "$CLAUDE_EFFORT" 2>"$claude_stderr"
  rc=$?
  output=$(cat "${claude_stderr}.out" 2>/dev/null)
  rm -f "$prompt_file" "${claude_stderr}.out"
  elapsed=$((SECONDS - started))
  said=$(tail -n 5 "$claude_stderr")
  if [[ -n "$cmd_timed_out" ]]; then
    degrade 1 "the claude CLI ran out of its ${PRINT_TIMEOUT_SECS}s timeout${label} after ${agy_reason}" \
      "cross-review: claude -p --model ${CLAUDE_MODEL}${label} was stopped after ${elapsed}s" ${said:+"$said"}
  fi
  if { (( rc != 0 )) || [[ -z "$output" ]]; } \
     && printf '%s\n%s\n' "$(cat "$claude_stderr" 2>/dev/null)" "$output" | grep -qiE "$CLAUDE_SIGNED_OUT"; then
    needs_login "the claude CLI is" "$CLAUDE_SIGN_IN" \
      "cross-review: claude -p --model ${CLAUDE_MODEL}${label} is not signed in (exit $rc after ${elapsed}s)" \
      ${said:+"$said"} ${output:+"$output"}
  fi
  if (( rc != 0 )) || [[ -z "$output" ]]; then
    degrade 1 "the claude CLI gave no review${label} (exit $rc after ${elapsed}s) after ${agy_reason}" \
      "cross-review: claude -p --model ${CLAUDE_MODEL}${label} ended without a review" ${said:+"$said"} ${output:+"$output"}
  fi
  reviewed_by="claude CLI, ${CLAUDE_MODEL}"; review_secs=$elapsed
}

# review_with <ask-function> <name> -- one call, one retry, then the contract
# verdict. Prints the review and exits 0, or degrades. The retry is a new
# process that never saw the first answer, so it is shown the answer (its first
# 4000 characters) and told what was wrong with it.
review_with() {
  local ask="$1" name="$2" retry
  "$ask" "$framing" ""
  if ! validate "$output"; then
    echo "cross-review: asking again: the answer was rejected because ${reject_reason}" >&2
    retry="An earlier answer to this same request was rejected because ${reject_reason}. It is quoted between the lines below. Give each of its findings that holds again, one block each in one of the forms; if none does, review afresh. No prose preamble. No prose outside the forms."
    retry+=$'\n\n--- rejected answer ---\n'"${output:0:4000}"$'\n--- end of rejected answer ---'
    "$ask" "${framing}"$'\n\n'"${retry}" " on retry"
    validate "$output" \
      || degrade 2 "${name} response violated the output contract twice" \
           "cross-review: contract violated after retry: ${reject_reason}. Raw output follows on stderr." "$output"
  fi
  echo "cross-review: reviewed by ${reviewed_by} in ${review_secs}s" >&2
  printf '%s\n' "$output"
  exit 0
}

# review_agy -- the agy review, its CLI check and model choice included.
review_agy() {
  command -v agy >/dev/null 2>&1 \
    || degrade 1 "agy CLI unavailable" "cross-review: agy CLI not found — caller should fall back"
  resolve_model
  review_with ask_agy agy
}

main() {
  local range="" has_range=""
  # --tier <name> / --tier=<name> beats CROSS_REVIEW_TIER. An unknown tier or
  # argument exits 2 before agy is touched: the caller asked for something
  # this script does not do, which is not a reason to fall back to another
  # model.
  while (( $# )); do
    case "$1" in
      --tier)
        [[ $# -ge 2 ]] || { echo "cross-review: --tier needs a name (default, high or wording)" >&2; exit 2; }
        TIER="$2"; shift 2 ;;
      --tier=*) TIER="${1#--tier=}"; shift ;;
      --pass)
        [[ $# -ge 2 ]] || { echo "cross-review: --pass needs a name (direction, correctness, likeness or craft)" >&2; exit 2; }
        PASS="$2"; shift 2 ;;
      --pass=*) PASS="${1#--pass=}"; shift ;;
      --range)
        [[ $# -ge 2 ]] || { echo "cross-review: --range needs commits, A..B" >&2; exit 2; }
        range="$2"; has_range=1; shift 2 ;;
      --range=*) range="${1#--range=}"; has_range=1; shift ;;
      --tiers) print_tiers; exit 0 ;;
      *) echo "cross-review: unknown argument '$1' (usage: cross-review.sh [--tier default|high|wording] [--pass direction|correctness|likeness|craft] [--range A..B] < material, or cross-review.sh --tiers)" >&2; exit 2 ;;
    esac
  done
  tier_settings "$TIER" \
    || { echo "cross-review: unknown tier '${TIER}' (use default, high or wording)" >&2; exit 2; }
  set_framing "$PASS" \
    || { echo "cross-review: unknown pass '${PASS}' (use direction, correctness, likeness or craft)" >&2; exit 2; }
  [[ "$HOST" == antigravity ]] && claude_models "$TIER"

  [[ "$HOST" == antigravity || "${CROSS_REVIEW_CHECKED:-}" == 1 ]] || check_whose_code ${has_range:+"$range"}

  [[ "$HOST" == antigravity ]] || command -v agy >/dev/null 2>&1 \
    || degrade 1 "agy CLI unavailable" "cross-review: agy CLI not found — caller should fall back"

  material=$(cat)
  [[ -n "$material" ]] \
    || degrade 2 "no review material on stdin" "cross-review: no review material on stdin"

  local ceiling="$MAX_MATERIAL_BYTES" bytes
  bytes=$(printf '%s' "$material" | LC_ALL=C wc -c)
  bytes=$((bytes))
  if (( ceiling > 0 && bytes > ceiling )); then
    degrade 1 "review material is ${bytes} bytes, over the ${ceiling}-byte ceiling for one review" \
      "cross-review: agy not called; the largest size measured to work is this ceiling"
  fi

  agy_stderr=$(mktemp "${TMPDIR:-/tmp}/cross-review.XXXXXX") \
    || degrade 1 "no temp file for agy's stderr" "cross-review: mktemp failed"
  agy_workdir=""
  trap 'rm -f "$agy_stderr" "${agy_stderr}.models" "${agy_stderr}.timedout"; [[ -n "$agy_workdir" ]] && rm -rf "$agy_workdir"' EXIT

  if [[ "$HOST" != antigravity ]]; then
    review_agy
  fi

  # Antigravity: Claude through agy, then the claude CLI. A contract violation
  # (exit 2) is a verdict on the answer, not a missing reviewer: it stands.
  local first rc
  first=$(review_agy)
  rc=$?
  # agy signed out: stop rather than review through the claude CLI alone, so
  # the operator hears about it. Name the claude CLI too when it is signed out
  # as well, so one stop covers both sign-ins.
  if (( rc == 3 )) && claude_signed_out; then
    needs_login "agy and the claude CLI are" "${AGY_SIGN_IN}; ${CLAUDE_SIGN_IN}" \
      "cross-review: \`claude auth status\` says loggedIn: false"
  fi
  if (( rc != 1 )); then
    printf '%s\n' "$first"
    exit "$rc"
  fi
  agy_reason="${first#CROSS-REVIEW-DEGRADED: }"
  agy_reason="${agy_reason%, using same-model reviewer}"
  echo "cross-review: no Claude review through agy (${agy_reason}); trying the claude CLI" >&2
  command -v claude >/dev/null 2>&1 \
    || degrade 1 "the claude CLI is unavailable after ${agy_reason}" \
         "cross-review: claude CLI not found — caller should fall back"
  claude_stderr=$(mktemp "${TMPDIR:-/tmp}/cross-review-claude.XXXXXX") \
    || degrade 1 "no temp file for the claude CLI's stderr" "cross-review: mktemp failed"
  trap 'rm -f "$agy_stderr" "$claude_stderr" "${claude_stderr}.timedout" "${claude_stderr}.prompt" "${claude_stderr}.out"' EXIT
  review_with ask_claude "claude CLI"
}

# Sourcing this file (e.g. from a test harness that wants to call validate()
# directly) must not run the agy flow — only direct execution does.
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  main "$@"
fi
