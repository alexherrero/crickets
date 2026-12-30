# How to run a named plan

> [!NOTE]
> **Goal:** Keep more than one plan going in a project, and pick which one `/plan`, `/work` and `/release` act on.
> **Prereqs:** the `development-lifecycle` plugin ([Install crickets plugins](Install-Crickets-Plugins)) and AgentM, which keeps your plans. Without AgentM the commands say there's no plan.

A named plan is a numbered task in your project's AgentM folder, `tasks/NNN-<name>/`, with its own plan, progress log and tracker. Give each plan a name and you can run several side by side. In a project that keeps tasks, a bare `/work` or `/release` asks which one you mean, and a bare `/plan` suggests a name.

## Steps

1. **Write the plan.** Run `/plan --name <name> <brief>`. AgentM numbers a new task, and `/plan` writes its plan, starts its progress log and opens its tracker as `queued`. Everything after the name is the brief. Use a plain name such as `add-login`: lower-case letters, digits and dashes.

2. **Work it.** In the Claude desktop app, a plan with two or more steps starts by itself once you've approved its spec: see [Run a whole plan from one session](Run-A-Whole-Plan). Otherwise run `/work --name <name>`. It works the steps in order, logs each one and keeps the tracker's State and Next current. The last step closes the tracker. Add `step N` to work one step: `/work --name <name> step 3`.

3. **Release it.** Run `/release --name <name>` once the last step has landed. It checks the tracker says `done` first. Each step was reviewed while you worked it; to review the finished change again, run `/developer-workflow --check <A..B>` on its commits.

## Write plans now, start them later

To line up plans without anyone working them yet:

1. **Stage it.** Run `/plan --stage <name> <brief>`. The task is written with its tracker at `queued`, and nothing works it while it stays there.
2. **Start it.** Run `/plan --activate <name>`. This moves the tracker from `queued` to `active`, adds a line to the progress log, and leaves the plan as you wrote it. It refuses if the plan or tracker is missing, or the tracker isn't `queued`.
3. **Work it,** as above. Activating a plan can start its run by itself, by the same rule.

Only a task can be staged. In a repo with no vault, AgentM keeps the plan in the repo's own `.harness/` folder, so staging refuses there: write the plan with `--name` instead.

## Its own worktree

If `.harness/project.json` sets `isolation.mode` to `worktree-per-plan`, `/work` opens a separate git worktree for the plan the first time you work it, and comes back to it on later runs. When the last step lands, it opens a pull request set to merge once the checks pass. Without that setting, `/work` works in your current checkout.

## Troubleshooting

- **`/work` stopped on a marker it couldn't follow.** A `.harness/active-plan` file names a plan that no longer resolves. `/work` stops rather than run a different plan. Fix or delete the file.
- **The name was refused.** Names that could point outside the project are refused. Use a plain name such as `add-login`.
- **`/plan --activate` refused.** The task's plan or tracker is missing, the tracker isn't `queued`, or the repo has no vault.
- **A bare `/work` asks which task.** The project keeps numbered tasks. Pass `--name <task>`.
- **The commands say there's no plan.** They couldn't find AgentM. Install it, or run `agentm-update` if it's older than crickets needs. Set `AGENTM_HOME` only if you keep AgentM somewhere else.

## Related

- [Development Lifecycle](Development-Lifecycle): the commands and their settings.
- [Run a whole plan from one session](Run-A-Whole-Plan): give each step its own session, with one session in charge.
- [Open a project by name](Open-A-Project-By-Name): find a project and see its plans.
- [Why phase-gating](Why-Phase-Gating): why each session does one job.
