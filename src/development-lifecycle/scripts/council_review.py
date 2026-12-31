#!/usr/bin/env python3
"""council_review.py — cross-review.sh with an ownership check in front, for a loop run with --council.

    council_review.py --tier T --pass P < MATERIAL

Run it from the repository's folder. The arguments, the input and the output are
cross-review.sh's, and so are the exit codes, with one more. It differs when Gemini may not see the
repository, by council.py's rule, it calls nothing, prints a CROSS-REVIEW-DEGRADED line
and exits 1, so the caller's same-model reviewer takes over. In Antigravity the outside
model is Claude and the session is Gemini, so there it exits 4 on such a repository, as
council.py does. Exit 2 also when the code-review plugin isn't installed.

It is a script of its own so that council.py, which a read-only session may run with
any arguments, gains no new input. Standard library only.
"""
import subprocess
import sys

sys.dont_write_bytecode = True

import council  # noqa: E402


def main() -> int:
    try:
        try:
            root = council.ask(["git", "rev-parse", "--show-toplevel"]).strip()
        except council.CouncilError:
            root = "."  # not a copy of a repository, and the rule below says no to that
        here = {"kind": "range", "root": root, "base": "HEAD", "head": "HEAD"}
        council.hold_antigravity(here)  # first: the caller carries on after any code but 4
        script = council.code_review("cross-review.sh")
        why = council.not_for_gemini(here) if council.outside_model() == "Gemini" else ""
        if why:
            print(f"CROSS-REVIEW-DEGRADED: {why}, using same-model reviewer")
            return 1
        return subprocess.run([council.bash(), script, *sys.argv[1:]]).returncode
    except council.CouncilError as exc:
        print(f"council_review: {exc}", file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
