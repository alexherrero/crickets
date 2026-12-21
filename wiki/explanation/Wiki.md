<!-- mode: explanation -->
# Wiki

The Wiki plugin sets up a repo's wiki and keeps it up to date as the code changes. A wiki tended by hand drifts: pages go stale, sections sprawl, and each page reads differently. This plugin gives every wiki the same six sections and has every page written in your voice.

## How it works

`/wiki-init` sets the wiki up: a folder for each section, the sidebars and front pages, and a GitHub workflow that checks the wiki on every push and publishes it. It never changes a page that's already there.

After that, ask in plain words: "add a how-to for the export command", "update the reference page for the config file". `wiki-author` picks the page and what kind of page it is, and hands the writing to the documenter, a helper that edits only the wiki and never your code. It shows you the change and saves it only when you approve. Every page passes the wiki check before it's saved.

## The six sections

| Section | What goes in it |
|---|---|
| How-to | Steps to get one thing done. |
| Reference | Facts to look up: commands, settings, formats. |
| Architecture | How the project fits together, one page per main part. |
| Designs | Why the project is built the way it is, kept current as decisions change. |
| Explanation | The reasoning behind how things work. |
| Operational | Running the project day to day. Added only for a repo that isn't public. |

Each page does one of these jobs, and the wiki check holds every page to it, so a reader always knows what kind of page they're on.

## Your voice

The documenter drafts from the style notes in your vault, and a second model then tightens the wording while Claude checks that every fact survived. Without a vault, or without `agy` for the second model, Claude does that pass alone and says so.

## With AgentM

With AgentM, `wiki-author` can update the wiki of any repo you've registered, by name. `/wiki-watch` checks a repo for changes worth documenting and opens a pull request with the updates, and `/recent-wiki-changes` lists pages that changed lately. Both read your list of repos from AgentM. Without AgentM, `wiki-author` works in the repo you have open, and the other two do nothing.

## When not to use it

- You already have a docs setup you like. This plugin decides the wiki's sections and how pages read.
- You want a free-form wiki. Pages that don't fit one section fail the check.
- Your docs are a single README.

## See also

- [Update a wiki page](Update-A-Wiki-Page) and [Provision a repo's wiki](Provision-A-Repo-Wiki): the steps.
- [Wiki](Plugins#wiki) in the plugin list.
- [Compatibility](Compatibility): what runs on each host.
