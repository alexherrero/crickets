#!/usr/bin/env python3
"""wiki-restructure.py — move and rename wiki pages, and fix everything that names them.

Give it a list of moves, with paths written from wiki/:

    [{"from": "how-to/Migrate.md", "to": "internals/Migrate-V2.md", "group": "Migrations"}]

`group` is optional: the heading the page is listed under in its new folder's
sidebar and front page. Without one, a page going to an unpublished folder is
listed under the name of the section it left, and any other page joins the end
of its new section's list.

  1. wiki-restructure.py moves.json               writes nothing; prints one
                                                  preview and an approval code
  2. wiki-restructure.py moves.json --apply CODE  makes exactly that change, or
                                                  refuses if the wiki has changed

What it changes, all of it in the preview:

  links      every link to a moved page, in the wiki and the README, and the
             links inside a page that moved. Addresses count when they name this
             repo's main branch; a tag, a commit or another repo is left alone.
  lists      a page that changes folder leaves its old section's sidebars and
             front page and joins the new one's, keeping its label and
             description. A page renamed inside its folder keeps its place.
  mode       a page moving to a folder of mixed pages gets a line naming the
             mode it had, unless that is already the folder's own.
  Home       rebuilt, when wiki.json says it comes from the README.

It lists two things for a person: links from a published page to one that no
longer is, and files outside the wiki that still name an old path.

Exit: 0 preview shown or change made; 1 the result would break the wiki, so no
code is given; 2 the list can't be used, or the code doesn't match. Stdlib only.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import importlib.util
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

if os.name == "nt":  # or Windows looks for git, or any program, in the repository first
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wiki_config  # noqa: E402  (beside this script)

_spec = importlib.util.spec_from_file_location("home_from_readme", HERE / "home-from-readme.py")
readme_home = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(readme_home)

STRUCTURAL = {"home", "_sidebar", "_footer", "readme"}
PAGE_RE = re.compile(r"(?:[A-Za-z0-9][\w-]*/)+[A-Za-z0-9][A-Za-z0-9-]*\.md")
HEADING_RE = re.compile(r"(#{1,6})\s+(.+?)\s*$")
TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
MODE_RE = re.compile(r"<!--\s*mode:\s*[a-z-]+\s*-->", re.IGNORECASE)
CLOSING_RE = re.compile(r"##\s+(?:See also|Related)\b", re.IGNORECASE)
RULE_ROW_RE = re.compile(r"\s*\|[\s|:-]*-{3,}[\s|:-]*$")
# A [[wiki link]], anything home-from-readme.py counts as a link, or an address
# standing by itself.
LINK_RE = re.compile(r"(?P<wikilink>\[\[[^\[\]\n]+\]\](?!\())|" + readme_home.LINK_RE.pattern
                     + r"""|(?P<bare>https?://[^\s<>"'`|()\[\]]*[\w/-])""", readme_home.LINK_RE.flags)
# A list item or table row that starts with a link: a page's entry in a list.
ENTRY_RE = re.compile(r"""(?P<lead>\s*(?:[-*+]|\d+[.)])\s+|\s*\|\s*)(?P<bold>\*\*|)
    (?:\[\[(?P<wikilink>[^\[\]\n]+)\]\]
      |\[(?P<label>(?:[^\[\]]|\[[^\[\]]*\])*)\]\((?P<target>[^\s)]+)[^)]*\))
    (?P=bold)(?P<rest>.*)$""", re.VERBOSE)


GONE = "\0"  # stands where an entry was taken out


class Refused(ValueError):
    """The list of moves can't be used."""


def top(path: str) -> str:
    """The wiki folder a page is in: `how-to` for wiki/how-to/A.md."""
    return path.split("/")[1] if path.count("/") > 1 else ""


def stem(path: str) -> str:
    return posixpath.basename(path)[:-3]


class Wiki:
    """Every wiki page and the README, by path from the repo root."""

    def __init__(self, root: Path, repo: str, pages: "dict[str, str]"):
        self.root, self.repo, self.pages = root, repo, pages
        self.names = {stem(p).lower(): p for p in pages if p.startswith("wiki/")
                      and (p == "wiki/Home.md" or stem(p).lower() not in STRUCTURAL)}
        self.file_re = re.compile(re.escape(repo) + r"/(?:blob|raw|edit)/(?:main|HEAD)/(.+)")

    def find(self, target: str, page: str) -> "tuple[str, str] | None":
        """How a link on `page` is written (name, path, wiki or file) and the page
        it leads to, or None when it leads somewhere else, or nowhere."""
        bare = target.partition("#")[0]
        if not bare:
            return None
        if self.repo:
            if bare.startswith(self.repo + "/wiki/"):
                found = self.names.get(bare[len(self.repo) + 6:].lower())
                return ("wiki", found) if found else None
            address = self.file_re.fullmatch(bare)
            if address:
                return ("file", address.group(1)) if address.group(1) in self.pages else None
        if readme_home.ELSEWHERE_RE.match(bare):
            return None
        if "/" in bare or bare.endswith(".md"):
            path = posixpath.normpath(posixpath.join(posixpath.dirname(page), bare))
            for candidate in (path, path + ".md"):
                if candidate in self.pages:
                    return "path", candidate
        if page.startswith("wiki/") and "/" not in bare:
            name = bare[:-3] if bare.endswith(".md") else bare
            found = self.names.get(name.strip().replace(" ", "-").lower())
            return ("name", found) if found else None
        return None

    def leads_to(self, target: str, page: str) -> str:
        """The page a link leads to, or ''."""
        found = self.find(target, page)
        return found[1] if found else ""

    def asset(self, bare: str, page: str) -> "str | None":
        """The file, not a page, that a relative link leads to."""
        path = posixpath.normpath(posixpath.join(posixpath.dirname(page), bare))
        is_file = not path.startswith("..") and path not in self.pages and (self.root / path).exists()
        return path if is_file else None

    def links(self, page: str):
        """(line number, target) for each link on a page."""
        lines = self.pages[page].split("\n")
        for start, end in readme_home.blocks_of_text(lines):
            block = "\n".join(lines[start:end])
            for m in LINK_RE.finditer(block):
                line = start + 1 + block.count("\n", 0, m.start())
                if m.group("wikilink"):
                    yield line, re.split(r"\\?\|", m.group("wikilink")[2:-2])[-1]
                elif not m.group("ticks"):
                    yield line, m.group("bare") or m.group("target")
                    for inner in readme_home.INNER_IMAGE_RE.finditer(m.group("open") or ""):
                        yield line, inner.group(2)

    def dead(self) -> "Counter[tuple[str, str]]":
        """Links that lead to no page and no file, as (page, target)."""
        out: "Counter[tuple[str, str]]" = Counter()
        for page in self.pages:
            for _, target in self.links(page):
                bare = target.partition("#")[0]
                if not bare or self.find(target, page):
                    continue
                address = self.file_re.fullmatch(bare) if self.repo else None
                if self.repo and bare.startswith(self.repo + "/wiki/"):
                    lost = True
                elif address:
                    lost = address.group(1).startswith("wiki/") and address.group(1).endswith(".md")
                else:
                    lost = not (readme_home.ELSEWHERE_RE.match(bare) or self.asset(bare, page))
                if lost:
                    out[page, target] += 1
        return out


# ── links ───────────────────────────────────────────────────────────────────

class Rewriter:
    """Rewrites the links of `wiki` for a set of moves, {old path: new path}."""

    def __init__(self, wiki: Wiki, moves: "dict[str, str]", unpublished: "tuple[str, ...]"):
        self.wiki, self.moves, self.unpublished = wiki, moves, unpublished
        paths = "|".join(re.escape(p) for p in sorted(moves, key=len, reverse=True))
        address = re.escape(wiki.repo) + r"/(?:blob|raw|edit)/(?:main|HEAD)/|" if wiki.repo else ""
        self.path_re = re.compile(rf"({address}(?<![\w/.:-])(?:\./)?)({paths})(?![\w-])") if moves else None

    def target(self, target: str, page: str, new_page: str) -> str:
        bare, mark, anchor = target.partition("#")
        folder, new_folder = posixpath.dirname(page), posixpath.dirname(new_page)
        found = self.wiki.find(target, page)
        if not found:
            if folder != new_folder and bare and not readme_home.ELSEWHERE_RE.match(bare):
                asset = self.wiki.asset(bare, page)
                if asset:
                    return posixpath.relpath(asset, new_folder or ".") + mark + anchor
            return target
        kind, old = found
        new = self.moves.get(old, old)
        if kind == "path":
            if new == old and folder == new_folder:
                return target
            path = posixpath.relpath(new, new_folder or ".")
            return (path if bare.endswith(".md") else path[:-3]) + mark + anchor
        if new == old or kind == "file":  # path_re has already done a file's address
            return target
        if kind == "wiki":
            where = f"/blob/HEAD/{new}" if top(new) in self.unpublished else f"/wiki/{stem(new)}"
            return self.wiki.repo + where + mark + anchor
        if stem(new) == stem(old):
            return target
        return stem(new) + (".md" if bare.endswith(".md") else "") + mark + anchor

    def _link(self, m: "re.Match[str]", page: str, new_page: str) -> str:
        if m.group("ticks"):
            return m.group(0)
        if m.group("wikilink"):
            label, bar, name = re.match(r"(?:(.*?)(\\?\|))?(.*)", m.group("wikilink")[2:-2]).groups()
            new = self.target(name, page, new_page)
            return m.group(0) if new == name else f"[[{label or name}{bar or '|'}{new}]]"
        if m.group("bare"):
            return self.target(m.group("bare"), page, new_page)
        opening = readme_home.INNER_IMAGE_RE.sub(
            lambda i: i.group(1) + self.target(i.group(2), page, new_page), m.group("open"))
        return opening + self.target(m.group("target"), page, new_page)

    def text(self, text: str, page: str, new_page: str) -> str:
        if self.path_re:
            text = self.path_re.sub(lambda m: m.group(1) + self.moves[m.group(2)], text)
        lines = text.split("\n")
        for start, end in readme_home.blocks_of_text(lines):
            block = "\n".join(lines[start:end])
            lines[start:end] = LINK_RE.sub(lambda m: self._link(m, page, new_page), block).split("\n")
        return "\n".join(lines)


# ── lists ───────────────────────────────────────────────────────────────────

class Entry:
    """One page's entry in a sidebar or front page: lines[start:end]."""

    def __init__(self, lines: "list[str]", start: int, m: "re.Match[str]"):
        self.start, self.end = start, start + 1
        self.row, self.bold = "|" in m.group("lead"), bool(m.group("bold"))
        if m.group("wikilink"):
            parts = re.split(r"\\?\|", m.group("wikilink"))
            self.label, self.target = parts[0], parts[-1]
        else:
            self.label, self.target = m.group("label"), m.group("target")
        rest = m.group("rest").strip()
        if self.row:
            beside, *cells = re.split(r"(?<!\\)\|", re.sub(r"(?<!\\)\|$", "", rest))
            self.cells = 1 + len(cells)
            self.about = " ".join(filter(None, [beside.strip(), *(c.strip() for c in cells[:1])]))
            return
        indent = len(lines[start]) - len(lines[start].lstrip())
        for line in lines[start + 1:]:
            if (len(line) - len(line.lstrip()) <= indent or not line.strip()
                    or re.match(r"\s*(?:[-*+]|\d+[.)])\s", line)):
                break
            rest += " " + line.strip()
            self.end += 1
        self.about = re.sub(r"^(?:—|–|-|:)\s*", "", rest)


def entries(wiki: Wiki, page: str) -> "list[tuple[str, Entry]]":
    """(page listed, its entry) for each entry in a sidebar, or in a front page's
    list. A link under "See also" is a pointer to follow, not a place in the list."""
    lines = wiki.pages[page].split("\n")
    out = []
    for i, line in readme_home.outside_fences(lines):
        if CLOSING_RE.match(line) and stem(page) != "_Sidebar":
            break
        m = ENTRY_RE.match(line)
        if m:
            entry = Entry(lines, i, m)
            listed = wiki.leads_to(entry.target, page)
            if listed:
                out.append((listed, entry))
    return out


def blocks(lines: "list[str]") -> "list[tuple[int, int, int]]":
    """(start, end, heading level) of each heading with what is under it; level 0
    is the part before the first heading."""
    starts = [(0, 0)] + [(i, len(m.group(1))) for i, line in readme_home.outside_fences(lines)
                         for m in [HEADING_RE.match(line)] if m]
    ends = [at for at, _ in starts[1:]] + [len(lines)]
    return [(at, end, level) for (at, level), end in zip(starts, ends)]


def drop_entries(wiki: Wiki, page: str, gone: "set[str]") -> None:
    """Take the entries of `gone` pages out of a page's lists, leaving GONE there."""
    lines = wiki.pages[page].split("\n")
    for listed, e in reversed(entries(wiki, page)):
        if listed in gone:
            lines[e.start:e.end] = [GONE]
    wiki.pages[page] = "\n".join(lines)


def clear_gone(wiki: Wiki, page: str) -> None:
    """Drop each GONE, with any table or heading that has nothing left under it.
    This waits until the new entries are in, since one may refill a section."""
    lines = wiki.pages[page].split("\n")
    if GONE not in lines:
        return
    kept: "list[tuple[int, list[str], bool]]" = []
    for start, end, level in blocks(lines):
        body = [line for line in lines[start:end] if line != GONE]
        touched = len(body) < end - start
        kept.append((level, _tidy(body) if touched else body, touched))
    for i in range(len(kept) - 1, -1, -1):
        level, body, touched = kept[i]
        parent = i + 1 < len(kept) and kept[i + 1][0] > level
        if (touched and level > 1 and not parent and "](" not in body[0]
                and not any(line.strip() for line in body[1:])):
            del kept[i]
            above = next((j for j in range(i - 1, -1, -1) if kept[j][0] < level), None)
            if above is not None:  # it may have nothing under it now either
                kept[above] = (*kept[above][:2], True)
    wiki.pages[page] = "\n".join(line for _, body, _ in kept for line in body)


def _tidy(lines: "list[str]") -> "list[str]":
    """Without a table that has lost all its rows, or a doubled blank line."""
    out: "list[str]" = []
    for i, line in enumerate(lines):
        if (RULE_ROW_RE.match(line) and out and out[-1].lstrip().startswith("|")
                and not (i + 1 < len(lines) and lines[i + 1].lstrip().startswith("|"))):
            out.pop()
        elif line.strip() or not out or out[-1].strip():
            out.append(line)
    return out


def front_page(wiki: Wiki, folder: str) -> str:
    """A folder's own page, such as wiki/how-to/How-To.md, or ''."""
    return next((p for p in wiki.pages if p.count("/") == 2 and top(p) == folder
                 and stem(p).lower() == folder.lower()), "")


def _names(heading: str, wiki: Wiki, front: str, folder: str, place: str) -> bool:
    """Whether a sidebar heading is a folder's: it links to the folder's front
    page, or it is the folder's name or that page's title."""
    link = LINK_RE.search(heading)
    if link:
        return bool(front and link.group("target") and wiki.leads_to(link.group("target"), place) == front)
    title = TITLE_RE.search(wiki.pages.get(front, ""))
    text, *names = (re.sub(r"[\W_]+", "", name).casefold()
                    for name in (heading, folder, title.group(1) if title else ""))
    return bool(text) and text in names


def add_entry(wiki: Wiki, place: str, page: str, label: str, about: str, target: str, group: str) -> None:
    """List `page` on `place`, a sidebar or its folder's front page: under the
    heading `group`, or at the end of the folder's list."""
    ending = "\n" if wiki.pages[place].endswith("\n") else ""
    lines = wiki.pages[place].rstrip("\n").split("\n")
    parts, sidebar = blocks(lines), stem(place) == "_Sidebar"
    start, end, level, section = 0, len(lines), 1, False
    if sidebar:  # only the part under the folder's own heading, when it has one
        for i, (at, _, depth) in enumerate(parts):
            if depth and _names(lines[at], wiki, front_page(wiki, top(page)), top(page), place):
                start, level, section = at, depth, True
                end = next((p[0] for p in parts[i + 1:] if p[2] <= depth), end)
                break
    else:
        end = next((at for at, _, _ in parts if CLOSING_RE.match(lines[at])), end)

    heading = next((p for p in parts if group and start <= p[0] < end and p[2] > level and
                    HEADING_RE.match(lines[p[0]]).group(2).casefold() == group.casefold()), None)
    if heading:
        start, end = heading[:2]
    here = [e for listed, e in entries(wiki, place) if start <= e.start < end
            and (section or heading or top(listed) == top(page))]
    if here and (heading or not group):
        at, new = here[-1].end, [_line(here[-1], label, about, target)]
    else:
        at = end
        while at > start + 1 and not lines[at - 1].strip():
            at -= 1
        new = [_line(None, label, "", target)] if sidebar else [
            "", "| Page | What it covers |", "|---|---|", _table_row(label, about, target, 2)]
        if group and not heading:
            new = ["", "#" * (level + 1) + " " + group, *new]
    lines[at:at] = new
    wiki.pages[place] = "\n".join(lines) + ending


def _table_row(label: str, about: str, target: str, cells: int) -> str:
    about = re.sub(r"(?<!\\)\|", r"\\|", about[:1].upper() + about[1:])
    return "| " + " | ".join(([f"[{label}]({target})", about] + [""] * cells)[:cells]) + " |"


def _line(like: "Entry | None", label: str, about: str, target: str) -> str:
    """An entry written the way the one above it is."""
    if like and like.row:
        return _table_row(label, about, target, like.cells)
    bold = "**" if like and like.bold else ""
    return f"- {bold}[{label}]({target}){bold}" + (f" — {about}" if about else "")


# ── the restructure ─────────────────────────────────────────────────────────

def read_pages(root: Path) -> "dict[str, str]":
    if not (root / "wiki").is_dir():
        raise Refused(f"{root} has no wiki/ folder")
    try:
        return {p.relative_to(root).as_posix(): p.read_bytes().decode("utf-8")
                for p in [*sorted((root / "wiki").rglob("*.md")), root / "README.md"] if p.is_file()}
    except (OSError, UnicodeDecodeError) as exc:
        raise Refused(f"a page can't be read: {exc}") from exc


def repo_address(root: Path) -> str:
    """https://github.com/owner/repo, from wiki.json or the origin remote, or ''."""
    named = wiki_config.home_from_readme(root / "wiki")
    if named:
        return named
    url = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"],
                         capture_output=True, text=True).stdout.strip()
    m = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url)
    return f"https://github.com/{m.group(1)}" if m else ""


def read_moves(path: str, wiki: Wiki) -> "tuple[dict[str, str], dict[str, str]]":
    """({old path: new path}, {new path: group}), checked against the wiki."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Refused(f"{path} can't be read as JSON: {exc}") from exc
    if not isinstance(raw, list) or not raw:
        raise Refused(f"{path} must hold a list of at least one move")
    folders = wiki_config.folder_modes(wiki.root / "wiki")
    moves: "dict[str, str]" = {}
    groups: "dict[str, str]" = {}
    for item in raw:
        if not (isinstance(item, dict) and {"from", "to"} <= set(item) <= {"from", "to", "group"}
                and all(isinstance(v, str) and v.strip() and "\n" not in v for v in item.values())):
            raise Refused(f"each move needs `from` and `to`, and may have `group`: {item!r}")
        for value in (item["from"], item["to"]):
            if not PAGE_RE.fullmatch(value):
                raise Refused(f"{value!r} isn't a page in a wiki folder, like how-to/Install.md")
            if stem(value).lower() in STRUCTURAL or re.fullmatch(r"([^/]+)/\1\.md", value, re.IGNORECASE):
                raise Refused(f"{value} is a folder's front page, or a page every wiki needs")
        old, new = "wiki/" + item["from"], "wiki/" + item["to"]
        if old not in wiki.pages:
            raise Refused(f"{old} doesn't exist")
        if old in moves:
            raise Refused(f"{old} is listed twice")
        if new in wiki.pages or new in moves.values():
            raise Refused(f"{new} is already taken")
        if top(new) not in folders:
            raise Refused(f"`{top(new)}` isn't one of the wiki's folders: {', '.join(folders)}. "
                          "A new folder is declared in wiki/wiki.json first")
        moves[old] = new
        if "group" in item:
            if top(old) == top(new):
                raise Refused(f"{old} stays in its folder, so it keeps its place there; take out `group`")
            groups[new] = item["group"].strip()
    after: "dict[str, str]" = {}
    for page in wiki.pages:
        name = stem(moves.get(page, page)).lower()
        if page.startswith("wiki/") and name not in STRUCTURAL:
            if name in after and {page, after[name]} & set(moves):
                raise Refused(f"{after[name]} and {page} would have the same name; GitHub's wiki "
                              "finds a page by its name, whatever its folder")
            after[name] = page
    return moves, groups


def is_mixed(root: Path, folder: str) -> bool:
    """True when a folder's name and wiki.json don't say what mode its pages are."""
    entry = wiki_config.load(root / "wiki").get("folders", {}).get(folder)
    return not (isinstance(entry, dict) and "mode" in entry) and (
        folder == "internals" or folder not in wiki_config.DEFAULT_MODES)


def restructure(old: Wiki, moves: "dict[str, str]", groups: "dict[str, str]") -> Wiki:
    """The wiki and README as they will be."""
    unpublished = wiki_config.unpublished(old.root / "wiki")
    modes = wiki_config.folder_modes(old.root / "wiki")
    rewriter = Rewriter(old, moves, unpublished)
    new = Wiki(old.root, old.repo, {moves.get(p, p): rewriter.text(text, p, moves.get(p, p))
                                    for p, text in old.pages.items()})
    pages = new.pages

    movers = {b: a for a, b in moves.items() if top(a) != top(b)}  # these change folder
    for page, was in movers.items():
        if (is_mixed(old.root, top(page)) and modes[top(page)] != modes[top(was)]
                and not MODE_RE.search(pages[page])):
            head = re.match(r"---\n.*?\n---\n", pages[page], re.DOTALL)
            at = head.end() if head else 0
            pages[page] = f"{pages[page][:at]}<!-- mode: {modes[top(was)]} -->\n{pages[page][at:]}"

    fronts = {folder: front_page(new, folder) for pair in movers.items() for folder in map(top, pair)}
    sidebars = [p for p in pages if stem(p) == "_Sidebar"]
    carried: "dict[str, dict[str, tuple[str, str, str]]]" = {p: {} for p in movers}
    every_front = filter(None, dict.fromkeys(front_page(new, top(p)) for p in pages if p.count("/") > 1))
    places = [*every_front, *sidebars]
    for place in places:
        for listed, entry in entries(new, place):
            if listed in movers:
                carried[listed].setdefault(stem(place), (entry.label, entry.about, place))
        # A front page of neither folder keeps its link to a page, unless the page is hidden now.
        drop_entries(new, place, {p for p, was in movers.items() if top(p) != top(place) and (
            place in sidebars or top(place) == top(was)
            or top(p) in unpublished and top(place) not in unpublished)})

    plain = Rewriter(new, {}, unpublished)
    for page, was in movers.items():
        front, left, hidden = fronts[top(page)], fronts[top(was)], top(page) in unpublished
        title = TITLE_RE.search(pages[page])
        own = (title.group(1) if title else stem(page), "", page)
        in_sidebar = carried[page].get("_Sidebar")
        label, about, source = carried[page].get(stem(left) if left else "") or in_sidebar or own
        section = TITLE_RE.search(pages.get(left, ""))
        group = groups.get(page) or ((section.group(1) if section else top(was)) if hidden else "")
        for place in filter(None, [front, f"wiki/{top(page)}/_Sidebar.md", *([] if hidden else ["wiki/_Sidebar.md"])]):
            if place not in pages or page in {listed for listed, _ in entries(new, place)}:
                continue
            if place == front:
                target = posixpath.relpath(page, posixpath.dirname(front)) if hidden else stem(page)
                add_entry(new, place, page, label, plain.text(about, source, front), target, group)
            else:
                name, about_it, source_of_it = in_sidebar or (label, "", place)
                add_entry(new, place, page, name, plain.text(about_it, source_of_it, place), stem(page), group)

    for place in places:
        clear_gone(new, place)

    for was in moves:  # a component's folder with only its sidebar left
        folder = posixpath.dirname(was)
        if folder.count("/") > 1 and [p for p in pages if p.startswith(folder + "/")] == [folder + "/_Sidebar.md"]:
            del pages[folder + "/_Sidebar.md"]
    if wiki_config.home_from_readme(old.root / "wiki") and "README.md" in pages:
        pages["wiki/Home.md"] = readme_home.home_from(pages["README.md"], old.repo)
    return Wiki(old.root, old.repo, pages)


# ── the preview ─────────────────────────────────────────────────────────────

def diff(old: Wiki, new: Wiki, moves: "dict[str, str]") -> str:
    came_from = {b: a for a, b in moves.items()}
    out = []
    for page in sorted({*(moves.get(p, p) for p in old.pages), *new.pages}):
        was = came_from.get(page, page)
        before, after = old.pages.get(was, ""), new.pages.get(page, "")
        if was != page:
            out.append(f"rename {was} => {page}\n")
        for line in difflib.unified_diff(before.splitlines(True), after.splitlines(True), "a/" + was,
                                         "b/" + page if page in new.pages else "/dev/null"):
            out.append(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
    return "".join(out)


def to_judge(old: Wiki, new: Wiki, moves: "dict[str, str]") -> "list[str]":
    """Links from a published page to a page that stops being published."""
    unpublished = wiki_config.unpublished(old.root / "wiki")
    hidden = {b for a, b in moves.items() if top(b) in unpublished and top(a) not in unpublished}
    built = wiki_config.home_from_readme(old.root / "wiki")
    return list(dict.fromkeys(
        f"  {page}:{n}: {target}" for page in sorted(new.pages)
        if top(page) not in unpublished and not (built and page == "wiki/Home.md")
        for n, target in new.links(page) if new.leads_to(target, page) in hidden))


def still_named(root: Path, moves: "dict[str, str]") -> "list[str]":
    """Files that aren't wiki pages and still hold an old path."""
    found = subprocess.run(["git", "-C", str(root), "grep", "-nIF", *(x for p in moves for x in ("-e", p[5:])),
                            "--", ".", ":(exclude)wiki/*.md", ":(exclude)README.md"],
                           capture_output=True, text=True, errors="replace")
    if found.returncode > 1:
        return ["  not checked: this folder isn't a git repository"]
    where: "dict[str, list[str]]" = {}
    for line in found.stdout.splitlines():
        name, number, _ = line.split(":", 2)
        where.setdefault(name, []).append(number)
    return [f"  {name}: line {', '.join(numbers)}" for name, numbers in where.items()]


def lint(wiki: Wiki) -> "Counter[tuple[str, str]]":
    """The hard issues check-wiki.py finds in a copy of this wiki, as (page, issue).
    Images are left to dead(): one kept outside wiki/ isn't in the copy."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp).resolve()
        shutil.copytree(wiki.root / "wiki", copy / "wiki", ignore=shutil.ignore_patterns("*.md"))
        for page, text in wiki.pages.items():
            (copy / page).parent.mkdir(parents=True, exist_ok=True)
            (copy / page).write_bytes(text.encode("utf-8"))
        run = subprocess.run([sys.executable, str(HERE / "check-wiki.py"), "--strict", "--no-readme",
                              "--root", str(copy / "wiki")], capture_output=True, text=True, cwd=copy)
    if "check-wiki: " not in run.stderr or run.returncode not in (0, 1):
        raise Refused(f"check-wiki.py didn't finish: {run.stderr.strip()[-400:]}")
    return Counter((m.group(2), f"{m.group(3)} {m.group(1)}") for m in re.finditer(
        r"^ERROR: (\[(?!r\])\w+\]) (.+?):\d+: (.*)$", run.stderr, re.MULTILINE))


def broken(old: Wiki, new: Wiki, moves: "dict[str, str]") -> str:
    """What the change would break that wasn't broken before, or ''."""
    names = {f"`{stem(a)}`": f"`{stem(b)}`" for a, b in moves.items()}

    def moved(found: "Counter[tuple[str, str]]") -> "Counter[tuple[str, str]]":
        return Counter({(moves.get(page, page), re.sub(r"`[^`]+`", lambda m: names.get(m.group(), m.group()), what)): n
                        for (page, what), n in found.items()})
    out = [f"  {page}: `{target}` leads nowhere" for page, target in sorted(new.dead() - moved(old.dead()))]
    hard = lint(new)
    return "\n".join(out + [f"  {page}: {what}" for page, what in sorted(hard - moved(lint(old)) if hard else [])])


def make(old: Wiki, new: Wiki, moves: "dict[str, str]") -> None:
    for was, page in moves.items():
        (old.root / page).parent.mkdir(parents=True, exist_ok=True)
        os.rename(old.root / was, old.root / page)
    before = {moves.get(p, p): text for p, text in old.pages.items()}
    for page in set(before) - set(new.pages):
        (old.root / page).unlink()
    for page, text in new.pages.items():
        if before.get(page) != text:
            (old.root / page).write_bytes(text.encode("utf-8"))
    for was in moves:
        folder = (old.root / was).parent
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(prog="wiki-restructure", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("moves", help="the JSON file listing the moves")
    parser.add_argument("--repo-root", default=".", help="the repo to work on (default: the current directory)")
    parser.add_argument("--apply", metavar="CODE", help="make the change that the preview with this code showed")
    args = parser.parse_args(argv)

    root = Path(args.repo_root).resolve()
    try:
        old = Wiki(root, repo_address(root), read_pages(root))
        moves, groups = read_moves(args.moves, old)
        new = restructure(old, moves, groups)
        change, judge, named = diff(old, new, moves), to_judge(old, new, moves), still_named(root, moves)
        problems = broken(old, new, moves)
    except (Refused, wiki_config.ConfigError) as exc:
        print(f"wiki-restructure: {exc}", file=sys.stderr)
        return 2
    if problems:
        print("wiki-restructure: this would break the wiki, so nothing was written:\n" + problems, file=sys.stderr)
        return 1

    preview = change + f"\n{len(moves)} page(s) moved or renamed.\n"
    if not old.repo:
        preview += "This repo's address isn't known, so full github.com addresses were left alone.\n"
    if judge:
        preview += ("\nPublished pages that link to a page readers can no longer open on the wiki. "
                    "Decide whether each link stays:\n" + "\n".join(judge) + "\n")
    if named:
        preview += "\nOther files that still name an old path, left as they are:\n" + "\n".join(named) + "\n"
    code = hashlib.sha256(preview.encode("utf-8")).hexdigest()[:12]
    if args.apply is None:
        print(f"{preview}\nNothing has been written. To make this change: --apply {code}")
        return 0
    if args.apply != code:
        print("wiki-restructure: this isn't the change that preview showed, because the wiki or the "
              "list has changed since. Nothing was written; run it again without --apply", file=sys.stderr)
        return 2
    try:
        make(old, new, moves)
    except OSError as exc:
        print(f"wiki-restructure: stopped part way: {exc}. `git status` shows what changed", file=sys.stderr)
        return 2
    print(f"wiki-restructure: {len(moves)} page(s) moved or renamed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
