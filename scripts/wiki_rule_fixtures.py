"""Small wikis that both repos' check-wiki.py are run on, so that
check-cross-repo-script-parity.py can compare what the rules do.

Each one is (name, files, extra arguments). A page is there to break a rule, or to
come close without breaking it. Every rule both copies have must report something
on at least one of them; the check fails when a rule has no fixture here.
"""
from __future__ import annotations

NOTE = "> [!NOTE]\n> **Goal:** Do it.\n> **Time:** 5 minutes.\n> **Prereqs:** None.\n\n"
STEPS = "## Steps\n\n1. Run it. See [Flags](Flags).\n"
TABLE = "| Flag | What |\n|---|---|\n| `-v` | Says more. |\n"
WORDS = "One more plain word in a line of prose. "


def _sidebar(*pages: str) -> str:
    return "".join(f"- [{page}]({page})\n" for page in pages)


# Follows every rule. The other wikis are this one with pages added or changed.
GOOD = {
    "wiki/Home.md": "# Home\n\n[Install](Install)\n",
    "wiki/_Sidebar.md": _sidebar("Install", "Flags", "Why"),
    "wiki/how-to/Install.md": f"# Install\n\n{NOTE}{STEPS}",
    "wiki/reference/Flags.md": f"# Flags\n\n{TABLE}",
    "wiki/explanation/Why.md": "# Why\n\nBecause it helps.\n",
    "README.md": "# Tool\n\nSee [the licence](LICENSE).\n",
    "LICENSE": "Free.\n",
}


def _wiki(listed: "list[str]", pages: "dict[str, str]") -> "dict[str, str]":
    """GOOD with these pages (paths under wiki/) added, and `listed` in its sidebar."""
    return {**GOOD, "wiki/_Sidebar.md": GOOD["wiki/_Sidebar.md"] + _sidebar(*listed),
            **{f"wiki/{path}": text for path, text in pages.items()}}


_SHOWN_NOT_USED = "`[x](Nowhere)` and `![x](nowhere.png)`\n\n```md\n[x](Nowhere)\n![x](nowhere.png)\n```\n"

FIXTURES: "list[tuple[str, dict[str, str], list[str]]]" = [
    ("a wiki that follows every rule", GOOD, []),
    ("pages in the wrong place", _wiki(["Loose", "Odd"], {
        "Loose.md": "# Loose\n", "misc/Odd.md": "# Odd\n"}), []),
    ("tutorials and how-tos", _wiki(["No-Note", "No-Goal", "First-Run", "Bad-Run", "No-Steps", "With-Why", "Numbered"], {
        "how-to/No-Note.md": f"# No note\n\n{STEPS}",
        "how-to/No-Goal.md": f"# No goal\n\n> [!NOTE]\n> **Prereqs:** None.\n\n{STEPS}",
        "how-to/First-Run.md": f"<!-- mode: tutorial -->\n# First run\n\n{NOTE}## Step 1 — Go\n\n[Install](Install)\n\n"
                          "## What you learned\n\nIt runs.\n",
        "how-to/Bad-Run.md": "<!-- mode: tutorial -->\n# Bad run\n\n> [!NOTE]\n> **Goal:** Go.\n> **Prereqs:** None.\n\nGo.\n",
        "how-to/No-Steps.md": f"# No steps\n\n{NOTE}Just [do it](Flags).\n",
        "how-to/With-Why.md": f"# With why\n\n{NOTE}## Why\n\nBecause.\n\n{STEPS}\n### Background\n\nLong ago.\n",
        "how-to/Numbered.md": f"# Numbered\n\n{NOTE}## 1. Go\n\n[Flags](Flags)\n"}), []),
    ("getting-started pages", _wiki(["Start-Good", "Start-Late", "Start-None"], {
        "how-to/Start-Good.md": f"<!-- mode: getting-started -->\n# Start\n\n{NOTE}## Why\n\nIt helps.\n\n{STEPS}",
        "how-to/Start-Late.md": f"<!-- mode: getting-started -->\n# Late\n\n{NOTE}{STEPS}\n## Context\n\nToo late.\n",
        "how-to/Start-None.md": f"<!-- mode: getting-started -->\n# None\n\n{NOTE}## Why\n\nIt helps.\n"}), []),
    ("reference pages", _wiki(["Prose", "Late-Table", "Fenced", "Long", "Hybrid", "Orphan"], {
        "reference/Prose.md": "# Prose\n\n" + (WORDS + "\n") * 30,
        "reference/Late-Table.md": "# Late table\n\n" + "Short.\n" * 26 + "\n" + TABLE + "| `-x` | More. |\n" * 20,
        "reference/Fenced.md": "# Fenced\n\n```bash\nrun\n```\n",
        "reference/Long.md": f"# Long\n\n{TABLE}" + "| `-x` | More. |\n" * 40 + "\n" + (WORDS * 8 + "\n") * 16,
        "reference/Hybrid.md": "# Hybrid\n\n## Architecture\n\n" + (WORDS + "\n") * 30 + "\n## Reference\n\n" + TABLE,
        "reference/Orphan.md": f"# Orphan\n\n{TABLE}",
        "explanation/Lists.md": "# Lists\n\n[a](Prose) [b](Fenced) [c](Long) [d](Hybrid)\n"}), []),
    ("explanation pages", _wiki(["Dump", "Drawn", "Noted", "Long-Note"], {
        "explanation/Dump.md": "# Dump\n\nFacts.\n\n| A | B |\n|---|---|\n" + "| 1 | 2 |\n" * 30,
        "explanation/Drawn.md": "# Drawn\n\nA picture.\n\n```text\n" + "box -> box\n" * 30 + "```\n",
        "designs/Noted.md": "# Noted\n\n> [!NOTE]\n> **Status:** launched. " + WORDS * 3 + "\n\nBody.\n",
        "designs/Long-Note.md": "# Long note\n\n> [!NOTE]\n> **Status:** launched. " + WORDS * 9 + "\n\nBody.\n"}), []),
    ("names", _wiki(["Under_Score", "Twin", "twin"], {
        "explanation/Twin.md": "# Twin\n", "designs/twin.md": "# twin\n"}) | {
            "wiki/explanation/Under_Score.md": "# Under score\n"}, []),
    ("links and images", _wiki(["Links", "Shown"], {
        "explanation/Links.md": "# Links\n\n[gone](Nowhere) [file](Flags.md) [part](Flags#a) [out](https://example.com)\n\n"
                           "![gone](nowhere.png) ![there](there.png)\n",
        "explanation/Shown.md": f"# Shown\n\n{_SHOWN_NOT_USED}"}) | {
            "wiki/explanation/there.png": "png\n",
            "README.md": "# Tool\n\n[gone](NOWHERE.md) [there](LICENSE) [part](#tool)\n"}, []),
    ("a README that is left alone", GOOD | {
        "README.md": "# Tool\n\n[gone](NOWHERE.md)\n"}, ["--no-readme"]),
    ("a README the repo opts out", GOOD | {
        "README.md": "# Tool\n\n[gone](NOWHERE.md)\n", ".diataxis.json": '{"include_readme": false}\n'}, []),
    ("no sidebar or Home", {k: v for k, v in GOOD.items() if k not in ("wiki/Home.md", "wiki/_Sidebar.md")}, []),
    ("sidebars", _wiki(["Hidden"], {
        "explanation/Unlisted.md": "# Unlisted\n", "reference/Unlisted-Too.md": f"# Unlisted too\n\n{TABLE}",
        "explanation/Second.md": "# Second\n",
        "explanation/_Sidebar.md": _sidebar("Second") + _SHOWN_NOT_USED,
        "internals/Hidden.md": "# Hidden\n", "internals/_Sidebar.md": _sidebar("Hidden")}) | {
            "wiki/wiki.json": '{"folders": {"how-to": "user", "reference": "user", "explanation": "user",'
                              ' "internals": "unpublished"}}\n'}, []),
    ("folders the repo declares", _wiki(["Join", "Old"], {
        "contributing/Join.md": f"# Join\n\n{STEPS}", "designs/Old.md": "# Old\n"}) | {
            "wiki/wiki.json": '{"folders": {"how-to": "user", "reference": "user", "explanation": "user",'
                              ' "contributing": {"audience": "contributor", "mode": "how-to"}}}\n'}, []),
    ("a wiki.json that can't be used", GOOD | {"wiki/wiki.json": '{"folders": {"how-to": "nobody"}}\n'}, []),
]
