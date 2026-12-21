<!-- mode: explanation -->
# Design

The Design plugin keeps one design note for each part of a project, and keeps it true. A design written once drifts from the code. Here the agent changes the note whenever a decision settles something, and records why in the same edit. The reasoning stays findable, and the next plan starts from it.

## How it works

Each note has four parts: what that part of the project is for, how it is designed now, the questions still open, and a log of changes. `/design` writes a new note or updates one. The body and the log change in the same edit, so the note never says one thing while its history says another. There is no draft stage and no review stage: the note is live from its first save.

A decision is recorded in the note it changes. Each log entry gives the date, what changed, why the alternative lost, and what would make you look at it again. There is no separate decision file.

When you run `/plan`, from Development Lifecycle, it finds the note for the part you're working on and holds the plan to it. That is why Design requires Development Lifecycle.

The plugin also has `prose-pass`, which has a second model tighten a finished note's wording while Claude checks that every fact survived. It runs only when you ask.

## Where the notes live

With AgentM, the notes live in your AgentM project. Without it, they go in a `.harness/` folder inside the repo. `prose-pass` reads your style notes from your vault. Without a vault, or without `agy` for the second model, Claude does the pass alone and says so.

## When not to use it

- You don't plan work with `/plan`. The notes exist for it to read.
- Your project keeps separate decision files and wants a tool for those.
- The change is small and explains itself. A one-file fix rarely needs a design note.

## Reference

| Command or skill | What it does |
|---|---|
| `/design` | Write or update the design note for one part of a project. |
| `prose-pass` | A second model tightens a finished document's wording; Claude checks the facts held. |

## See also

- [Author a design](Author-A-Design): the steps.
- [Run a cross-model prose pass](Run-A-Prose-Pass): the wording pass.
- [Development Lifecycle](Development-Lifecycle): `/plan`, which reads the notes.
- [Design](Plugins#design) in the plugin list.
