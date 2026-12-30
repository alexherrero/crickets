#!/usr/bin/env python3
"""Shared model + parsing for the crickets `src/` source-of-truth tree.

Used by `scripts/lint_src.py` (validation) and `scripts/generate.py` (emission)
so the two share one parser. Requires PyYAML (CI installs it).
"""
from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover — callers guard before parsing
    yaml = None  # type: ignore

KIND_ENUM = {
    "skill", "agent", "hook", "command", "mcp-server", "status-line",
    "output-style", "workflow", "rule", "snippet", "settings-fragment",
}
HOST_ENUM = {"claude-code", "antigravity"}

# kind -> (glob relative to a group dir, fn(manifest_path) -> primitive name)
PRIMITIVE_KINDS = {
    "skill": ("skills/*/SKILL.md", lambda p: p.parent.name),
    "hook": ("hooks/*/hook.md", lambda p: p.parent.name),
    "agent": ("agents/*.md", lambda p: p.stem),
    "command": ("commands/*.md", lambda p: p.stem),
    "output-style": ("output-styles/*.md", lambda p: p.stem),
    "rule": ("rules/*.md", lambda p: p.stem),
    "snippet": ("snippets/*.md", lambda p: p.stem),
}
# kind -> the hosts whose emitter actually turns that kind into real output
# (R2.1 / cricketsBuild#1). A primitive's `supported_hosts:` frontmatter is a
# CLAIM; this table is the corresponding fact, read from each emitter's own
# dispatch (scripts/emit_claude.py, scripts/emit_antigravity.py). Kept in
# sync manually — when an emitter's dispatch gains or drops a kind for a
# host, update this table in the same change; `lint_src.py` fails a primitive
# whose `supported_hosts` names a host not listed here for its kind.
KIND_HOST_EXPRESSIBLE: dict[str, frozenset[str]] = {
    "skill": frozenset({"claude-code", "antigravity"}),
    "agent": frozenset({"claude-code", "antigravity"}),
    "command": frozenset({"claude-code", "antigravity"}),
    "hook": frozenset({"claude-code", "antigravity"}),
    "mcp-server": frozenset({"claude-code", "antigravity"}),
    "output-style": frozenset({"claude-code", "antigravity"}),
    "rule": frozenset({"claude-code", "antigravity"}),
    # emit_claude.py explicitly drops snippet ("Claude has no instruction-file
    # primitive") — a deliberate, logged coverage gap, not a bug.
    "snippet": frozenset({"antigravity"}),
}

# A hook folder holding this file carries code that Claude Code runs itself: a
# panel, a slash command answered without a model, a check on a prompt. The
# Claude emitter lists it under `modules` in the plugin's hooks.json. Exactly
# this name counts; its tests (`*.test.ts`, `*.test.tsx`) stay in src/.
HOOK_CODE = "register.tsx"

KNOWN_KIND_DIRS = {"skills", "hooks", "agents", "commands", "snippets", "mcp", "output-styles", "rules", "scripts", "templates", "reference"}
# `scripts/`, `templates/`, and `reference/` are NOT primitive kinds — they're
# group-level asset dirs copied verbatim into the emitted plugin (e.g. code-review's
# cross-review.sh; wiki-maintenance's wiki-sync.yml + section-template library;
# conventions' reference/gate-inventory.md). Listed here so lint doesn't flag it as
# an unexpected kind folder. `reference/` docs are deliberately NOT primitives (no
# name/description/kind/supported_hosts/version frontmatter required) — they are
# objective house facts a rule cites, not a lifecycle-bearing thing to install/
# enable/update on its own (crickets-conventions.md's "cited, not gated").


def read_frontmatter(path: Path):
    """Return the parsed YAML frontmatter dict, or None if the file has none."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return None
    return yaml.safe_load(m.group(1)) or {}


def strip_frontmatter(text: str) -> str:
    """Return `text` with a leading YAML frontmatter block removed, or `text`
    unchanged if it has none. Mirrors `read_frontmatter`'s own delimiter match."""
    m = re.match(r"^---\n.*?\n---\n?", text, re.S)
    return text[m.end():] if m else text


# opinion-consumer markdown-prose grammar (PLAN-opinion-consumer-grammar task 2).
# A primitive that is genuine cross-plugin reuse of an opinion (its `opinions:`
# name does NOT `implements:` the primitive's own capability) declares the name
# in `opinions:` and marks the splice point in its own body with an HTML-comment
# pair, `<!-- opinion:<name> --> ... <!-- /opinion:<name> -->`. At emit time the
# marked block's contents are replaced with the committed snapshot's body (never
# a live agentm read — see scripts/check-opinion-snapshot-parity.py). A
# self-provider primitive (its opinion `implements:` itself) declares `opinions:`
# too, but has no marker in its body — it stays hardwired prose, honesty-checked
# separately, and this function is a no-op for it (no marker to replace).
_OPINION_SNAPSHOTS_DIR = Path(__file__).resolve().parent / "opinion-snapshots"


def find_agentm_opinions_dir() -> Path | None:
    """Locate agentm's opinions/ dir via path-fallback, or None. Shared by
    every opinion-honesty gate that needs a live agentm read (verification
    only -- never generate.py's build path, which reads only the committed
    snapshot store above).

    Mirrors development-lifecycle's agentm_bridge.py `_find_capability_resolver`
    candidate order (formerly find_capability.py, merged in CONS-2 task 2):
      1. $AGENTM_SCRIPTS_DIR/../opinions   (explicit override)
      2. <this-script-dir>/../opinions     (co-located install)
      3. ~/Antigravity/agentm/opinions     (conventional clone)
    """
    here = Path(__file__).resolve().parent
    candidates: list[Path] = []
    env_dir = os.environ.get("AGENTM_SCRIPTS_DIR", "").strip()
    if env_dir:
        candidates.append(Path(os.path.expanduser(env_dir)) / ".." / "opinions")
    candidates.append(here / ".." / "opinions")
    candidates.append(Path.home() / "Antigravity" / "agentm" / "opinions")
    for c in candidates:
        if c.is_dir():
            return c.resolve()
    return None


def find_agentm_scripts_dir() -> Path | None:
    """Locate agentm's scripts/ dir via path-fallback, or None.

    Used by cross-repo checks that need agentm's top-level scripts/ (not
    opinions/) -- e.g. check-cross-repo-script-parity.py. Deliberately reads
    $AGENTM_SCRIPTS (not $AGENTM_SCRIPTS_DIR above) -- that's the env var name
    the obsidian-vault conformance suite (scripts/test_obsidian_vault_*.py)
    and its CI job already established for "point directly at agentm's
    scripts/ dir", so a new cross-repo check reuses the existing convention
    instead of adding a third variant name.

    Order:
      1. $AGENTM_SCRIPTS               (explicit override; CI sets this to
                                         the sibling kernel checkout's scripts/)
      2. ~/Antigravity/agentm/scripts   (conventional clone -- location-
                                         independent, so it resolves the same
                                         whether run from the repo root or a
                                         worktree under .claude/worktrees/)
    """
    env_dir = os.environ.get("AGENTM_SCRIPTS", "").strip()
    if env_dir:
        p = Path(os.path.expanduser(env_dir))
        return p if p.is_dir() else None
    conventional = Path.home() / "Antigravity" / "agentm" / "scripts"
    return conventional if conventional.is_dir() else None


def _opinion_marker_re(name: str) -> re.Pattern:
    open_tag = re.escape(f"<!-- opinion:{name} -->")
    close_tag = re.escape(f"<!-- /opinion:{name} -->")
    return re.compile(f"{open_tag}.*?{close_tag}", re.S)


def interpolate_opinions(text: str, opinions: list, snapshots_dir: Path | None = None) -> str:
    """Splice each declared opinion's committed-snapshot body into its marker
    pair inside `text`. A name with no marker present, or no matching snapshot
    file, is left untouched (covers the self-provider case, and a not-yet-baked
    cross-plugin opinion) -- so this is always safe to call unconditionally."""
    snapshots_dir = snapshots_dir or _OPINION_SNAPSHOTS_DIR
    for name in opinions:
        pattern = _opinion_marker_re(str(name))
        if not pattern.search(text):
            continue
        snapshot_path = snapshots_dir / f"{name}.md"
        if not snapshot_path.is_file():
            continue
        body = strip_frontmatter(snapshot_path.read_text(encoding="utf-8")).strip()
        replacement = f"<!-- opinion:{name} -->\n{body}\n<!-- /opinion:{name} -->"
        # No count= limit: every marker pair for this name gets spliced, not
        # just the first. A primitive with the same opinion's marker repeated
        # (e.g. referenced in two sections) must not silently keep stale seed
        # prose in its second occurrence (found in review, PLAN-opinion-
        # consumer-grammar close-out — not triggered by any shipped primitive
        # today, but the marker syntax is a one-way door for every future
        # cross-plugin binding).
        text = pattern.sub(lambda _m, r=replacement: r, text)
    return text


def render_primitive_text(prim: "Primitive", snapshots_dir: Path | None = None) -> str:
    """Return a primitive's manifest text, with any declared `opinions:`
    markers interpolated from the committed snapshot store — ready for
    `write_utf8`. A primitive with no `opinions:` frontmatter key returns its
    source text unchanged -- byte-identical (once `write_utf8`-encoded) to
    the plain `copy2` this replaces, for every primitive that doesn't opt in.

    Reads `prim.manifest`, not `prim.root` -- for a single-file primitive
    (command/agent/output-style/rule/snippet) the two are the same file, but
    for a directory-rooted primitive (skill/hook) `root` is the directory and
    `manifest` is the actual SKILL.md/hook.md inside it. Using `root` here
    unconditionally would raise IsADirectoryError for every skill/hook that
    declares `opinions:` (found during PLAN-wave-d-tokens-and-privacy task 4's
    privacy-review retrofit -- the emitters' directory-copytree branch never
    called this function at all, so no skill/hook had ever exercised it)."""
    text = prim.manifest.read_text(encoding="utf-8")
    opinions = prim.frontmatter.get("opinions") or []
    if not opinions:
        return text
    return interpolate_opinions(text, opinions, snapshots_dir)


@dataclass
class Primitive:
    name: str
    kind: str
    supported_hosts: list[str]
    manifest: Path          # the frontmatter file (SKILL.md / hook.md / <agent>.md)
    root: Path              # primitive root: the dir (skill/hook) or the .md file (agent)
    frontmatter: dict

    def supports(self, host: str) -> bool:
        return host in self.supported_hosts


@dataclass
class Enhance:
    """A soft-composition edge: this plugin augments `group` (optionally its
    `capability`) when both are installed. Declarative metadata — the runtime
    engages via a capability probe, not a host primitive. Does NOT imply a hard
    dependency (that is `requires`)."""
    group: str
    capability: str | None
    effect: str


def parse_enhance(entry) -> "Enhance":
    """Normalize one `group.yaml` `enhances:` entry. Accepts the string shorthand
    (`enhances: [other-group]`) or the dict form (`{group, capability?, effect}`).
    Lenient — `lint_src.py` validates the result."""
    if isinstance(entry, str):
        return Enhance(group=entry, capability=None, effect="")
    if isinstance(entry, dict):
        cap = entry.get("capability")
        return Enhance(
            group=str(entry.get("group", "")),
            capability=str(cap) if cap is not None else None,
            effect=str(entry.get("effect", "")),
        )
    return Enhance(group="", capability=None, effect="")  # malformed → lint flags


def build_renames_map(groups: "list[Group]") -> dict[str, str]:
    """Build the Claude Code marketplace `renames` map (old name -> new name)
    from every group's `renamed_from:` chain.

    Each group's `renamed_from` list (oldest-first, excluding its own current
    slug) plus its current slug forms a chain; consecutive pairs become one
    `renames` entry apiece — `zip(chain, chain[1:])` — so a name renamed twice
    resolves through both hops rather than collapsing to a single
    old-name -> final-name jump. This matches Claude Code's own chain-
    resolution contract (code.claude.com/docs/en/plugin-marketplaces.md,
    "Rename or remove a plugin," v2.1.193+: "if you later rename
    `code-formatter` to `formatter-pro`, add a second entry rather than
    editing the first"). A group with no `renamed_from` contributes nothing.

    Deterministic: `groups` is already sorted (load_groups iterates `src/` in
    sorted path order); a group with an empty `renamed_from` is a no-op, so
    iteration order only matters for two groups that happened to declare a
    colliding old name — a source-authoring error `lint_src.py` should catch,
    not something this function resolves silently."""
    renames: dict[str, str] = {}
    for group in groups:
        if not group.renamed_from:
            continue
        chain = list(group.renamed_from) + [group.slug]
        for old, new in zip(chain, chain[1:]):
            renames[old] = new
    return renames


def enhances_to_json(enhances: "list[Enhance]") -> list[dict]:
    """Serialize `enhances` to JSON-friendly dicts for emitted metadata
    (`capability`/`effect` omitted when empty)."""
    out = []
    for e in enhances:
        d: dict = {"group": e.group}
        if e.capability is not None:
            d["capability"] = e.capability
        if e.effect:
            d["effect"] = e.effect
        out.append(d)
    return out


# What a plugin can need from outside crickets, and how the docs name it.
NEED_NAMES = {
    "agentm": "AgentM",
    "vault": "a memory vault",
    "github-project": "a GitHub project board",
}


@dataclass
class Need:
    """One `needs:` entry in group.yaml: something outside crickets the plugin
    uses (`what`, a NEED_NAMES key), what uses it (`for`, plain words),
    whether the plugin's main use works without it (`optional`), and, when
    only some of its commands need it, which (`only`, e.g. `/plan`)."""
    what: str
    for_: str
    optional: bool = False
    only: tuple[str, ...] = ()


def parse_need(raw) -> Need:
    """Normalize one `needs:` entry (a mapping with `what`, `for`, `optional`,
    `only`)."""
    if not isinstance(raw, dict):
        raise ValueError(f"needs entry must be a mapping, got {raw!r}")
    only = raw.get("only") or []
    if not isinstance(only, list):
        raise ValueError(f"needs only must be a list of /commands, got {only!r}")
    return Need(what=str(raw.get("what", "")), for_=str(raw.get("for", "")),
                optional=bool(raw.get("optional", False)),
                only=tuple(str(c) for c in only))


@dataclass
class Group:
    slug: str
    name: str
    description: str
    category: str
    requires: list[str]
    standalone: bool
    primitives: list[Primitive] = field(default_factory=list)
    manifest: Path | None = None
    # soft-composition fields appended (keep positional order stable for callers
    # that build Group(..., primitives) positionally — e.g. the emit tests)
    enhances: list[Enhance] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    # per-plugin marketplace version (the `version:` in group.yaml). Independent
    # of the per-primitive frontmatter versions. Bumping it is what lets
    # `claude plugin update <slug>@crickets` pull new primitives — the marketplace
    # entry compares this value. Defaults to "0.1.0" for groups built positionally
    # (the emit tests) or whose group.yaml omits the key. Appended LAST so the
    # positional ctor `Group(..., primitives)` stays valid.
    version: str = "0.1.0"
    # prior marketplace slug(s) this group was known as, oldest-first, excluding
    # the current slug (e.g. `[wiki-maintenance]`) — feeds the Claude Code
    # marketplace `renames` map (build_renames_map below) so an install that
    # predates a group rename resolves natively instead of `plugin-not-found`.
    # No Antigravity equivalent (named skip — see emit_antigravity.py).
    renamed_from: list[str] = field(default_factory=list)
    # What the plugin gives you, one plain sentence each (`adds:`), and what it
    # needs from outside crickets (`needs:`). generate.py writes the plugin
    # catalog page and each plugin's README from these, with `description`,
    # `requires` and `docs` (the plugin's wiki page name).
    adds: list[str] = field(default_factory=list)
    needs: list["Need"] = field(default_factory=list)
    docs: str = ""

    def works_alone(self) -> bool:
        """True when the plugin needs no other plugin and nothing outside crickets
        for its main use. An optional need does not count."""
        return not self.requires and not any(not n.optional for n in self.needs)

    def works_in_part(self) -> bool:
        """True when the plugin needs no other plugin and every outside need
        it cannot do without names the commands that use it (`only`): the
        rest of the plugin works alone."""
        hard = [n for n in self.needs if not n.optional]
        return not self.requires and bool(hard) and all(n.only for n in hard)

    def has_group_assets(self) -> bool:
        """True when the group carries a host-agnostic group-level asset payload —
        a `scripts/`, `templates/`, or `reference/` dir. Such a payload is emittable
        (and must emit, so the dist plugin actually carries it) even when the group
        has zero host primitives: e.g. `obsidian-vault`, whose only payload is the
        agentm-discovered storage backend under `scripts/` (LC-2 — a backend is
        engine-consumed, not a host primitive)."""
        if self.manifest is None:
            return False
        gd = self.manifest.parent
        return (gd / "scripts").is_dir() or (gd / "templates").is_dir() or (gd / "reference").is_dir()

    def supports(self, host: str) -> bool:
        """A group targets a host if any of its primitives do, or it carries a
        host-agnostic group-level asset payload (`scripts/`/`templates/`) — those
        are copied wholesale to every host, so an asset-only group emits on all."""
        return any(p.supports(host) for p in self.primitives) or self.has_group_assets()


# Transient/gitignored cruft excluded from EVERY bundled-asset copytree (group
# scripts/ AND primitive roots — skills, hooks) so the emitted dist/ stays
# deterministic + drift-free regardless of whether tests (or anything else)
# compiled a bundled .py into __pycache__ before the build runs. The factory
# returns a fresh ignore callable per call (shutil's is stateless, but keeping
# it a factory avoids any shared-state surprise).
def bundle_ignore():
    """The `ignore=` filter shared by all bundled-asset copytrees."""
    # `.harness` (R2.1 / cricketsBuild#3): a plan-in-progress can leave a
    # `.harness/` under a group's `scripts/`/`templates/` asset root — it's
    # in .gitignore, but a bare copytree doesn't consult .gitignore, so
    # without this it would leak into the emitted dist/ payload.
    # `*.test.ts(x)`: a code hook's tests, run from src/ by
    # check-plugin-code.py and of no use to an installed plugin.
    return shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", ".harness",
                                  "*.test.ts", "*.test.tsx")


def copy_group_scripts(group: "Group", plugin_dir: Path) -> None:
    """Copy a group's verbatim `scripts/` asset dir (e.g. code-review's
    `cross-review.sh`) into the emitted plugin at `<plugin_dir>/scripts/`.

    NOT a discovered primitive — a wholesale, host-agnostic asset bundle. No-op
    when the group has no manifest (synthetic groups built positionally) or no
    `scripts/` dir. Shared by both host emitters."""
    if group.manifest is None:
        return
    src_scripts = group.manifest.parent / "scripts"
    if src_scripts.is_dir():
        shutil.copytree(
            src_scripts, plugin_dir / "scripts", dirs_exist_ok=True,
            ignore=bundle_ignore())


def copy_group_templates(group: "Group", plugin_dir: Path) -> None:
    """Copy a group's verbatim `templates/` asset dir into the emitted plugin at
    `<plugin_dir>/templates/`. Like `copy_group_scripts` — a wholesale,
    host-agnostic asset bundle (e.g. wiki-maintenance's `workflows/wiki-sync.yml`
    + the section-template library `wiki-init` scaffolds from). No-op when the
    group has no manifest or no `templates/` dir. Shared by both host emitters."""
    if group.manifest is None:
        return
    src_templates = group.manifest.parent / "templates"
    if src_templates.is_dir():
        shutil.copytree(
            src_templates, plugin_dir / "templates", dirs_exist_ok=True,
            ignore=bundle_ignore())


def copy_group_reference(group: "Group", plugin_dir: Path) -> None:
    """Copy a group's verbatim `reference/` asset dir into the emitted plugin at
    `<plugin_dir>/reference/`. Like `copy_group_scripts`/`copy_group_templates` —
    a wholesale, host-agnostic asset bundle (e.g. conventions' `gate-inventory.md`).
    No-op when the group has no manifest or no `reference/` dir. Shared by both
    host emitters."""
    if group.manifest is None:
        return
    src_reference = group.manifest.parent / "reference"
    if src_reference.is_dir():
        shutil.copytree(
            src_reference, plugin_dir / "reference", dirs_exist_ok=True,
            ignore=bundle_ignore())


# A list for AgentM's event watcher, which looks for this name at the top of an
# installed plugin (agentm `wiki/internals/Event-Watcher.md`).
WATCH_LIST = "watch.yaml"


def copy_group_watch_list(group: "Group", plugin_dir: Path) -> None:
    """Copy a group's `watch.yaml` to the top of the emitted plugin, byte for byte.
    No-op when the group has no manifest or no such file. Shared by both host
    emitters."""
    if group.manifest is None:
        return
    src_list = group.manifest.parent / WATCH_LIST
    if src_list.is_file():
        shutil.copyfile(src_list, plugin_dir / WATCH_LIST)


def load_groups(src: Path) -> list[Group]:
    """Parse the `src/` tree into Group/Primitive model objects (no validation).

    Deterministic: groups + primitives are returned in sorted path order.
    """
    groups: list[Group] = []
    if not src.is_dir():
        return groups
    for gd in sorted(p for p in src.iterdir() if p.is_dir()):
        gy = gd / "group.yaml"
        meta = yaml.safe_load(gy.read_text(encoding="utf-8")) or {} if gy.exists() else {}
        requires = list(meta.get("requires") or [])
        enhances = [parse_enhance(e) for e in (meta.get("enhances") or [])]
        capabilities = [str(c) for c in (meta.get("capabilities") or [])]
        renamed_from = [str(s) for s in (meta.get("renamed_from") or [])]
        group = Group(
            slug=gd.name,
            name=meta.get("name", gd.name),
            description=meta.get("description", ""),
            category=meta.get("category", "Coding"),
            requires=requires,
            standalone=bool(meta.get("standalone", not requires)),
            enhances=enhances,
            capabilities=capabilities,
            version=str(meta.get("version", "0.1.0")),
            manifest=gy if gy.exists() else None,
            renamed_from=renamed_from,
            adds=[str(a) for a in (meta.get("adds") or [])],
            needs=[parse_need(n) for n in (meta.get("needs") or [])],
            docs=str(meta.get("docs") or ""),
        )
        for kind, (glb, name_of) in PRIMITIVE_KINDS.items():
            for mp in sorted(gd.glob(glb)):
                fm = read_frontmatter(mp) or {}
                root = mp.parent if kind in ("skill", "hook") else mp
                group.primitives.append(Primitive(
                    name=fm.get("name", name_of(mp)),
                    kind=fm.get("kind", kind),
                    supported_hosts=list(fm.get("supported_hosts") or []),
                    manifest=mp,
                    root=root,
                    frontmatter=fm,
                ))
        groups.append(group)
    return groups
