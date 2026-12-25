# How to run a whole plan from one session

> [!NOTE]
> **Goal:** Approve a plan once, then have one session run every step and come back only with real decisions and one closing report.
> **Prereqs:** the Claude desktop app, the `development-lifecycle` plugin ([Install crickets](Install-Crickets-Plugins)), and AgentM.

When you approve a plan with two or more steps, the session you're in carries on as its coordinator. It starts a separate session for each step, checks each result, records it, archives that session and starts the next one. You don't have to type `/coordinate`, but you can.

## Steps

1. **Open a new session yourself** in the project's repo. The app can refuse to start more sessions from one that another session opened.
2. **Write and approve the plan.** Run `/plan --name <name> <brief>` and approve the spec it shows you. When the plan is written, the run starts by itself. Its first message says so. Say "stop" and it starts no more steps. Your approval is your yes to starting a session per step, turning on Auto-fix, merging each pull request once its checks pass, and archiving a session after its result is checked. It also covers taking the recommended answer on routine choices, and accepting the last fixes from a step's review once the coordinator has read them. That yes covers this plan only.
3. **Answer what it asks.** It sends one message with each open question, its options and what it recommends. Steps that don't depend on your answer keep going.
4. **Read the closing report.** It lists each step with its pull request, what was checked, what wasn't, and every choice it made without asking you. It names each review fix it accepted, because you haven't read those.

## Start it yourself

Type `/coordinate <plan>` with a task name or the path to a plan. It is the same yes, for that plan only. `/plan` ends without starting a run when:

- **The plan has one step.** Run `/work` instead.
- **You staged it for later.** `/plan --activate <name>` starts the run, by the same rule.
- **You haven't approved the spec.** When you activate a staged plan in another session, the plan's progress log has to say you did, and the spec can't have changed since.
- **You wrote the plan in a terminal or in Antigravity.** Open the desktop app to run it, or run `/work` where you are.
- **A coordinator started the session.** Only the coordinator runs the plan.

## What it still asks you

- A change to the approved spec, or an approach that turns out to be wrong.
- Anything that can't be undone.
- A sign-in or a password.
- Real money.
- Loosening a security or permission setting.
- **A review finding that isn't fixed, or a security one,** and any fix the coordinator has doubts about.

## Troubleshooting

- **It says this host has no session tools.** You are in a terminal or in Antigravity. Run `/work` instead: it works the steps in one session.
- **It offers a card instead of starting a step.** The app allows 10 starts for each message you send, and it can refuse a start you didn't prompt or a coordinator that another session opened. Click the card to start that step. If the 10 are used up, any message from you allows 10 more.
- **A step that looks ready hasn't started.** The app runs 5 of these sessions at once. The step starts when one finishes.
- **A finished session is still in the list.** Its check didn't pass, it is waiting for you, or the app refused to archive it. The closing report says which.

## Related

- [Run a named plan](Run-A-Named-Plan): write the plan, or work it in one session.
- [Development Lifecycle](Development-Lifecycle): every command and what it does.
