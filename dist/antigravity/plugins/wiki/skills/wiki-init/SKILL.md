---
name: wiki-init
description: "Set up a repo's wiki, with its section folders, a front page and sidebar for each, and the workflow that checks and publishes it. Idempotent + preview-first; never clobbers existing pages."
---

**Usage:** `/wiki-init ['optional — "--preview"', '--sections a,b,c', '--name <project>', '--visibility public|private|internal', '--no-ci']`

You are setting up the current repo's wiki. Plugins can't install anything into a repo by
themselves, so you run the bundled scaffolder.

**Argument (if any):** <what the user typed after /wiki-init>

## What it does

Scaffolds `wiki/` with the section folders (default `how-to · reference · architecture ·
designs · explanation · operational`, where `architecture` needs a `wiki/architecture.yml`
and `operational` a non-public repo; a `wiki/wiki.json` or `--sections` changes the set), each with a **section-index landing**
(`<!-- mode: index -->`) + a per-folder `_Sidebar.md`, plus the curated `Home.md`
and the root `_Sidebar.md`. The scaffold is **gate-passing by construction** — a
fresh wiki/ has zero hard `check-wiki` issues.

It is **idempotent + preview-first**: it fills only what's missing and **never
overwrites an operator-authored page**; a second run is a no-op. A component page that was
moved to another folder stays there: the scaffolder doesn't make it again.

## Folders and who reads them

A repo that wants other folders, or wants some kept off its published wiki, says so in
`wiki/wiki.json`:

```json
{
  "folders": {
    "how-to": "user",
    "contributing": {"audience": "contributor", "mode": "how-to"},
    "internals": "unpublished"
  }
}
```

List **every** top-level folder the wiki has; `check-wiki` refuses a page in one that is
missing from the list. The audience is `user`, `contributor` (published, listed under "For
contributors") or `unpublished` (kept in the repo, never on the published wiki, listed only
by its own sidebar). `mode` is the default page type for the folder. With no `wiki.json`,
nothing changes: the default sections, all published. Write the file before running
the scaffolder; `check-wiki`, `wiki-init` and the publish workflow all read it.

A repo set up before `wiki.json` existed has older copies of the scripts in
`.github/scripts/`. Running `wiki-init` after adding the file updates them, and so does
`--resync-gate`.

## Words a newcomer wouldn't know

The same `wiki/wiki.json` can hold the project's own vocabulary:

```json
{
  "insider_words": {
    "arcs": ["Phase R"],
    "work_item_ids": ["LC-\\d+"],
    "internal_names": ["Project Kestrel"]
  },
  "terms": ["vault", "MCP"]
}
```

`check-insider-words.py` reads the README and every page written for users. It lists each
insider word (these are regular expressions; plan numbers, task numbers and amendment logs
are built in), and `--strict` makes one a failure. It also warns, without failing, about a
sentence of more than 40 words, and about a page that uses one of `terms` without
explaining it the first time.

```bash
python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/wiki}/scripts/check-insider-words.py" --strict
```

## A Home page built from the README

If the README and the wiki Home should say the same thing, name the repo in
`wiki/wiki.json`:

```json
{ "home_from_readme": "https://github.com/you/your-repo" }
```

`home-from-readme.py` then fails when the two drift. The README is the source: change it,
then rebuild Home with `--fix`, which prints what it changes. Home gets everything above
"## Contributing" or "## License", with wiki links as page names and repo files as full
addresses.

```bash
python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/wiki}/scripts/home-from-readme.py" --fix
```

## How to run it

1. **Always preview first** — show the gap-fill plan, write nothing:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/wiki}/scripts/wiki_init.py" --preview <what the user typed after /wiki-init>
   ```

2. Present the plan to the operator. On confirmation, **apply** (drop `--preview`):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/wiki}/scripts/wiki_init.py" --yes <what the user typed after /wiki-init>
   ```

   (`--yes` skips the script's own prompt since you already confirmed; omit it to
   keep the interactive guard.)

3. `--sections a,b,c` selects the folder set; `--name <project>` sets the
   Home/_Sidebar titles (defaults to the repo directory name); `--visibility
   public|private|internal` overrides the detected visibility when `gh` can't see the repo.

## Cost warning on non-public targets

The scaffolder drops one GitHub Actions workflow (`wiki-sync.yml` — a `lint-wiki`
job runs the gate on each push/PR that touches the wiki, an `update-wiki` job publishes only
`needs: lint-wiki`, so a broken wiki never reaches the GitHub Wiki). Actions
minutes are **free only on public repos** — on a private/internal target they're
billed. The preview auto-detects visibility (via `gh`) and prints a billed-minutes
warning when the target isn't public; the apply prompt then gates on it. **Surface
that warning to the operator and get an explicit OK before applying** — don't
auto-confirm a non-public run. Use `--no-ci` to scaffold the wiki only (no
workflow, no billing surface). The repo then has no copy of the check, so run the plugin's
own: `python3 "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/wiki}/scripts/check-wiki.py" --strict`.

## Non-negotiables

- **Preview before any write.** The operator sees the exact file list first.
- **Never clobber.** The scaffolder only writes missing files; if it would touch
  an existing page, that's a bug — stop and report.
- **Honor the non-public cost warning.** If the preview warns about billed Actions
  minutes, relay it and confirm before applying; never silently `--yes` past it.
- **Don't hand-edit `wiki/` to "fix" the scaffold.** If the scaffolded wiki fails
  `check-wiki`, that's a scaffolder defect — surface it.
