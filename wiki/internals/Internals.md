<!-- mode: index -->
# Internals

Pages for the people who change crickets, rather than the people who use it. They live in the repository beside the rest of the wiki, and none of them is published to the GitHub wiki. Browse them in the `wiki/internals/` folder.

## Designs

[Designs](Designs) holds the design records: what each plugin and the build are meant to do and why, with a dated log of later changes. They stay in `wiki/designs/`, because the planning tools and the design-index checks read them from that path.

## How crickets is built

| Page | What it covers |
|---|---|
| [Build & distribution](Build-And-Distribution.md) | How `src/` becomes the `dist/` plugins each host installs. |
| [Customization model](Customization-Model.md) | The kinds of thing a plugin ships, and how plugins add to each other. |
| [Host adapters](Host-Adapters.md) | Where each authored piece lands on each host. |
| [How crickets targets each host](Host-Support.md) | Emitting per host, how each host is checked, and the hook adapter's contract. |
| [Repo layout](Repo-Layout.md) | What each folder in the repository holds. |

## Changing a plugin

| Page | What it covers |
|---|---|
| [Plugin anatomy](Plugin-Anatomy.md) | What a plugin is and how it's put together. |
| [Customization types](Customization-Types.md) | Skills, agents, commands, hooks, snippets and the rest. |
| [Manifest schema](Manifest-Schema.md) | The frontmatter and `group.yaml` a plugin declares. |
| [Per-host paths](Per-Host-Paths.md) | Where each kind ends up once a plugin is built. |
| [Add a plugin](Add-A-Plugin.md) | Create a new plugin. |
| [Add a skill](Add-A-Skill.md) | Add a skill to a plugin. |
| [Modify a plugin](Modify-A-Plugin.md) | Change a plugin, rebuild it and try it. |
| [Hook adapter and authoring](Hook-Adapter.md) | The adapter's translation table, and how to write a portable hook. |

## Checking and releasing

| Page | What it covers |
|---|---|
| [CI gates](CI-Gates.md) | Every check that runs locally and in CI. |
| [Try a change and release it](Develop-And-Release.md) | Take a change through a candidate to a release. |
| [Configure main branch protection](Configure-Main-Branch-Protection.md) | The rules the merge checks expect. |
| [Maintainer troubleshooting](Maintainer-Troubleshooting.md) | Host updates, red CI, a bad wiki publish, and recording an Antigravity gap. |

## Plans, workers and boards

| Page | What it covers |
|---|---|
| [Named plans](Named-Plans.md) | How plans and trackers are named and resolved, in detail. |
| [Run isolated tasks](Run-Isolated-Tasks.md) | Run a step in its own worktree. |
| [Coordinator roles](Coordinator-Roles.md) | The one coordinator role left, `worker`. |
| [Run a coordinator-directed worker team](Run-A-Coordinator-Directed-Worker-Team.md) | Coordinate several workers on one plan. |
| [Sync a project board](Sync-A-Project-Board.md) | Run the board sync scripts by hand. |
| [One-way vault-to-board sync](One-Way-Vault-To-Board-Synthesis.md) | Why the board is written from the vault and never the other way. |

## Decisions and history

| Page | What it covers |
|---|---|
| [Record a design decision](Record-An-Architectural-Decision.md) | Log a decision in the design it changes. |
| [Looking back at version 3](v3-retrospective.md) | What shipped, and what was learned. |

## How it stays private

[`wiki/wiki.json`](https://github.com/alexherrero/crickets/blob/main/wiki/wiki.json) lists the wiki's folders and marks `designs` and `internals` as `unpublished`. The publish step drops those two before it writes the GitHub wiki, and it points any published link to one of these pages at the file in the repository instead. `check-wiki` reads the same file and refuses a user-facing sidebar that links into either folder, so a page here can't drift back into a reader's navigation by accident.
