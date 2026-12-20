# How to declare a project's Architecture

> [!NOTE]
> **Goal:** List your project's main parts in `wiki/architecture.yml`, and have `/wiki-init` add an Architecture section with a page for each part.
> **Prereqs:** the Wiki plugin ([Install crickets](Install-Crickets-Plugins)), a repo with a `wiki/` folder ([Provision a repo's wiki](Provision-A-Repo-Wiki)), and PyYAML for Python 3 (`pip install pyyaml`).

Every project's Architecture section is different, so `/wiki-init` builds it from a short list you write. With no list there is no Architecture section. If the list has a mistake, `/wiki-init` says what is wrong and writes nothing.

## Steps

1. **Pick your main parts.** Choose the few large parts a reader needs to understand the project, usually three to six. Each gets its own folder and page. The order you list them in is the order they appear.

2. **Write `wiki/architecture.yml`.** Give each part four keys: `slug` (its folder name), `title` (the name readers see), `summary` (one line about it) and `overview` (its page's file name, without `.md`):

   ```yaml
   architecture:
     components:
       - slug: ingest
         title: Ingest pipeline
         summary: How raw events are received, checked and queued.
         overview: Ingest-Pipeline
       - slug: store
         title: Storage layer
         summary: The store that keeps the data, and its schema.
         overview: Storage-Layer
   ```

3. **Optional: add a ready-made part.** Three common parts come ready-made, each with its own wording: `host-adapters`, `sibling-interface` and `distribution`. Name them under `pillars:`:

   ```yaml
   architecture:
     pillars: [distribution]
     components:
       - slug: core
         title: Core engine
         summary: The loop everything else feeds.
         overview: Core-Engine
   ```

   Ready-made parts come first. To move one lower, or to word it your own way, list it under `components:` with the same `slug` instead.

4. **Run `/wiki-init`** from the repo. It reads the list, shows the pages it would add, and writes them when you say yes.

5. **Add the parts to the main sidebar.** `/wiki-init` never changes a file that already exists, so an existing `wiki/_Sidebar.md` keeps its old list. Add an Architecture line, with one indented line under it for each part, linking to that part's page.

6. **Write each part's page.** `/wiki-init` adds each page as a short placeholder. Replace it with what the part is, how it works, and how it connects to the others. [Update a wiki page](Update-A-Wiki-Page) can do this for you.

## Verify

The repo has `wiki/architecture/Architecture.md`, plus a folder and a page for each part, and the wiki check passes:

```bash
python3 .github/scripts/check-wiki.py --strict
```

Running `/wiki-init` again adds nothing.

## See also

- [Provision a repo's wiki](Provision-A-Repo-Wiki): set up the wiki first.
- [Update a wiki page](Update-A-Wiki-Page): write each part's page.
- [Wiki](Plugins#wiki): the plugin.
- [Compatibility](Compatibility): what runs on each host.
