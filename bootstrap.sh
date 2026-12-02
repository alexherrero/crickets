#!/usr/bin/env bash
# crickets installer and updater (crickets task 107).
#
#   curl -fsSL https://raw.githubusercontent.com/alexherrero/crickets/stable/bootstrap.sh | bash
#
# Once installed it is also `crickets-update` (in ~/.local/bin):
#
#   crickets-update             bring each host to the `stable` branch
#   crickets-update vX.Y.Z      go back to (or hold at) that release on this machine
#   crickets-update --check     report each host's commit and versions; change nothing
#
# Installs from a released commit and leaves no clone behind. A THIN wrapper
# over each host's NATIVE plugin install — it never parses manifests or copies
# primitives itself:
#   - Claude Code adds the GitHub marketplace at the ref (`alexherrero/crickets#stable`)
#     and installs into its own plugin cache.
#   - Antigravity has no marketplace, so the script checks the same ref out
#     into a temporary folder, has `agy` copy each plugin from it, and removes
#     the folder on exit.
# The recommended set and its install order come from that checkout's
# dist/default-set.json and Claude marketplace render.
#
# Environment:
#   CRICKETS_GITHUB_REPO  owner/name on GitHub (default alexherrero/crickets)
#   CRICKETS_REF          the branch or tag to install (default stable; an
#                         argument wins)
#   CRICKETS_BIN          where crickets-update goes (default ~/.local/bin)
#   CRICKETS_LIB          where its helper install_check.py goes (default
#                         ~/.local/share/crickets), for a ref that predates it
#   CRICKETS_SOURCE       tests only: use this folder as the checkout instead
#                         of fetching one
set -euo pipefail

REPO="${CRICKETS_GITHUB_REPO:-alexherrero/crickets}"
REF="${CRICKETS_REF:-stable}"
CHECK=0
for arg in "$@"; do
    case "$arg" in
        --check) CHECK=1 ;;
        -h|--help) sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        -*) echo "bootstrap: unknown option $arg" >&2; exit 2 ;;
        *) REF="$arg" ;;
    esac
done
case "$REF" in
    *[!A-Za-z0-9._/-]*|-*|"") echo "bootstrap: not a branch or tag name: $REF" >&2; exit 2 ;;
esac

# ── the commit to install, checked out where nothing keeps it ───────────────
TMP="$(mktemp -d "${TMPDIR:-/tmp}/crickets.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
if [ -n "${CRICKETS_SOURCE:-}" ]; then
    SRC="$CRICKETS_SOURCE"
else
    command -v git >/dev/null 2>&1 || { echo "bootstrap: git is needed to fetch $REPO at $REF" >&2; exit 1; }
    echo "==> fetching $REPO at $REF (temporary; removed on exit)"
    git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$REF" \
        "https://github.com/$REPO.git" "$TMP/crickets"
    SRC="$TMP/crickets"
fi
COMMIT="$(git -C "$SRC" rev-parse HEAD 2>/dev/null || echo unknown)"
echo "==> $REPO $REF is commit $COMMIT"

DIST="$SRC/dist"
SET_FILE="$DIST/default-set.json"
# The ref's own checker, else the copy kept from the last install: a release
# from before crickets task 107 ships none, and going back to one still needs it.
LIB="${CRICKETS_LIB:-$HOME/.local/share/crickets}"
CHECKER="$SRC/scripts/install_check.py"
[ -f "$CHECKER" ] || CHECKER="$LIB/install_check.py"
if [ ! -f "$SET_FILE" ]; then
    echo "bootstrap: $SET_FILE missing — $REF holds no generated dist/" >&2
    exit 1
fi

if [ "$CHECK" -eq 1 ]; then
    [ -f "$CHECKER" ] || { echo "bootstrap: no install_check.py in $REF or $LIB" >&2; exit 1; }
    rc=0
    python3 "$CHECKER" report --dist "$DIST" --commit "$COMMIT" || rc=$?
    exit "$rc"
fi

DEFAULT_SET="$(python3 -c "import json, sys; print(' '.join(json.load(open(sys.argv[1]))['plugins']))" "$SET_FILE")"

# Install order is dependency-first, not alphabetical. `agy` resolves no
# cross-plugin dependencies, so ordering is the installer's job; the committed
# Claude marketplace render carries every plugin's `requires:` as
# `dependencies`, and resolve_install_order.py topologically sorts the set over
# those edges. A cycle is fatal there — no silent fallback to catalog order.
ORDER="$SRC/scripts/resolve_install_order.py"
MKT="$DIST/claude-code/.claude-plugin/marketplace.json"
if [ -f "$ORDER" ] && [ -f "$MKT" ]; then
    if ! DEFAULT_SET="$(python3 "$ORDER" "$MKT" $DEFAULT_SET | tr '\n' ' ')"; then
        echo "bootstrap: cannot resolve a plugin install order (see above)" >&2
        exit 1
    fi
else
    echo "    WARN: $ORDER or $MKT missing — installing in catalog order," \
         "which may install a plugin before something it requires" >&2
fi
echo "==> recommended plugins (install order): $DEFAULT_SET"

installed_any=0

# ── Claude Code ─────────────────────────────────────────────────────────────
# What Claude Code has now: line 1 the crickets marketplace source as
# `owner/name#ref` (or `other:...` for any other kind), line 2 the crickets
# plugins it has installed. Read here, not by a helper, so a ref of any age can
# answer it.
claude_now() {
    python3 - "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins" <<'PY'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
def load(name):
    try:
        return json.loads((d / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
src = ((load("known_marketplaces.json").get("crickets") or {}).get("source") or {})
if src.get("source") == "github":
    print(src.get("repo", "") + ("#" + src["ref"] if src.get("ref") else ""))
elif src:
    print("other:" + json.dumps(src, sort_keys=True))
else:
    print("")
names = [k.split("@")[0] for k in (load("installed_plugins.json").get("plugins") or {})
         if k.endswith("@crickets")]
print(" ".join(sorted(names)))
PY
}

if command -v claude >/dev/null 2>&1; then
    WANT="$REPO#$REF"
    NOW="$(claude_now)"
    HAVE="$(printf '%s\n' "$NOW" | sed -n 1p)"
    INSTALLED="$(printf '%s\n' "$NOW" | sed -n 2p)"
    if [ -z "$HAVE" ]; then
        echo "==> Claude Code: adding marketplace $WANT"
        claude plugin marketplace add "$WANT"
    elif [ "$HAVE" = "$WANT" ]; then
        echo "==> Claude Code: updating marketplace $WANT"
        claude plugin marketplace update crickets
    else
        # Claude Code keeps one source per marketplace name, so moving to
        # another ref means removing the marketplace (which uninstalls its
        # plugins and resets their saved options) and adding it back.
        echo "==> Claude Code: moving the crickets marketplace from $HAVE to $WANT"
        echo "    (its plugins are reinstalled; options saved for them are reset)"
        claude plugin marketplace remove crickets
        claude plugin marketplace add "$WANT"
        INSTALLED=""
    fi
    for p in $DEFAULT_SET; do
        case " $INSTALLED " in
            *" $p "*) claude plugin update "${p}@crickets" --scope user || \
                          echo "    WARN: claude update ${p} failed (continuing)" >&2 ;;
            *) claude plugin install "${p}@crickets" --scope user || \
                   echo "    WARN: claude install ${p} failed (continuing)" >&2 ;;
        esac
    done
    installed_any=1
fi

# ── Antigravity ─────────────────────────────────────────────────────────────
# agy has NO marketplace-registration command — the `name@crickets` syntax is
# Claude-only. So install each plugin by its path in the temporary checkout,
# in the dependency-first order resolved above; agy keeps its own copy.
if command -v agy >/dev/null 2>&1; then
    echo "==> Antigravity: installing copies of $COMMIT"
    for p in $DEFAULT_SET; do
        agy plugin install "$DIST/antigravity/plugins/${p}" \
            || echo "    WARN: agy install ${p} failed (continuing)" >&2
    done
    if [ -f "$CHECKER" ]; then
        python3 "$CHECKER" record-agy --dist "$DIST" --commit "$COMMIT" --ref "$REF" >/dev/null \
            || echo "    WARN: could not record the Antigravity commit" >&2
    fi
    installed_any=1
fi

if [ "$installed_any" -eq 0 ]; then
    echo "bootstrap: neither 'claude' nor 'agy' found on PATH — nothing installed" >&2
    exit 1
fi

# ── crickets-update ─────────────────────────────────────────────────────────
BIN="${CRICKETS_BIN:-$HOME/.local/bin}"
# Only a ref that has the updater's helper replaces it: going back to an older
# release keeps the newer crickets-update, which can still come forward.
if [ -f "$SRC/scripts/install_check.py" ]; then
    if mkdir -p "$BIN" "$LIB" 2>/dev/null \
            && cp "$SRC/bootstrap.sh" "$BIN/crickets-update" 2>/dev/null \
            && cp "$SRC/scripts/install_check.py" "$LIB/install_check.py" 2>/dev/null; then
        chmod +x "$BIN/crickets-update"
        echo "==> crickets-update installed at $BIN/crickets-update"
        case ":$PATH:" in *":$BIN:"*) ;; *) echo "    (add $BIN to PATH to run it by name)" ;; esac
    else
        echo "    WARN: could not install crickets-update into $BIN" >&2
    fi
fi

# ── Enhancer suggestions (soft composition) ─────────────────────────────────
SUGGEST="$SRC/scripts/suggest_enhancers.py"
if [ -f "$SUGGEST" ] && [ -f "$MKT" ]; then
    python3 "$SUGGEST" "$MKT" $DEFAULT_SET 2>/dev/null || true
fi

# ── Same commit on every host? ──────────────────────────────────────────────
if [ -f "$CHECKER" ]; then
    python3 "$CHECKER" report --dist "$DIST" --commit "$COMMIT" \
        || echo "    WARN: the hosts differ from $COMMIT (see above); run crickets-update again" >&2
fi

echo "==> done. Installed crickets plugins for the detected host(s)."
