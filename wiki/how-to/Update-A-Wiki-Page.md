# How to update a wiki page

> [!NOTE]
> **Goal:** Have the agent write or update a page in your repo's `wiki/` folder, see the change before it is saved, and keep the wiki passing its check.
> **Prereqs:** the Wiki plugin ([Install crickets](Install-Crickets-Plugins)), and a repo with a `wiki/` folder. For a repo with no wiki yet, run `/wiki-init` first ([Provision a repo's wiki](Provision-A-Repo-Wiki)). Optional: `agy`, so a second model can tighten the wording.

The Wiki plugin's `wiki-author` skill writes wiki pages for you. It works in the repo you have open, and nothing is saved until you approve it.

## Steps

1. **Ask in plain words**, from the repo:
   - "Update the wiki" after a change, and it picks the page that change affects.
   - "Add this to the wiki", and it picks the section from what you're adding.
   - "Create a wiki page for the release steps", and it asks which section if your words don't settle it.

2. **Read the preview.** It lists the facts it found, then shows the new page or the change to an existing one, and any sidebar or section page it would update to link it. It writes nothing yet.

3. **Approve it, or say what to change.** Reply "approve" to save, or tell it what to fix and it shows a new preview. It writes only inside `wiki/`.

4. **Let it check its work.** Along the way it tightens the wording, with a second model when `agy` is installed, and runs the wiki check. If a page fails the check, it fixes the page or splits it in two.

## How pages are sorted

Each page does one job, and its folder says which:

| Folder | Holds |
|---|---|
| `how-to/` | steps to get one thing done |
| `reference/` | facts to look up: commands, settings, formats |
| `explanation/` | why something works the way it does |
| `architecture/` | the parts of the project and how they connect |
| `designs/` | design records, kept off the published wiki |
| `operational/` | running it: recovery and troubleshooting, on private wikis only |

A page that mixes two jobs fails the check and is split into two pages.

## Verify

Run the check yourself from the repo root:

```bash
python3 .github/scripts/check-wiki.py --strict
```

It ends with a count, such as `0 structural issue(s)`, and exits 1 when a page breaks a rule. `/wiki-init` put this copy of the check in the repo for CI, which runs it on every push. If you ran `/wiki-init --no-ci`, there is no copy: ask the agent to run the wiki check instead.

## See also

- [Provision a repo's wiki](Provision-A-Repo-Wiki): set up `wiki/` and its publishing.
- [Declare architecture](Declare-Architecture): add an Architecture section.
- [Wiki](Plugins#wiki): the plugin.
- [Compatibility](Compatibility): what runs on each host.
