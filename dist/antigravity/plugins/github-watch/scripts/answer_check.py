#!/usr/bin/env python3
"""answer_check.py — hold an answer to the writing rules before you read it.

    answer_check.py < PAYLOAD      the payload Claude Code gives a hook

Every prompt in this plugin's watch.yaml ends with the same writing rules. The
prompts' words are fixed, so none of them can ask a session to check itself: this
does, as a hook. It looks at two things:

  length           the answer stays under the number of words the rules give, not
                   counting drafts when the prompt asked for one
  first sentence   agentm's check for memory cards (plain_check.py) finds nothing in
                   it that someone new to the code couldn't follow

An answer that fails is sent back once, with what to change. After that it is shown
however it reads. It runs at two moments:

  Stop             the session is about to show its answer. The council's answer, sent
                   back once already, isn't looked at again; what is added to it, or
                   written after it, is
  PostToolUse      `council.py check` passed the council's answer. It is looked at
                   here, in council-answer.md, before the evaluator grades it: later,
                   a rewrite would undo what was graded

It says nothing in any session but one that was given one of those prompts, which it
reads from the session's saved conversation. It writes nothing, and when anything goes
wrong it lets the answer through. Without agentm it checks the length only.

Exit code: always 0. A finding is JSON on stdout. Standard library only.
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

sys.dont_write_bytecode = True  # a hook that says it writes nothing leaves no cache either

HERE = Path(__file__).resolve().parent
LIST = HERE.parent / "watch.yaml"
MEMORY_SCRIPTS = "harness/skills/memory/scripts"

# How a finding starts. It is also how this knows that it asked before.
MARK = "This answer doesn't follow the writing rules yet."

A_LINE_OR_TWO = 40  # words

WHAT = {
    "file": "a file name outside backticks",
    "path": "a path or a link outside backticks",
    "code": "a name from the code outside backticks",
    "ref": "a reference number or an internal label",
    "id": "an id",
    "abbr": "an abbreviation the answer doesn't explain",
}


# ---------------------------------------------------------------- the rules

def rules() -> str:
    """The `ending` of the list, read without a YAML library: a hook can't count on
    one. A test holds this to what a YAML library reads."""
    lines = LIST.read_text(encoding="utf-8").splitlines()
    out: List[str] = []
    for line in lines[lines.index("ending: |") + 1:]:
        if line and not line.startswith("  "):
            break
        out.append(line[2:])
    return "\n".join(out).strip()


def limit(text: str) -> int:
    found = re.search(r"\bunder (\d+) words\b", text)
    if not found:
        raise ValueError("the writing rules give no number of words")
    return int(found.group(1))


# ----------------------------------------------------- the saved conversation

def _plain(text: str) -> str:
    """Text as it was meant: a message passed on by the app may come with its quotes
    escaped and its lines wrapped."""
    return " ".join(html.unescape(text).split())


def _said(row: Dict[str, Any]) -> str:
    """What a saved row says to the session; nothing for a tool's result."""
    if row.get("type") == "attachment":
        a = row.get("attachment") or {}
        content = a.get("prompt") if a.get("type") == "queued_command" else None
    elif row.get("type") == "user":
        content = (row.get("message") or {}).get("content")
    else:
        return ""
    if isinstance(content, str):
        return content
    return "\n".join(str(b.get("text") or "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def _by_person(row: Dict[str, Any], said: str) -> bool:
    """Whether someone wrote that, and not Claude Code itself, which marks its own
    rows or puts them in tags. The app puts a reminder in front of what you write, as it
    does with your first message in a session that the watcher started."""
    said = said.lstrip()
    while said.startswith("<system-reminder>"):
        said = said.partition("</system-reminder>")[2].lstrip()
    return bool(said.strip()) and not (row.get("isMeta") or row.get("isCompactSummary")
                                       or said.lstrip().startswith(("<", "[Request interrupted")))


class Past(NamedTuple):
    given: bool = False                 # it was given one of the prompts
    last: bool = False                  # and nobody has written to it since
    drafts: bool = False                # the prompt asks for a draft as well
    asked: frozenset = frozenset()      # the hooks that sent an answer back since that prompt
    council: Optional[Path] = None      # the answer of the council it ran for that prompt


def history(path: Path, ending: str) -> Past:
    """What the saved conversation says about the session."""
    want = _plain(ending)
    raw = path.read_bytes()
    past = Past()
    # Most sessions never had one, and this runs in all of them. One word can't be wrapped.
    if max(re.findall(r"[A-Za-z]+", want), key=len).encode() not in raw:
        return past
    for line in raw.splitlines():
        marked = MARK.encode() in line
        if not (marked or any(w in line for w in (b'"user"', b'"queued_command"', b"council.py"))):
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("isSidechain"):
            continue
        said = _said(row)
        if want in _plain(said):
            past = Past(given=True, last=True, drafts=bool(re.search(r"\b[Dd]raft (?:a|the) ", _plain(said))))
        elif _by_person(row, said):
            past = past._replace(last=False)
        elif marked and row.get("type") == "attachment":
            past = past._replace(asked=past.asked | {(row.get("attachment") or {}).get("hookEvent")})
        elif past.last and row.get("type") == "assistant":
            for block in (row.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    note = council_answer((block.get("input") or {}).get("command"), row.get("cwd"), "")
                    past = past._replace(council=note or past.council)
    return past


_COUNCIL = re.compile(r"council\.py[\"']?\s+(\w+)[^<\n]{0,400}<\s*(?:\"([^\"\n]+)\"|'([^'\n]+)'|((?:\\.|[^\s;&|\\])+))")


def council_answer(command: Any, cwd: Any, verb: str) -> Optional[Path]:
    """Where the council's answer is, when this command is that `council.py` one, or any
    of them when `verb` is empty."""
    found = [m for m in _COUNCIL.finditer(str(command or "")) if verb in ("", m.group(1))]
    if not found:
        return None
    note = found[-1].group(2) or found[-1].group(3) or re.sub(r"\\(.)", r"\1", found[-1].group(4))
    return Path(os.path.normpath(os.path.join(str(cwd or "."), os.path.expanduser(note)))).with_name("council-answer.md")


# --------------------------------------------------------------- the answer

_FENCE = re.compile(r"^\s{0,3}(`{3,}(?!.*`)|~{3,})")
_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")
_LABEL = re.compile(r"^\s*(?:\*\*([^*]+)\*\*:?|([^.!?]{1,80}):)\s*$")
_DRAFT = re.compile(r"^\W*(?:(?:here is|here's|my|the|your|a)\s+)*(?:(?:suggested\s+)?draft(?:ed)?\b"
                    r"(?!\s+(?:PRs?|pull requests?)\b)|(?:suggested\s+)?(?:review|reply|comment)\b.*\b(?:to|can) post\b"
                    r"|suggested\s+(?:review|reply|comment)\b)", re.IGNORECASE)


def without_drafts(answer: str) -> str:
    """The answer without what is only a draft for someone to post: what stands under a
    heading or a label that says it is one."""
    out: List[str] = []
    fence = ""
    draft = 0  # the level of the heading the draft is under; 7 is a label
    begun = False  # whether the draft under a label has any words yet
    for line in answer.splitlines():
        mark = _FENCE.match(line)
        if fence:
            if mark and mark.group(1).startswith(fence) and line.strip() == mark.group(1):
                fence = ""
        elif mark:
            fence = mark.group(1)
        # Inside a fence, a line that starts with # is no heading.
        plain = not (fence or mark)
        heading, label = plain and _HEADING.match(line), plain and _LABEL.match(line)
        if heading:
            level = len(heading.group(1))
            if draft and level > draft:
                continue
            draft = level if _DRAFT.match(heading.group(2)) else 0
        elif label and draft in (0, 7):
            # A draft can have lines of its own that end in a colon; only a bold one ends it.
            if _DRAFT.match(label.group(1) or label.group(2)):
                draft, begun = 7, False
            elif label.group(1):
                draft = 0
        elif plain and draft == 7 and re.match(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$", line):
            # A line above a draft and one below frame it.
            draft = 0 if begun else 7
        else:
            begun = begun or bool(line.strip())
        if not draft:
            out.append(line)
    return "\n".join(out).strip()


def words(text: str) -> int:
    return sum(1 for w in text.split() if any(c.isalnum() for c in w))


def unclear(text: str) -> List[Tuple[str, str]]:
    """What agentm's check for memory cards finds in the first sentence, as (kind,
    word). Nothing when agentm isn't here."""
    import agentm_home
    root = agentm_home.dirs("")
    if not root or not (root[0] / MEMORY_SCRIPTS / "plain_check.py").is_file():
        return []
    sys.path[:0] = [str(root[0] / "scripts"), str(root[0] / MEMORY_SCRIPTS)]
    import plain_check  # type: ignore[import-not-found]
    everyday = frozenset()
    try:  # your own everyday words, which it never flags
        import harness_memory  # type: ignore[import-not-found]
        # Reading an old config makes agentm bring the file up to date; this only reads.
        harness_memory._migrate_config_vault_path = lambda *_: None
        memory = harness_memory.memory_root()
        if memory:
            everyday = plain_check.vault_words(memory)
    except Exception:  # noqa: BLE001 — without them it only flags a word or two more
        pass
    return [(f.kind, f.word) for f in plain_check.check_text("", text, words=everyday)]


def problems(answer: str, most: int, drafts: bool, council: bool) -> List[str]:
    text = without_drafts(answer) if drafts else answer
    out = []
    count = words(text)
    if count >= most:
        out.append(f"It is {count} words long, and it should stay under {most}."
                   + (' A draft doesn\'t count when it is under its own heading that starts with "Draft".'
                      if drafts else ""))
        if council:
            out.append("Give the worst problems a sentence or two, and each of the others one short line with its file "
                       f"and line. Leave no true problem out, even if that keeps it over {most}.")
    found = unclear(text)
    if found:
        kinds = dict.fromkeys(kind for kind, _ in found)
        named = "; ".join(f"{WHAT.get(k, k)}: {', '.join(w for kind, w in found if kind == k)}" for k in kinds)
        out.append(f"Its first sentence has {named}. Start with what you recommend, or what the reader has to decide, "
                   "in everyday words.")
    return out


# ----------------------------------------------------------------- the hook

def shows(answer: str, note: Optional[Path]) -> bool:
    """Whether the answer is the council's, as it stands in its file. A draft may come
    with it, and a line or two that anyone could follow."""
    try:
        graded = _plain(without_drafts(note.read_text(encoding="utf-8"))) if note else ""
    except (OSError, UnicodeDecodeError):
        return False
    before, found, after = _plain(without_drafts(answer)).partition(graded) if graded else ("", "", "")
    return bool(found) and words(before) + words(after) <= A_LINE_OR_TWO and not (before and unclear(before))


def look(payload: Dict[str, Any]) -> Optional[str]:
    """What to change before the answer is shown, or None."""
    event, saved = payload.get("hook_event_name"), payload.get("transcript_path")
    if not saved:
        return None
    if event == "PostToolUse":
        path = council_answer((payload.get("tool_input") or {}).get("command"), payload.get("cwd"), "check")
        response = payload.get("tool_response")
        out = response.get("stdout") if isinstance(response, dict) else response
        if path is None or not str(out or "").startswith("The answer holds."):
            return None
        ending = rules()
        past = history(Path(saved), ending)
        # Someone may have written since the prompt, to say that a sign-in is done. That
        # council is still the prompt's; one they ask for themselves isn't.
        if not (past.last or (past.given and path == past.council)) or event in past.asked:
            return None
        found = problems(path.read_text(encoding="utf-8"), limit(ending), drafts=True, council=True)
        after = "Change council-answer.md, run `council.py check` again, and only then have the evaluator grade it."
    elif event == "Stop":
        # A review still running means that this isn't the answer yet.
        going = [t for t in payload.get("background_tasks") or [] if isinstance(t, dict)
                 and t.get("status") not in ("completed", "failed", "killed", "stopped", "cancelled")]
        if payload.get("stop_hook_active") or going:
            return None
        ending = rules()
        past, answer, most = history(Path(saved), ending), str(payload.get("last_assistant_message") or ""), limit(ending)
        if not past.last or event in past.asked or ("PostToolUse" in past.asked and shows(answer, past.council)):
            return None
        found = problems(answer, most, past.drafts, council=past.council is not None)
        after = "Write the whole answer again with that changed, and say nothing about this check."
    else:
        return None
    if not found:
        return None
    return "\n".join([MARK, *(f"- {f}" for f in found), after])


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        reason = look(payload) if isinstance(payload, dict) else None
        if reason:
            print(json.dumps({"decision": "block", "reason": reason}))
    except Exception as exc:  # noqa: BLE001 — a fault here never keeps an answer from you
        print(f"answer-check: let the answer through: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
