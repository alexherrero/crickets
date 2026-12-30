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
#   crickets-update --uninstall remove crickets' plugins from both hosts, then
#                               crickets-update itself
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

usage() {
    cat <<'USAGE'
crickets installer and updater.
  bootstrap.sh | crickets-update            bring each host to the stable branch
  crickets-update vX.Y.Z                     go back to (or hold at) that release
  crickets-update --check [REF]              report each host's commit and versions
  crickets-update --uninstall                remove crickets' plugins from both hosts,
                                             then crickets-update and its files
  (without crickets-update: curl ... | bash -s -- --uninstall)
Needs python3, git (to fetch a release) and claude or agy (to install into).
Environment: CRICKETS_GITHUB_REPO, CRICKETS_REF, CRICKETS_BIN, CRICKETS_LIB.
USAGE
}

# ── --uninstall ─────────────────────────────────────────────────────────────
# What crickets left behind comes from one place, `install_check.py leftovers`:
# it picks what to remove here, decides when everything is gone, and is what CI
# checks after uninstalling. An Antigravity plugin counts as crickets' only
# when its manifest names this repo, never by its name alone.

# Run the checker's `leftovers` verb; its lines go to $LEFT. A crash is not
# "nothing left": exit 1 with no lines, or any other exit, stops the run.
leftovers() {
    local rc=0
    LEFT="$(python3 "$CK" leftovers --repo "$REPO" "$@")" || rc=$?
    if [ "$rc" -gt 1 ] || { [ "$rc" -eq 1 ] && [ -z "$LEFT" ]; }; then
        echo "bootstrap: could not list what crickets left (see above)" >&2
        exit 1
    fi
}

# Items of one kind from $LEFT, one per line (for agy-plugin, the name only).
of_kind() {
    local kind what rest
    while IFS=$'\t' read -r kind what rest; do
        [ "$kind" = "$1" ] && printf '%s\n' "$what"
    done <<< "$LEFT"
    return 0
}

uninstall() {
    # The kept checker, when it is new enough to know `leftovers`; else the
    # one in the ref. Copied aside, since the kept one is removed at the end.
    CK="$TMP/install_check.py"
    if python3 "$LIB/install_check.py" leftovers --help >/dev/null 2>&1; then
        cp "$LIB/install_check.py" "$CK"
    else
        fetch
        if ! python3 "$SRC/scripts/install_check.py" leftovers --help >/dev/null 2>&1; then
            echo "bootstrap: $REPO at $REF cannot uninstall; run: crickets-update --uninstall stable" >&2
            return 1
        fi
        cp "$SRC/scripts/install_check.py" "$CK"
    fi

    leftovers
    if [ -z "$LEFT" ]; then
        echo "==> no crickets plugins installed on either host"
    fi
    local p
    if command -v claude >/dev/null 2>&1; then
        for p in $(of_kind claude-plugin); do
            echo "==> Claude Code: uninstalling $p"
            claude plugin uninstall "$p" --scope user \
                || echo "    WARN: claude could not uninstall $p (continuing)" >&2
        done
        if [ -n "$(of_kind claude-marketplace)" ]; then
            echo "==> Claude Code: removing the crickets marketplace"
            claude plugin marketplace remove crickets \
                || echo "    WARN: claude could not remove the crickets marketplace (continuing)" >&2
        fi
    fi
    if command -v agy >/dev/null 2>&1; then
        for p in $(of_kind agy-plugin); do
            echo "==> Antigravity: uninstalling $p"
            agy plugin uninstall "$p" \
                || echo "    WARN: agy could not uninstall $p (continuing)" >&2
        done
    fi

    # Every host clean before crickets-update goes: while anything is left,
    # it stays, so there is something to run again.
    leftovers
    if [ -n "$LEFT" ]; then
        echo "bootstrap: crickets is not fully removed. Still there:" >&2
        local kind what rest
        while IFS=$'\t' read -r kind what rest; do
            case "$kind" in
                claude-*)
                    if ! command -v claude >/dev/null 2>&1; then
                        echo "  - Claude Code $what: put claude on PATH and run crickets-update --uninstall again" >&2
                    elif [ "$kind" = claude-plugin ]; then
                        echo "  - Claude Code plugin $what: run claude plugin uninstall $what (inside the project, for one installed there)" >&2
                    elif [ "$kind" = claude-marketplace ]; then
                        echo "  - Claude Code marketplace crickets: run claude plugin marketplace remove crickets" >&2
                    else
                        echo "  - $what: Claude Code no longer lists this copy; delete the folder" >&2
                    fi ;;
                agy-plugin)
                    if ! command -v agy >/dev/null 2>&1; then
                        echo "  - Antigravity plugin $what ($rest): put agy on PATH and run crickets-update --uninstall again" >&2
                    else
                        echo "  - Antigravity plugin $what ($rest): run agy plugin uninstall $what" >&2
                    fi ;;
                *) echo "  - $kind $what" >&2 ;;
            esac
        done <<< "$LEFT"
        echo "bootstrap: kept crickets-update and its files, so you can run it again" >&2
        return 1
    fi

    # Only crickets' own files go: each known file, then its folder if empty.
    local state="${XDG_STATE_HOME:-$HOME/.local/state}/crickets"
    rm -f "$BIN/crickets-update" "$LIB/install_check.py" "$state/antigravity.json"
    rmdir "$LIB" "$state" 2>/dev/null || true
    leftovers --own
    if [ -n "$LEFT" ]; then
        echo "bootstrap: the plugins are gone; these hold files crickets did not put there, so they stay:" >&2
        of_kind own | while IFS= read -r what; do echo "  - $what" >&2; done
        return 1
    fi
    echo "==> removed crickets-update and its files"
    echo "==> done. crickets is uninstalled from every host."
}

# The whole run is one function, called on the last line. Bash reads all of it
# before it starts, so `curl | bash` cannot hand a later line to a command that
# reads stdin, and crickets-update can replace its own file mid-run.
main() {
REPO="${CRICKETS_GITHUB_REPO:-alexherrero/crickets}"
REF="${CRICKETS_REF:-stable}"
CHECK=0
UNINSTALL=0
for arg in "$@"; do
    case "$arg" in
        --check) CHECK=1 ;;
        --uninstall) UNINSTALL=1 ;;
        -h|--help) usage; exit 0 ;;
        -*) echo "bootstrap: unknown option $arg" >&2; exit 2 ;;
        *) REF="$arg" ;;
    esac
done
case "$REF" in
    *[!A-Za-z0-9._/-]*|-*|"") echo "bootstrap: not a branch or tag name: $REF" >&2; exit 2 ;;
esac
if [ "$CHECK" -eq 1 ] && [ "$UNINSTALL" -eq 1 ]; then
    echo "bootstrap: --check and --uninstall do not go together" >&2; exit 2
fi
# Nothing below reads the terminal or the piped script.
exec </dev/null

# ── what this run needs, all reported at once, before anything is fetched ───
missing=""
command -v python3 >/dev/null 2>&1 || \
    missing="$missing  - python3: reads each host's plugin lists and the release's catalog\n"
if [ -z "${CRICKETS_SOURCE:-}" ] && [ "$UNINSTALL" -eq 0 ]; then
    command -v git >/dev/null 2>&1 || \
        missing="$missing  - git: fetches $REPO at $REF\n"
fi
if [ "$CHECK" -eq 0 ] && [ "$UNINSTALL" -eq 0 ] \
        && ! command -v claude >/dev/null 2>&1 && ! command -v agy >/dev/null 2>&1; then
    missing="$missing  - claude or agy: the host the plugins go into (Claude Code, Antigravity, or both)\n"
fi
if [ -n "$missing" ]; then
    printf 'bootstrap: missing what this needs; install it and run again:\n%b' "$missing" >&2
    exit 1
fi

TMP="$(mktemp -d "${TMPDIR:-/tmp}/crickets.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
LIB="${CRICKETS_LIB:-$HOME/.local/share/crickets}"
BIN="${CRICKETS_BIN:-$HOME/.local/bin}"

# ── the commit to install, checked out where nothing keeps it ───────────────
fetch() {
    if [ -n "${CRICKETS_SOURCE:-}" ]; then
        SRC="$CRICKETS_SOURCE"
    else
        command -v git >/dev/null 2>&1 || { echo "bootstrap: git is needed to fetch $REPO at $REF" >&2; exit 1; }
        echo "==> fetching $REPO at $REF (temporary; removed on exit)"
        git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$REF" \
            "https://github.com/$REPO.git" "$TMP/crickets"
        SRC="$TMP/crickets"
    fi
}

if [ "$UNINSTALL" -eq 1 ]; then
    uninstall
    exit $?
fi

fetch
COMMIT="$(git -C "$SRC" rev-parse HEAD 2>/dev/null || echo unknown)"
echo "==> $REPO $REF is commit $COMMIT"

DIST="$SRC/dist"
SET_FILE="$DIST/default-set.json"
# The ref's own checker, else the copy kept from the last install: a release
# from before crickets task 107 ships none, and going back to one still needs it.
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
# What Claude Code has now: line 1 the crickets marketplace source, in the
# form `claude plugin marketplace add` takes back (`owner/name#ref`, `url#ref`
# or a folder), line 2 the crickets plugins it has installed. Read here, not by
# a helper, so a ref of any age can answer it.
claude_now() {
    python3 - "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins" <<'PY'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
def load(name):
    try:
        data = json.loads((d / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}
def obj(v):
    return v if isinstance(v, dict) else {}
src = obj(obj(load("known_marketplaces.json").get("crickets")).get("source"))
kind, ref = src.get("source"), src.get("ref")
where = {"github": src.get("repo"), "git": src.get("url"), "url": src.get("url"),
         "directory": src.get("path")}.get(kind) or ""
if kind == "directory" or not isinstance(ref, str):
    ref = ""
print(f"{where}#{ref}" if where and ref else where)
names = [k.split("@")[0] for k in obj(load("installed_plugins.json").get("plugins"))
         if isinstance(k, str) and k.endswith("@crickets")]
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
        if ! claude plugin marketplace add "$WANT"; then
            echo "bootstrap: could not add $WANT; putting $HAVE back" >&2
            if claude plugin marketplace add "$HAVE"; then
                for p in $INSTALLED; do
                    claude plugin install "${p}@crickets" --scope user || \
                        echo "    WARN: could not reinstall ${p}" >&2
                done
            else
                echo "bootstrap: could not put $HAVE back either; run: claude plugin marketplace add $HAVE" >&2
            fi
            exit 1
        fi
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
    agy_failed=0
    for p in $DEFAULT_SET; do
        agy plugin install "$DIST/antigravity/plugins/${p}" \
            || { echo "    WARN: agy install ${p} failed (continuing)" >&2; agy_failed=1; }
    done
    # Record the commit only when every copy came from it.
    if [ "$agy_failed" -ne 0 ]; then
        echo "    WARN: not recording $COMMIT for Antigravity: an install failed" >&2
    elif [ -f "$CHECKER" ]; then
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
# Only a ref that has the updater's helper replaces it: going back to an older
# release keeps the newer crickets-update, which can still come forward.
if [ -f "$SRC/scripts/install_check.py" ]; then
    # Copy beside, then rename over: a running crickets-update keeps reading
    # its own file, which a plain cp would rewrite under it.
    if mkdir -p "$BIN" "$LIB" 2>/dev/null \
            && cp "$SRC/bootstrap.sh" "$BIN/.crickets-update.$$" 2>/dev/null \
            && chmod +x "$BIN/.crickets-update.$$" \
            && mv -f "$BIN/.crickets-update.$$" "$BIN/crickets-update" \
            && cp "$SRC/scripts/install_check.py" "$LIB/install_check.py" 2>/dev/null; then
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

# ── The GitHub watcher ──────────────────────────────────────────────────────
# Its list is one of the plugins, and the program that reads it is AgentM's. Say
# whether it can run here, and why not. It never stops an install.
WATCHER="$DIST/claude-code/plugins/github-watch/scripts/watch_status.py"
if command -v claude >/dev/null 2>&1 && [ -f "$WATCHER" ]; then
    python3 "$WATCHER" 2>/dev/null || true
fi

# ── Same commit on every host? ──────────────────────────────────────────────
if [ -f "$CHECKER" ]; then
    python3 "$CHECKER" report --dist "$DIST" --commit "$COMMIT" \
        || echo "    WARN: the hosts differ from $COMMIT (see above); run crickets-update again" >&2
fi

echo "==> done. Installed crickets plugins for the detected host(s)."
}

main "$@"
