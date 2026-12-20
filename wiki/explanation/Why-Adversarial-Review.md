# Why adversarial review

Tell a reviewer "this code is probably fine, take a look" and it tends to agree. Tell it "this code has bugs, find them" and it tends to find them. Crickets' reviewers are told the second thing, on purpose.

A model asked for an opinion drifts toward agreeing with whatever it's shown. A friendly review checks that the code looks reasonable; a hostile one hunts for the input that breaks it. Only the second finds bugs.

So a review must end in one of three things: a test that fails, a defect at a named file and line, or a plain "no issues found" after a real look. A paragraph of general comments counts as none of them. That keeps the review doing work instead of decorating the change.

## See also

- [Why deterministic gates run first](Why-Deterministic-Gates): the checks that run before any review.
- [Review a change](Use-Code-Review): run a review yourself.
