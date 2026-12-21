<!-- mode: index -->
# Internals

This area holds the pages written for the people who maintain crickets rather than the people who use it. It lives in the repository beside the rest of the wiki, and nothing in it is published to the GitHub wiki. You find it by browsing the `wiki/` folder in the repository.

## What lives here

- **[Designs](Designs)** — the design records: what each plugin and the build are meant to do and why, with a dated log of later changes. They stay in `wiki/designs/`, because the planning tools and the design-index checks read them from that path. They belong to this area even though they sit in their own folder.
- **Maintainer pages** — the CI gates, release history, coordinator and board pages that only matter when you change crickets itself. They move into this folder as the user-facing wiki is rewritten. So far: [Hook adapter and authoring](Hook-Adapter), [How crickets targets each host](Host-Support), [Maintainer troubleshooting](Maintainer-Troubleshooting) and [Record a design decision](Record-An-Architectural-Decision).

## How it stays private

The publish step drops `wiki/designs/` and `wiki/internals/` before it writes the GitHub wiki, and it points any published link to one of these pages at the file in the repository instead. `check-wiki --unpublished designs,internals` refuses a user-facing sidebar that links into either folder, so a page here can't drift back into a reader's navigation by accident.
