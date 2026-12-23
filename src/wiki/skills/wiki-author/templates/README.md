# Wiki templates and house rules

> The `wiki-author` skill and the `documenter` agent both follow this page. When a page
> disagrees with it, the page is wrong. A repo's own `.diataxis-conventions.md` comes first.

## 1. The composition model

A wiki is built from **pages**; each page is composed from **sections**.

- A **section-template** — `templates/sections/<name>.md` — is a reusable unit: frontmatter
  (`section`, `reusable`, `applies-to`) + a scaffold + a baked-in opinion comment. Authored
  once; composed into any page whose type appears in its `applies-to`.
- A **page-template** — `templates/<page-type>.md` — is a **manifest**: frontmatter
  `sections: [ordered list]`. The list *is* the page — resolve each name to
  `sections/<name>.md` and compose in order. Edit the list to author a page.
- **Page types:** the landing pages (`home`, `section-index`, `component-overview`) and
  `plugin-reference` are section lists. The mode templates (`how-to`, `getting-started`, `tutorial`,
  `reference`, `explanation`) are whole pages to fill in; their sections are in the library too.
- `check-wiki` reads the `component-overview` list, through `scripts/composer.py`, to know which
  headings such a page needs and in what order.

## 2. The section library

| Section | Page types | Purpose |
|---|---|---|
| `hero` | landing | banner · tagline · badges (landing-only, not reusable) |
| `intro` | landing, plugin-home, reference, section-index | what it is, one plain paragraph |
| `get-started` | landing, plugin-home | the single first action (install) |
| `task-scenarios` | landing, plugin-home | user-intent table — What / Component / Example primitives |
| `lookup` | landing | user-facing reference list |
| `why-it-works` | landing, plugin-home | principles + research grounding |
| `major-designs` | landing | architecture first, then components |
| `decisions-index` | landing | one link to the designs, whose amendment logs hold the decisions |
| `contribute` | landing, plugin-home | short pointer; specs live elsewhere |
| `plugin-composition` | plugin-home | one plugin's standalone / requires / enhances + host reach |
| `how-it-works` | component-overview, plugin-reference | the mechanism in plain prose — the lead of a component/plugin page; table for the parallel parts |
| `component-composition` | component-overview | one Architecture component's couplings to its siblings |
| `safety` | component-overview | OPTIONAL cross-cutting-concern callout (`## Safety` / `## Host gaps`) — only when a guardrail or host-gap story exists |
| `architecture-overview` | plugin-reference | plain-spoken opener — what the plugin is + why it's useful, generalized |
| `diagram` | plugin-reference | the house-SVG picture(s) — composition (always) + mechanism (when a flow needs it) |
| `composition-table` | plugin-reference | the plugin's four couplings — enhances / enhanced-by / requires / required-by |
| `why-not` | plugin-reference | the honest counter-case — who should reach for something else |
| `commands-and-skills` | plugin-reference | the primitives table, each name linked to its source |
| `configuration` | plugin-reference | what the operator sets up front, or "works out of the box" |
| `section-contents` | section-index | the section's pages as curated one-liners (not regurgitated) |
| `recent-changes` | section-index, plugin-home | dated list of recent edits, kept by whoever edits the section |
| `mode-block` | how-to, tutorial | the `> [!NOTE]` Goal / [Time] / Prereqs block |
| `steps` | how-to, tutorial | numbered, imperative steps |
| `verify` | how-to, tutorial | confirm the result (optional) |
| `notes` | how-to, reference | caveats / gotchas (optional) |
| `see-also` | all | cross-links — the universal footer |
| `what-you-learned` | tutorial | the recap |
| `next` | tutorial | where to go after |
| `quick-reference` | reference | the `## ⚡ Quick Reference` opener table; doubles as a catalog (add a Details column) |
| `host-differences` | reference | per-host asymmetry — state both hosts + the equivalent, not just "unsupported" |
| `validation` | reference | what the validator asserts (grouped by scope) + the command to run it |

Section lists: `home.md` (the wiki's front page), `section-index.md` (one per section folder),
`component-overview.md` (one per `architecture.yml` entry) and `plugin-reference.md` (one page per
plugin, Architecture then Reference). `plugin-home.md` is an older per-plugin landing; use
`plugin-reference.md`.

> **Keep the library current.** When a page needs a section the library lacks and others could use it,
> add it to `templates/sections/` with a row here, in the same change.

## 3. Structural opinions (the house wiki structure)

- **By default a wiki has six sections, in this order: How-to · Reference · Architecture · Designs ·
  Explanation · Operational.** The order follows the reader: *do the thing*, *look it up*, *how it's
  built*, *why it was designed that way*, *the principles*, *running it*. `check-wiki` rejects a page
  filed outside them, except in `internals/`, which holds pages for the project's maintainers.
- **A repo can declare its own folders in `wiki/wiki.json`,** with who reads each one: `user`,
  `contributor` (published, listed under "For contributors") or `unpublished` (kept in the repo, never
  published, listed only by its own sidebar). Then that list is the wiki's sections. `/wiki-init`
  scaffolds it and `check-wiki` holds pages to it.
- **Two of the six are conditional.** **Architecture** appears only when the repo declares components in
  `wiki/architecture.yml`, one `{slug, title, summary, overview}` entry each. **Operational** appears
  only when the repo isn't public. The other four are always there.
- **Architecture nests a third level; every other section is flat.** The sidebars have
  two levels (the root lists each section; a per-folder `_Sidebar.md` lists that section's
  pages). Architecture is the one exception: in the **root** `_Sidebar.md`, its bullet expands into
  one indented sub-bullet per declared component — `  - [Title](Overview)`, two-space GFM indent, in
  manifest order — each linking to that component's `component-overview` landing (one per
  `architecture.yml` entry). No other section nests on the root.
- **Landing pages are curated, not exhaustive sitemaps.** Completeness lives in the per-section
  sidebars (see *the sidebar is per-section* below); a landing lists only what a reader acts on.
- The **How-to** section organizes by **user intent** — a `What / Component / Example primitives`
  table — never a flat how-to dump. Not-yet-built intents get a `coming soon` marker, never
  a dead link.
- **Long enumerations** (design sub-parts, a full page list) sit behind a single **index link**,
  never inline on a landing.
- **Link the design for the reasoning.** When a page explains *how* something works, link the design
  that covers it. A decision is an entry in that design's `## Amendment log`, with the body brought up
  to date in the same change. There are no separate decision records.
- **User-facing vs contributor-facing are separated.** The landing *body* stays
  user-facing; dev/authoring specs live with the other reference material (the
  `_Sidebar` **Reference** section) + `CONTRIBUTING`, not in the landing body.
- **"Why it works" = principles + research/precedent**, ordered scope → protocol →
  principles. Not decision history (that's the amendment log) and not retrospectives.
- **"Major designs"** lists architecture/substrate first (refer *out* to the substrate's own
  docs), then components in plain English.
- **The sidebar is per-section, not one complete sitemap.** Each section
  folder carries its own `_Sidebar.md`; GitHub Wiki renders the **nearest** one, so a per-folder sidebar shows the full section list with **only the current
  section expanded**; collapsed headings link to that section's **index landing**. The **root
  sidebar (the homepage)** instead shows **all sections expanded one level** — the full map (plus
  Architecture's third-level component sub-bullets, the one nested exception above).
  Reachability is **≤2 levels** — the root shows each section's pages one level deep, a per-folder
  sidebar lists its full section; a page need not be on the root. (Needs the wiki-sync to exempt `_Sidebar.md`/`_Footer.md`
  from the basename dupe-check; `check-wiki` rule-j checks the union of all sidebars.)
- **Mode follows intent, not folder — pin it with a hint when they diverge.** Intent folders mix
  Diátaxis modes (a how-to filed under `reference/`; a tutorial-shaped page in `how-to/`). A page
  whose folder default doesn't fit carries an invisible `<!-- mode: tutorial|how-to|getting-started|reference|explanation|index -->`
  comment that `check-wiki` reads (folder default otherwise). Folder→mode defaults: `how-to`
  → how-to, `reference` → reference, `architecture` → index (a landing), `designs`/`explanation`
  → explanation, `operational` → how-to.
- **A getting-started page may say why before how.** It is the page a newcomer reads first, so it is a
  how-to with one freedom: a `## Why`, `## Background`, `## Context` or `## Rationale` section may come
  before its first step. It lives in `how-to/` with a `<!-- mode: getting-started -->` hint, starts from
  `getting-started.md`, and gets the prose pass with `--newcomer`.
- **Page basenames are globally unique — case-insensitively.** GitHub Wiki flattens every page to its
  basename and resolves links **case-insensitively**, so `Developer-Safety` and `developer-safety`
  collide and the second silently clobbers the first. `check-wiki` rule-g enforces this. When a
  user-facing page and an internal/design page want the same name, the **user-facing page wins the
  clean name**; the design page takes a `-design` qualifier.
- **Every section has an index landing — not a redirect to a sub-page.** Each intent-folder gets an
  index page (`How-To`, `Reference`, `Architecture`, …) marked `<!-- mode: index -->` (a shape-exempt landing,
  not a Diátaxis mode): what the section *is* + its pages as curated one-liners (not regurgitated) +
  a **Recent changes** block, updated with each edit. The sidebar's section heading links to the index,
  never the first sub-page. (The `section-index` page-template, with the
  `section-contents` and `recent-changes` sections.)
- **Pick the mode by reader intent, not topic.** A page that's mostly lookup — tables, a
  catalog, troubleshooting — with thin task content is **reference**, not how-to, even if it's
  titled "How to use X."
- **Infrastructure other workflows invoke is reference, not how-to.** A page about a mechanism the
  system runs *for* the operator — a voice layer, a hook, a watcher — is **reference**, even if you
  *can* drive it by hand. Lead with **what it is** + **how the infra uses it** (which workflows invoke
  it), describe the mechanism, and demote any hands-on to a **light section at the end** (for
  experimenting). A how-to is a task the operator performs; if they rarely run it, it's reference.
- **One-line pointer over inline detail.** When content's canonical home is another page, leave
  a brief pointer (a line or a few words), not a duplicated block.
- **Status column for support/capability tables.** A reference table cataloging support or
  capability carries an explicit status column — ✅ Supported / ⚠️ Partial / ❌ Unsupported —
  with the explanation in the adjacent column.
  A **gaps/limitations register** uses a different status vocabulary — 🟡 mitigated (a workaround
  exists; the gap is contained) / ✅ resolved (the host shipped a path; strike the row) — because
  a gap with a mitigation isn't "open"; it only reopens when the host provides a path to resolve
  it.
- **Catalog a family of primitives on one reference page.** Related items (hooks, plugins,
  kinds) get a central reference page — an explainer + a `⚡ Quick Reference` table with a
  **Details** column linking per-item detail; those Details links repoint to per-item pages as
  they land.
- **Retiring a page.** When a page's subject is retired (a removed tool, a dropped feature),
  delete the page rather than leave it stale: repoint live See-also links to the successor page,
  drop the `_Sidebar` entry, de-link historical references in designs and the CHANGELOG (preserve the prose —
  drop only the dead link, mark *(retired in vX)*), and fold any surviving lookup surface into the
  page that owns the workflow.
- **Ground a reference in the artifacts, not the old prose.** When rewriting a reference that
  catalogs concrete outputs — paths, generated files, schema values — derive every fact from the
  real artifacts (the build output, the emitter/source code), never from the page's prior prose. A
  stale reference's prose describes a dead model; the artifacts are the truth.
- **Document host asymmetries symmetrically.** For a two-host project, state what *each* host does.
  When one host lacks a feature, name its equivalent — what it does *instead* — never just
  "unsupported / n/a". The `host-differences` section bakes this in.
- **A cluster of detail pages needs an anchor.** When several reference pages each document a *part*
  of one thing, add an overview/anchor page that says what the whole *is* and points down to the
  parts; the parts link back up. Distinct from cataloging items on one page — this is an overview
  *over a cluster of pages*.
- **A plugin gets one combined reference page — Architecture, then Reference.** Each plugin's page
  lives in `architecture/` under two H2 parents: `## Architecture` — a plain-spoken opener on what it is
  and why it's useful, at least a composition **diagram**, a plain How it works, the four-direction
  Composition table, and a Why not — then `## Reference` — the primitives table (each name linked to
  its source) and Configuration. The two prose sections stay plain and spoken, not in the weeds;
  field-level detail is the Reference half's job. Every plugin page carries at least a composition
  diagram — a mechanism diagram too when an internal flow needs one — in the house SVG style
  (`style/diagram-style.md`). `check-wiki` rule (e) exempts this two-parent shape from the
  open-with-a-table rule.
- **A cross-cutting concern is its own section, not a composition bullet.** On a component
  overview, a guardrail or where-it-falls-short story (PII defense, a destructive-action gate, a
  host capability with no authoring path) gets its OWN short section after `how-it-fits`, before
  `see-also` — `## Safety` for a guardrail, `## Host gaps` / `## Limitations` for the shortfall
  variant. Never a `how-it-fits` bullet: that section is for sibling-component couplings, and a
  concern is not a coupling. Include it only when the component carries one (most don't), and name
  the enforcer/gap + where it's tracked — the full mechanism is the Reference page's job. The `safety` section-template bakes this in.

## 4. Voice

- **Base style guide, then the operator's lessons**: the committed floor at
  `style/base-style-guide.md`, plus the lessons in the vault that `wiki_context.py` names (the operator's and the project's).
- Governing lesson — **`user-facing-prose`** (global): plain, present-tense; cut marketing
  boasts, version-history asides, docs meta-commentary, and **LLM-tell vocabulary**
  ("first-class" → "supported", "seamless", "robust", "leverage"). Describe what a thing does now.
- **Overview and How it works stay plain-spoken, not in the weeds.** On a component or plugin page, the
  opening says what the thing is and why it's useful — generalized, the way you'd tell a colleague — and
  How it works explains the mechanism in plain speech. Keep implementation detail (internal names, exact
  paths, event/hook names, install order) out of the prose; it belongs in the reference tables.
- **Explanation pages lead with the why (the four-beat shape).** An explanation page's opening must
  deliver the same why its landing bullet promised — the motivating reason, reasoned out, in the first
  paragraph, before any table / definition / diagram / mechanics. Then the trade-off, then what it is
  not. The common failure is a page that argues the why well but buries it under a definition or a
  fact-table; `templates/explanation.md` bakes the four beats in so the why can't be displaced.
- **Strip plan-internal jargon + implementation internals from user-facing pages.** Cut design-call
  codes (`DC-W4`, `DC-8`), task/part numbers (`part 4`, `task 1-4`), internal IDs (`(W1)`), and bucket
  labels; cut implementation names a reader doesn't act on — resolver/function names, internal `.py`
  filenames, test counts (`38 tests`), internal mechanics (`CycleReport`, `finalize_cycle`). State the
  behaviour, not how it's built or which task shipped it.
- Lesson — **`command-howto-clarity`** (global): in command/install how-tos, flag example
  lists as examples + show per-item commands; state versions as minimums; defer per-host
  detail to the reference page.
- **Cross-links name the seam, not the page.** A `How it fits` or `See also` bullet says what
  crosses between the two pages — the division of labor — not a re-description of the linked page;
  prefer a crisp two-clause contrast that splits the work.
- **Brand:** a tastefully *hidden* easter-egg link is welcome (e.g. the banner tagline); keep
  the Men-in-Black reference implicit — never explained inline.

## 5. Languages

Pages are written in English. Other languages, Spanish first, are planned as a translation of the
finished page; nothing builds that yet.
