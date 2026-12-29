#!/usr/bin/env bash
# answer-check — holds an answer to the writing rules (see hook.md).
#
# Runs on Claude Code's Stop, and after a `council.py check`. All of it is in
# scripts/answer_check.py; this only finds that and never fails.
set -uo pipefail
# CRICKETS_HOOKS=off: an unattended model call runs none of crickets' hooks.
[[ "${CRICKETS_HOOKS:-}" == off ]] && exit 0

command -v python3 >/dev/null 2>&1 || exit 0
root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
[[ -f "$root/scripts/answer_check.py" ]] || exit 0
python3 "$root/scripts/answer_check.py" || true
exit 0
