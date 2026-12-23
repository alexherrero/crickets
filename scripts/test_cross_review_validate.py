#!/usr/bin/env python3
"""Contract test for cross-review.sh's validate() function (R2.2 task 5).

cross-review.sh dispatches an adversarial review to a different model
(Gemini, via the `agy` CLI) and requires the response to be made of three
shapes: a failing test in a fenced code block or a `DEFECT: path:line` line,
one for each defect, or `NO ISSUES FOUND`. Prose-only responses must be rejected —
otherwise a sub-agent could satisfy the contract with hand-waving instead of
a concrete finding. This test sources the script (its bottom source-guard
keeps that from also running the agy call, so no `agy` binary or network
access is required) and exercises the real `validate()` against sample
outputs.
"""
from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parent
_SCRIPT = _REPO / "src" / "code-review" / "scripts" / "cross-review.sh"


def _find_bash() -> str:
    """See test_dist_hooks_functional.py's `_find_bash` for the rationale —
    a bare `bash` PATH lookup on windows-latest can resolve to the WSL
    launcher stub ahead of Git's real bash.exe."""
    if os.name != "nt":
        return "bash"
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    for candidate in (
        Path(program_files) / "Git" / "bin" / "bash.exe",
        Path(program_files) / "Git" / "usr" / "bin" / "bash.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return "bash"  # fall back to PATH lookup (may hit the WSL stub)


_BASH = _find_bash()


def _validate(sample: str) -> bool:
    """Source cross-review.sh and call its real `validate()` against
    `sample`, returning the function's own exit code as a bool."""
    script = f'source "{_SCRIPT.as_posix()}"\nvalidate "$1"\n'
    r = subprocess.run(
        [_BASH, "-c", script, "_", sample],
        capture_output=True, text=True, timeout=10,
    )
    return r.returncode == 0


class TestCrossReviewValidateContract(unittest.TestCase):
    def test_source_guard_skips_agy_flow(self):
        # Sourcing must not fall into main() — no `agy` binary or stdin
        # required just to reach validate().
        r = subprocess.run(
            [_BASH, "-c", f'source "{_SCRIPT.as_posix()}"; echo SOURCED'],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(r.returncode, 0, f"stderr={r.stderr!r}")
        self.assertIn("SOURCED", r.stdout)

    def test_no_issues_found_form_accepted(self):
        sample = (
            "NO ISSUES FOUND\n"
            "Reviewed: src/foo.py, src/bar.py\n"
            "Categories checked: spec adherence, edge cases, API design, "
            "security concerns without a lint rule, dead code, regressions"
        )
        self.assertTrue(_validate(sample))

    def test_defect_form_accepted(self):
        sample = (
            "DEFECT: src/code-review/scripts/cross-review.sh:42\n"
            "Spec says: validate() must reject prose\n"
            "Actual: it doesn't\n"
            "Minimal reproducer: 'looks good' -> accepted != rejected"
        )
        self.assertTrue(_validate(sample))

    def test_failing_test_fence_form_accepted(self):
        sample = (
            "```python\n"
            "# test_foo.py\n"
            "def test_it():\n"
            "    assert False\n"
            "```\n"
        )
        self.assertTrue(_validate(sample))

    def test_prose_only_response_rejected(self):
        sample = "This code looks good overall, consider adding error handling."
        self.assertFalse(_validate(sample))

    def test_fenced_block_without_path_comment_rejected(self):
        # A fence whose first line isn't a path comment doesn't satisfy
        # FORM 1 — otherwise a reviewer could fence arbitrary prose to slip
        # past the contract.
        sample = "```\nsome commentary, not a test\n```\n"
        self.assertFalse(_validate(sample))

    def test_defect_without_line_number_rejected(self):
        sample = "DEFECT: src/foo.py\nSpec says: x\nActual: y"
        self.assertFalse(_validate(sample))

    def test_markdown_around_a_form_is_not_a_violation(self):
        # Each of these cost a second full call until 2026-12-22 (agentm task 235, G7).
        for sample in (
            "**DEFECT:** src/a.py:3\nActual: x", "- DEFECT: src/a.py:3", "1. DEFECT: src/a.py:3",
            "## DEFECT: src/a.py:3", "**DEFECT: `src/a.py:3`**", "> - **DEFECT:** `src/__init__.py:3`",
            "## Review\n\nDEFECT: src/a.py:3", "**NO ISSUES FOUND**\nReviewed: a.py", "### NO ISSUES FOUND",
            "DEFECT: src/a.py:3\r\nActual: x\r", "```\nDEFECT: src/a.py:3\n```",
        ):
            with self.subTest(sample=sample):
                self.assertTrue(_validate(sample))

    def test_decoration_does_not_hide_a_missing_line_number(self):
        for sample in ("**DEFECT:** src/a.py", "- DEFECT: src/a.py", "## DEFECT: src/a.py", "DEFECT: the parser",
                       "**DEFECT:** `src/a.py`\nSpec says: 3:4"):
            with self.subTest(sample=sample):
                self.assertFalse(_validate(sample))

    def test_a_heading_is_not_a_tests_path_comment(self):
        for sample in ("# Review\n\n```python\ndef test_it():\n    assert False\n```",
                       "# src/review.md\n```python\nassert False\n```",
                       "```python\n# a test for the parser\nassert False\n```",
                       "```python\n# e.g. this one\nassert False\n```",
                       "```python\nassert False\n# tests/test_a.py\n```"):
            with self.subTest(sample=sample):
                self.assertFalse(_validate(sample))

    def test_the_path_comment_in_each_shape_reviewers_write(self):
        for first in ("# tests/test_a.py", "// src/a.test.ts", "// app/[id]/page.test.tsx", "# File: tests/test_a.py",
                      "-- db/check.sql", "/* a.test.css */", "#!/usr/bin/env bash\n# scripts/test_a.sh", "\n# test_a.py"):
            with self.subTest(first=first):
                self.assertTrue(_validate(f"```\n{first}\nbody\n```"))

    def test_a_form_buried_past_the_first_lines_does_not_count(self):
        self.assertFalse(_validate("prose\n" * 30 + "NO ISSUES FOUND"))
        self.assertTrue(_validate("prose\n" * 29 + "NO ISSUES FOUND"))

    def test_an_answer_with_several_findings_is_accepted(self):
        blocks = "\n\n".join("DEFECT: src/a.py:%d\nSpec says: x\nActual: y\nMinimal reproducer: 1 -> 2" % n
                             for n in range(1, 12))
        self.assertTrue(_validate(blocks))
        self.assertTrue(_validate("```python\n# tests/test_a.py\nassert False\n```\n\n" + blocks))


class TestEveryPassAsksForEveryDefect(unittest.TestCase):
    """The reviewer was told to give "exactly ONE" form, and 74 of 86 cross-model rounds with
    findings held one, so the next defect cost another round (agentm task 237, O13)."""

    def _framing(self, name: str) -> str:
        r = subprocess.run([_BASH, "-c", f'source "{_SCRIPT.as_posix()}"\nset_framing "$1" && printf "%s" "$framing"',
                            "_", name], capture_output=True, text=True, encoding="utf-8", timeout=10)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_the_instructions_ask_for_all_of_them_one_block_each(self):
        for name in ("correctness", "direction", "likeness", "craft"):
            with self.subTest(name=name):
                text = self._framing(name)
                self.assertIn("Report every defect you can support", text)
                self.assertIn("one FORM 1 or FORM 2 block for each", text)
                self.assertNotIn("exactly ONE", text)

    def test_the_retry_does_not_ask_for_one_either(self):
        self.assertNotIn("exactly ONE", _SCRIPT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
