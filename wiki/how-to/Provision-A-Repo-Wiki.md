# How to provision a repo's wiki

> [!NOTE]
> **Goal:** Give a repo a `wiki/` folder with its sections, and a GitHub workflow that checks the wiki each time it changes and publishes it to the repo's GitHub wiki.
> **Prereqs:** the Wiki plugin ([Install crickets](Install-Crickets-Plugins)), and `git`. To publish, also an authenticated `gh` and the wiki turned on in the repo's GitHub settings.

`/wiki-init` sets the wiki up from the repo you have open. It only adds what is missing and never changes a page that already exists, so you can run it again at any time.

## Steps

1. **Run `/wiki-init`** in the repo. It shows what it would add and writes nothing yet.

2. **Read the list.** Each `+` line is a file it would add. An `=` line is a workflow you already have, which stays as it is. Pages you already have aren't listed. It adds:
   - A folder per section, each with a front page and its own sidebar, plus `wiki/Home.md` and the main sidebar. The sections are How-to, Reference, Designs and Explanation. Architecture is added when the repo has a `wiki/architecture.yml` ([Declare a project's Architecture](Declare-Architecture)), and Operational when the repo isn't public.
   - A workflow, `.github/workflows/wiki-sync.yml`. On every push and pull request that changes the wiki, it runs the wiki check. On your default branch, once the check passes, it publishes the wiki. A wiki that fails the check is never published.
   - Copies of the wiki check, the publish step and the settings reader they share (`wiki_config.py`) in `.github/scripts/`, for the workflow to run.

3. **Mind the cost on a private repo.** GitHub Actions minutes are free only for public repos, so on a private one `/wiki-init` warns that the workflow will use paid minutes, and waits for your yes. To set up the wiki with no workflow, run `/wiki-init --no-ci` instead.

4. **Say yes.** `/wiki-init` writes what it listed.

5. **Change the defaults if you need to.** Add these after `/wiki-init`:
   - `--sections how-to,reference` to choose the sections.
   - `--name "My Project"` to set the title on Home and the sidebar. It defaults to the repo folder's name.
   - `--visibility private` when `gh` can't tell whether the repo is public, since that decides the Operational section and the cost warning.

6. **Refresh the workflow's copies after you update crickets.** The workflow can't reach your installed plugins, so it runs the copies in `.github/scripts/`. To get the new versions, delete `check-wiki.py` and `wiki_publish_transform.py` from that folder and run `/wiki-init` again. It copies those two in again, with a fresh `wiki_config.py`, and leaves the rest alone.

## Verify

Run the check from the repo root:

```bash
python3 .github/scripts/check-wiki.py --strict
```

A new wiki ends with `0 structural issue(s)`. After your first push, the **[W] Update Wiki** workflow appears in the repo's Actions tab.

With `--no-ci`, the repo has no `.github/scripts/` folder. Ask your agent to run the Wiki plugin's `check-wiki.py --strict` on the repo instead.

## See also

- [Update a wiki page](Update-A-Wiki-Page): write the pages once the wiki exists.
- [Declare a project's Architecture](Declare-Architecture): add an Architecture section.
- [Wiki](Plugins#wiki): the plugin.
- [Compatibility](Compatibility): what runs on each host.
