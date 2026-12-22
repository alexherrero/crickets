#!/usr/bin/env python3
"""wiki_context.py — what wiki-author and the documenter ask agentm for.

    wiki_context.py context [--cwd DIR | --project SLUG]
    wiki_context.py repos

`context` names the notes to read before writing a page: the operator's voice
lessons, the project's own voice lessons, and the project's design records.
One `<kind>\\t<path>` line each, where kind is `voice`, `project-voice` or
`design`. It prints paths, not contents, so the caller reads only what the page
needs.

`repos` lists the repos agentm knows, one `<slug>\\t<root>\\t<wiki>` line each.

agentm is optional. When it is absent, too old, or has no vault, both verbs say
"no vault" on stderr, print nothing on stdout and exit 1, and the caller works
in the current repo alone. Neither verb looks for agentm in the current
directory: a repo that happens to hold a scripts/harness_memory.py is not one.

Exit codes:
    0 — answered (`context` may print nothing: a vault with no notes yet)
    1 — no vault: carry on with the current repo only
    2 — a usage error; for `context`, also a vault that names no home for this
        project, with the operator's own voice lessons still printed
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_VAULT_LAYOUT = _HERE.parent / "skills" / "wiki-author" / "scripts" / "vault_layout.py"

NO_VAULT = 1
NO_PROJECT = 2


def _load(name: str, path: Path):
    """A sibling file as a module, by path: a bare import could reach a module
    of the same name in another plugin or in agentm."""
    key = f"crickets_wiki_{name}"
    module = sys.modules.get(key)
    if module is None:
        spec = importlib.util.spec_from_file_location(key, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        spec.loader.exec_module(module)
    return module


def _no_vault(reason: str) -> int:
    print(f"[wiki_context] no vault: {reason}", file=sys.stderr)
    return NO_VAULT


def _notes(kind: str, directory: "Path | None") -> "list[tuple[str, Path]]":
    if directory is None or not directory.is_dir():
        return []
    return [(kind, p) for p in sorted(directory.glob("*.md"))]


def context(cwd: "str | None", project: "str | None") -> int:
    homes = _load("project_homes", _HERE / "project_homes.py")
    layout = _load("vault_layout", _VAULT_LAYOUT)
    rc, designs, reason = homes.ask_home("designs", cwd=cwd, project=project)
    if homes._find(homes._SEAM_NAME) is None:
        return _no_vault(reason)
    root = layout.resolve_memory_root()
    if root is None:
        return _no_vault("agentm has no vault configured")
    found = _notes("voice", layout.global_wiki_style_dir_if_present(root))
    if designs is not None:
        # The project's home is agentm's answer; its voice lessons sit beside
        # its designs.
        found += _notes("project-voice", designs.parent / "wiki-style")
        found += _notes("design", designs)
    for kind, path in found:
        print(f"{kind}\t{path}")
    if rc != 0:
        print(f"[wiki_context] no project: {reason}", file=sys.stderr)
        return NO_PROJECT
    return 0


def repos() -> int:
    config = _load("wiki_watch_config", _HERE / "wiki_watch_config.py")
    if config.find_registry_script() is None:
        return _no_vault("agentm is not installed")
    listed = config.list_repos_via_registry()
    if not listed:
        return _no_vault("agentm lists no repos")
    for repo in listed:
        root = repo.get("root_path") or ""
        wiki = repo.get("wiki_path") or (str(Path(root) / "wiki") if root else "")
        print(f"{repo.get('slug', '')}\t{root}\t{wiki}")
    return 0


def main(argv: "list[str] | None" = None) -> int:
    p = argparse.ArgumentParser(prog="wiki_context.py", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="verb", required=True)
    c = sub.add_parser("context", help="name the notes to read before writing a page")
    where = c.add_mutually_exclusive_group()
    where.add_argument("--cwd", default=None, help="the repo being documented (default: cwd)")
    where.add_argument("--project", default=None, help="a project agentm knows, by slug")
    sub.add_parser("repos", help="list the repos agentm knows")
    ns = p.parse_args(argv)
    return repos() if ns.verb == "repos" else context(ns.cwd, ns.project)


if __name__ == "__main__":
    sys.exit(main())
