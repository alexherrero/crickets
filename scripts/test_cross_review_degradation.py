#!/usr/bin/env python3
"""End-to-end tests for cross-review.sh's fallback visibility (crickets
Consolidation follow-ups batch; retargeted from `gemini` to `agy` in V8
proving Lane G, 2026-07-13; every fallback exit marked, 2026-09-13).

test_cross_review_validate.py already proves the output-contract validator
in isolation (sourced, never reaching main()). This file drives the real
main() end to end against a MOCKED `agy` binary placed on PATH — no live
LLM calls, no network, no dependency on the actual Antigravity CLI being
installed.

Covers:
  (a) a well-formed mocked reply passes through cleanly (exit 0).
  (b) a malformed/garbage reply triggers exactly one retry, then a clean
      rejection (exit 2) -- never a crash or a hang.
  (c) every fallback exit prints the visible "CROSS-REVIEW-DEGRADED: ..."
      marker as its only stdout line: a missing `agy`; agy printing nothing,
      on the first call or the retry; agy's print timeout, with or without
      part of an answer; a failed call; empty stdin; material over the size
      ceiling. A broken, absent or slow agy CLI can never silently downgrade
      a "cross-model" review into a same-model one without a trace.
  (d) the model agy is asked for: by default one `agy models` lists,
      CROSS_REVIEW_MODEL names another, and a name agy no longer serves
      degrades with a marker that names the model, with agy's error line
      and its model list on stderr.

The 2026-09-13 regression: agy ran into its 180s print timeout and exited 0
with nothing on stdout, and the script wrote only "agy call failed (exit
0)" to stderr. NoOutputTests reproduces that shape; it fails against 0.3.3.

The 2026-10-16 regression: agy 1.4.0 no longer served "Gemini 3.1 Pro
(High)", so every review degraded. ModelTests' passing cases fail against
0.4.0. The marker said only "agy returned no output (exit 1 after 3s, ...)",
and agy's error line sat above the five stderr lines the script kept, so
nothing named the model. The retired-model test fails against 0.4.1.

stdlib only.
"""
from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import time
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


# What `agy models` served on 2026-12-19 (agy 1.6.1), as display names, in its
# order. The list a fake agy serves; a name outside it is rejected the way agy
# does.
_AGY_SERVED_MODELS = (
    "Gemini Neon (High)", "Gemini Neon (XHigh)", "Gemini Neon (Medium)", "Gemini Neon (Low)",
    "Gemini Carbon (Medium)", "Gemini Carbon (High)", "Gemini Carbon (Low)", "Gemini Helium (High)",
    "Gemini Helium (XHigh)", "Gemini Helium (Medium)", "Gemini Helium (Low)", "Gemini Hydrogen (High)",
    "Gemini Hydrogen (XHigh)", "Gemini Hydrogen (Medium)", "Gemini Hydrogen (Low)", "Orchestrator (Neon)",
    "Orchestrator (Carbon)", "Claude Opus 5.5 (Low)", "Claude Opus 5.5 (Medium)", "Claude Opus 5.5 (High)",
    "Claude Sonnet 5.5 (Low)", "Claude Sonnet 5.5 (Medium)", "Claude Sonnet 5.5 (High)",
)


def _agy_models_branch(models=_AGY_SERVED_MODELS) -> str:
    """Bash for a fake agy that answers `agy models` the way the real one does:
    its progress line on stderr, then an "<id><TAB><name>" row per model."""
    rows = "".join(f"id-{i}\\t{name}\\n" for i, name in enumerate(models))
    return ('if [ "${1:-}" = models ]; then\n'
            '  echo "Fetching available models..." >&2\n'
            f"  printf '{rows}'\n  exit 0\nfi\n")


def _write_fake_agy(bin_dir: Path, body: str, models=_AGY_SERVED_MODELS) -> Path:
    """Write an executable fake `agy` script into `bin_dir` that runs `body`
    on stdout. Ignores its own argv (`-p`/`--model`/`--print-timeout` etc.)
    same as a real CLI would just use them; the fake never needs to care
    what they are. Doesn't touch stdin -- the real cross-review.sh closes
    agy's stdin (`< /dev/null`) rather than piping the review material, so
    there is nothing to consume here (unlike the old `gemini` fake).
    `agy models` lists `models` before `body` runs; None leaves it to `body`."""
    path = bin_dir / "agy"
    head = "" if models is None else _agy_models_branch(models)
    path.write_text(f"#!/usr/bin/env bash\n{head}{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _run_cross_review(material: str, *, path_prefix: "Path | None" = None,
                       env_extra: "dict | None" = None,
                       args: "tuple | list" = ()) -> subprocess.CompletedProcess:
    # Start from a clean CROSS_REVIEW_* slate: the caller's own tier or model
    # pin must not change what a test asserts.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("CROSS_REVIEW_") and k != "ANTIGRAVITY_AGENT"}
    # Whose code it is belongs to test_whose_code.py; these tests are about what comes after.
    env["CROSS_REVIEW_CHECKED"] = "1"
    if path_prefix is not None:
        env["PATH"] = f"{path_prefix}{os.pathsep}{env.get('PATH', '')}"
    else:
        # Deliberately narrow PATH so a real `agy`, if one ever appeared on
        # this machine, can't leak into the "missing binary" scenario.
        env["PATH"] = os.pathsep.join(p for p in ("/usr/bin", "/bin") if Path(p).is_dir())
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [_BASH, str(_SCRIPT), *args],
        input=material, capture_output=True, text=True, timeout=15, env=env,
    )


# agy 1.2.2's stderr line when --print-timeout fires, verbatim from a live
# probe with a 1s timeout. agy then exits 0 with what it had, usually nothing.
_AGY_TIMEOUT_LINE = ("[agy] print timeout after 1s with turn in progress; "
                     "returning partial output")


# Stand-in for the tier table (cross-review.sh's tier_defaults): a timeout and
# a ceiling a test can reach. The overrides in tier_settings stay real.
_TINY_TIER = ('tier_defaults() { FAMILIES="Gemini Neon"; EFFORT="Medium"; '
              'PRINT_TIMEOUT_SECS=%d; MAX_MATERIAL_BYTES=%d; }')


def _run_main_with(material: str, prelude: str, *, path_prefix: Path) -> subprocess.CompletedProcess:
    """Source the script, run `prelude` (assignments standing in for values a
    test can't wait out, like the 300s print timeout), then call main(). A
    stand-in tier table (_TINY_TIER) is the prelude for those."""
    env = {k: v for k, v in os.environ.items() if k != "ANTIGRAVITY_AGENT"}
    env["PATH"] = f"{path_prefix}{os.pathsep}{env.get('PATH', '')}"
    env["CROSS_REVIEW_CHECKED"] = "1"
    script = f'source "{_SCRIPT.as_posix()}"\n{prelude}\nmain\n'
    return subprocess.run(
        [_BASH, "-c", script],
        input=material, capture_output=True, text=True, timeout=15, env=env,
    )


def _degraded_line(test: unittest.TestCase, result: subprocess.CompletedProcess,
                   code: int) -> str:
    """The contract every fallback exit keeps: exit `code`, and stdout is one
    CROSS-REVIEW-DEGRADED line with nothing else. Returns that line."""
    test.assertEqual(result.returncode, code,
                     f"stdout={result.stdout!r} stderr={result.stderr!r}")
    lines = result.stdout.splitlines()
    test.assertEqual(len(lines), 1, f"stdout must be the marker alone: {result.stdout!r}")
    test.assertRegex(lines[0], r"^CROSS-REVIEW-DEGRADED: .+, using same-model reviewer$")
    return lines[0]


class WellFormedReplyTests(unittest.TestCase):
    def test_well_formed_reply_passes_through_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, (
                'echo "NO ISSUES FOUND"\n'
                'echo "Reviewed: src/foo.py"\n'
                'echo "Categories checked: spec adherence, edge cases, API design, '
                'security concerns without a lint rule, dead code, regressions"\n'
            ))
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
            self.assertIn("NO ISSUES FOUND", result.stdout)
            self.assertNotIn("CROSS-REVIEW-DEGRADED", result.stdout)


class MalformedReplyRetryTests(unittest.TestCase):
    def test_malformed_reply_retries_exactly_once_then_rejects_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            counter = Path(tmp) / "agy_calls.count"
            _write_fake_agy(bin_dir, (
                'n=0\n'
                f'[[ -f "{counter}" ]] && n=$(cat "{counter}")\n'
                'n=$((n + 1))\n'
                f'echo "$n" > "{counter}"\n'
                'echo "This looks fine overall, consider adding a few comments."\n'
            ))
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            # Never a crash/hang — a clean, deterministic rejection.
            self.assertEqual(result.returncode, 2, f"stderr={result.stderr!r}")
            self.assertIn(
                "CROSS-REVIEW-DEGRADED: agy response violated the output "
                "contract twice, using same-model reviewer",
                result.stdout,
            )
            # Exactly one retry: the initial call plus one more, never a
            # third attempt.
            self.assertEqual(counter.read_text(encoding="utf-8").strip(), "2")


class PromptTests(unittest.TestCase):
    """What the reviewer is asked, read from the prompt a fake agy was given."""

    def _prompts(self, answers, *, args=(), env_extra=None):
        """One review; the fake gives `answers` in turn. Returns the result and each call's prompt."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        for i, a in enumerate(answers, 1):
            (d / f"answer{i}").write_text(a, encoding="utf-8")
        at = d.as_posix()
        _write_fake_agy(d, (
            f'n=$(( $(ls "{at}" | grep -c "^prompt") + 1 ))\n'
            f'printf "%s" "$2" > "{at}/prompt$n"\n'
            f'cat "{at}/answer$n"\n'))
        result = _run_cross_review("=== ARTIFACT ===\nsome diff\n", path_prefix=d, args=args, env_extra=env_extra)
        prompts = [p.read_text(encoding="utf-8") for p in sorted(d.glob("prompt*"))]
        return result, prompts

    def test_the_retry_shows_the_rejected_answer_and_the_reason(self):
        bad = "DEFECT: src/foo.py\nActual: it drops the last batch\n"
        result, prompts = self._prompts([bad, "DEFECT: src/foo.py:9\nActual: it drops the last batch\n"])
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(result.stdout, "DEFECT: src/foo.py:9\nActual: it drops the last batch\n")
        self.assertEqual(len(prompts), 2)
        self.assertNotIn("rejected answer", prompts[0])
        self.assertIn("it drops the last batch", prompts[1])
        self.assertIn("was rejected because its DEFECT line does not give the place as path/file:line", prompts[1])
        # The second call is a new process: there is no response of its own to refer to.
        self.assertNotIn("previous response", prompts[1])
        self.assertIn("some diff", prompts[1])

    def test_a_decorated_answer_costs_no_second_call_and_is_passed_on_unchanged(self):
        answer = "**DEFECT:** `src/foo.py:9`\nActual: x\n"
        result, prompts = self._prompts([answer, "NO ISSUES FOUND\n"])
        self.assertEqual((result.returncode, len(prompts)), (0, 1), result.stderr)
        self.assertEqual(result.stdout, answer)

    def test_each_pass_is_asked_for_what_it_is(self):
        said = {
            "direction": "checking an approach before anything is built",
            "correctness": "adversarial code reviewer",
            "likeness": "against the reference it has to match",
            "craft": "technical quality of made work",
        }
        for name, opening in said.items():
            for args in (("--pass", name), (f"--pass={name}",)):
                with self.subTest(args=args):
                    result, (prompt,) = self._prompts(["NO ISSUES FOUND\n"], args=args)
                    self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
                    self.assertIn(opening, prompt)
                    for other in said:
                        if other != name:
                            self.assertNotIn(said[other], prompt)
        _, (plain,) = self._prompts(["NO ISSUES FOUND\n"])
        self.assertIn(said["correctness"], plain)

    def test_every_pass_names_the_sections_the_material_has(self):
        for name in ("direction", "correctness", "likeness", "craft"):
            with self.subTest(name=name):
                _, (prompt,) = self._prompts(["NO ISSUES FOUND\n"], args=("--pass", name))
                instructions = prompt.split("=== REVIEW MATERIAL ===")[0]
                for section in ("- ARTIFACT:", "- CONTRACT:", "- RULES:"):
                    self.assertIn(section, instructions)
                self.assertNotIn("PLAN", instructions)
                for form in ("FORM 1", "DEFECT: <path/file>:<line>", "NO ISSUES FOUND"):
                    self.assertIn(form, instructions)

    def test_an_unknown_pass_exits_2_without_calling_agy(self):
        for args, needle in ((("--pass", "vibes"), "unknown pass 'vibes'"), (("--pass",), "--pass needs a name")):
            with self.subTest(args=args):
                result, prompts = self._prompts(["NO ISSUES FOUND\n"], args=args)
                self.assertEqual((result.returncode, result.stdout, prompts), (2, "", []))
                self.assertIn(needle, result.stderr)

    def test_the_prompt_gives_the_size_ceiling_and_what_a_part_is(self):
        _, (prompt,) = self._prompts(["NO ISSUES FOUND\n"], env_extra={"CROSS_REVIEW_MAX_BYTES": "4321"})
        second = prompt.splitlines()[1]
        self.assertIn("at most 4321 bytes of material", second)
        self.assertIn('"part N of M"', second)
        # With the ceiling off there is no number to give.
        _, (prompt,) = self._prompts(["NO ISSUES FOUND\n"], env_extra={"CROSS_REVIEW_MAX_BYTES": "0"})
        self.assertNotIn("bytes of material", prompt)

    def test_stderr_names_the_model_that_gave_the_review(self):
        result, _ = self._prompts(["NO ISSUES FOUND\n"], args=("--tier", "high"))
        self.assertRegex(result.stderr, r"(?m)^cross-review: reviewed by Gemini Neon \(High\) in \d+s$")
        self.assertEqual(result.stdout, "NO ISSUES FOUND\n")
        result, _ = self._prompts(["prose\n", "more prose\n"])
        self.assertNotIn("reviewed by", result.stderr)


class MissingBinaryTests(unittest.TestCase):
    def test_missing_binary_falls_back_with_visible_degradation_marker(self):
        result = _run_cross_review("=== DIFF ===\nsome diff\n")
        self.assertEqual(
            _degraded_line(self, result, 1),
            "CROSS-REVIEW-DEGRADED: agy CLI unavailable, using same-model reviewer",
        )


class NoOutputTests(unittest.TestCase):
    """agy ending without an answer is a fallback exit like any other."""

    def test_agy_printing_nothing_and_exiting_zero_prints_the_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, "exit 0")
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("agy returned no output (exit 0 after ", line)
            self.assertIn("before its 300s print timeout", line)

    def test_print_timeout_agy_reports_is_named_in_the_marker(self):
        # The 2026-09-13 shape: empty stdout, exit 0, and agy's own timeout
        # line on stderr, which 0.3.3 sent to /dev/null.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, f'echo "{_AGY_TIMEOUT_LINE}" >&2\nexit 0')
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("agy returned no output (exit 0 after ", line)
            self.assertIn("its 300s print timeout fired", line)
            self.assertIn(_AGY_TIMEOUT_LINE, result.stderr)

    def test_silent_call_as_long_as_the_timeout_says_it_may_have_fired(self):
        # No timeout line from agy, but the call lasted the whole print
        # timeout. A one-second tier stands in for the real 300s.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, "sleep 2\nexit 0")
            result = _run_main_with("=== DIFF ===\nsome diff\n", _TINY_TIER % (1, 1_000_000),
                                    path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("agy returned no output (exit 0 after ", line)
            self.assertIn("its 1s print timeout may have fired", line)

    def test_nonzero_exit_with_no_output_prints_the_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, 'echo "agy: not signed in" >&2\nexit 3')
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("agy returned no output (exit 3 after ", line)
            self.assertIn("before its 300s print timeout", line)
            self.assertIn("agy: not signed in", result.stderr)

    def test_retry_that_returns_nothing_prints_the_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            counter = Path(tmp) / "agy_calls.count"
            _write_fake_agy(bin_dir, (
                'n=0\n'
                f'[[ -f "{counter}" ]] && n=$(cat "{counter}")\n'
                'n=$((n + 1))\n'
                f'echo "$n" > "{counter}"\n'
                'if [[ $n -eq 1 ]]; then echo "This looks fine overall."; fi\n'
                'exit 0\n'
            ))
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("agy returned no output on retry (exit 0 after ", line)
            self.assertEqual(counter.read_text(encoding="utf-8").strip(), "2")


class CutOffOrFailedReplyTests(unittest.TestCase):
    def test_timeout_with_partial_output_is_not_passed_off_as_a_review(self):
        # A cut-off answer can open with a line validate() accepts.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, (
                f'echo "{_AGY_TIMEOUT_LINE}" >&2\n'
                'echo "DEFECT: src/foo.py:12"\n'
                'echo "Spec says: the parser rejects"\n'
            ))
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("agy returned partial output (exit 0 after ", line)
            self.assertIn("its 300s print timeout fired", line)
            self.assertIn("DEFECT: src/foo.py:12", result.stderr)

    def test_timed_out_chatter_above_a_finished_answer_passes_through(self):
        # Only agy's own print-timeout line means the answer was cut off.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, (
                'echo "request timed out, retrying" >&2\n'
                'echo "NO ISSUES FOUND"\n'
                'echo "Reviewed: src/foo.py"\n'
            ))
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
            self.assertIn("NO ISSUES FOUND", result.stdout)
            self.assertNotIn("CROSS-REVIEW-DEGRADED", result.stdout)

    def test_nonzero_exit_with_output_prints_the_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, 'echo "NO ISSUES FOUND"\nexit 2')
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("agy failed (exit 2 after ", line)
            self.assertIn("NO ISSUES FOUND", result.stderr)


def _write_model_checking_agy(bin_dir: Path, log: Path, models=_AGY_SERVED_MODELS) -> None:
    """A fake agy that serves only `models` (default _AGY_SERVED_MODELS). It
    logs each --model it is given, answers a served one, and rejects any other
    the way the real one does: its error and model list on stderr, nothing on
    stdout, exit 1."""
    cases = " | ".join(f'"{name}"' for name in models)
    listing = "".join(f'  {name}\\n' for name in models)
    _write_fake_agy(bin_dir, (
        'model=""\n'
        'while (( $# )); do\n'
        '  case "$1" in\n'
        '    --model) model="$2"; shift 2 ;;\n'
        '    *) shift ;;\n'
        '  esac\n'
        'done\n'
        f'printf \'%s\\n\' "$model" >> "{log}"\n'
        'case "$model" in\n'
        f'  {cases}) echo "NO ISSUES FOUND"; echo "Reviewed: src/foo.py" ;;\n'
        '  *)\n'
        '    echo "error: invalid model selection (--model \\"$model\\" --effort \\"\\"): '
        'model $model is not recognized as a known model or custom model in settings" >&2\n'
        f'    printf \'Available models:\\n{listing}\' >&2\n'
        '    exit 1 ;;\n'
        'esac\n'
    ), models)


class PickModelTests(unittest.TestCase):
    """pick_model, sourced from the script: which listed model a preference
    asks for."""

    def _pick(self, families: str, effort: str, models) -> str:
        listing = "Fetching available models...\n" + "".join(f"some-id\t{m}\n" for m in models)
        r = subprocess.run([_BASH, "-c", f'source "{_SCRIPT.as_posix()}"\npick_model "$1" "$2"\n',
                            "x", families, effort],
                           input=listing, capture_output=True, text=True, timeout=15)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_the_first_family_wins_wherever_it_sits_in_the_list(self):
        models = ("Gemini Hydrogen (High)", "Gemini Helium (High)")
        self.assertEqual(self._pick("Gemini Helium,Gemini Hydrogen", "High", models), "Gemini Helium (High)")
        self.assertEqual(self._pick("Gemini Hydrogen,Gemini Helium", "High", models), "Gemini Hydrogen (High)")

    def test_the_next_family_when_the_first_is_not_served_at_the_effort(self):
        models = ("Gemini Helium (Medium)", "Gemini Helium (XHigh)", "Gemini Hydrogen (High)")
        self.assertEqual(self._pick("Gemini Helium,Gemini Hydrogen", "High", models), "Gemini Hydrogen (High)")

    def test_the_newest_version_wins_and_no_version_is_newest(self):
        versions = ("Gemini 5.9 Neon (High)", "Gemini 5.10 Neon (High)", "Gemini 4 Neon (High)")
        self.assertEqual(self._pick("Gemini Neon", "High", versions), "Gemini 5.10 Neon (High)")
        self.assertEqual(self._pick("Gemini Neon", "High", (*versions, "Gemini Neon (High)")),
                         "Gemini Neon (High)")
        self.assertEqual(self._pick("Claude Opus", "High", ("Claude Opus 5.5 (High)", "Claude Opus 5.6 (High)")),
                         "Claude Opus 5.6 (High)")

    def test_a_family_that_only_shares_a_word_is_not_a_match(self):
        self.assertEqual(self._pick("Gemini Neon", "High", ("Orchestrator (Neon)", "Gemini Neon Lite (High)",
                                                            "Gemini Carbon (High)")), "")


class AgentmRecallTests(unittest.TestCase):
    """agentm's agy plugin runs recall hooks on every agy call. A review judges
    the material cold, so cross-review.sh switches that off for its own call."""

    def test_agy_is_run_with_the_recall_switch_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            log = bin_dir / "recall_switch.log"
            _write_fake_agy(bin_dir, (
                f'printf \'%s\\n\' "${{AGENTM_AGY_RECALL-unset}}" >> "{log}"\n'
                'echo "NO ISSUES FOUND"\n'
            ))
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir,
                                       env_extra={"AGENTM_AGY_RECALL": "on"})
            self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
            self.assertEqual(log.read_text(encoding="utf-8").split(), ["off"])


    def test_agy_is_run_with_every_crickets_hook_off(self):
        # agy has no flag that turns hooks off; CRICKETS_HOOKS=off is the switch
        # every crickets hook reads (plan 225, audit U31).
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            log = bin_dir / "hooks_switch.log"
            _write_fake_agy(bin_dir, (
                f'printf \'%s\\n\' "${{CRICKETS_HOOKS-unset}}" >> "{log}"\n'
                'echo "NO ISSUES FOUND"\n'
            ))
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir,
                                       env_extra={"CRICKETS_HOOKS": "on"})
            self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
            self.assertEqual(log.read_text(encoding="utf-8").split(), ["off"])

    def test_the_prompt_says_the_reviewer_has_no_repo_and_how_long_it_has(self):
        # Plan 225 (audit U16): the model is told what it cannot see and the print
        # timeout, instead of finding out from a denied tool and a discarded answer.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            log = bin_dir / "prompt.txt"
            _write_fake_agy(bin_dir, f'printf "%s" "$2" | head -n 3 > "{log}"\necho "NO ISSUES FOUND"\n')
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir,
                                       env_extra={"CROSS_REVIEW_TIMEOUT_SECS": "77"})
            self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
            second = log.read_text(encoding="utf-8").splitlines()[1]
            self.assertIn("You have no access to the repository", second)
            self.assertIn("You have 77 seconds", second)
            self.assertIn("name what you could not check", second)


class NoToolsTests(unittest.TestCase):
    """`agy -p` is a full agent. On 2026-12-01 it spent a 300s print timeout
    running git and reading files in the caller's worktree instead of
    answering. So every call opens with a no-tools line, runs from a fresh
    empty folder (removed afterwards), and that folder holds a hook that
    denies every tool."""

    # The fake copies the folder it was run in, records where that was and
    # the prompt's first line, then answers. One numbered record per call.
    _RECORDING_AGY = (
        'n=$(ls "{rec}" | wc -l | tr -d " ")\n'
        'd="{rec}/call$n"\n'
        'mkdir -p "$d"\n'
        'cp -R . "$d/folder"\n'
        'pwd -P > "$d/cwd"\n'
        'printf "%s" "$2" | head -n 1 > "$d/first_line"\n'
        '{answer}\n'
    )

    def _run(self, answer: str):
        tmp = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        bin_dir, rec = Path(tmp) / "bin", Path(tmp) / "rec"
        bin_dir.mkdir()
        rec.mkdir()
        _write_fake_agy(bin_dir, self._RECORDING_AGY.format(rec=rec.as_posix(), answer=answer))
        result = _run_cross_review("=== DIFF ===\nsrc/foo.py changed\n", path_prefix=bin_dir)
        return result, sorted(rec.iterdir())

    def test_the_prompt_opens_with_the_no_tools_line(self):
        result, calls = self._run('echo "NO ISSUES FOUND"')
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(len(calls), 1)
        first = (calls[0] / "first_line").read_text(encoding="utf-8").strip()
        self.assertTrue(first.startswith("Answer from the review material below alone."), first)
        self.assertIn("Do not run commands, read files, search, or call any tool", first)

    def test_agy_runs_in_a_fresh_empty_folder_that_is_removed_after(self):
        result, calls = self._run('echo "NO ISSUES FOUND"')
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        cwd = (calls[0] / "cwd").read_text(encoding="utf-8").strip()
        self.assertNotEqual(Path(cwd).resolve(), Path.cwd().resolve())
        self.assertTrue(Path(cwd).name.startswith("cross-review-agy."), cwd)
        # Nothing in it but the hook that denies tools.
        folder = calls[0] / "folder"
        found = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*"))
        self.assertEqual(found, [".agents", ".agents/deny.json", ".agents/hooks.json"])
        self.assertFalse(Path(cwd).exists(), f"{cwd} was left behind")

    def test_the_retry_gets_its_own_fresh_folder(self):
        result, calls = self._run('echo "This looks fine overall."')
        self.assertEqual(result.returncode, 2, f"stdout={result.stdout!r}")
        self.assertEqual(len(calls), 2)
        cwds = [(c / "cwd").read_text(encoding="utf-8").strip() for c in calls]
        self.assertNotEqual(cwds[0], cwds[1])
        for c in calls:
            self.assertEqual(sorted(p.name for p in (c / "folder").iterdir()), [".agents"])
        for cwd in cwds:
            self.assertFalse(Path(cwd).exists(), f"{cwd} was left behind")

    def test_the_hook_denies_every_tool(self):
        _, calls = self._run('echo "NO ISSUES FOUND"')
        agents = calls[0] / "folder" / ".agents"
        hooks = __import__("json").loads((agents / "hooks.json").read_text(encoding="utf-8"))
        (group,) = hooks["cross-review-no-tools"]["PreToolUse"]
        self.assertEqual(group["matcher"], "*")
        (handler,) = group["hooks"]
        self.assertEqual(handler["type"], "command")
        if os.name == "nt":
            self.assertIn("type deny.json", handler["command"])
            return
        # Run it the way agy does: sh -c, in the folder holding hooks.json,
        # the hook input on stdin. The input carries the whole prompt, so make
        # it bigger than a pipe buffer: the hook must drain it and still answer.
        payload = '{"toolCall":{"name":"run_command"},"lastUserInput":"' + "x" * 200_000 + '"}'
        ran = subprocess.run(["sh", "-c", handler["command"]], cwd=agents, input=payload,
                             capture_output=True, text=True, timeout=10)
        self.assertEqual(ran.returncode, 0, ran.stderr)
        answer = __import__("json").loads(ran.stdout)
        self.assertEqual(answer["decision"], "deny")


class ModelTests(unittest.TestCase):
    """The model cross-review.sh asks agy for. agy 1.4.0 rejects a name it no
    longer serves, so on 2026-10-16 the old "Gemini 3.1 Pro (High)" pin sent
    every review to the same-model fallback."""

    def _run(self, env_extra: "dict | None" = None, models=_AGY_SERVED_MODELS):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        bin_dir = Path(tmp.name)
        log = bin_dir / "agy_models.log"
        _write_model_checking_agy(bin_dir, log, models)
        saved = os.environ.pop("CROSS_REVIEW_MODEL", None)
        if saved is not None:
            self.addCleanup(os.environ.__setitem__, "CROSS_REVIEW_MODEL", saved)
        result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir,
                                   env_extra=env_extra)
        asked = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        return result, asked

    def test_default_model_is_one_agy_serves(self):
        result, asked = self._run()
        self.assertEqual(result.returncode, 0, f"stdout={result.stdout!r} stderr={result.stderr!r}")
        self.assertIn("NO ISSUES FOUND", result.stdout)
        self.assertEqual(asked, ["Gemini Helium (High)"])

    def test_override_names_another_model(self):
        result, asked = self._run({"CROSS_REVIEW_MODEL": "Gemini Carbon (High)"})
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(asked, ["Gemini Carbon (High)"])

    def test_empty_override_keeps_the_default(self):
        result, asked = self._run({"CROSS_REVIEW_MODEL": ""})
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(asked, ["Gemini Helium (High)"])

    def test_a_model_agy_no_longer_serves_degrades_naming_the_model(self):
        # The 2026-10-16 shape, from agentm task 191's /bugfix.
        result, asked = self._run({"CROSS_REVIEW_MODEL": "Gemini 3.1 Pro (High)"})
        self.assertEqual(
            _degraded_line(self, result, 1),
            "CROSS-REVIEW-DEGRADED: agy does not serve model 'Gemini 3.1 Pro (High)' "
            "(see agy models; CROSS_REVIEW_MODEL names another), using same-model reviewer",
        )
        # agy's error line, above a model list longer than five lines.
        self.assertIn(
            'error: invalid model selection (--model "Gemini 3.1 Pro (High)" --effort ""): '
            "model Gemini 3.1 Pro (High) is not recognized as a known model or custom "
            "model in settings",
            result.stderr.splitlines(),
        )
        self.assertIn("Available models:", result.stderr)
        for name in _AGY_SERVED_MODELS:
            self.assertIn(name, result.stderr)
        # A rejected model is not a format miss, so there is no retry.
        self.assertEqual(asked, ["Gemini 3.1 Pro (High)"])

    # agy renames models by version number now and then (agy 1.6.1 dropped the
    # "4" from "Gemini 4 Neon (Medium)"). The tier's model is asked for under the
    # name the list gives it; a model the caller named is used as given.
    _RENAMED = tuple(m.replace("Gemini Helium (High)", "Gemini 5 Helium (High)")
                     for m in _AGY_SERVED_MODELS)

    def test_a_model_renamed_by_version_is_asked_for_by_its_listed_name(self):
        result, asked = self._run(models=self._RENAMED)
        self.assertEqual(result.returncode, 0, f"stdout={result.stdout!r} stderr={result.stderr!r}")
        self.assertIn("NO ISSUES FOUND", result.stdout)
        self.assertEqual(asked, ["Gemini 5 Helium (High)"])

    def test_a_named_model_is_never_swapped(self):
        result, asked = self._run({"CROSS_REVIEW_MODEL": "Gemini Helium (High)"},
                                  models=self._RENAMED)
        self.assertIn("agy does not serve model 'Gemini Helium (High)'", _degraded_line(self, result, 1))
        self.assertEqual(asked, ["Gemini Helium (High)"])

    def test_the_newest_of_two_versions_is_asked_for(self):
        result, asked = self._run(models=self._RENAMED + ("Gemini 6 Helium (High)",))
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(asked, ["Gemini 6 Helium (High)"])

    def test_no_family_served_degrades_naming_what_is(self):
        # A tier never falls back to a fixed name or to another family's model.
        gone = tuple(m for m in _AGY_SERVED_MODELS if "Gemini Neon" not in m and "Gemini Helium" not in m)
        result, asked = self._run(models=gone)
        line = _degraded_line(self, result, 1)
        self.assertIn("agy serves no Gemini Helium (High) or Gemini Neon (High) (CROSS_REVIEW_MODEL names another); it serves ", line)
        for name in gone:
            (self.assertNotIn if name.startswith("Claude") else self.assertIn)(name, line)
        self.assertEqual(asked, [])

    def test_default_takes_neon_when_helium_is_gone(self):
        # Helium leads since the replay of 2026-12-22 (agentm task 235). At any
        # other effort it is not the model that was compared, so Neon is next.
        for gone in ("Gemini Helium", "Gemini Helium (High)"):
            with self.subTest(gone=gone):
                result, asked = self._run(models=tuple(m for m in _AGY_SERVED_MODELS if gone not in m))
                self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
                self.assertEqual(asked, ["Gemini Neon (High)"])

    def test_wording_takes_helium_then_hydrogen_then_degrades(self):
        without = lambda *families: tuple(  # noqa: E731
            m for m in _AGY_SERVED_MODELS if not any(f in m for f in families))
        for models, expected in ((_AGY_SERVED_MODELS, "Gemini Helium (High)"),
                                 (without("Hydrogen"), "Gemini Helium (High)"),
                                 (without("Helium"), "Gemini Hydrogen (High)")):
            with self.subTest(expected=expected, served=len(models)):
                result, asked = self._run({"CROSS_REVIEW_TIER": "wording"}, models=models)
                self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
                self.assertEqual(asked, [expected])
                said = "cross-review: agy serves no Gemini Helium (High); using Gemini Hydrogen (High)"
                (self.assertIn if "Hydrogen" in expected else self.assertNotIn)(said, result.stderr)
        result, asked = self._run({"CROSS_REVIEW_TIER": "wording"}, models=without("Hydrogen", "Helium"))
        self.assertIn("agy serves no Gemini Helium (High) or Gemini Hydrogen (High) ",
                      _degraded_line(self, result, 1))
        self.assertEqual(asked, [])

    def _run_list(self, models_body: str, env_extra: "dict | None" = None, prelude: str = ""):
        """A fake agy whose `agy models` runs `models_body` and whose review
        call answers. Returns (result, the calls it got, in order). A `%s` in
        `prelude` is the file those calls are logged in."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        bin_dir = Path(tmp.name)
        log = bin_dir / "calls.log"
        _write_fake_agy(bin_dir, (
            f'echo "$1" >> "{log}"\n'
            f'if [ "$1" = models ]; then\n{models_body}\nfi\n'
            'echo "NO ISSUES FOUND"\n'), models=None)
        if prelude:
            result = _run_main_with("=== DIFF ===\nsome diff\n", prelude % log, path_prefix=bin_dir)
        else:
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir, env_extra=env_extra)
        return result, log.read_text(encoding="utf-8").splitlines()

    def test_a_list_that_will_not_read_degrades_before_the_review_call(self):
        for body, reason in (("echo 'network is down' >&2; exit 4", "agy models failed (exit 4)"),
                             ("exit 0", "agy models listed no models"),
                             ("echo 'Fetching available models...'; exit 0", "agy models listed no models")):
            with self.subTest(body=body):
                result, calls = self._run_list(body)
                self.assertIn(f"{reason}, so Gemini Helium (High) or Gemini Neon (High) could not be looked up",
                              _degraded_line(self, result, 1))
                self.assertEqual(calls, ["models"])
        self.assertIn("network is down", self._run_list("echo 'network is down' >&2; exit 4")[0].stderr)

    def test_a_list_that_hangs_is_stopped(self):
        # The one second starts when the fake agy has logged its call. A busy
        # machine can take longer than that to start it, and an agy stopped
        # before it began logs nothing.
        started = time.monotonic()
        result, calls = self._run_list("exec sleep 12", prelude=(
            'MODELS_TIMEOUT_SECS=1\n'
            'sleep() { until [ -s "%s" ]; do command sleep 0.1; done; command sleep "$@"; }'))
        self.assertLess(time.monotonic() - started, 10)
        self.assertIn("agy models did not answer in 1s, so Gemini Helium (High) or Gemini Neon (High) could not be looked up",
                      _degraded_line(self, result, 1))
        self.assertEqual(calls, ["models"])

    def test_the_list_is_read_once_and_only_when_no_model_is_named(self):
        rows = "printf 'a\\tGemini Helium (High)\\n'; exit 0"
        result, calls = self._run_list(rows)
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(calls, ["models", "-p"])
        result, calls = self._run_list(rows, {"CROSS_REVIEW_MODEL": "Gemini Carbon (High)"})
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(calls, ["-p"])

    def test_other_failures_keep_their_reasons(self):
        # Only agy's model rejection names the model; a sign-in failure that
        # mentions the model is still "no output".
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, (
                'echo "agy: not signed in; cannot load model settings" >&2\nexit 1'
            ))
            result = _run_cross_review("=== DIFF ===\nsome diff\n", path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("agy returned no output (exit 1 after ", line)
            self.assertNotIn("does not serve model", line)


def _write_argv_logging_agy(bin_dir: Path, log: Path) -> None:
    """A fake agy that logs `<model>|<print-timeout>` for each call and answers
    well-formed, so a test can read back what a tier asked agy for."""
    _write_fake_agy(bin_dir, (
        'model=""; timeout=""\n'
        'while (( $# )); do\n'
        '  case "$1" in\n'
        '    --model) model="$2"; shift 2 ;;\n'
        '    --print-timeout) timeout="$2"; shift 2 ;;\n'
        '    *) shift ;;\n'
        '  esac\n'
        'done\n'
        f'printf \'%s|%s\\n\' "$model" "$timeout" >> "{log}"\n'
        'echo "NO ISSUES FOUND"\n'
    ))


class TierTests(unittest.TestCase):
    """--tier / CROSS_REVIEW_TIER pick the model and the print timeout agy is
    asked for; the explicit overrides still win; an unknown tier is a caller
    error (exit 2) that never reaches agy."""

    def _run(self, *, args=(), env_extra=None, material="=== DIFF ===\nsome diff\n"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        bin_dir = Path(tmp.name)
        log = bin_dir / "agy_argv.log"
        _write_argv_logging_agy(bin_dir, log)
        result = _run_cross_review(material, path_prefix=bin_dir, env_extra=env_extra, args=args)
        asked = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        return result, asked

    def test_no_tier_means_default(self):
        result, asked = self._run()
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(asked, ["Gemini Helium (High)|300s"])

    def test_each_tier_resolves_to_its_model_and_timeout(self):
        for tier, expected in (
            ("default", "Gemini Helium (High)|300s"),
            ("high", "Gemini Neon (High)|480s"),
            ("wording", "Gemini Helium (High)|300s"),
        ):
            with self.subTest(tier=tier, via="flag"):
                result, asked = self._run(args=("--tier", tier))
                self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
                self.assertEqual(asked, [expected])
            with self.subTest(tier=tier, via="env"):
                result, asked = self._run(env_extra={"CROSS_REVIEW_TIER": tier})
                self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
                self.assertEqual(asked, [expected])
            with self.subTest(tier=tier, via="flag=value"):
                result, asked = self._run(args=(f"--tier={tier}",))
                self.assertEqual(asked, [expected])

    def test_the_flag_beats_the_environment(self):
        result, asked = self._run(args=("--tier", "wording"),
                                  env_extra={"CROSS_REVIEW_TIER": "high"})
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(asked, ["Gemini Helium (High)|300s"])

    def test_model_override_wins_in_every_tier_and_keeps_the_tiers_timeout(self):
        result, asked = self._run(args=("--tier", "high"),
                                  env_extra={"CROSS_REVIEW_MODEL": "Gemini Carbon (High)"})
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(asked, ["Gemini Carbon (High)|480s"])

    def test_timeout_override_wins_over_the_tiers_timeout(self):
        result, asked = self._run(args=("--tier", "high"),
                                  env_extra={"CROSS_REVIEW_TIMEOUT_SECS": "45"})
        self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        self.assertEqual(asked, ["Gemini Neon (High)|45s"])

    def test_a_malformed_timeout_override_is_ignored_out_loud(self):
        # "00" and "000" are zero too (#287): the guard once matched only the literal "0".
        for bad in ("fast", "0", "00", "000", "30s", "-5"):
            with self.subTest(value=bad):
                result, asked = self._run(env_extra={"CROSS_REVIEW_TIMEOUT_SECS": bad})
                self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
                self.assertEqual(asked, ["Gemini Helium (High)|300s"])
                self.assertIn(f"ignoring CROSS_REVIEW_TIMEOUT_SECS='{bad}'", result.stderr)

    def test_the_tier_table_ceilings(self):
        # 160 KB for every tier since 2026-12-22 (agentm task 235): the largest size
        # measured to work. The measurement is in cross-review.sh's header.
        # Read the table itself: pushing 60 KB through a fake agy's argv would
        # fail on Windows, and the over-ceiling side is covered by the marker
        # tests, which never reach agy.
        script = (f'source "{_SCRIPT.as_posix()}"\n'
                  'for t in default high wording; do tier_defaults "$t"; '
                  'echo "$t|$FAMILIES|$EFFORT|$PRINT_TIMEOUT_SECS|$MAX_MATERIAL_BYTES"; done\n')
        out = subprocess.run([_BASH, "-c", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.splitlines(), [
            "default|Gemini Helium,Gemini Neon|High|300|160000",
            "high|Gemini Neon|High|480|160000",
            "wording|Gemini Helium,Gemini Hydrogen|High|300|160000",
        ])

    def test_tiers_prints_the_table_for_agentms_model_watch(self):
        # agentm parses these lines (model_release_watch.py): a changed shape
        # needs a change there too. No agy, no material, no model call.
        r = _run_cross_review("", args=("--tiers",))
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertEqual(r.stdout.splitlines(), [
            "default\tGemini Helium,Gemini Neon\tHigh",
            "high\tGemini Neon\tHigh",
            "wording\tGemini Helium,Gemini Hydrogen\tHigh",
            "antigravity default\tClaude Sonnet\tMedium",
            "antigravity high\tClaude Opus\tHigh",
            "antigravity wording\tClaude Sonnet\tMedium",
        ])

    def test_the_default_ceiling_still_degrades_before_agy(self):
        result, asked = self._run(material="x" * 160_001)
        line = _degraded_line(self, result, 1)
        self.assertIn("review material is 160001 bytes, over the 160000-byte ceiling for one review", line)
        self.assertEqual(asked, [])

    def test_the_high_tiers_ceiling_degrades_before_agy_too(self):
        result, asked = self._run(args=("--tier", "high"), material="x" * 170_000)
        line = _degraded_line(self, result, 1)
        self.assertIn("review material is 170000 bytes, over the 160000-byte ceiling for one review", line)
        self.assertEqual(asked, [])

    def test_an_unknown_tier_exits_2_without_calling_agy(self):
        for how in ({"args": ("--tier", "turbo")},
                    {"args": ("--tier=turbo",)},
                    {"env_extra": {"CROSS_REVIEW_TIER": "turbo"}}):
            with self.subTest(how=how):
                result, asked = self._run(**how)
                self.assertEqual(result.returncode, 2, f"stderr={result.stderr!r}")
                self.assertIn("unknown tier 'turbo'", result.stderr)
                self.assertEqual(result.stdout, "", "a caller error is not a degradation")
                self.assertEqual(asked, [])

    def test_an_unknown_argument_or_a_bare_tier_flag_exits_2(self):
        for args, needle in ((("--bogus",), "unknown argument '--bogus'"),
                             (("--tier",), "--tier needs a name")):
            with self.subTest(args=args):
                result, asked = self._run(args=args)
                self.assertEqual(result.returncode, 2, f"stderr={result.stderr!r}")
                self.assertIn(needle, result.stderr)
                self.assertEqual(asked, [])


class NoMaterialTests(unittest.TestCase):
    def test_empty_stdin_prints_the_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, 'echo "NO ISSUES FOUND"')
            result = _run_cross_review("", path_prefix=bin_dir)
            self.assertEqual(
                _degraded_line(self, result, 2),
                "CROSS-REVIEW-DEGRADED: no review material on stdin, using same-model reviewer",
            )


class MaterialCeilingTests(unittest.TestCase):
    """Material too big for an answer inside agy's print timeout degrades
    before agy is called, instead of spending the timeout. Materials carry no
    newlines, so their byte counts match on every platform."""

    def test_the_agentm_plan_07_material_degrades_without_calling_agy(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            called = Path(tmp) / "agy_called"
            _write_fake_agy(bin_dir, f'touch "{called}"\necho "NO ISSUES FOUND"')
            # 216,549 bytes: that review's whole material.
            result = _run_cross_review("x" * 216_549, path_prefix=bin_dir)
            self.assertEqual(
                _degraded_line(self, result, 1),
                "CROSS-REVIEW-DEGRADED: review material is 216549 bytes, over the "
                "160000-byte ceiling for one review, using same-model reviewer",
            )
            self.assertFalse(called.exists(), "agy must not be called over the ceiling")

    def test_material_at_the_ceiling_still_goes_to_agy(self):
        # A 200-byte tier ceiling stands in for the real one, so no test
        # pushes 50 KB through agy's argv.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, 'echo "NO ISSUES FOUND"')
            result = _run_main_with("x" * 200, _TINY_TIER % (180, 200), path_prefix=bin_dir)
            self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
            self.assertEqual(result.stdout, "NO ISSUES FOUND\n")

    def test_override_sets_another_ceiling(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, 'echo "NO ISSUES FOUND"')
            result = _run_cross_review("x" * 200, path_prefix=bin_dir,
                                       env_extra={"CROSS_REVIEW_MAX_BYTES": "100"})
            line = _degraded_line(self, result, 1)
            self.assertIn("review material is 200 bytes, over the 100-byte ceiling", line)

    def test_override_of_zero_turns_the_check_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, 'echo "NO ISSUES FOUND"')
            result = _run_main_with("x" * 200,
                                    _TINY_TIER % (180, 10) + "\nCROSS_REVIEW_MAX_BYTES=0",
                                    path_prefix=bin_dir)
            self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
            self.assertEqual(result.stdout, "NO ISSUES FOUND\n")

    def test_a_prompt_agy_would_cut_is_never_sent_even_with_the_ceiling_off(self):
        # agy 1.6.1 cuts a prompt at about 191,600 bytes and tells only the model, so
        # a review of the first half came back looking like a review of the whole.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            called = Path(tmp) / "agy_called"
            _write_fake_agy(bin_dir, f'touch "{called}"\necho "NO ISSUES FOUND"')
            result = _run_cross_review("x" * 200_000, path_prefix=bin_dir,
                                       env_extra={"CROSS_REVIEW_MAX_BYTES": "0"})
            line = _degraded_line(self, result, 1)
            self.assertRegex(line, r"the whole prompt is 20\d{4} bytes, over the 1[39][01]000 that reach agy's model uncut")
            self.assertFalse(called.exists(), "agy must not be called with a prompt it would cut")

    def test_the_prompt_limit_counts_the_instructions_and_leaves_room_for_a_full_ceiling(self):
        # The limit is on the whole prompt: material just under it is still over
        # once the instructions are added. And on macOS and Windows a full
        # ceiling of material, plus a quoted 4000-character answer, fits.
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, 'echo "NO ISSUES FOUND"')
            tiny = _TINY_TIER % (300, 0) + "\nAGY_PROMPT_MAX_BYTES=%d"
            result = _run_main_with("x" * 900, tiny % 1000, path_prefix=bin_dir)
            self.assertIn("over the 1000 that reach", _degraded_line(self, result, 1))
            result = _run_main_with("x" * 900, tiny % 20_000, path_prefix=bin_dir)
            self.assertEqual(result.returncode, 0, f"stderr={result.stderr!r}")
        script = (f'OSTYPE=darwin; source "{_SCRIPT.as_posix()}"\n'
                  'for p in direction correctness likeness craft; do\n'
                  '  set_framing "$p"; material=""\n'
                  '  echo $(( $(agy_prompt "$framing" | wc -c) + MAX_MATERIAL_BYTES + 16000 + 1000 < AGY_PROMPT_MAX_BYTES ))\n'
                  'done\n')
        out = subprocess.run([_BASH, "-c", script], capture_output=True, text=True, timeout=15)
        self.assertEqual(out.stdout.split(), ["1"] * 4, out.stderr)

    def test_override_that_is_not_a_byte_count_is_ignored_out_loud(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            _write_fake_agy(bin_dir, 'echo "NO ISSUES FOUND"')
            result = _run_main_with("x" * 200,
                                    _TINY_TIER % (180, 100) + "\nCROSS_REVIEW_MAX_BYTES=50KB",
                                    path_prefix=bin_dir)
            line = _degraded_line(self, result, 1)
            self.assertIn("over the 100-byte ceiling", line)
            self.assertIn("ignoring CROSS_REVIEW_MAX_BYTES='50KB'", result.stderr)


def _write_fake(bin_dir: Path, name: str, body: str) -> Path:
    path = bin_dir / name
    path.write_text(f"#!/usr/bin/env bash\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return path


_REVIEW = 'echo "NO ISSUES FOUND"; echo "Reviewed: src/foo.py"'


class AntigravityHostTests(unittest.TestCase):
    """On Antigravity the reviewer is Claude: through agy, then the claude CLI
    on the Claude Code quota, then the marker. Fakes only; nothing calls a model."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        self.log = self.dir / "calls.log"

    def agy(self, body: str) -> None:
        _write_fake(self.bin, "agy", f'printf "agy %s\\n" "$*" >> "{self.log}"\n{_agy_models_branch()}{body}')

    def claude(self, body: str) -> None:
        _write_fake(self.bin, "claude",
                    f'printf "claude %s\\n" "$*" >> "{self.log}"\n'
                    f'cat > "{self.dir}/claude.stdin"\n{body}')

    def run_review(self, *args: str, env: "dict | None" = None, prelude: str = "") -> subprocess.CompletedProcess:
        base = {k: v for k, v in os.environ.items()
                if not k.startswith(("CROSS_REVIEW_", "ANTIGRAVITY_")) and k not in ("CLAUDECODE",)}
        # Only the fakes, never a real agy or claude on this machine.
        base["PATH"] = os.pathsep.join([str(self.bin), *(p for p in ("/usr/bin", "/bin") if Path(p).is_dir())])
        base["ANTIGRAVITY_AGENT"] = "1"
        base["CROSS_REVIEW_CHECKED"] = "1"  # for the runs that name Claude Code; whose code it is isn't tested here
        base.update(env or {})
        script = f'source "{_SCRIPT.as_posix()}"\n{prelude}\nmain {" ".join(args)}\n'
        return subprocess.run([_BASH, "-c", script], input="=== DIFF ===\nthe material\n",
                              capture_output=True, text=True, timeout=20, env=base)

    def calls(self) -> str:
        return self.log.read_text(encoding="utf-8") if self.log.exists() else ""

    def test_claude_through_agy_answers_and_the_claude_cli_is_not_called(self):
        self.agy(_REVIEW)
        self.claude(_REVIEW)
        r = self.run_review()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NO ISSUES FOUND", r.stdout)
        self.assertIn("--model Claude Sonnet 5.5 (Medium)", self.calls())
        self.assertNotIn("claude -p", self.calls())

    def test_a_spent_agy_quota_falls_back_to_the_claude_cli(self):
        self.agy('echo "quota exhausted for Claude Sonnet 5.5" >&2; exit 1')
        self.claude(_REVIEW)
        r = self.run_review()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NO ISSUES FOUND", r.stdout)
        self.assertNotIn("CROSS-REVIEW-DEGRADED", r.stdout)
        self.assertIn("trying the claude CLI", r.stderr)
        call = [l for l in self.calls().splitlines() if l.startswith("claude ")][0]
        for flag in ("-p", "--safe-mode", "--tools  ", "--no-session-persistence", "--model sonnet",
                     "--effort medium "):
            self.assertIn(flag, call + " ")
        self.assertIn("the material", (self.dir / "claude.stdin").read_text(encoding="utf-8"))

    def test_no_agy_at_all_goes_straight_to_the_claude_cli(self):
        self.claude(_REVIEW)
        r = self.run_review()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("agy CLI unavailable", r.stderr)

    def test_the_high_tier_asks_for_opus(self):
        self.agy("exit 1")
        self.claude(_REVIEW)
        r = self.run_review("--tier", "high")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--model Claude Opus 5.5 (High)", self.calls())
        self.assertIn("--model opus", self.calls())
        # Without the flag the claude CLI reviews a high-risk change at its own default, medium.
        self.assertIn("--effort high", self.calls())

    def test_both_failing_prints_the_marker_naming_both(self):
        self.agy("exit 1")
        self.claude('echo "API Error: 529 overloaded" >&2; exit 1')
        r = self.run_review()
        line = _degraded_line(self, r, 1)
        self.assertIn("the claude CLI gave no review", line)
        self.assertIn("after agy returned no output", line)
        self.assertIn("529 overloaded", r.stderr)

    def test_no_claude_cli_prints_the_marker(self):
        self.agy("exit 1")
        line = _degraded_line(self, self.run_review(), 1)
        self.assertIn("the claude CLI is unavailable", line)

    def test_a_slow_claude_cli_is_stopped_at_the_timeout(self):
        self.agy("exit 1")
        self.claude('sleep 15; echo "NO ISSUES FOUND"')
        started = time.monotonic()
        r = self.run_review(prelude=_TINY_TIER % (1, 1_000_000))
        self.assertLess(time.monotonic() - started, 10)
        line = _degraded_line(self, r, 1)
        self.assertIn("ran out of its 1s timeout", line)

    def test_a_claude_cli_that_ignores_sigterm_is_still_stopped(self):
        # Found by review: TERM alone let a process that traps it run on.
        self.agy("exit 1")
        self.claude('trap "" TERM; sleep 15; echo "NO ISSUES FOUND"')
        started = time.monotonic()
        r = self.run_review(prelude=_TINY_TIER % (1, 1_000_000))
        self.assertLess(time.monotonic() - started, 8)
        line = _degraded_line(self, r, 1)
        self.assertIn("ran out of its 1s timeout", line)

    def test_a_contract_violation_through_agy_stands(self):
        self.agy('echo "Looks fine to me."')
        self.claude(_REVIEW)
        r = self.run_review()
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertNotIn("claude -p", self.calls())

    def test_claude_code_is_the_host_when_claudecode_is_set(self):
        self.agy(_REVIEW)
        self.claude(_REVIEW)
        r = self.run_review(env={"CLAUDECODE": "1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--model Gemini Helium (High)", self.calls())

    def test_cross_review_host_wins_over_the_environment(self):
        self.agy(_REVIEW)
        r = self.run_review(env={"CROSS_REVIEW_HOST": "claude-code"})
        self.assertIn("--model Gemini Helium (High)", self.calls())
        self.agy("exit 1")
        self.claude(_REVIEW)
        r = self.run_review(env={"CLAUDECODE": "1", "CROSS_REVIEW_HOST": "antigravity"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("claude -p", self.calls())

    def test_no_claude_model_through_agy_goes_to_the_claude_cli(self):
        _write_fake(self.bin, "agy", _agy_models_branch(("Gemini Neon (Medium)", "Claude Haiku 5.5 (Low)")))
        self.claude(_REVIEW)
        r = self.run_review()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("agy serves no Claude Sonnet (Medium) (CROSS_REVIEW_MODEL names another); "
                      "it serves Claude Haiku 5.5 (Low)", r.stderr)

    def test_model_overrides_reach_both_clis(self):
        self.agy("exit 1")
        self.claude(_REVIEW)
        r = self.run_review(env={"CROSS_REVIEW_MODEL": "Claude Opus 5.5 (Low)",
                                 "CROSS_REVIEW_CLAUDE_MODEL": "claude-sonnet-5-5"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--model Claude Opus 5.5 (Low)", self.calls())
        self.assertIn("--model claude-sonnet-5-5", self.calls())


# agy 1.5's stderr in print mode with no session, verbatim from the
# 2026-11-26 Antigravity run (its 60s wait shortened to nothing here).
_AGY_SIGNED_OUT = ('echo "Waiting for authentication (timeout 60s)..." >&2; '
                   'echo "Or, paste the authorization code here and press Enter:" >&2; '
                   'echo "Error: authentication timed out." >&2; '
                   'echo "error: authentication failed or timed out" >&2; exit 1')
# The claude CLI from the same run: the message is on stdout, exit 1.
_CLAUDE_SIGNED_OUT = 'echo "Not logged in · Please run /login"; exit 1'


def _login_line(test: unittest.TestCase, result: subprocess.CompletedProcess) -> str:
    """A sign-in stop: exit 3, and stdout is one CROSS-REVIEW-NEEDS-LOGIN line
    with no CROSS-REVIEW-DEGRADED anywhere, so no caller falls back."""
    test.assertEqual(result.returncode, 3, f"stdout={result.stdout!r} stderr={result.stderr!r}")
    lines = result.stdout.splitlines()
    test.assertEqual(len(lines), 1, f"stdout must be the marker alone: {result.stdout!r}")
    test.assertRegex(lines[0], r"^CROSS-REVIEW-NEEDS-LOGIN: .+ signed out: .+, then run the review again$")
    test.assertNotIn("CROSS-REVIEW-DEGRADED", result.stdout)
    return lines[0]


class SignedOutTests(unittest.TestCase):
    """A signed-out CLI stops the review for the operator to sign in (exit 3)
    instead of falling back. The 2026-11-26 regression: both CLIs were signed
    out on an Antigravity /work run, every pass fell back to a same-model
    reviewer, and nothing asked the operator to sign in. Against code-review
    2.3.4 each of these exits 1 with a CROSS-REVIEW-DEGRADED line."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        self.log = self.dir / "calls.log"

    def agy(self, body: str) -> None:
        _write_fake(self.bin, "agy", f'printf "agy %s\\n" "$*" >> "{self.log}"\n{_agy_models_branch()}{body}')

    def claude(self, body: str, *, logged_in: bool = True) -> None:
        status = "true" if logged_in else "false"
        _write_fake(self.bin, "claude",
                    f'printf "claude %s\\n" "$*" >> "{self.log}"\n'
                    f'if [ "$1" = auth ]; then echo \'{{"loggedIn": {status}}}\'; exit 0; fi\n'
                    f'cat > /dev/null\n{body}')

    def run_review(self, *, antigravity: bool) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("CROSS_REVIEW_", "ANTIGRAVITY_")) and k != "CLAUDECODE"}
        env["PATH"] = os.pathsep.join([str(self.bin), *(p for p in ("/usr/bin", "/bin") if Path(p).is_dir())])
        env["CROSS_REVIEW_HOST"] = "antigravity" if antigravity else "claude-code"
        env["CROSS_REVIEW_CHECKED"] = "1"  # whose code it is isn't tested here
        return subprocess.run([_BASH, str(_SCRIPT)], input="=== DIFF ===\nthe material\n",
                              capture_output=True, text=True, timeout=20, env=env)

    def calls(self) -> "list[str]":
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def test_claude_code_signed_out_agy_stops_without_a_retry(self):
        self.agy(_AGY_SIGNED_OUT)
        r = self.run_review(antigravity=False)
        line = _login_line(self, r)
        self.assertIn("agy is signed out", line)
        self.assertIn("run `agy` in a terminal", line)
        self.assertIn("authentication failed or timed out", r.stderr)
        self.assertNotIn("BypassSandbox", r.stderr)
        self.assertEqual(len([c for c in self.calls() if c.startswith("agy -p")]), 1)

    def test_agy_signed_out_when_the_list_is_read_stops_too(self):
        _write_fake(self.bin, "agy", f'printf "agy %s\\n" "$*" >> "{self.log}"\n{_AGY_SIGNED_OUT}')
        for antigravity in (False, True):
            with self.subTest(antigravity=antigravity):
                self.log.unlink(missing_ok=True)
                r = self.run_review(antigravity=antigravity)
                self.assertIn("agy is signed out", _login_line(self, r))
                self.assertEqual(self.calls(), ["agy models"])

    def test_antigravity_signed_out_agy_emits_sandbox_hint_on_stderr_only(self):
        self.agy(_AGY_SIGNED_OUT)
        self.claude(_REVIEW)
        r = self.run_review(antigravity=True)
        line = _login_line(self, r)
        self.assertIn("agy is signed out", line)
        self.assertNotIn("BypassSandbox", line)
        self.assertIn("if this ran inside Antigravity's terminal sandbox", r.stderr)
        self.assertIn("BypassSandbox: true", r.stderr)

    def test_antigravity_rule_emitted_only_for_antigravity_host(self):
        agy_rule = (_REPO / "dist" / "antigravity" / "plugins" / "code-review"
                    / "rules" / "cross-review-unsandboxed.md")
        claude_rule = (_REPO / "dist" / "claude-code" / "plugins" / "code-review"
                       / "rules" / "cross-review-unsandboxed.md")
        self.assertTrue(agy_rule.is_file(), agy_rule)
        self.assertIn("trigger: model_decision", agy_rule.read_text(encoding="utf-8"))
        self.assertFalse(claude_rule.exists(), claude_rule)

    def test_antigravity_signed_out_agy_stops_before_the_claude_cli(self):
        self.agy(_AGY_SIGNED_OUT)
        self.claude(_REVIEW)
        line = _login_line(self, self.run_review(antigravity=True))
        self.assertIn("agy is signed out", line)
        self.assertNotIn("claude CLI", line)
        self.assertFalse([c for c in self.calls() if c.startswith("claude -p")],
                         "a signed-out agy must stop the run, not hand it to the claude CLI")

    def test_antigravity_both_signed_out_names_both_in_one_stop(self):
        self.agy(_AGY_SIGNED_OUT)
        self.claude(_REVIEW, logged_in=False)
        line = _login_line(self, self.run_review(antigravity=True))
        self.assertIn("agy and the claude CLI are signed out", line)
        self.assertIn("run `agy` in a terminal", line)
        self.assertIn("run `claude` in a terminal, then /login", line)

    def test_antigravity_signed_out_claude_cli_stops(self):
        self.agy('echo "quota exhausted for Claude Sonnet 5.5" >&2; exit 1')
        self.claude(_CLAUDE_SIGNED_OUT)
        r = self.run_review(antigravity=True)
        line = _login_line(self, r)
        self.assertIn("the claude CLI is signed out", line)
        self.assertIn("Not logged in", r.stderr)

    def test_an_expired_claude_session_on_stderr_stops_too(self):
        self.agy("exit 1")
        self.claude('echo "Failed to authenticate: OAuth session expired and could not be refreshed" >&2; exit 1')
        line = _login_line(self, self.run_review(antigravity=True))
        self.assertIn("the claude CLI is signed out", line)

    def test_a_review_that_quotes_the_phrases_is_still_a_review(self):
        # Read only from a call that gave no review: an answer may quote them.
        self.agy('echo "Waiting for authentication (timeout 60s)..." >&2; '
                 'echo "NO ISSUES FOUND"; echo "Reviewed: login.py (handles not logged in)"')
        r = self.run_review(antigravity=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NO ISSUES FOUND", r.stdout)
        self.agy("exit 1")
        self.claude('echo "NO ISSUES FOUND"; echo "Reviewed: auth.py (Please run /login message)"')
        r = self.run_review(antigravity=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NO ISSUES FOUND", r.stdout)


if __name__ == "__main__":
    unittest.main()
