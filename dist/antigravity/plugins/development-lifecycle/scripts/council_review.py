#!/usr/bin/env python3
"""council_review.py — cross-review.sh with an ownership check in front, for a loop run with --council.

    council_review.py --tier T --pass P < MATERIAL

Run it from the repository's folder. The arguments, the input and the output are
cross-review.sh's, except `--range`, which it refuses with exit 2: it checks the folder's
HEAD, not a range's commits. The exit codes are cross-review.sh's too, with one more. When Gemini may not see the
repository, by whose_code.py's rule, it calls nothing, prints a CROSS-REVIEW-DEGRADED line
and exits 1, so the caller's same-model reviewer takes over. It checks for itself because
the code-review plugin updates separately, and an older cross-review.sh has no check; a
newer one is told not to repeat it. In Antigravity the outside model is Claude and the
session is Gemini, so there it exits 4 on such a repository, as council.py does. Exit 2
also when the code-review plugin isn't installed.

It is a script of its own so that council.py, which a read-only session may run with
any arguments, gains no new input. Standard library only.
"""
import os
import subprocess
import sys

if os.name == "nt":  # or Windows looks for git, or any program, in the repository first
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

sys.dont_write_bytecode = True

import council  # noqa: E402


def main() -> int:
    if any(arg == "--range" or arg.startswith("--range=") for arg in sys.argv[1:]):
        print("council_review: --range isn't taken here: only the folder's HEAD is checked", file=sys.stderr)
        return 2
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
        env = {**os.environ, "CROSS_REVIEW_CHECKED": "1"}  # checked above
        return subprocess.run([council.bash(), script, *sys.argv[1:]], env=env).returncode
    except council.CouncilError as exc:
        print(f"council_review: {exc}", file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
