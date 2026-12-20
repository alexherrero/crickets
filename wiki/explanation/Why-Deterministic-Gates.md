# Why deterministic gates run first

Every change in crickets goes through the project's own checks, such as its tests, before any model gives an opinion. Those checks are cheap and give the same answer every time. They don't flatter either: a test passes or it fails. A model's judgment costs more, and it can be talked into approving code a compiler would reject.

So the order is fixed. Machines check what machines can check. The model adds what they can't, such as whether a change does what was asked, and never stands in for them. A model's approval on top of failing tests is worth nothing, so the tests run first, and they win.

## See also

- [Why adversarial review](Why-Adversarial-Review): how the review after the checks is framed.
- [Why phase-gating](Why-Phase-Gating): why each session does one job.
