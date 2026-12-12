#!/usr/bin/env bash
# push-guard — ask before a Bash `git push` that deletes, forces, mirrors or prunes.
#
# Fires on Claude Code's PreToolUse event (matcher Bash). Thin shim: it reads the
# event, exits at once when the text has no "push" (most Bash calls), and hands
# the rest to push_guard.py beside it, which prints an `ask` decision or nothing.
#
# Graceful-skip: never blocks a tool call when python3 or the helper is missing.
# See hook.md in this directory for full documentation.

set -uo pipefail
# CRICKETS_HOOKS=off: an unattended model call (`agy -p`) runs none of crickets' hooks.
[[ "${CRICKETS_HOOKS:-}" == off ]] && exit 0

HELPER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/push_guard.py"
[[ -f "$HELPER" ]] || exit 0

payload="$(cat)"
case "$payload" in
    *push*) ;;
    *) exit 0 ;;
esac

command -v python3 >/dev/null 2>&1 || exit 0
printf '%s' "$payload" | python3 "$HELPER"
exit 0
