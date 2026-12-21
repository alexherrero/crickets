# Why phase-gating

Each session does one job and then stops: you plan in one session, build in the next, and release in another. What carries from one to the next is saved in files, not in the conversation.

## One job per session

A session that plans, codes, reviews and ships all at once does none of them well. Splitting the work into steps, plan then work then release, gives each step one job and a check at its end. You don't write code while planning, and you don't merge while building. Each piece stays small enough to finish and check before the next starts.

## Saved in files, not in the chat

A conversation is gone the moment the session ends, and long ones get compacted along the way, losing detail. So `/plan` writes the plan to a file, and `/work` ticks off each step and logs what it did as it goes. With AgentM these files live in your AgentM project. The next session reads them and picks up where the last one stopped, even if it's a different day or a different host. What isn't written down is lost, so it gets written down.

## See also

- [Run the development loop](Run-The-Development-Loop): the commands, step by step.
- [Why deterministic gates run first](Why-Deterministic-Gates): the check at the end of each step.
- [Why token efficiency](Why-Token-Efficiency): why a fresh session is also a cheaper one.
