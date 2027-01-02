#!/usr/bin/env python3
"""push-guard — ask before a Bash `git push` that deletes, forces, mirrors or prunes.

Reads Claude Code's PreToolUse JSON on stdin. For a Bash call it parses every
`git push` in the command and, when one is destructive, prints an `ask`
decision. Everything else prints nothing and exits 0 (no decision), and so does
any failure of the hook itself: it must never block a tool call by crashing.

Ask for:
  - a deletion: a refspec starting with `:`, `--delete`, `-d`
  - a bare force: `--force`, `-f`, or a refspec starting with `+`
  - a lease force (`--force-with-lease`, `--force-if-includes`) to main, master,
    stable, rc, release*, or a tag; a lease push to any other branch passes
  - `--mirror`, `--prune`
  - a command that does not parse, or has more shells or `env -S` inside one
    another than this reads, but contains both `git` and `push`

Stdlib only, Python 3.8+.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys

if os.name == "nt":  # or Windows looks for git, or any program, in the repository first
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

PROTECTED = ("main", "master", "stable", "rc")
_MAX_DEPTH = 6

# git push's long options (for unique-prefix matching, as git does).
_LONG = (
    "all", "branches", "prune", "mirror", "delete", "tags", "follow-tags",
    "force", "force-with-lease", "force-if-includes", "no-force-if-includes",
    "repo", "receive-pack", "exec", "dry-run", "porcelain", "thin", "no-thin",
    "verbose", "quiet", "progress", "set-upstream", "push-option", "signed",
    "atomic", "no-atomic", "verify", "no-verify", "ipv4", "ipv6",
    "recurse-submodules", "no-recurse-submodules", "negotiate", "no-negotiate",
    "force-with-lease", "no-force-with-lease",
)
_LONG_TAKES_ARG = {"repo", "receive-pack", "exec", "push-option"}
_GIT_OPT_TAKES_ARG = {"-C", "-c", "--attr-source", "--git-dir", "--work-tree", "--namespace",
                      "--super-prefix", "--config-env", "--exec-path"}
_WRAPPERS = {"env", "command", "builtin", "exec", "nohup", "time", "sudo", "nice",
             "timeout", "xargs", "stdbuf", "caffeinate", "watch", "arch", "flock", "su", "!", "{", "}", "then", "do", "else",
             "if", "elif", "while", "until"}
_WRAPPER_OPT_ARG = {"-u", "-C", "-n", "-g", "-h", "-p", "-S", "-s", "-k", "-I",
                    "-L", "-P", "-d", "-E", "-a"}
_ENV_SPLIT = re.compile(r"-[0iv]*S|--s[a-z-]*(?:=|$)")  # env -S, --split-string
_ENV_ESCAPES = {"_": " ", "t": "\t", "n": "\n", "r": "\r", "f": "\f", "v": "\v"}
_SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish", "csh", "tcsh"}


class ParseError(Exception):
    pass


# ── a small shell lexer ─────────────────────────────────────────────────────

def _is_assign(w: str) -> bool:
    k = w.split("=", 1)[0]
    return "=" in w and bool(k) and (k[0].isalpha() or k[0] == "_") and all(
        ch.isalnum() or ch == "_" for ch in k)


def _mentions_push(text: str) -> bool:
    return "git" in text and "push" in text


def _heredoc_commands(body: str) -> list:
    """The commands in the `$(...)` and backticks of a here-doc body that expands them.

    Quotes are plain text there, and so is a backtick with no partner. Raises
    ParseError when a substitution that mentions a push does not parse.
    """
    cmds: list = []
    i = 0
    while i < len(body):
        if body[i] == "\\":
            i += 2
            continue
        if body.startswith("$(", i):
            end = len(body)
        elif body[i] == "`" and (end := _closing_backtick(body, i + 1)) >= 0:
            end += 1
        else:
            i += 1
            continue
        try:
            sub, i = _backtick(body, i + 1) if body[i] == "`" else lex(body, i + 2, True)
            cmds.extend(sub)
        except ParseError:
            if _mentions_push(body[i:end]):
                raise
            i = end
    return cmds


def _closing_backtick(s: str, i: int) -> int:
    while i < len(s) and s[i] != "`":
        i += 2 if s[i] == "\\" else 1
    return i if i < len(s) else -1


def _backtick(s: str, start: int):
    """The commands between a backtick and its partner, and the index after it."""
    j = _closing_backtick(s, start)
    if j < 0:
        raise ParseError("unterminated backtick")
    return lex(s[start:j].replace("\\`", "`"))[0], j + 1


def _skip_heredocs(s: str, i: int, pending: list):
    """From the start of a line after a newline, skip the pending here-doc bodies.

    Returns (index, bodies of the unquoted-delimiter here-docs): those bodies
    expand `$(...)`, so the caller lexes them for substitutions.
    """
    n = len(s)
    bodies = []
    for delim, dash, quoted in pending:
        start = i
        end = n
        while i < n:
            j = s.find("\n", i)
            line = s[i:] if j < 0 else s[i:j]
            here = i
            i = n if j < 0 else j + 1
            if (line.lstrip("\t") if dash else line) == delim:
                end = here
                break
        if not quoted:
            bodies.append(s[start:end])
    pending.clear()
    return i, bodies


def _ansi_c(text: str) -> str:
    try:
        return text.encode("latin-1", "replace").decode("unicode_escape")
    except Exception:
        return text


def lex(s: str, i: int = 0, in_sub: bool = False):
    """Split a script into simple commands (lists of unquoted words).

    Command substitutions ($(…) and backticks) are lexed too and their commands
    returned alongside. Returns (commands, index). Raises ParseError on an
    unterminated quote or substitution.
    """
    cmds: list = []
    words: list = []
    cur: list = []
    has = False
    pending: list = []
    opened: list = []  # the "(", "case" and "${" still open, innermost last
    n = len(s)

    def end_word():
        nonlocal cur, has
        if has:
            words.append("".join(cur))
        cur, has = [], False

    def end_cmd():
        nonlocal words
        end_word()
        if words:
            cmds.append(words)
            first = next((w for w in words if w not in _WRAPPERS), "")
            if first == "case" and words[-1] != "esac":
                opened.append("case")
            elif first == "esac" and opened[-1:] == ["case"]:
                opened.pop()
        words = []

    def substitution(start: int):
        sub, j = lex(s, start, True)
        cmds.extend(sub)
        return j

    def backtick(start: int):
        sub, j = _backtick(s, start)
        cmds.extend(sub)
        return j

    while i < n:
        c = s[i]
        in_param = opened[-1:] == ["${"]  # where `#` and parentheses are plain text
        if c == "\\":
            if i + 1 < n and s[i + 1] == "\n":
                i += 2
                continue
            if i + 1 < n:
                cur.append(s[i + 1])
                has = True
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            if j < 0:
                raise ParseError("unterminated single quote")
            cur.append(s[i + 1:j])
            has = True
            i = j + 1
            continue
        if c == '"':
            i += 1
            has = True
            while True:
                if i >= n:
                    raise ParseError("unterminated double quote")
                d = s[i]
                if d == '"':
                    i += 1
                    break
                if d == "\\" and i + 1 < n:
                    if s[i + 1] in '"\\$`':
                        cur.append(s[i + 1])
                    elif s[i + 1] != "\n":
                        cur.append(d + s[i + 1])
                    i += 2
                    continue
                if d == "$" and s[i + 1:i + 2] == "(":
                    i = substitution(i + 2)
                    cur.append("$()")
                    continue
                if d == "`":
                    i = backtick(i + 1)
                    cur.append("$()")
                    continue
                cur.append(d)
                i += 1
            continue
        if c == "$" and s[i + 1:i + 2] == "'":
            j = i + 2
            while j < n and s[j] != "'":
                j += 2 if s[j] == "\\" else 1
            if j >= n:
                raise ParseError("unterminated $'' string")
            cur.append(_ansi_c(s[i + 2:j]))
            has = True
            i = j + 1
            continue
        if c == "$" and s[i + 1:i + 2] == "(":
            i = substitution(i + 2)
            cur.append("$()")
            has = True
            continue
        if c == "`":
            i = backtick(i + 1)
            cur.append("$()")
            has = True
            continue
        if c in " \t":
            end_word()
            i += 1
            continue
        if c == "\n":
            end_cmd()
            i += 1
            if pending:
                i, bodies = _skip_heredocs(s, i, pending)
                for body in bodies:
                    cmds.extend(_heredoc_commands(body))
            continue
        if c == "#" and not has and not in_param:
            while i < n and s[i] != "\n":
                i += 1
            continue
        if c == "&" and (s[i - 1:i] in ("<", ">") or s[i + 1:i + 2] == ">"):
            cur.append(c)
            has = True
            i += 1
            continue
        if c in ";|&":
            end_cmd()
            while i < n and s[i] in ";|&":
                i += 1
            continue
        if c == "$" and s[i + 1:i + 2] == "{":
            opened.append("${")
        elif c == "}" and in_param:
            opened.pop()
        if c == "(" and (not in_param or s[i - 1] in "<>"):  # `<(` runs there too
            end_cmd()
            opened.append("(")
            i += 1
            continue
        if c == ")" and not in_param:
            end_cmd()
            if opened[-1:] == ["("]:
                opened.pop()
            elif in_sub and not opened:
                return cmds, i + 1
            i += 1
            continue
        if s.startswith("<<<", i):  # a here-string: its text is the next word
            if not "".join(cur).isdigit():  # `0<<<` names a file descriptor
                end_word()
            cur.append("<<<")
            has = True
            end_word()
            i += 3
            continue
        if (c == "<" and s[i:i + 2] == "<<"
                and "((" not in s[s.rfind("\n", 0, i) + 1:i]):
            j = i + 2
            dash = s[j:j + 1] == "-"
            if dash:
                j += 1
            while j < n and s[j] in " \t":
                j += 1
            delim = []
            quoted = False
            while j < n and s[j] not in " \t\n;|&()<>":
                if s[j] in "'\"\\":
                    quoted = True
                    j += 1
                    continue
                delim.append(s[j])
                j += 1
            pending.append(("".join(delim), dash, quoted))
            i = j
            continue
        cur.append(c)
        has = True
        i += 1
    if in_sub:
        raise ParseError("unterminated command substitution")
    end_cmd()
    return cmds, i


# ── what a command does ─────────────────────────────────────────────────────

def _strip_redirects(args: list) -> list:
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        t = a.lstrip("0123456789")
        if t[:1] in ("<", ">") and (len(a) - len(t) <= 2):
            if t.strip("<>&") == "":
                skip = True  # a bare operator: the next word is its target
            continue
        out.append(a)
    return out


def _env_split(s: str) -> list:
    """Split the value of `env -S` into words the way env does.

    Raises ParseError on an unclosed quote.
    """
    words: list = []
    cur = None  # the word being read; None between words
    quote = ""
    i = 0
    while i < len(s):
        c = s[i]
        i += 1
        if c == "\\" and i < len(s) and (quote != "'" or s[i] in "\\'"):
            c = s[i]
            i += 1
            if quote or c not in "_c":
                cur = (cur or "") + _ENV_ESCAPES.get(c, c)
                continue
            if c == "c":  # ignore the rest
                break
            c = " "
        if quote:
            if c == quote:
                quote = ""
            else:
                cur += c
        elif c in "'\"":
            quote = c
            cur = cur or ""
        elif c.isspace():
            if cur is not None:
                words.append(cur)
            cur = None
        elif c == "#" and cur is None:
            break
        else:
            cur = (cur or "") + c
    if quote:
        raise ParseError("unterminated quote in env -S")
    return words + ([] if cur is None else [cur])


def _shell_script(w: list, k: int) -> int:
    """The index in w of the script a shell runs, given that of the option holding `c`.

    More options may follow. Each `o` or `O` takes a word of its own, except in
    zsh and ksh, where the rest of the option word is the value if there is any.
    """
    joins = os.path.basename(w[0]) in ("zsh", "ksh")
    while k < len(w) and w[k][:1] in ("-", "+") and w[k] not in ("-", "--"):
        opt = w[k]
        k += 1
        if joins:
            k += opt.find("o") == len(opt) - 1
        elif not opt.startswith("--"):
            k += opt.count("o") + opt.count("O")
    return k + (w[k:k + 1] in (["-"], ["--"]))


def _unwrap(words: list):
    """Drop assignments and wrapper commands; return (words, from_xargs)."""
    w = list(words)
    splits = 0
    while w:
        head = w[0]
        if _is_assign(head):
            w.pop(0)
            continue
        base = os.path.basename(head)
        if base in _WRAPPERS:
            w.pop(0)
            while w and (w[0].startswith("-") or _is_assign(w[0])):
                opt = w.pop(0)
                split = base == "env" and _ENV_SPLIT.match(opt)
                if split:
                    splits += 1
                    if splits > _MAX_DEPTH:
                        raise ParseError("too many env -S inside one another")
                    value = opt[split.end():]
                    if not value and not opt.endswith("=") and w:
                        value = w.pop(0)
                    w[:0] = _env_split(value)
                    continue
                if opt in _WRAPPER_OPT_ARG and w and not _is_assign(w[0]):
                    w.pop(0)
            if base == "timeout" and w and not w[0].startswith("-"):
                w.pop(0)
            continue
        break
    return w


def _long_option(name: str):
    if name in _LONG:
        return {name}
    return {o for o in _LONG if o.startswith(name)}


def _dir_for(cwd: str, c_paths: list) -> str:
    d = cwd or ""
    for p in c_paths:
        d = p if os.path.isabs(p) or not d else os.path.join(d, p)
    return d


def _git(dir_: str, *args: str):
    try:
        r = subprocess.run(["git", "-C", dir_, *args], capture_output=True,
                           text=True, encoding="utf-8", timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _short(ref: str) -> str:
    for prefix in ("refs/heads/", "heads/"):
        if ref.startswith(prefix):
            return ref[len(prefix):]
    return ref


def _is_protected_branch(name: str) -> bool:
    s = _short(name)
    if "*" in s or "?" in s or "[" in s:  # a glob may name a protected branch
        return True
    return s in PROTECTED or fnmatch.fnmatchcase(s, "release*")


def _current_branch(dir_: str):
    if not dir_:
        return None
    b = _git(dir_, "rev-parse", "--abbrev-ref", "HEAD")
    return b if b and b != "HEAD" else None


def _is_tag(dir_: str, name: str) -> bool:
    if name.startswith("refs/tags/"):
        return True
    if not dir_ or name.startswith("refs/"):
        return False
    return _git(dir_, "show-ref", "--verify", "--quiet", "refs/tags/" + name) is not None


def _brace(word: str, budget: int = 64) -> list:
    """Expand the first `{a,b}` group of a word (and, recursively, the rest)."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", word)
    if not m or budget <= 0:
        return [word]
    out: list = []
    for alt in m.group(1).split(","):
        out.extend(_brace(word[:m.start()] + alt + word[m.end():], budget - len(out)))
    return out


def analyze_push(args: list, dir_: str) -> list:
    """Hazard reasons for one `git push` whose arguments (after `push`) are args."""
    args = [x for a in _strip_redirects(args) for x in _brace(a)]
    deletion = force = lease = mirror = prune = all_branches = tags = False
    repo_opt = False
    positional: list = []
    i = 0
    while i < len(args):
        a = args[i]
        i += 1
        if a == "--":
            positional.extend(args[i:])
            break
        if a.startswith("--"):
            name, eq, _val = a[2:].partition("=")
            cands = _long_option(name)
            if "force" in cands:
                force = True
            if cands & {"force-with-lease", "force-if-includes"}:
                lease = True
            if "delete" in cands:
                deletion = True
            if "mirror" in cands:
                mirror = True
            if "prune" in cands:
                prune = True
            if cands & {"all", "branches"}:
                all_branches = True
            if "tags" in cands:
                tags = True
            if "repo" in cands:
                repo_opt = True
            if len(cands) == 1 and next(iter(cands)) in _LONG_TAKES_ARG and not eq and i < len(args):
                i += 1
            continue
        if a.startswith("-") and len(a) > 1:
            for k, ch in enumerate(a[1:], 1):
                if ch == "f":
                    force = True
                elif ch == "d":
                    deletion = True
                elif ch == "o":
                    if k == len(a) - 1 and i < len(args):
                        i += 1
                    break
            continue
        positional.append(a)

    reasons: list = []
    if mirror:
        reasons.append("--mirror overwrites and deletes remote refs")
    if prune:
        reasons.append("--prune deletes remote refs")
    if deletion:
        reasons.append("deletes a remote ref (--delete/-d)")
    if force:
        reasons.append("force push (--force/-f)")

    refspecs = positional if repo_opt else positional[1:]
    targets: list = []  # destination names, for the lease check
    j = 0
    while j < len(refspecs):
        r = refspecs[j]
        j += 1
        if r == "tag" and j < len(refspecs):
            targets.append("refs/tags/" + refspecs[j])
            j += 1
            continue
        if r.startswith(":"):
            reasons.append(f"deletes a remote ref ({r})")
            continue
        if r.startswith("+"):
            reasons.append(f"force push ({r})")
            r = r[1:]
        src, colon, dst = r.partition(":")
        targets.append(dst if colon else src)

    if lease and not force:
        protected = tags or all_branches
        unresolved = False
        for t in targets or ["HEAD"]:  # no refspec: the push goes to the current branch
            if t in ("", "HEAD", "@"):
                t = _current_branch(dir_)
                if t is None:
                    unresolved = True
                    continue
            if _is_protected_branch(t) or _is_tag(dir_, t):
                protected = True
        if protected:
            reasons.append("force-with-lease to a protected branch or tag")
        elif unresolved:
            reasons.append("force-with-lease and the current branch could not be resolved")
    return reasons


def analyze_command(command: str, cwd: str, depth: int = 0) -> list:
    """Hazard reasons for every `git push` in a Bash command. Raises ParseError."""
    if depth > _MAX_DEPTH:
        return ["too many shells inside one another to read, and the command "
                "mentions git push"] if _mentions_push(command) else []
    reasons: list = []
    cmds, _ = lex(command)
    for words in cmds:
        w = _unwrap(words)
        if not w:
            continue
        head = os.path.basename(w[0])
        if head in _SHELLS:
            for a, text in zip(w, w[1:]):  # a here-string may be its script
                if a.lstrip("0123456789") == "<<<" and _mentions_push(text):
                    reasons += analyze_command(text, cwd, depth + 1)
            for k, a in enumerate(w[1:], 1):
                if a.startswith("-") and not a.startswith("--") and "c" in a and k + 1 < len(w):
                    for script in w[_shell_script(w, k):][:1]:
                        reasons += analyze_command(script, cwd, depth + 1)
                    break
            else:
                if not [a for a in w[1:] if not a.startswith("-")] and "git" in command:
                    reasons.append("a shell reads commands from stdin and the command mentions git push")
            continue
        if head == "cd" and len(w) > 1 and not w[1].startswith("-"):
            cwd = w[1] if os.path.isabs(w[1]) or not cwd else os.path.join(cwd, w[1])
            continue
        if head == "eval":
            reasons += analyze_command(" ".join(w[1:]), cwd, depth + 1)
            continue
        if head != "git":
            continue
        i, c_paths = 1, []
        while i < len(w):
            a = w[i]
            if a in _GIT_OPT_TAKES_ARG:
                if a == "-C" and i + 1 < len(w):
                    c_paths.append(w[i + 1])
                i += 2
            elif a.startswith("-"):
                i += 1
            else:
                break
        if i < len(w) and w[i] == "push":
            reasons += analyze_push(w[i + 1:], _dir_for(cwd, c_paths))
    return reasons


def decide(payload) -> str:
    """The ask reason for a PreToolUse payload, or '' for no decision."""
    if not isinstance(payload, dict) or payload.get("tool_name") != "Bash":
        return ""
    ti = payload.get("tool_input")
    command = ti.get("command") if isinstance(ti, dict) else None
    if not isinstance(command, str) or "push" not in command:
        return ""
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else ""
    try:
        reasons = analyze_command(command, cwd)
    except ParseError:
        if "git" in command:
            return "push-guard: the command could not be parsed and mentions git push"
        return ""
    seen: list = []
    for r in reasons:
        if r not in seen:
            seen.append(r)
    return ("push-guard: " + "; ".join(seen)) if seen else ""


def main() -> int:
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
        reason = decide(json.loads(raw))
    except Exception:
        return 0
    if reason:
        sys.stdout.write(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
