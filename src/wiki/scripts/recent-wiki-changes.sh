#!/usr/bin/env bash
# recent-wiki-changes.sh — cross-repo "show me all my recent wiki changes" surface.
#
# Walks `repo_registry.list_repos()` (`repos.json` in agentm's engine state directory
# from V4 #30 plan 1); for each registered repo's `root_path`, walks the
# `wiki/` subtree for files modified within the last N days; emits a
# one-row-per-modified-page table sorted by mtime descending.
#
# Built as part of V4 #30 plan 2 task 6 (Wiki I/O codification +
# cross-repo views). Companion to the new `/recent-wiki-changes` slash
# command (task 7).
#
# Usage:
#   bash agentm/scripts/recent-wiki-changes.sh [OPTIONS]
#
# Options:
#   --repo <slug>       Filter to one repo only (default: all registered)
#   --days N            Override AGENTM_WIKI_RECENT_DAYS env (default: 7)
#   --limit N           Cap rows shown (default: 50)
#   --vault-path <path> Override $MEMORY_ROOT env
#   --help, -h          Print this help and exit
#
# Env:
#   MEMORY_ROOT               memory root (required unless --vault-path passed;
#                             MEMORY_VAULT_PATH is the deprecated alias, read
#                             when MEMORY_ROOT is unset)
#   AGENTM_WIKI_RECENT_DAYS   default recent-window in days (default: 7)
#   AGENTM_SCRIPTS_DIR        explicit override for locating agentm kernel scripts
#                             (agentm_config.py / repo_registry.py) when this
#                             script runs from its installed dist location, which
#                             ships neither file nor a lib/ fallback dir (mirrors
#                             wiki_watch_config.py's find_agentm_script resolver)
#
# Exit:
#   0  success (may emit 0 rows if no recent changes)
#   1  vault unavailable / registry empty / agentm kernel scripts unresolved
#      (graceful-skip with JSON skip marker)
#   2  argument error

set -euo pipefail

VAULT_PATH="${MEMORY_ROOT:-${MEMORY_VAULT_PATH:-}}"
REPO_FILTER=""
DAYS="${AGENTM_WIKI_RECENT_DAYS:-7}"
LIMIT=50

print_help() {
    sed -n '/^# recent-wiki-changes.sh/,/^[^#]/p' "$0" | sed 's|^# \?||' | sed '$d'
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Locate an agentm kernel script (mirrors wiki_watch_config.py's
# find_agentm_script — candidates, first hit wins):
#   1. $AGENTM_SCRIPTS_DIR/<name>          (explicit operator override)
#   2. <this-script-dir>/<name>            (co-located install, e.g. this repo's src/)
#   3. <this-script-dir>/../lib/install/python/<name>
#   4. agentm's scripts/<name>, as agentm_home.py finds it (task 107)
# Prints the resolved path and returns 0, or returns 1 with nothing printed —
# the dist-installed plugin ships none of these by default, so an unresolved
# script is an expected, graceful-skip case, not a crash.
_find_agentm_script() {
    local name="$1" candidate
    if [[ -n "${AGENTM_SCRIPTS_DIR:-}" ]]; then
        candidate="${AGENTM_SCRIPTS_DIR%/}/$name"
        [[ -f "$candidate" ]] && { printf '%s' "$candidate"; return 0; }
    fi
    candidate="$SCRIPT_DIR/$name"
    [[ -f "$candidate" ]] && { printf '%s' "$candidate"; return 0; }
    candidate="$SCRIPT_DIR/../lib/install/python/$name"
    [[ -f "$candidate" ]] && { printf '%s' "$candidate"; return 0; }
    candidate="$(python3 "$SCRIPT_DIR/agentm_home.py" find "scripts/$name")" \
        && [[ -f "$candidate" ]] && { printf '%s' "$candidate"; return 0; }
    return 1
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --repo)
            REPO_FILTER="${2:-}"
            [[ -z "$REPO_FILTER" ]] && { echo "--repo requires a value" >&2; exit 2; }
            shift 2
            ;;
        --days)
            DAYS="${2:-}"
            [[ -z "$DAYS" ]] && { echo "--days requires a value" >&2; exit 2; }
            if ! [[ "$DAYS" =~ ^[0-9]+$ ]]; then
                echo "--days must be a positive integer, got: $DAYS" >&2; exit 2
            fi
            shift 2
            ;;
        --limit)
            LIMIT="${2:-}"
            [[ -z "$LIMIT" ]] && { echo "--limit requires a value" >&2; exit 2; }
            if ! [[ "$LIMIT" =~ ^[0-9]+$ ]]; then
                echo "--limit must be a positive integer, got: $LIMIT" >&2; exit 2
            fi
            shift 2
            ;;
        --vault-path)
            VAULT_PATH="${2:-}"
            [[ -z "$VAULT_PATH" ]] && { echo "--vault-path requires a value" >&2; exit 2; }
            shift 2
            ;;
        --help|-h) print_help; exit 0 ;;
        *) echo "Unknown option: $1" >&2; echo "" >&2; print_help >&2; exit 2 ;;
    esac
done

# v4.5.1: resolution order: --vault-path CLI → $MEMORY_ROOT env, else its
# deprecated alias $MEMORY_VAULT_PATH (set as $VAULT_PATH default above) →
# vault_path in .agentm-config.json.
if [[ -z "$VAULT_PATH" ]]; then
    AGENTM_CONFIG_PY="$(_find_agentm_script agentm_config.py || true)"
    if [[ -n "$AGENTM_CONFIG_PY" ]]; then
        VAULT_PATH="$(python3 "$AGENTM_CONFIG_PY" --get vault_path 2>/dev/null || true)"
    fi
fi
if [[ -z "$VAULT_PATH" || ! -d "$VAULT_PATH" ]]; then
    echo '{"skipped": true, "reason": "MEMORY_ROOT unset AND no vault_path resolved (agentm_config.py unreachable — set $AGENTM_SCRIPTS_DIR if agentm is installed separately from this plugin — or no vault_path in .agentm-config.json, or resolved directory missing). Run agentm_config.py --vault-path <path> to set."}'
    exit 1
fi

REGISTRY_PY="$(_find_agentm_script repo_registry.py || true)"
if [[ -z "$REGISTRY_PY" ]]; then
    echo '{"skipped": true, "reason": "repo_registry.py not found relative to '"$SCRIPT_DIR"' or $AGENTM_SCRIPTS_DIR — the dist-installed plugin does not bundle the agentm kernel; set $AGENTM_SCRIPTS_DIR to a checkout that has it."}'
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 required on PATH" >&2
    exit 1
fi

# Delegate the heavy lifting to a Python script via stdin to avoid bash heredoc
# quote-nesting hell. Exports env so child reads vault + registry.
export MEMORY_ROOT="$VAULT_PATH"
export MEMORY_VAULT_PATH="$VAULT_PATH"  # deprecated alias, kept one release
export AGENTM_WIKI_RECENT_DAYS="$DAYS"
export _RWC_REPO_FILTER="$REPO_FILTER"
export _RWC_LIMIT="$LIMIT"
export _RWC_REGISTRY_PY="$REGISTRY_PY"

python3 - <<'PYEOF'
import json
import os
import subprocess
import sys
import time
from pathlib import Path

vault = os.environ["MEMORY_ROOT"]
days = int(os.environ.get("AGENTM_WIKI_RECENT_DAYS", "7"))
filter_slug = os.environ.get("_RWC_REPO_FILTER", "")
limit = int(os.environ.get("_RWC_LIMIT", "50"))
registry_py = os.environ["_RWC_REGISTRY_PY"]

# Fetch registry via the existing CLI
try:
    res = subprocess.run(
        [sys.executable, registry_py, "list"],
        capture_output=True, text=True,
        env={**os.environ, "MEMORY_ROOT": vault, "MEMORY_VAULT_PATH": vault},
    )
    data = json.loads(res.stdout or '{"repos": []}')
except (subprocess.CalledProcessError, json.JSONDecodeError):
    data = {"repos": []}

repos = data.get("repos", [])
if filter_slug:
    repos = [r for r in repos if r.get("slug") == filter_slug]

if not repos:
    if filter_slug:
        print(f"No repo registered with slug: {filter_slug}", file=sys.stderr)
        print(f"Available: python3 {registry_py} list", file=sys.stderr)
    else:
        print("No repos registered in agentm's repo registry.", file=sys.stderr)
        print(f"Register one: python3 {registry_py} register <slug> --root <path>", file=sys.stderr)
    sys.exit(0)

cutoff = time.time() - (days * 86400)
rows = []  # (mtime, slug, mode, page)

VALID_MODES = {"tutorials", "how-to", "reference", "explanation"}

for repo in repos:
    slug = repo.get("slug", "?")
    root = repo.get("root_path", "")
    if not root:
        continue
    wiki_dir = Path(root) / "wiki"
    if not wiki_dir.is_dir():
        continue
    for md_path in wiki_dir.rglob("*.md"):
        if not md_path.is_file():
            continue
        try:
            mtime = md_path.stat().st_mtime
        except OSError:
            continue
        if mtime < cutoff:
            continue
        rel = md_path.relative_to(wiki_dir)
        parts = rel.parts
        mode = parts[0] if parts and parts[0] in VALID_MODES else "—"
        page = str(rel)
        rows.append((mtime, slug, mode, page))

rows.sort(key=lambda r: r[0], reverse=True)
rows = rows[:limit]

if not rows:
    print(f"No wiki changes in the last {days} day(s) across registered repos.", file=sys.stderr)
    sys.exit(0)

# Format aligned table
def col_widths():
    headers = ["SLUG", "MODE", "PAGE", "MODIFIED"]
    formatted = [headers]
    for mtime, slug, mode, page in rows:
        iso = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))
        formatted.append([slug, mode, page, iso])
    return [max(len(r[i]) for r in formatted) for i in range(4)], formatted

widths, formatted = col_widths()
header = formatted[0]
print(f"{header[0]:<{widths[0]}}  {header[1]:<{widths[1]}}  {header[2]:<{widths[2]}}  {header[3]:<{widths[3]}}")
print(f"{'-'*widths[0]}  {'-'*widths[1]}  {'-'*widths[2]}  {'-'*widths[3]}")
for r in formatted[1:]:
    print(f"{r[0]:<{widths[0]}}  {r[1]:<{widths[1]}}  {r[2]:<{widths[2]}}  {r[3]:<{widths[3]}}")

print(f"\n({len(rows)} row(s); last {days} day(s); --limit {limit})")
PYEOF
